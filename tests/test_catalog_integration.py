"""Image catalog integration: search, fetch by id, save outputs, and editing a catalog image."""

from io import BytesIO
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from unittest.mock import MagicMock
from urllib.parse import parse_qs, urlparse

from fastmcp import Client
from PIL import Image as PILImage
import pytest

from nanobanana_mcp_server.config.settings import GeminiConfig
from nanobanana_mcp_server.core.exceptions import ValidationError
from nanobanana_mcp_server.services.catalog_client import (
    CatalogClient,
    CatalogError,
    reset_catalog_client,
)
from nanobanana_mcp_server.services.enhanced_image_service import EnhancedImageService
from nanobanana_mcp_server.services.gemini_client import ExtractedAsset, InteractionResult
from nanobanana_mcp_server.services.image_database_service import ImageDatabaseService
from nanobanana_mcp_server.services.image_input_resolver import resolve_single_image

TOKEN = "test-catalog-token"


def _png(color=(10, 120, 200), size=(32, 24)) -> bytes:
    buf = BytesIO()
    PILImage.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


class FakeCatalog:
    """A tiny in-process stand-in for the catalog web app."""

    def __init__(self):
        self.images = {
            "abc123def456": {
                "bytes": _png(),
                "filename": "office.png",
                "description": "woman at a laptop in a bright home office",
            },
            "999888777666": {
                "bytes": _png((200, 30, 30)),
                "filename": "red.png",
                "description": "a red bicycle in santa monica",
            },
        }
        self.saved = []
        self.auth_headers = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _json(self, payload, status=200):
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                owner.auth_headers.append(self.headers.get("Authorization"))
                url = urlparse(self.path)
                qs = parse_qs(url.query)
                if url.path == "/api/search":
                    q = (qs.get("q") or [""])[0].lower()
                    hits = [
                        {"id": i, "filename": m["filename"], "description": m["description"]}
                        for i, m in owner.images.items()
                        if any(word in m["description"] for word in q.split())
                    ]
                    self._json({"query": q, "count": len(hits), "results": hits})
                elif url.path == "/api/assets":
                    rows = [
                        {"id": i, "filename": m["filename"], "description": m["description"]}
                        for i, m in owner.images.items()
                    ]
                    self._json({"total": len(rows), "count": len(rows), "results": rows})
                elif url.path.startswith("/api/image/"):
                    asset = owner.images.get(url.path.rsplit("/", 1)[1])
                    if not asset:
                        self._json({"error": "not found"}, 404)
                        return
                    self.send_response(200)
                    self.send_header("content-type", "image/png")
                    self.send_header(
                        "content-disposition", f'attachment; filename="{asset["filename"]}"'
                    )
                    self.send_header("content-length", str(len(asset["bytes"])))
                    self.end_headers()
                    self.wfile.write(asset["bytes"])
                else:
                    self._json({"error": "unknown"}, 404)

            def do_POST(self):
                owner.auth_headers.append(self.headers.get("Authorization"))
                payload = json.loads(self.rfile.read(int(self.headers["content-length"])) or b"{}")
                if self.path == "/api/catalog":
                    owner.saved.append(payload)
                    self._json({"asset_id": f"saved{len(owner.saved):03d}xyz"})
                elif self.path == "/api/check":
                    self._json({"action": "generate", "matches": []})
                else:
                    self._json({"error": "unknown"}, 404)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.api_url = f"{self.base}/api/catalog"

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def fake_catalog():
    catalog = FakeCatalog()
    yield catalog
    catalog.close()


@pytest.fixture
def catalog_env(fake_catalog, monkeypatch, tmp_path):
    monkeypatch.setenv("ASSET_CATALOG_URL", fake_catalog.api_url)
    monkeypatch.setenv("CATALOG_BEARER_TOKEN", TOKEN)
    monkeypatch.setenv("CATALOG_DOWNLOAD_URL", "https://catalog.example.com/dl")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("IMAGE_OUTPUT_DIR", str(tmp_path))
    reset_catalog_client()
    yield fake_catalog
    reset_catalog_client()


