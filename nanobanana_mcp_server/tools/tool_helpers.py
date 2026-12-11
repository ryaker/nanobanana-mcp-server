"""Shared helpers for MCP image generation and editing tools."""

import logging
import os
from typing import Any, Dict, List, Optional

try:
    from fastmcp.tools import ToolResult
except ImportError:  # older fastmcp releases
    from fastmcp.tools.tool import ToolResult
from fastmcp.utilities.types import Image as MCPImage
from mcp.types import TextContent

from ..config.constants import (
    MODEL_NANO_BANANA_1,
    MODEL_NANO_BANANA_2,
    MODEL_NANO_BANANA_2_1,
    MODEL_NANO_BANANA_2_LITE,
    MODEL_NANO_BANANA_3,
    MODEL_NANO_BANANA_PRO,
)
from ..config.settings import ServerConfig
from ..services import get_enhanced_image_service, get_image_database_service
from ..services.image_input_resolver import ResolvedImage, resolve_single_image

logger = logging.getLogger(__name__)


def model_display_name(model_id: Optional[str]) -> str:
    """Return human-readable name for a Gemini image model ID."""
    mapping = {
        MODEL_NANO_BANANA_3: "Nano Banana 3",
        MODEL_NANO_BANANA_2_1: "Nano Banana 2.1",
        MODEL_NANO_BANANA_2: "Nano Banana 2",
        MODEL_NANO_BANANA_2_LITE: "Nano Banana 2 Lite",
        MODEL_NANO_BANANA_PRO: "Nano Banana Pro",
        MODEL_NANO_BANANA_1: "Nano Banana (2.5 Flash)",
    }
    if not model_id:
        return "Nano Banana 3"
    return mapping.get(model_id, model_id)


def build_download_url(asset_id: str, server_config: Optional[ServerConfig] = None) -> str:
    """Build download URL for an asset served via built-in /dl/{asset_id}."""
    cfg = server_config or ServerConfig.from_env()
    base = cfg.public_base_url
    if not base:
        base = f"http://{cfg.host}:{cfg.port}" if cfg.transport in ("http", "streamable-http") else ""
    url = f"{base}/dl/{asset_id}" if base else f"/dl/{asset_id}"
    if cfg.download_token:
        url = f"{url}?token={cfg.download_token}"
    return url


def resolve_input_source(
    *,
    image_path: Optional[str] = None,
    image_url: Optional[str] = None,
    image_base64: Optional[str] = None,
    asset_id: Optional[str] = None,
    file_id: Optional[str] = None,
    reference_name: Optional[str] = None,
) -> Optional[ResolvedImage]:
    """Resolve an input image from any local or remote source."""
    db_service = None
    try:
        db_service = get_image_database_service()
    except Exception:
        pass
    return resolve_single_image(
        image_path=image_path,
        image_url=image_url,
        image_base64=image_base64,
        asset_id=asset_id,
        file_id=file_id,
        reference_name=reference_name,
        db_service=db_service,
    )


