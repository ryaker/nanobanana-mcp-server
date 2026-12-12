"""
ASGI entry point for remote MCP (Streamable HTTP) deployment behind Cloudflare Worker / Access / Tunnel.

Usage:
    uvicorn asgi:app --host 0.0.0.0 --port 9000

Endpoints:
    POST/GET/DELETE /mcp      — Streamable HTTP MCP endpoint
    GET             /health   — Health check for monitoring & tunnel probes
    POST            /ul       — Remote image upload endpoint (optional UPLOAD_TOKEN)
    GET             /dl/{id}  — Full-res image / SVG download endpoint (optional DOWNLOAD_TOKEN)
"""

from __future__ import annotations

from datetime import datetime
import hashlib
import hmac
from io import BytesIO
import logging
import mimetypes
import os
from pathlib import Path
import sys
from typing import Optional

from PIL import Image as PILImage
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route

from nanobanana_mcp_server import services
from nanobanana_mcp_server.config.constants import MAX_REMOTE_IMAGE_BYTES, SUPPORTED_IMAGE_TYPES
from nanobanana_mcp_server.config.settings import GeminiConfig
from nanobanana_mcp_server.server import create_wrapper_app

logger = logging.getLogger(__name__)

wrapper = create_wrapper_app()
server_config = wrapper.config
gemini_config = GeminiConfig()
mcp_app = wrapper.build_http_app()


def _verify_token(request: Request, expected: str, header_name: str) -> bool:
    """Verify optional query/header token using constant-time comparison."""
    if not expected:
        return True
    query_token = request.query_params.get("token", "")
    if query_token and hmac.compare_digest(query_token, expected):
        return True
    header_token = request.headers.get(header_name, "")
    if header_token and hmac.compare_digest(header_token, expected):
        return True
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        bearer = auth_header[7:].strip()
        if bearer and hmac.compare_digest(bearer, expected):
            return True
    return False


async def health_check(request: Request) -> JSONResponse:
    """Health check endpoint for Cloudflare Tunnel & uptime probes."""
    return JSONResponse(
        {
            "status": "ok",
            "service": "nanobanana",
            "model": gemini_config.model_name,
            "transport": "streamable-http",
            "stateless_http": server_config.stateless_http,
            "auth_mode": server_config.auth_mode,
            "onecli_enabled": server_config.onecli_enabled,
        }
    )


async def upload_image(request: Request) -> JSONResponse:
    """Accept multipart image upload and register it as an asset_id for remote editing."""
    if not _verify_token(request, server_config.upload_token, "x-upload-token"):
        return JSONResponse({"error": "unauthorized"}, status_code=401)

    form = await request.form()
    upload = form.get("file")
    if upload is None or not hasattr(upload, "read"):
        return JSONResponse({"error": "missing_file", "message": "Multipart field 'file' is required"}, status_code=400)

    raw_bytes = await upload.read()
    if not raw_bytes:
        return JSONResponse({"error": "empty_file"}, status_code=400)
    if len(raw_bytes) > MAX_REMOTE_IMAGE_BYTES:
        return JSONResponse(
            {"error": "file_too_large", "max_bytes": MAX_REMOTE_IMAGE_BYTES},
            status_code=413,
        )

    content_type = (getattr(upload, "content_type", None) or "").lower()
    try:
        with PILImage.open(BytesIO(raw_bytes)) as img:
            width, height = img.size
            fmt = (img.format or "PNG").lower()
            if fmt == "jpg":
                fmt = "jpeg"
            detected_mime = f"image/{fmt}"
    except Exception:
        return JSONResponse({"error": "invalid_image"}, status_code=400)

    mime_type = content_type if content_type in SUPPORTED_IMAGE_TYPES else detected_mime
    ext = "jpg" if fmt == "jpeg" else fmt

    uploads_dir = Path(server_config.image_output_dir) / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    digest = hashlib.md5(raw_bytes).hexdigest()[:8]
    filename = f"upload_{ts}_{digest}.{ext}"
    file_path = uploads_dir / filename
    file_path.write_bytes(raw_bytes)

    db_service = services.get_image_database_service()
    asset_id = db_service.generate_asset_id()
    db_service.upsert_image(
        path=str(file_path),
        thumb_path="",
        mime_type=mime_type,
        width=width,
        height=height,
        size_bytes=len(raw_bytes),
        metadata={"type": "upload", "original_filename": getattr(upload, "filename", filename)},
        asset_id=asset_id,
    )

    return JSONResponse(
        {
            "asset_id": asset_id,
            "file_path": str(file_path),
            "filename": filename,
            "mime_type": mime_type,
            "width": width,
            "height": height,
            "size_bytes": len(raw_bytes),
        }
    )


