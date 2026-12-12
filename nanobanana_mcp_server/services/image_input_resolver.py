"""Unified input image resolver for remote and local MCP clients.

Supports resolving images from:
1. Direct base64 or data URI (image_base64)
2. Remote HTTP/HTTPS URL (image_url, with SSRF protection)
3. Previously generated asset ID (asset_id, looked up in ImageDatabaseService). If the id is not
   known locally and the image catalog is enabled, it is fetched from the catalog.
4. Image catalog ID (catalog_id, or an asset_id written as "catalog:<id>"), fetched from the catalog
5. Gemini Files API ID (file_id, e.g. 'files/abc123')
6. Named reference from registry (reference_name)
7. Local file path or filename (image_path, via file_discovery)
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
import ipaddress
import logging
import mimetypes
import os
import re
import socket
from typing import Optional
from urllib.parse import urlparse

import httpx

from ..config.constants import MAX_REMOTE_IMAGE_BYTES, SUPPORTED_IMAGE_TYPES
from ..config.references import load_references, resolve_reference
from ..core.exceptions import ValidationError
from ..utils.file_discovery import find_image_file
from .catalog_client import (
    CATALOG_ID_PREFIX,
    CatalogError,
    get_catalog_client,
    strip_catalog_prefix,
)

logger = logging.getLogger(__name__)

_DATA_URI_RE = re.compile(r"^data:(?P<mime>image/[a-zA-Z0-9.+-]+);base64,(?P<data>.+)$", re.DOTALL)


@dataclass
class ResolvedImage:
    """Resolved raw image bytes and metadata."""

    data: bytes
    mime_type: str
    source_label: str
    file_path: Optional[str] = None
    file_id: Optional[str] = None
    asset_id: Optional[str] = None
    catalog_id: Optional[str] = None

    @property
    def base64_data(self) -> str:
        return base64.b64encode(self.data).decode("utf-8")


def _validate_public_url(url: str) -> None:
    """Validate URL scheme and block private/loopback/link-local addresses (SSRF guard)."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationError(f"Invalid image URL: {url}")

    if os.getenv("ALLOW_LOCAL_URLS", "false").lower() == "true":
        return

    hostname = parsed.hostname
    if not hostname:
        raise ValidationError(f"Missing hostname in image URL: {url}")

    lower_host = hostname.lower()
    if lower_host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        raise ValidationError(f"Blocked loopback URL: {url}")

    try:
        infos = socket.getaddrinfo(hostname, None)
        for info in infos:
            ip_str = info[4][0]
            ip_obj = ipaddress.ip_address(ip_str)
            if (
                ip_obj.is_private
                or ip_obj.is_loopback
                or ip_obj.is_link_local
                or ip_obj.is_multicast
                or ip_obj.is_reserved
            ):
                raise ValidationError(f"Blocked non-public IP address for URL: {url}")
    except socket.gaierror as e:
        raise ValidationError(f"Could not resolve hostname in URL '{url}': {e}") from e


def decode_base64_image(image_base64: str, default_mime: str = "image/png") -> tuple[bytes, str]:
    """Decode raw base64 or data URI image payload."""
    stripped = image_base64.strip()
    mime_type = default_mime
    b64_payload = stripped

    match = _DATA_URI_RE.match(stripped)
    if match:
        mime_type = match.group("mime").lower()
        b64_payload = match.group("data")

    try:
        raw = base64.b64decode(b64_payload, validate=True)
    except Exception as e:
        raise ValidationError(f"Invalid base64 image payload: {e}") from e

    if not raw:
        raise ValidationError("Decoded base64 image is empty")
    if len(raw) > MAX_REMOTE_IMAGE_BYTES:
        raise ValidationError(
            f"Image size ({len(raw)} bytes) exceeds limit ({MAX_REMOTE_IMAGE_BYTES} bytes)"
        )
    if mime_type not in SUPPORTED_IMAGE_TYPES:
        raise ValidationError(f"Unsupported image MIME type: {mime_type}")
    return raw, mime_type


def fetch_image_url(url: str, timeout: float = 30.0) -> tuple[bytes, str]:
    """Fetch remote image bytes safely via httpx."""
    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        current = url
        # Follow redirects by hand so that every hop passes the public-address check; a public
        # URL must not be able to bounce the server onto localhost or the LAN.
        for _ in range(5):
            _validate_public_url(current)
            resp = client.get(current)
            location = resp.headers.get("location")
            if resp.is_redirect and location:
                current = str(httpx.URL(current).join(location))
                continue
            break
        else:
            raise ValidationError(f"Too many redirects fetching image URL: {url}")
        resp.raise_for_status()
        content = resp.content

    if not content:
        raise ValidationError(f"Empty response from image URL: {url}")
    if len(content) > MAX_REMOTE_IMAGE_BYTES:
        raise ValidationError(
            f"Remote image size ({len(content)} bytes) exceeds limit ({MAX_REMOTE_IMAGE_BYTES} bytes)"
        )

    content_type = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
    if not content_type or not content_type.startswith("image/"):
        guessed, _ = mimetypes.guess_type(urlparse(url).path)
        content_type = guessed or "image/png"

    if content_type not in SUPPORTED_IMAGE_TYPES:
        raise ValidationError(f"Unsupported remote image content type: {content_type}")

    return content, content_type


