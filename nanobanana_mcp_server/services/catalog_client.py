"""Client for the Asset Intelligence image catalog (search, fetch by id, save outputs).

The catalog is optional. It is enabled when ASSET_CATALOG_URL is set (for example
http://localhost:8765/api/catalog). API used:

- POST {base}/api/catalog       save a generated image (by file path) and get a catalog id
- POST {base}/api/check         pre-generation similarity check
- GET  {base}/api/search?q=     search existing images
- GET  {base}/api/assets        list images
- GET  {base}/api/image/{id}    download the full image

Env:
- ASSET_CATALOG_URL (or ASSET_INTELLIGENCE_API_URL): catalog API URL; enables the integration.
- CATALOG_BEARER_TOKEN (or CATALOG_DOWNLOAD_TOKEN): sent as a Bearer token to the catalog, and
  appended to public download links.
- CATALOG_DOWNLOAD_URL: public base for download links, e.g. https://catalog.example.com/dl
"""

from __future__ import annotations

import logging
import mimetypes
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx

from ..config.constants import MAX_REMOTE_IMAGE_BYTES, SUPPORTED_IMAGE_TYPES

logger = logging.getLogger(__name__)

CATALOG_ID_PREFIX = "catalog:"
_CATALOG_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,64}$")


class CatalogError(Exception):
    """Raised when the catalog is unavailable or a lookup fails."""


def _env(*names: str) -> str:
    for name in names:
        value = os.getenv(name, "").strip()
        if value:
            return value
    return ""


def strip_catalog_prefix(ref: str) -> str:
    """Return the bare catalog id for `catalog:<id>` (or an unprefixed id)."""
    ref = ref.strip()
    return ref[len(CATALOG_ID_PREFIX) :] if ref.lower().startswith(CATALOG_ID_PREFIX) else ref


