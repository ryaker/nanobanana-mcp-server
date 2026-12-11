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