def load_image_from_path(path_or_name: str) -> ResolvedImage:
    """Resolve and read a local image file."""
    resolved = find_image_file(path_or_name)
    if not resolved:
        raise ValidationError(f"Input image not found: {path_or_name}")

    with open(resolved, "rb") as f:
        data = f.read()

    if not data:
        raise ValidationError(f"Image file is empty: {resolved}")
    if len(data) > MAX_REMOTE_IMAGE_BYTES:
        raise ValidationError(f"Image file exceeds {MAX_REMOTE_IMAGE_BYTES} bytes: {resolved}")

    mime_type, _ = mimetypes.guess_type(resolved)
    if not mime_type or not mime_type.startswith("image/"):
        mime_type = "image/png"
    if mime_type == "image/jpg":
        mime_type = "image/jpeg"

    return ResolvedImage(
        data=data,
        mime_type=mime_type,
        source_label=resolved,
        file_path=resolved,
    )


def load_image_from_catalog(catalog_ref: str) -> ResolvedImage:
    """Fetch an image from the image catalog by id ("catalog:<id>" or a bare id)."""
    catalog = get_catalog_client()
    if not catalog.enabled:
        raise ValidationError(
            "The image catalog is not configured on this server (ASSET_CATALOG_URL is not set)."
        )
    catalog_id = strip_catalog_prefix(catalog_ref)
    try:
        data, mime_type, _filename = catalog.fetch_image(catalog_id)
    except CatalogError as e:
        raise ValidationError(str(e)) from e
    return ResolvedImage(
        data=data,
        mime_type=mime_type,
        source_label=f"{CATALOG_ID_PREFIX}{catalog_id}",
        catalog_id=catalog_id,
    )


def resolve_single_image(
    *,
    image_path: Optional[str] = None,
    image_url: Optional[str] = None,
    image_base64: Optional[str] = None,
    asset_id: Optional[str] = None,
    catalog_id: Optional[str] = None,
    file_id: Optional[str] = None,
    reference_name: Optional[str] = None,
    db_service=None,
) -> Optional[ResolvedImage]:
    """Resolve an image from any supported input source in priority order."""
    if image_base64:
        data, mime = decode_base64_image(image_base64)
        return ResolvedImage(data=data, mime_type=mime, source_label="base64_input")

    if image_url:
        data, mime = fetch_image_url(image_url)
        return ResolvedImage(data=data, mime_type=mime, source_label=image_url)

    if catalog_id:
        return load_image_from_catalog(catalog_id)

    if asset_id and asset_id.lower().startswith(CATALOG_ID_PREFIX):
        return load_image_from_catalog(asset_id)

    if asset_id and db_service is not None:
        record = db_service.get_by_asset_id(asset_id)
        if not record:
            # Not a local asset: try the image catalog before giving up.
            if get_catalog_client().enabled:
                try:
                    return load_image_from_catalog(asset_id)
                except ValidationError:
                    pass
            raise ValidationError(f"Unknown asset_id: {asset_id}")
        if not os.path.exists(record.path):
            raise ValidationError(f"Asset file missing on disk for asset_id={asset_id}")
        with open(record.path, "rb") as f:
            data = f.read()
        return ResolvedImage(
            data=data,
            mime_type=record.mime_type or "image/png",
            source_label=f"asset:{asset_id}",
            file_path=record.path,
            file_id=record.file_id,
            asset_id=asset_id,
        )

    if file_id and db_service is not None:
        record = db_service.get_by_file_id(file_id)
        if record and os.path.exists(record.path):
            with open(record.path, "rb") as f:
                data = f.read()
            return ResolvedImage(
                data=data,
                mime_type=record.mime_type or "image/png",
                source_label=f"file:{file_id}",
                file_path=record.path,
                file_id=file_id,
                asset_id=getattr(record, "asset_id", None),
            )

    if reference_name:
        registry = load_references()
        ref_path = resolve_reference(reference_name, registry)
        if not ref_path:
            raise ValidationError(
                f"Unknown reference name '{reference_name}'. Available: {list(registry.keys())}"
            )
        resolved = load_image_from_path(ref_path)
        resolved.source_label = f"ref:{reference_name}"
        return resolved

    if image_path:
        return load_image_from_path(image_path)

    return None