class CatalogClient:
    """Synchronous client for the image catalog. Reads configuration from the environment."""

    def __init__(
        self,
        api_url: Optional[str] = None,
        token: Optional[str] = None,
        download_url: Optional[str] = None,
        timeout: float = 30.0,
    ):
        self.api_url = (
            api_url if api_url is not None else _env("ASSET_CATALOG_URL", "ASSET_INTELLIGENCE_API_URL")
        ).rstrip("/")
        self.token = token if token is not None else _env("CATALOG_BEARER_TOKEN", "CATALOG_DOWNLOAD_TOKEN")
        self.download_base = (
            download_url if download_url is not None else _env("CATALOG_DOWNLOAD_URL")
        ).rstrip("/")
        self.timeout = timeout

    # ------------------------------------------------------------------ config
    @property
    def enabled(self) -> bool:
        return bool(self.api_url)

    @property
    def base_url(self) -> str:
        """Catalog origin, without a trailing /api/... path."""
        return re.sub(r"/api(/catalog|/check)?$", "", self.api_url)

    def _headers(self) -> Dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def _require_enabled(self) -> None:
        if not self.enabled:
            raise CatalogError("Image catalog is not configured (set ASSET_CATALOG_URL)")

    # ------------------------------------------------------------------ reads
    def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Search catalog images by text. Returns metadata dicts (id, filename, description...)."""
        self._require_enabled()
        limit = max(1, min(int(limit), 50))
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(
                    f"{self.base_url}/api/search",
                    params={"q": query, "limit": limit},
                    headers=self._headers(),
                )
            resp.raise_for_status()
        except httpx.HTTPError as e:
            raise CatalogError(f"Catalog search failed: {e}") from e
        return list(resp.json().get("results", []))

    def list_assets(
        self, limit: int = 20, offset: int = 0, subject: Optional[str] = None
    ) -> Dict[str, Any]:
        """List catalog images (newest first) with pagination."""
        self._require_enabled()
        params: Dict[str, Any] = {"limit": max(1, min(int(limit), 100)), "offset": max(0, int(offset))}
        if subject:
            params["subject"] = subject
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(
                    f"{self.base_url}/api/assets", params=params, headers=self._headers()
                )
            resp.raise_for_status()
        except httpx.HTTPError as e:
            raise CatalogError(f"Catalog list failed: {e}") from e
        return resp.json()

    def find_by_filename(
        self,
        prefix: str = "",
        created_after: str = "",
        limit: int = 10,
        max_scan: int = 10000,
    ) -> List[Dict[str, Any]]:
        """Newest-first images whose filename starts with `prefix`. The catalog's own search
        does not look at filenames, so this walks the listing."""
        after = created_after.replace("T", " ")
        found: List[Dict[str, Any]] = []
        for offset in range(0, max_scan, 100):
            page = self.list_assets(limit=100, offset=offset).get("results", [])
            for item in page:
                if after and str(item.get("created_at", "")).replace("T", " ") < after:
                    return found
                if str(item.get("filename", "")).lower().startswith(prefix.lower()):
                    found.append(item)
                    if len(found) >= limit:
                        return found
            if len(page) < 100:
                break
        return found

    def fetch_image(self, asset_id: str) -> Tuple[bytes, str, str]:
        """Download a catalog image by id. Returns (bytes, mime_type, filename)."""
        self._require_enabled()
        asset_id = strip_catalog_prefix(asset_id)
        if not _CATALOG_ID_RE.match(asset_id):
            raise CatalogError(f"Invalid catalog id: {asset_id!r}")
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                resp = client.get(
                    f"{self.base_url}/api/image/{asset_id}", headers=self._headers()
                )
        except httpx.HTTPError as e:
            raise CatalogError(f"Catalog fetch failed for {asset_id}: {e}") from e
        if resp.status_code == 404:
            raise CatalogError(f"Catalog image not found: {asset_id}")
        if resp.status_code != 200:
            raise CatalogError(f"Catalog fetch failed for {asset_id}: HTTP {resp.status_code}")

        data = resp.content
        if not data:
            raise CatalogError(f"Catalog image is empty: {asset_id}")
        if len(data) > MAX_REMOTE_IMAGE_BYTES:
            raise CatalogError(f"Catalog image {asset_id} exceeds {MAX_REMOTE_IMAGE_BYTES} bytes")

        mime = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
        disposition = resp.headers.get("content-disposition", "")
        match = re.search(r'filename="?([^";]+)"?', disposition)
        filename = match.group(1) if match else f"{asset_id}.img"
        if not mime.startswith("image/"):
            mime = mimetypes.guess_type(filename)[0] or "image/png"
        if mime not in SUPPORTED_IMAGE_TYPES:
            raise CatalogError(f"Unsupported catalog image type: {mime}")
        return data, mime, filename

    def check_similar(
        self,
        description: str,
        *,
        subject: Optional[str] = None,
        aspect_ratio: Optional[str] = None,
        similarity_threshold: float = 0.7,
    ) -> Optional[Dict[str, Any]]:
        """Pre-generation check for similar existing images. Returns None when unavailable."""
        if not self.enabled:
            return None
        payload: Dict[str, Any] = {
            "description": description,
            "similarity_threshold": similarity_threshold,
        }
        if subject:
            payload["subject"] = subject
        if aspect_ratio:
            payload["aspect_ratio"] = aspect_ratio
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(
                    f"{self.base_url}/api/check", json=payload, headers=self._headers()
                )
            if resp.status_code == 200:
                return resp.json()
        except httpx.HTTPError as e:
            logger.debug(f"Catalog similarity check skipped: {e}")
        return None

    # ----------------------------------------------------------------- writes
    def save_output(
        self,
        filepath: str,
        *,
        prompt: str,
        model: str,
        reference_images: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        subject: Optional[str] = None,
    ) -> Optional[str]:
        """Save a generated image (by local file path) into the catalog. Returns the catalog id."""
        if not self.enabled:
            return None
        payload = {
            "filepath": filepath,
            "description": prompt[:2000],
            "prompt": prompt,
            "tags": tags or [],
            "generation_model": model,
            "reference_images": reference_images or [],
        }
        if subject:
            payload["subject"] = subject
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    f"{self.base_url}/api/catalog", json=payload, headers=self._headers()
                )
            if resp.status_code == 200:
                asset_id = resp.json().get("asset_id")
                if asset_id:
                    return str(asset_id)
                logger.warning(f"Catalog returned no asset_id for {os.path.basename(filepath)}")
            else:
                logger.warning(
                    f"Catalog returned HTTP {resp.status_code} for {os.path.basename(filepath)}"
                )
        except httpx.HTTPError as e:
            logger.warning(f"Could not save {os.path.basename(filepath)} to the catalog: {e}")
        return None

    def download_link(self, catalog_id: str) -> Optional[str]:
        """Public download link for a catalog image, when CATALOG_DOWNLOAD_URL is configured."""
        if not self.download_base:
            return None
        url = f"{self.download_base}/{catalog_id}"
        return f"{url}?token={self.token}" if self.token else url


_client: Optional[CatalogClient] = None


def get_catalog_client() -> CatalogClient:
    """Process-wide catalog client configured from the environment."""
    global _client
    if _client is None:
        _client = CatalogClient()
    return _client


def reset_catalog_client() -> None:
    """Drop the cached client (used by tests after changing the environment)."""
    global _client
    _client = None