async def download_asset(request: Request) -> Response:
    """Serve full-resolution generated/edited images and SVGs by asset_id or safe filename."""
    if not _verify_token(request, server_config.download_token, "x-download-token"):
        return JSONResponse({"error": "unauthorized"}, status_code=401)

    asset_ref = request.path_params["asset_id"]
    db_service = services.get_image_database_service()
    record = db_service.get_by_asset_id(asset_ref)

    target_path: Optional[Path] = None
    media_type: Optional[str] = None

    if record and os.path.exists(record.path):
        target_path = Path(record.path).resolve()
        media_type = record.mime_type
    else:
        # Fallback: safe filename lookup strictly inside IMAGE_OUTPUT_DIR
        output_root = Path(server_config.image_output_dir).resolve()
        candidate = (output_root / os.path.basename(asset_ref)).resolve()
        if candidate.is_file() and candidate.is_relative_to(output_root):
            target_path = candidate
            media_type, _ = mimetypes.guess_type(str(candidate))

    if target_path is None or not target_path.exists():
        return JSONResponse({"error": "not_found", "asset_id": asset_ref}, status_code=404)

    # Images open in the browser; ?download=1 forces a file download.
    wants_download = request.query_params.get("download") in ("1", "true", "yes")
    return FileResponse(
        path=str(target_path),
        media_type=media_type or "application/octet-stream",
        filename=target_path.name,
        content_disposition_type="attachment" if wants_download else "inline",
    )


class OptionalBearerMiddleware:
    """Fallback static bearer middleware when MCP_AUTH_MODE=bearer is enabled."""

    def __init__(self, app, token: str):
        self.app = app
        self.token = token

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope.get("path", "").startswith("/mcp"):
            headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in scope.get("headers", [])}
            auth = headers.get("authorization", "")
            provided = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
            if not provided or not hmac.compare_digest(provided, self.token):
                resp = JSONResponse({"error": "unauthorized"}, status_code=401)
                await resp(scope, receive, send)
                return
        await self.app(scope, receive, send)


_base_app = Starlette(
    routes=[
        Route("/health", health_check, methods=["GET"]),
        Route("/ul", upload_image, methods=["POST"]),
        Route("/dl/{asset_id}", download_asset, methods=["GET"]),
        Mount("/", app=mcp_app),
    ],
    lifespan=mcp_app.lifespan,
)

# Add CORS for remote web/MCP inspector clients
cors_origins = [
    o.strip() for o in os.getenv("CORS_ALLOW_ORIGINS", "*").split(",") if o.strip()
] or ["*"]
_base_app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept",
        "Mcp-Session-Id",
        "Mcp-Method",
        "Mcp-Name",
        "MCP-Protocol-Version",
        "X-Upload-Token",
        "X-Download-Token",
    ],
    expose_headers=["Mcp-Session-Id", "MCP-Protocol-Version"],
)

if server_config.auth_mode == "bearer" and server_config.bearer_token:
    _base_app = OptionalBearerMiddleware(_base_app, server_config.bearer_token)

# Optional custom middleware (session persistence, request logging)
try:
    _shared = os.getenv("SHARED_LIB_PATH")
    if _shared:
        sys.path.insert(0, _shared)
    from mcp_request_logging import RequestLoggingMiddleware
    from mcp_session_middleware import PersistentSessionMiddleware

    _session_app = PersistentSessionMiddleware(_base_app, service="nanobanana")
    app = RequestLoggingMiddleware(_session_app, service="nanobanana")
except ImportError:
    app = _base_app