def maybe_check_asset_catalog(
    prompt: str,
    *,
    subject: Optional[str] = None,
    aspect_ratio: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Optionally check external Asset Intelligence catalog if ASSET_CATALOG_URL is configured."""
    catalog_url = (
        os.getenv("ASSET_CATALOG_URL", "").strip()
        or os.getenv("ASSET_INTELLIGENCE_API_URL", "").strip()
    )
    if not catalog_url:
        return None

    try:
        import httpx

        check_url = catalog_url.replace("/api/catalog", "/api/check")
        payload: Dict[str, Any] = {"description": prompt, "similarity_threshold": 0.7}
        if subject:
            payload["subject"] = subject
        if aspect_ratio:
            payload["aspect_ratio"] = aspect_ratio

        with httpx.Client(timeout=10.0) as client:
            resp = client.post(check_url, json=payload)
            if resp.status_code == 200:
                return resp.json()
    except Exception as e:
        logger.debug(f"Optional Asset Intelligence pre-check skipped/failed: {e}")
    return None


def maybe_catalog_external(
    metadata: List[Dict[str, Any]],
    prompt: str,
    model: str,
    input_image_paths: Optional[List[str]] = None,
) -> None:
    """Optionally push newly generated assets to an external Asset Intelligence server."""
    catalog_url = (
        os.getenv("ASSET_CATALOG_URL", "").strip()
        or os.getenv("ASSET_INTELLIGENCE_API_URL", "").strip()
    )
    if not catalog_url:
        return

    try:
        import httpx

        with httpx.Client(timeout=15.0) as client:
            for meta in metadata:
                filepath = meta.get("full_path")
                if not filepath:
                    continue
                payload = {
                    "filepath": filepath,
                    "description": prompt[:2000],
                    "prompt": prompt,
                    "generation_model": model,
                    "reference_images": input_image_paths or [],
                }
                client.post(catalog_url, json=payload)
    except Exception as e:
        logger.debug(f"Optional external cataloging failed: {e}")


def build_asset_tool_result(
    *,
    title: str,
    thumbnails: List[MCPImage],
    metadata: List[Dict[str, Any]],
    model: Optional[str] = None,
    extra_lines: Optional[List[str]] = None,
    extra_structured: Optional[Dict[str, Any]] = None,
    svg_content: Optional[str] = None,
) -> ToolResult:
    """Format a uniform ToolResult with inline thumbnails, asset_ids, interaction_id, and download URLs."""
    server_cfg: Optional[ServerConfig] = None
    try:
        server_cfg = ServerConfig.from_env()
    except Exception:
        pass

    clean_meta = [m for m in metadata if isinstance(m, dict)]
    if not clean_meta:
        msg = f"❌ {title}: no outputs were returned."
        return ToolResult(
            content=[TextContent(type="text", text=msg)],
            structured_content={"error": "no_outputs", "message": msg, **(extra_structured or {})},
        )

    lines = [f"✅ {title} ({model_display_name(model)})."]
    if extra_lines:
        lines.extend(extra_lines)

    asset_ids: List[str] = []
    download_urls: List[str] = []
    interaction_id: Optional[str] = None

    lines.append("\n📁 **Outputs:**")
    for idx, meta in enumerate(clean_meta, 1):
        asset_id = meta.get("asset_id") or ""
        filename = meta.get("filename") or os.path.basename(meta.get("full_path", "asset"))
        mime = meta.get("mime_type", "image/png")
        width = meta.get("width", "?")
        height = meta.get("height", "?")
        size_kb = round((meta.get("size_bytes") or 0) / 1024, 1)
        role = meta.get("layer_role")

        if meta.get("interaction_id"):
            interaction_id = meta["interaction_id"]

        dl_url = ""
        if asset_id:
            asset_ids.append(asset_id)
            dl_url = build_download_url(asset_id, server_cfg)
            download_urls.append(dl_url)
            meta["download_url"] = dl_url

        role_tag = f" [{role}]" if role else ""
        dims = f"{width}×{height} • " if width and height else ""
        lines.append(f"  {idx}. `{filename}`{role_tag} (`asset_id`: `{asset_id}`)")
        lines.append(f"     📏 {dims}{mime} • 💾 {size_kb} KB")
        if dl_url:
            lines.append(f"     📥 Download: `{dl_url}`")

    if interaction_id:
        lines.append(
            f"\n🔄 **Multi-Turn Interaction ID:** `{interaction_id}` "
            "(pass as `previous_interaction_id` to `edit_image` for stateful follow-up edits)"
        )

    if svg_content:
        lines.append(f"\n🧩 **Editable Layered SVG (`image/svg+xml`):**\n```xml\n{svg_content}\n```")

    content: List[Any] = [TextContent(type="text", text="\n".join(lines))]
    content.extend(thumbnails)

    structured_content: Dict[str, Any] = {
        "model": model or MODEL_NANO_BANANA_3,
        "count": len(clean_meta),
        "asset_ids": asset_ids,
        "download_urls": download_urls,
        "interaction_id": interaction_id,
        "images": clean_meta,
        "file_paths": [m.get("full_path") for m in clean_meta if m.get("full_path")],
        **(extra_structured or {}),
    }
    if svg_content is not None:
        structured_content["svg"] = svg_content

    return ToolResult(content=content, structured_content=structured_content)


def get_enhanced_service():
    """Lazy lookup for EnhancedImageService."""
    return get_enhanced_image_service()