# ---------------------------------------------------------------- client


def test_client_is_disabled_without_a_url(monkeypatch):
    monkeypatch.delenv("ASSET_CATALOG_URL", raising=False)
    monkeypatch.delenv("ASSET_INTELLIGENCE_API_URL", raising=False)
    client = CatalogClient()
    assert client.enabled is False
    with pytest.raises(CatalogError):
        client.search("anything")


def test_search_list_and_fetch(catalog_env):
    client = CatalogClient()
    assert client.enabled and client.base_url == catalog_env.base

    hits = client.search("laptop office")
    assert [h["id"] for h in hits] == ["abc123def456"]

    listing = client.list_assets(limit=10)
    assert listing["total"] == 2

    data, mime, filename = client.fetch_image("catalog:abc123def456")
    assert data == catalog_env.images["abc123def456"]["bytes"]
    assert mime == "image/png"
    assert filename == "office.png"


def test_fetch_missing_and_invalid_ids(catalog_env):
    client = CatalogClient()
    with pytest.raises(CatalogError):
        client.fetch_image("doesnotexist1")
    with pytest.raises(CatalogError):
        client.fetch_image("../../etc/passwd")


def test_bearer_token_is_sent_and_used_in_download_links(catalog_env):
    client = CatalogClient()
    client.search("laptop")
    client.save_output("/tmp/x.png", prompt="p", model="m")
    assert set(catalog_env.auth_headers) == {f"Bearer {TOKEN}"}
    assert client.download_link("abc") == f"https://catalog.example.com/dl/abc?token={TOKEN}"


def test_save_output_posts_the_file_path_and_prompt(catalog_env):
    client = CatalogClient()
    catalog_id = client.save_output(
        "/images/out.png", prompt="a red apple", model="gemini-nano-banana-3", reference_images=["/r.png"]
    )
    assert catalog_id == "saved001xyz"
    assert catalog_env.saved[0]["filepath"] == "/images/out.png"
    assert catalog_env.saved[0]["prompt"] == "a red apple"
    assert catalog_env.saved[0]["generation_model"] == "gemini-nano-banana-3"
    assert catalog_env.saved[0]["reference_images"] == ["/r.png"]


def test_catalog_down_does_not_break_saving(monkeypatch):
    client = CatalogClient(api_url="http://127.0.0.1:1/api/catalog")
    assert client.save_output("/tmp/x.png", prompt="p", model="m") is None


# --------------------------------------------------------------- resolver


def test_resolver_loads_catalog_image_by_catalog_id(catalog_env):
    resolved = resolve_single_image(catalog_id="abc123def456")
    assert resolved.data == catalog_env.images["abc123def456"]["bytes"]
    assert resolved.catalog_id == "abc123def456"
    assert resolved.source_label == "catalog:abc123def456"


def test_resolver_accepts_prefixed_asset_id_and_unknown_local_ids(catalog_env, tmp_path):
    prefixed = resolve_single_image(asset_id="catalog:999888777666")
    assert prefixed.data == catalog_env.images["999888777666"]["bytes"]

    db = ImageDatabaseService(db_path=str(tmp_path / "images.db"))
    fallback = resolve_single_image(asset_id="abc123def456", db_service=db)
    assert fallback.catalog_id == "abc123def456"

    with pytest.raises(ValidationError):
        resolve_single_image(asset_id="nope_nope_nope", db_service=db)


def test_resolver_reports_when_catalog_is_not_configured(monkeypatch):
    monkeypatch.delenv("ASSET_CATALOG_URL", raising=False)
    monkeypatch.delenv("ASSET_INTELLIGENCE_API_URL", raising=False)
    reset_catalog_client()
    with pytest.raises(ValidationError, match="catalog is not configured"):
        resolve_single_image(catalog_id="abc123def456")
    reset_catalog_client()


