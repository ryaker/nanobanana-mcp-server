"""Unit tests for EnhancedImageService Nano Banana 3 workflows."""

from io import BytesIO
from unittest.mock import MagicMock

from PIL import Image as PILImage
import pytest

from nanobanana_mcp_server.config.constants import MODEL_NANO_BANANA_3
from nanobanana_mcp_server.config.settings import GeminiConfig
from nanobanana_mcp_server.services.enhanced_image_service import EnhancedImageService
from nanobanana_mcp_server.services.gemini_client import ExtractedAsset
from nanobanana_mcp_server.services.image_database_service import ImageDatabaseService


def _make_png_bytes(color=(255, 0, 0, 255), mode="RGBA", size=(64, 64)) -> bytes:
    buf = BytesIO()
    PILImage.new(mode, size, color).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def image_service(tmp_path):
    db = ImageDatabaseService(db_path=str(tmp_path / "images.db"))
    files_api = MagicMock()
    files_api.upload_and_track.return_value = ("files/test123", "https://example.com/files/test123")
    gemini_client = MagicMock()
    cfg = GeminiConfig()
    svc = EnhancedImageService(
        gemini_client=gemini_client,
        files_api_service=files_api,
        db_service=db,
        config=cfg,
        out_dir=str(tmp_path),
    )
    return svc, gemini_client, db


def test_generate_images_persists_asset_id_and_alpha(image_service):
    svc, gemini_client, db = image_service
    rgba_bytes = _make_png_bytes()
    gemini_client.extract_outputs.return_value = [ExtractedAsset(data=rgba_bytes, mime_type="image/png")]

    thumbs, meta = svc.generate_images(prompt="Steampunk compass", background="transparent")
    assert len(thumbs) == 1
    assert len(meta) == 1
    assert meta[0]["has_alpha"] is True
    assert meta[0]["asset_id"].startswith("img_")
    assert meta[0]["model"] == MODEL_NANO_BANANA_3
    assert db.get_by_asset_id(meta[0]["asset_id"]) is not None


def test_decompose_layers_saves_background_and_foreground_layers(image_service):
    svc, gemini_client, _ = image_service
    layer0 = ExtractedAsset(data=_make_png_bytes((200, 200, 200, 255)), mime_type="image/png")
    layer1 = ExtractedAsset(data=_make_png_bytes((0, 128, 255, 180)), mime_type="image/png")
    gemini_client.interact_image.return_value = ([layer0, layer1], "int_layers_1", "")

    thumbs, meta, interaction_id = svc.decompose_layers(prompt="Coffee shop counter", layer_count=3)
    assert interaction_id == "int_layers_1"
    assert len(thumbs) == 2
    assert meta[0]["layer_role"] == "background_plate"
    assert meta[1]["layer_role"] == "foreground_layer_1"


def test_generate_svg_saves_svg_and_preview(image_service):
    svc, gemini_client, _ = image_service
    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg"><g><text>SOLARIS</text></g></svg>'
    preview_bytes = _make_png_bytes()
    gemini_client.extract_outputs.return_value = [
        ExtractedAsset(data=svg_bytes, mime_type="image/svg+xml"),
        ExtractedAsset(data=preview_bytes, mime_type="image/png"),
    ]
    gemini_client.extract_text.return_value = ""

    thumbs, meta, svg_text = svc.generate_svg(prompt="Solaris Cold Brew poster")
    assert "<text>SOLARIS</text>" in svg_text
    assert len(thumbs) == 1  # PNG preview generates thumbnail
    assert len(meta) == 2
    assert meta[0]["mime_type"] == "image/svg+xml"
    assert meta[1]["mime_type"] == "image/png"


def test_masked_edit_uses_base_and_mask_parts(image_service):
    svc, gemini_client, _ = image_service
    base_bytes = _make_png_bytes((100, 100, 100, 255))
    mask_bytes = _make_png_bytes((255, 255, 255, 255))
    edited_bytes = _make_png_bytes((180, 90, 60, 255))

    gemini_client.create_masked_edit_parts.return_value = ["base_part", "mask_part"]
    gemini_client.extract_outputs.return_value = [ExtractedAsset(data=edited_bytes, mime_type="image/png")]

    thumbs, meta = svc.edit_image(
        instruction="Paint wall terracotta",
        base_image_bytes=base_bytes,
        mask_image_bytes=mask_bytes,
    )
    assert len(thumbs) == 1
    assert meta[0]["masked_edit"] is True
    gemini_client.create_masked_edit_parts.assert_called_once()


def test_upscale_image_calls_upscale_task_without_aspect_ratio(image_service):
    svc, gemini_client, _ = image_service
    base_bytes = _make_png_bytes()
    upscaled_bytes = _make_png_bytes(size=(256, 256))
    gemini_client.extract_outputs.return_value = [ExtractedAsset(data=upscaled_bytes, mime_type="image/png")]

    thumbs, meta = svc.upscale_image(base_bytes, "image/png", target_resolution="8K")
    assert len(thumbs) == 1
    assert meta[0]["target_resolution"] == "8K"
    call_kwargs = gemini_client.generate_content.call_args.kwargs
    assert call_kwargs["task"] == "UPSCALE"
    assert call_kwargs["resolution"] == "8K"
    assert "aspect_ratio" not in call_kwargs
