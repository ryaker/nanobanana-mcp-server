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

from ..config.settings import GeminiConfig, ServerConfig
from ..services import get_enhanced_image_service, get_image_database_service
from ..services.image_input_resolver import ResolvedImage, resolve_single_image

logger = logging.getLogger(__name__)

# Larger SVGs (they can embed megabytes of raster data) are only offered as a download.
MAX_INLINE_SVG_CHARS = 60_000


def build_download_url(asset_id: str, server_config: Optional[ServerConfig] = None) -> str:
    """Build the download URL for an asset served by this server's /dl/{asset_id}.

    Set PUBLIC_BASE_URL to the address clients reach the server at (for example
    https://mcp.example.com/nanobanana). Without it the link uses the bind address.
    """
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
    catalog_id: Optional[str] = None,
    file_id: Optional[str] = None,
    reference_name: Optional[str] = None,
) -> Optional[ResolvedImage]:
    """Resolve an input image from any local, remote, or catalog source."""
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
        catalog_id=catalog_id,
        file_id=file_id,
        reference_name=reference_name,
        db_service=db_service,
    )


def reference_paths_of(images: List[ResolvedImage]) -> List[str]:
    """Local file paths (or catalog refs) of resolved inputs, recorded as the output's references."""
    return [img.file_path or img.source_label for img in images if img.file_path or img.source_label]


def build_asset_tool_result(
    *,
    title: str,
    thumbnails: List[MCPImage],
    metadata: List[Dict[str, Any]],
    extra_lines: Optional[List[str]] = None,
    extra_structured: Optional[Dict[str, Any]] = None,
    svg_content: Optional[str] = None,
) -> ToolResult:
    """Format a uniform ToolResult with inline thumbnails, ids, interaction_id, and download URLs."""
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

    lines = [f"✅ {title} (Nano Banana 3)."]
    if extra_lines:
        lines.extend(extra_lines)

    asset_ids: List[str] = []
    catalog_ids: List[str] = []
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
            meta["download_url"] = dl_url

        catalog_id = meta.get("catalog_id")
        catalog_url = meta.get("catalog_download_url")
        if catalog_id:
            catalog_ids.append(catalog_id)
        # Prefer the catalog link when there is one: it works outside this server's auth.
        if catalog_url or dl_url:
            download_urls.append(catalog_url or dl_url)

        role_tag = f" [{role}]" if role else ""
        dims = f"{width}×{height} • " if width and height else ""
        ids = f"asset_id: {asset_id}"
        if catalog_id:
            ids += f", catalog_id: {catalog_id}"
        lines.append(f"  {idx}. {filename}{role_tag} ({ids})")
        lines.append(f"     📏 {dims}{mime} • 💾 {size_kb} KB")
        if mime != "image/svg+xml":
            if meta.get("has_alpha"):
                lines.append(
                    f"     🏁 has_alpha: true, {meta.get('transparent_percent', 0)}% transparent "
                    "(checkerboard in the preview)"
                )
            else:
                lines.append("     has_alpha: false")
        if catalog_url:
            lines.append(f"     📥 Catalog download: {catalog_url}")
        if dl_url:
            lines.append(f"     📥 Server download: {dl_url}")

    if interaction_id:
        lines.append(
            f"\n🔄 **Interaction ID:** {interaction_id} "
            "(pass as previous_interaction_id to edit_image to keep editing this image)"
        )

    if svg_content and len(svg_content) > MAX_INLINE_SVG_CHARS:
        lines.append(
            f"\n🧩 The layered SVG is {len(svg_content) // 1024} KB, too large to show here. "
            "Use its download link above."
        )
        svg_content = None
    if svg_content:
        lines.append("\n🧩 **Editable layered SVG (image/svg+xml):**\n" + "```xml\n" + svg_content + "\n```")

    content: List[Any] = [TextContent(type="text", text="\n".join(lines))]
    content.extend(thumbnails)

    structured_content: Dict[str, Any] = {
        "model": GeminiConfig().model_name,
        "count": len(clean_meta),
        "asset_ids": asset_ids,
        "catalog_ids": catalog_ids,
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


def project_tags(tags: Optional[List[str]], project: Optional[str]) -> List[str]:
    """User tags plus project:<name>."""
    return list(tags or []) + ([f"project:{project}"] if project else [])
