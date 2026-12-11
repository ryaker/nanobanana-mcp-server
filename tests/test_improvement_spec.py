"""Jobs and retries, size-preserving and masked edits, transparency, names, and catalog filters."""

from io import BytesIO
import threading
import time
from unittest.mock import MagicMock

from fastmcp import Client, FastMCP
from PIL import Image, ImageChops
import pytest

from nanobanana_mcp_server.config.settings import GeminiConfig
from nanobanana_mcp_server.services import job_service
from nanobanana_mcp_server.services.catalog_client import CatalogClient
from nanobanana_mcp_server.services.enhanced_image_service import EnhancedImageService
from nanobanana_mcp_server.services.gemini_client import ExtractedAsset, InteractionResult
from nanobanana_mcp_server.services.image_database_service import ImageDatabaseService
from nanobanana_mcp_server.tools.job_runner import ToolResult, as_job, register_job_tools
from nanobanana_mcp_server.utils import pixel_ops


def _png(color=(10, 120, 200), size=(64, 36), mode="RGB") -> bytes:
    out = BytesIO()
    Image.new(mode, size, color).save(out, format="PNG")
    return out.getvalue()


def _answer(data: bytes, interaction_id="int_1") -> InteractionResult:
    return InteractionResult([ExtractedAsset(data, "image/png")], interaction_id, "")


@pytest.fixture
def service(tmp_path):
    client = MagicMock()
    svc = EnhancedImageService(
        client,
        MagicMock(),
        ImageDatabaseService(str(tmp_path / "images.db")),
        GeminiConfig(),
        str(tmp_path),
    )
    return svc, client


@pytest.fixture
def jobs(tmp_path, monkeypatch):
    monkeypatch.setenv("IMAGE_OUTPUT_DIR", str(tmp_path))
    monkeypatch.setenv("NANOBANANA_SYNC_WAIT_SECONDS", "0.3")
    server = FastMCP("t")
    runs, release = [], threading.Event()
    release.set()

    @server.tool
    @as_job()
    def make(prompt: str, ctx=None) -> ToolResult:
        runs.append(prompt)
        release.wait(5)
        if prompt == "boom":
            raise ValueError("model said no")
        return ToolResult(content=f"made {prompt}", structured_content={"count": 1})

    register_job_tools(server)
    return server, runs, release


async def _call(client, name, **args):
    return (await client.call_tool(name, args)).structured_content


async def test_slow_call_returns_job_id_and_a_retry_joins_it(jobs):
    server, runs, release = jobs
    release.clear()
    async with Client(server) as client:
        started = time.time()
        first = await _call(client, "make", prompt="layers")
        assert time.time() - started < 2
        retry = await _call(client, "make", prompt="layers")
        assert first["status"] in ("queued", "running")
        assert retry["job_id"] == first["job_id"]
        release.set()
        done = await _call(client, "get_job", job_id=first["job_id"], wait_seconds=5)
    assert done["status"] == "done" and done["count"] == 1
    assert runs == ["layers"]


async def test_idempotency_key_survives_a_restart_and_rejects_reuse(jobs):
    server, runs, _ = jobs
    async with Client(server) as client:
        first = await _call(client, "make", prompt="a", idempotency_key="k1")
        job_service._service = None  # as after a restart: only the database is left
        again = await _call(client, "make", prompt="a", idempotency_key="k1")
        assert again["job_id"] == first["job_id"] and again["reused"] is True
        with pytest.raises(Exception, match="different arguments"):
            await client.call_tool("make", {"prompt": "b", "idempotency_key": "k1"})
    assert runs == ["a"]


async def test_failures_surface_and_may_be_retried(jobs):
    server, runs, _ = jobs
    async with Client(server) as client:
        for _ in range(2):
            with pytest.raises(Exception, match="model said no"):
                await client.call_tool("make", {"prompt": "boom"})
    assert len(runs) == 2


def test_edit_without_resolution_keeps_the_source_size(service):
    svc, client = service
    # 2K 16:9 source; the model answers a few pixels off.
    client.interact.return_value = _answer(_png(size=(2752, 1536)))
    _, meta = svc.edit_image("warmer light", base_image_bytes=_png(size=(2720, 1530)))
    sent = client.interact.call_args.kwargs
    assert (sent["resolution"], sent["aspect_ratio"]) == ("2K", "16:9")
    assert (meta[0]["width"], meta[0]["height"]) == (2720, 1530)


