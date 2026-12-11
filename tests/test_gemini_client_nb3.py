"""Unit tests for the Interactions API client wrapper (Nano Banana 3 only)."""

import base64
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from nanobanana_mcp_server.config.constants import MODEL_NANO_BANANA_3
from nanobanana_mcp_server.config.settings import GeminiConfig, ServerConfig
from nanobanana_mcp_server.services.gemini_client import GeminiClient


@pytest.fixture
def client_wrapper(tmp_path):
    server_cfg = ServerConfig(gemini_api_key="test-key", image_output_dir=str(tmp_path))
    wrapper = GeminiClient(server_cfg, GeminiConfig())
    wrapper._client = MagicMock()
    return wrapper


def _interaction(*items, interaction_id="int_1"):
    return SimpleNamespace(
        id=interaction_id,
        steps=[
            SimpleNamespace(type="thought", content=[]),
            SimpleNamespace(type="model_output", content=list(items)),
        ],
    )


def _image_item(raw=b"PNGDATA", mime="image/png"):
    return SimpleNamespace(type="image", data=base64.b64encode(raw).decode(), mime_type=mime)


def test_default_model_is_nano_banana_3(monkeypatch):
    monkeypatch.delenv("NANOBANANA_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_IMAGE_MODEL", raising=False)
    cfg = GeminiConfig()
    assert cfg.model_name == MODEL_NANO_BANANA_3 == "gemini-nano-banana-3"
    assert cfg.api_version == "v1beta"
    assert "8K" in cfg.supported_resolutions
    assert len(cfg.supported_aspect_ratios) == 14


def test_model_can_be_overridden_by_env(monkeypatch):
    monkeypatch.setenv("NANOBANANA_MODEL", "gemini-future-image")
    assert GeminiConfig().model_name == "gemini-future-image"


def test_interact_sends_text_prompt_and_reads_output(client_wrapper):
    create = client_wrapper.client.interactions.create
    create.return_value = _interaction(_image_item(b"abc"))

    result = client_wrapper.interact("A red apple", aspect_ratio="1:1", resolution="2K")

    kwargs = create.call_args.kwargs
    assert kwargs["model"] == MODEL_NANO_BANANA_3
    assert kwargs["input"] == "A red apple"
    assert kwargs["response_format"] == {"type": "image", "aspect_ratio": "1:1", "image_size": "2K"}
    assert "previous_interaction_id" not in kwargs
    assert result.interaction_id == "int_1"
    assert [a.data for a in result.assets] == [b"abc"]


def test_interact_sends_images_before_text_and_previous_interaction(client_wrapper):
    create = client_wrapper.client.interactions.create
    create.return_value = _interaction(_image_item())

    client_wrapper.interact(
        "Make it green",
        input_images=[{"data": b"img", "mime_type": "image/jpeg"}],
        previous_interaction_id="int_prev",
        background="transparent",
        thinking_level="HIGH",
    )

    kwargs = create.call_args.kwargs
    assert kwargs["input"][0]["type"] == "image"
    assert kwargs["input"][0]["mime_type"] == "image/jpeg"
    assert base64.b64decode(kwargs["input"][0]["data"]) == b"img"
    assert kwargs["input"][1] == {"type": "text", "text": "Make it green"}
    assert kwargs["previous_interaction_id"] == "int_prev"
    assert kwargs["response_format"]["background"] == "transparent"
    assert kwargs["generation_config"] == {"thinking_level": "high"}


def test_hard_mask_tags_base_image_and_mask(client_wrapper):
    create = client_wrapper.client.interactions.create
    create.return_value = _interaction(_image_item())

    client_wrapper.interact(
        "Replace the mug",
        input_images=[
            {"data": b"base", "mime_type": "image/png", "reference_type": "base_image"},
            {"data": b"mask", "mime_type": "image/png", "reference_type": "mask"},
        ],
    )

    inputs = create.call_args.kwargs["input"]
    assert inputs[0]["annotations"] == [{"type": "image_metadata", "reference_type": "base_image"}]
    assert inputs[1]["annotations"] == [{"type": "image_metadata", "reference_type": "mask"}]
    assert create.call_args.kwargs["response_modalities"] == ["text", "image"]


def test_upscale_sends_image_only_with_task(client_wrapper):
    create = client_wrapper.client.interactions.create
    create.return_value = _interaction(_image_item())

    client_wrapper.interact(
        None,
        input_images=[{"data": b"img", "mime_type": "image/png"}],
        resolution="4K",
        task="upscale",
    )

    kwargs = create.call_args.kwargs
    assert all(part["type"] == "image" for part in kwargs["input"])  # no text allowed
    assert kwargs["generation_config"] == {"image_config": {"task": "upscale"}}
    assert "aspect_ratio" not in kwargs["response_format"]
    assert kwargs["response_format"]["image_size"] == "4K"


def test_svg_layering_and_grounding(client_wrapper):
    create = client_wrapper.client.interactions.create
    create.return_value = _interaction(
        SimpleNamespace(type="text", text="done"), _image_item(b"<svg/>", "image/svg+xml")
    )

    result = client_wrapper.interact("Poster", task="svg_layering", use_grounding=True)

    kwargs = create.call_args.kwargs
    assert kwargs["generation_config"] == {"image_config": {"task": "svg_layering"}}
    assert kwargs["response_modalities"] == ["text", "image"]
    assert kwargs["tools"] == [{"type": "google_search"}]
    assert result.text == "done"
    assert result.assets[0].is_svg
