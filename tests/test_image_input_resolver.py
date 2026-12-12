"""Unit tests for remote/local image input resolver."""

import base64
from io import BytesIO

from PIL import Image as PILImage
import pytest

from nanobanana_mcp_server.core.exceptions import ValidationError
from nanobanana_mcp_server.services.image_database_service import ImageDatabaseService
from nanobanana_mcp_server.services.image_input_resolver import (
    _validate_public_url,
    decode_base64_image,
    resolve_single_image,
)


def _png_bytes() -> bytes:
    buf = BytesIO()
    PILImage.new("RGB", (8, 8), (10, 20, 30)).save(buf, format="PNG")
    return buf.getvalue()


def test_decode_base64_data_uri():
    raw = _png_bytes()
    b64 = base64.b64encode(raw).decode("utf-8")
    decoded, mime = decode_base64_image(f"data:image/png;base64,{b64}")
    assert decoded == raw
    assert mime == "image/png"


def test_ssrf_blocks_loopback_and_private_ips():
    with pytest.raises(ValidationError):
        _validate_public_url("http://127.0.0.1:8080/secret.png")
    with pytest.raises(ValidationError):
        _validate_public_url("http://169.254.169.254/latest/meta-data/")


def test_resolve_by_asset_id(tmp_path):
    db = ImageDatabaseService(db_path=str(tmp_path / "images.db"))
    img_path = tmp_path / "sample.png"
    raw = _png_bytes()
    img_path.write_bytes(raw)
    asset_id = "img_testasset01"
    db.upsert_image(
        path=str(img_path),
        thumb_path="",
        mime_type="image/png",
        width=8,
        height=8,
        size_bytes=len(raw),
        asset_id=asset_id,
    )

    resolved = resolve_single_image(asset_id=asset_id, db_service=db)
    assert resolved is not None
    assert resolved.data == raw
    assert resolved.asset_id == asset_id


def test_redirect_to_loopback_is_blocked(monkeypatch):
    """A public URL that redirects to localhost must not be fetched."""
    import httpx

    from nanobanana_mcp_server.services import image_input_resolver as r

    monkeypatch.setattr(
        r.socket, "getaddrinfo", lambda host, *a, **k: [(2, 1, 6, "", ("93.184.216.34", 0))]
    )
    requested = []

    def handler(request):
        requested.append(str(request.url))
        return httpx.Response(302, headers={"location": "http://127.0.0.1:8765/api/assets"})

    real_client = httpx.Client
    monkeypatch.setattr(
        r.httpx,
        "Client",
        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )
    with pytest.raises(ValidationError):
        r.fetch_image_url("https://public.example/pic.png")
    assert requested == ["https://public.example/pic.png"]


def test_catalog_annotation_keeps_subject(tmp_path):
    db = ImageDatabaseService(db_path=str(tmp_path / "images.db"))
    note = db.annotate_catalog_image("abc123def456", ["a"], "Shaun")
    assert note["subject"] == "Shaun"
    again = db.annotate_catalog_image("abc123def456", ["b"], None)
    assert again["subject"] == "Shaun" and again["tags"] == ["a", "b"]
    assert db.catalog_notes()["abc123def456"]["subject"] == "Shaun"