def test_follow_up_edit_takes_the_size_of_the_previous_output(service):
    svc, client = service
    client.interact.return_value = _answer(_png(size=(1344, 756)), "int_a")
    svc.generate_images("x")
    svc.edit_image("again", previous_interaction_id="int_a")
    assert client.interact.call_args.kwargs["resolution"] == "1K"


def test_mask_edit_leaves_unmasked_pixels_identical(service):
    svc, client = service
    base = Image.effect_noise((200, 100), 80).convert("RGB")
    buf = BytesIO()
    base.save(buf, format="PNG")
    mask = Image.new("L", (200, 100), 0)
    mask.paste(255, (0, 0, 100, 100))
    mbuf = BytesIO()
    mask.save(mbuf, format="PNG")
    client.interact.return_value = _answer(_png((255, 0, 0), size=(1376, 768)))

    _, meta = svc.edit_image(
        "red", base_image_bytes=buf.getvalue(), mask_image_bytes=mbuf.getvalue()
    )

    out = Image.open(meta[0]["full_path"]).convert("RGB")
    assert out.size == (200, 100)
    assert ImageChops.difference(out, base).crop((100, 0, 200, 100)).getbbox() is None
    assert out.getpixel((10, 10)) == (255, 0, 0)


def test_mask_is_binary_source_sized_grows_and_inverts():
    shape = Image.new("L", (100, 100), 0)
    shape.paste(255, (40, 40, 60, 60))
    buf = BytesIO()
    shape.save(buf, format="PNG")

    def build(**kw):
        return Image.open(BytesIO(pixel_ops.build_mask(buf.getvalue(), (200, 200), **kw)))

    plain, grown, inverse = build(), build(grow_px=20), build(grow_px=20, inverse=True)
    assert plain.size == (200, 200) and set(plain.get_flattened_data()) == {0, 255}
    assert plain.getpixel((65, 100)) == 0 and grown.getpixel((65, 100)) == 255
    assert grown.getpixel((65, 65)) == 255 and grown.getpixel((55, 55)) == 0
    assert inverse.getpixel((100, 100)) == 0 and inverse.getpixel((5, 5)) == 255
    with pytest.raises(ValueError):
        pixel_ops.build_mask(_png((0, 0, 0)), (10, 10))


def test_transparency_is_reported_and_previewed_on_a_checkerboard(service):
    svc, client = service
    client.interact.return_value = _answer(_png((0, 0, 0, 0), mode="RGBA"))
    _, meta = svc.generate_images("sticker", background="transparent")
    assert meta[0]["has_alpha"] is True and meta[0]["transparent_percent"] == 100.0
    colors = Image.open(meta[0]["thumb_path"]).convert("L").getextrema()
    assert colors[0] < 215 and colors[1] > 240  # two shades, not plain white


def test_reused_output_name_does_not_overwrite(service):
    svc, client = service
    client.interact.return_value = _answer(_png())
    names = [svc.generate_images("x", output_name="hero")[1][0]["filename"] for _ in range(2)]
    assert names == ["hero.png", "hero-2.png"]


def test_filename_prefix_and_date_filter(monkeypatch):
    rows = [
        {"id": "3", "filename": "shaun_layers-layer-1.png", "created_at": "2026-12-10 21:25:00"},
        {"id": "2", "filename": "shaun_layers-layer-0.png", "created_at": "2026-12-10 21:24:00"},
        {"id": "1", "filename": "other.png", "created_at": "2026-12-09 10:00:00"},
    ]
    catalog = CatalogClient(api_url="http://catalog.invalid")
    monkeypatch.setattr(catalog, "list_assets", lambda **kw: {"results": rows})
    assert [r["id"] for r in catalog.find_by_filename("shaun_layers")] == ["3", "2"]
    assert [r["id"] for r in catalog.find_by_filename("", "2026-12-10T00:00:00")] == ["3", "2"]


def test_huge_svg_is_not_returned_inline(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    from nanobanana_mcp_server.tools.tool_helpers import build_asset_tool_result

    meta = [{"asset_id": "img_1", "filename": "a.svg", "mime_type": "image/svg+xml"}]
    svg = "<svg>" + "x" * 100_000 + "</svg>"
    result = build_asset_tool_result(title="t", thumbnails=[], metadata=meta, svg_content=svg)
    assert "svg" not in result.structured_content
    assert len(result.content[0].text) < 2000