# ---------------------------------------------------- outputs into the catalog


def test_generated_outputs_are_saved_to_the_catalog(catalog_env, tmp_path):
    gemini = MagicMock()
    gemini.interact.return_value = InteractionResult(
        assets=[ExtractedAsset(data=_png(), mime_type="image/png")], interaction_id="int_1", text=""
    )
    svc = EnhancedImageService(
        gemini_client=gemini,
        files_api_service=MagicMock(),
        db_service=ImageDatabaseService(db_path=str(tmp_path / "images.db")),
        config=GeminiConfig(),
        out_dir=str(tmp_path),
        catalog=CatalogClient(),
    )

    _, meta = svc.generate_images(prompt="a blue square")

    assert meta[0]["catalog_id"] == "saved001xyz"
    assert meta[0]["catalog_download_url"].startswith("https://catalog.example.com/dl/saved001xyz")
    assert catalog_env.saved[0]["filepath"] == meta[0]["full_path"]
    assert catalog_env.saved[0]["prompt"] == "a blue square"


# ---------------------------------- edit an image that lives in the catalog (end to end)


@pytest.fixture
def mcp_server(catalog_env, monkeypatch):
    from nanobanana_mcp_server.server import create_app
    from nanobanana_mcp_server.services.gemini_client import GeminiClient

    calls = []

    def fake_interact(self, prompt=None, **kwargs):
        calls.append({"prompt": prompt, **kwargs})
        return InteractionResult(
            assets=[ExtractedAsset(data=_png((0, 200, 0)), mime_type="image/png")],
            interaction_id="int_edit_1",
            text="",
        )

    monkeypatch.setattr(GeminiClient, "interact", fake_interact)
    app = create_app()
    app.calls = calls
    return app


async def test_search_catalog_then_edit_the_found_image(mcp_server, catalog_env):
    async with Client(mcp_server) as client:
        search = await client.call_tool("search_catalog", {"query": "laptop"})
        found = search.structured_content["results"]
        assert [r["id"] for r in found] == ["abc123def456"]

        edit = await client.call_tool(
            "edit_image",
            {"catalog_id": found[0]["id"], "instruction": "Make the walls green"},
        )

    # The catalog image's bytes were what NB3 received as the image to edit.
    sent = mcp_server.calls[-1]
    assert sent["prompt"] == "Make the walls green"
    assert sent["input_images"][0]["data"] == catalog_env.images["abc123def456"]["bytes"]

    out = edit.structured_content
    assert out["source"] == "catalog:abc123def456"
    assert out["interaction_id"] == "int_edit_1"
    # ... and the edited result was filed back into the catalog.
    assert out["catalog_ids"] == ["saved001xyz"]
    assert catalog_env.saved[0]["reference_images"] == ["catalog:abc123def456"]


async def test_get_catalog_image_returns_a_local_asset(mcp_server, catalog_env):
    async with Client(mcp_server) as client:
        fetched = await client.call_tool("get_catalog_image", {"catalog_id": "999888777666"})
        out = fetched.structured_content
        assert out["catalog_id"] == "999888777666"
        local_asset = out["asset_ids"][0]

        # The fetched local asset can be edited by its asset_id too.
        await client.call_tool("edit_image", {"asset_id": local_asset, "instruction": "Make it blue"})

    assert mcp_server.calls[-1]["input_images"][0]["data"] == catalog_env.images["999888777666"]["bytes"]
    assert catalog_env.saved == [] or all("filepath" in s for s in catalog_env.saved)


async def test_edit_with_an_unknown_catalog_id_is_a_clear_error(mcp_server):
    async with Client(mcp_server) as client:
        result = await client.call_tool(
            "edit_image",
            {"catalog_id": "doesnotexist1", "instruction": "x"},
            raise_on_error=False,
        )
    assert result.is_error
    assert "not found" in result.content[0].text.lower()
