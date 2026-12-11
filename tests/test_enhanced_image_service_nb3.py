"""Unit tests for EnhancedImageService (Nano Banana 3 over the Interactions API)."""

from io import BytesIO
from unittest.mock import MagicMock

from PIL import Image as PILImage
import pytest

from nanobanana_mcp_server.config.constants import MODEL_NANO_BANANA_3
from nanobanana_mcp_server.config.settings import GeminiConfig
from nanobanana_mcp_server.services.enhanced_image_service import (
    EnhancedImageService,
    nearest_aspect_ratio,
)
from nanobanana_mcp_server.services.gemini_client import ExtractedAsset, InteractionResult
from nanobanana_mcp_server.services.image_database_service import ImageDatabaseService


def _png(color=(255, 0, 0, 255), mode="RGBA", size=(64, 64)) -> bytes:
    buf = BytesIO()
    PILImage.new(mode, size, color).save(buf, format="PNG")
    return buf.getvalue()


def _result(*assets, interaction_id="int_1", text=""):
    return InteractionResult(assets=list(assets), interaction_id=interaction_id, text=text)


def _asset(data=None, mime="image/png"):
    return ExtractedAsset(data=data or _png(), mime_type=mime)


@pytest.fixture
def image_service(tmp_path):
    db = ImageDatabaseService(db_path=str(tmp_path / "images.db"))
    gemini_client = MagicMock()
    svc = EnhancedImageService(
        gemini_client=gemini_client,
        files_api_service=MagicMock(),
        db_service=db,
        config=GeminiConfig(),
        out_dir=str(tmp_path),
    )
    return svc, gemini_client, db


def test_generate_images_persists_asset_id_and_alpha(image_service):
    svc, gemini_client, db = image_service
    gemini_client.interact.return_value = _result(_asset())

    thumbs, meta = svc.generate_images(prompt="Steampunk compass", background="transparent")

    assert len(thumbs) == 1 and len(meta) == 1
    assert meta[0]["has_alpha"] is True
    assert meta[0]["asset_id"].startswith("img_")
    assert meta[0]["model"] == MODEL_NANO_BANANA_3
    assert meta[0]["interaction_id"] == "int_1"
    assert db.get_by_asset_id(meta[0]["asset_id"]).interaction_id == "int_1"
    assert gemini_client.interact.call_args.kwargs["background"] == "transparent"


def test_generate_images_sends_reference_images(image_service):
    svc, gemini_client, _ = image_service
    gemini_client.interact.return_value = _result(_asset())

    svc.generate_images(prompt="Same character at the beach", input_images=[(b"ref", "image/png")])

    sent = gemini_client.interact.call_args.kwargs["input_images"]
    assert sent == [{"data": b"ref", "mime_type": "image/png"}]


def test_generate_images_raises_when_nothing_is_produced(image_service):
    svc, gemini_client, _ = image_service
    gemini_client.interact.return_value = _result()
    with pytest.raises(ValueError):
        svc.generate_images(prompt="x")


def test_decompose_layers_saves_background_and_foreground_layers(image_service):
    svc, gemini_client, _ = image_service
    gemini_client.interact.return_value = _result(
        _asset(_png((200, 200, 200, 255))), _asset(_png((0, 128, 255, 180))), interaction_id="int_layers"
    )

    thumbs, meta, interaction_id = svc.decompose_layers(
        prompt="Coffee shop counter", image_bytes=_png(size=(160, 90)), layer_count=3
    )

    assert interaction_id == "int_layers"
    assert len(thumbs) == 2
    assert meta[0]["layer_role"] == "background_plate"
    assert meta[1]["layer_role"] == "foreground_layer_1"
    kwargs = gemini_client.interact.call_args.kwargs
    assert kwargs["aspect_ratio"] == "16:9"  # matched to the source image
    assert kwargs["output_mime_type"] == "image/png"


def test_generate_svg_saves_svg_and_preview(image_service):
    svc, gemini_client, _ = image_service
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><g><text>SOLARIS</text></g></svg>'
    gemini_client.interact.return_value = _result(
        ExtractedAsset(data=svg, mime_type="image/svg+xml"), _asset()
    )

    thumbs, meta, svg_text = svc.generate_svg(prompt="Solaris Cold Brew poster")

    assert "<text>SOLARIS</text>" in svg_text
    assert len(thumbs) == 1  # only the PNG preview has a thumbnail
    assert [m["mime_type"] for m in meta] == ["image/svg+xml", "image/png"]
    assert gemini_client.interact.call_args.kwargs["task"] == "svg_layering"


def test_masked_edit_tags_base_and_mask(image_service):
    svc, gemini_client, _ = image_service
    gemini_client.interact.return_value = _result(_asset(_png((180, 90, 60, 255))))

    thumbs, meta = svc.edit_image(
        instruction="Paint wall terracotta",
        base_image_bytes=_png((100, 100, 100, 255)),
        mask_image_bytes=_png((255, 255, 255, 255)),
        aspect_ratio="16:9",
    )

    assert meta[0]["masked_edit"] is True
    kwargs = gemini_client.interact.call_args.kwargs
    assert [i["reference_type"] for i in kwargs["input_images"]] == ["base_image", "mask"]
    assert kwargs["aspect_ratio"] is None  # mask edits keep the base image size


def test_multi_turn_edit_needs_no_image(image_service):
    svc, gemini_client, _ = image_service
    gemini_client.interact.return_value = _result(_asset(), interaction_id="int_2")

    _, meta = svc.edit_image(instruction="Add a vase", previous_interaction_id="int_1")

    kwargs = gemini_client.interact.call_args.kwargs
    assert kwargs["previous_interaction_id"] == "int_1"
    assert kwargs["input_images"] is None
    assert meta[0]["interaction_id"] == "int_2"


def test_edit_without_image_or_interaction_is_rejected(image_service):
    svc, _, _ = image_service
    with pytest.raises(ValueError):
        svc.edit_image(instruction="Do something")


def test_upscale_sends_image_only_with_upscale_task(image_service):
    svc, gemini_client, _ = image_service
    gemini_client.interact.return_value = _result(_asset(_png(size=(256, 256))))

    thumbs, meta = svc.upscale_image(_png(), "image/png", target_resolution="8K")

    assert meta[0]["target_resolution"] == "8K"
    args, kwargs = gemini_client.interact.call_args
    assert args[0] is None  # no text prompt
    assert kwargs["task"] == "upscale"
    assert kwargs["resolution"] == "8K"
    assert "aspect_ratio" not in kwargs


def test_nearest_aspect_ratio():
    assert nearest_aspect_ratio(1920, 1080) == "16:9"
    assert nearest_aspect_ratio(1000, 1000) == "1:1"
    assert nearest_aspect_ratio(0, 10) is None
