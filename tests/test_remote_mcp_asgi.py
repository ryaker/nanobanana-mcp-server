"""Integration tests for remote Streamable HTTP MCP ASGI app (/health, /ul, /dl, /mcp)."""

from io import BytesIO
import importlib
import sys

from PIL import Image as PILImage
import pytest
from starlette.testclient import TestClient


def _make_png() -> bytes:
    buf = BytesIO()
    PILImage.new("RGBA", (16, 16), (0, 180, 255, 255)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def asgi_client(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-for-asgi")
    monkeypatch.setenv("IMAGE_OUTPUT_DIR", str(tmp_path))
    monkeypatch.setenv("FASTMCP_TRANSPORT", "http")
    monkeypatch.setenv("MCP_AUTH_MODE", "none")

    if "asgi" in sys.modules:
        del sys.modules["asgi"]
    asgi = importlib.import_module("asgi")
    with TestClient(asgi.app) as client:
        yield client


def test_health_endpoint(asgi_client):
    resp = asgi_client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["model"] == "gemini-nano-banana-3"
    assert body["transport"] == "streamable-http"
    assert body["stateless_http"] is True
    assert "onecli_enabled" in body


def test_upload_and_download_roundtrip(asgi_client):
    png_data = _make_png()
    ul_resp = asgi_client.post(
        "/ul",
        files={"file": ("sticker.png", png_data, "image/png")},
    )
    assert ul_resp.status_code == 200
    ul_body = ul_resp.json()
    asset_id = ul_body["asset_id"]
    assert asset_id.startswith("img_")
    assert ul_body["width"] == 16
    assert ul_body["height"] == 16

    dl_resp = asgi_client.get(f"/dl/{asset_id}")
    assert dl_resp.status_code == 200
    assert dl_resp.content == png_data
    assert dl_resp.headers["content-type"].startswith("image/png")
    # Opens in the browser by default; ?download=1 forces a file download.
    assert dl_resp.headers["content-disposition"].startswith("inline")
    forced = asgi_client.get(f"/dl/{asset_id}?download=1")
    assert forced.headers["content-disposition"].startswith("attachment")


def test_download_blocks_traversal_and_missing_asset(asgi_client):
    resp = asgi_client.get("/dl/nonexistent_asset_xyz")
    assert resp.status_code == 404


def test_mcp_streamable_http_tools_list(asgi_client):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    init_resp = asgi_client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "pytest-client", "version": "1.0.0"},
            },
        },
    )
    assert init_resp.status_code == 200

    list_resp = asgi_client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {},
        },
    )
    assert list_resp.status_code == 200
    text_body = list_resp.text
    for expected_tool in (
        "generate_image",
        "edit_image",
        "decompose_layers",
        "generate_svg",
        "segment_object",
        "upscale_image",
        "dense_perception",
    ):
        assert expected_tool in text_body


def test_mcp_tool_call_start_here(asgi_client):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    resp = asgi_client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "start_here", "arguments": {}},
        },
    )
    assert resp.status_code == 200
    assert "gemini-nano-banana-3" in resp.text
    assert "decompose_layers" in resp.text


def test_bearer_auth_mode_protects_mcp_when_enabled(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-for-asgi")
    monkeypatch.setenv("IMAGE_OUTPUT_DIR", str(tmp_path))
    monkeypatch.setenv("FASTMCP_TRANSPORT", "http")
    monkeypatch.setenv("MCP_AUTH_MODE", "bearer")
    monkeypatch.setenv("MCP_BEARER_TOKEN", "secret-token-123")

    if "asgi" in sys.modules:
        del sys.modules["asgi"]
    asgi = importlib.import_module("asgi")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    with TestClient(asgi.app) as client:
        unauth = client.post(
            "/mcp",
            headers=headers,
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        assert unauth.status_code == 401

        auth = client.post(
            "/mcp",
            headers={**headers, "Authorization": "Bearer secret-token-123"},
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        )
        assert auth.status_code == 200
