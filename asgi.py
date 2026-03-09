"""
ASGI entry point for uvicorn with hot reload.

Usage:
    uvicorn asgi:app --reload --host 0.0.0.0 --port 9000

For production with Cloudflare tunnel, see docs/CLOUDFLARE_TUNNEL.md
"""
from nanobanana_mcp_server.server import create_app
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route, Mount

# Create the FastMCP server and get the HTTP ASGI app
mcp = create_app()
mcp_app = mcp.http_app()


# Health check endpoint for monitoring (also used by Cloudflare tunnel health checks)
async def health_check(request):
    return JSONResponse({"status": "ok", "service": "nanobanana"})


# Create wrapper app with health endpoint + MCP routes
# Must pass lifespan from mcp_app for FastMCP's StreamableHTTPSessionManager
_base_app = Starlette(
    routes=[
        Route("/health", health_check, methods=["GET"]),
        Mount("/", app=mcp_app),  # Mount MCP app at root
    ],
    lifespan=mcp_app.lifespan,  # Required for FastMCP ASGI integration
)

# Optional: layer in custom middleware if available (e.g. session persistence, logging)
# These are optional — the server works fine without them.
try:
    import sys
    import os
    _shared = os.getenv("SHARED_LIB_PATH")
    if _shared:
        sys.path.insert(0, _shared)
    from mcp_session_middleware import PersistentSessionMiddleware
    from mcp_request_logging import RequestLoggingMiddleware
    _session_app = PersistentSessionMiddleware(_base_app, service="nanobanana")
    app = RequestLoggingMiddleware(_session_app, service="nanobanana")
except ImportError:
    # Running without optional middleware (standard deployment)
    app = _base_app
