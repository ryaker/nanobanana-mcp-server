"""Unit tests for GeminiClient Nano Banana 3 support."""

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
    gemini_cfg = GeminiConfig()
    wrapper = GeminiClient(server_cfg, gemini_cfg)
    wrapper._client = MagicMock()
    return wrapper


def test_default_model_is_nano_banana_3():
    cfg = GeminiConfig()
    assert cfg.model_name == MODEL_NANO_BANANA_3
    assert cfg.api_version == "v1beta"
    assert "8K" in cfg.supported_resolutions
    assert len(cfg.supported_aspect_ratios) == 14


def test_generate_content_strips_unsupported_nb3_sampling_params(client_wrapper):
    client_wrapper.client.models.generate_content.return_value = SimpleNamespace(candidates=[])
    client_wrapper.generate_content(
        contents=["A mountain sunrise"],
        temperature=0.7,
        top_p=0.9,
        top_k=40,
        seed=1234,
        logprobs=True,
    )
    call_kwargs = client_wrapper.client.models.generate_content.call_args.kwargs
    assert call_kwargs["model"] == MODEL_NANO_BANANA_3
    for forbidden in ("temperature", "top_p", "top_k", "seed", "logprobs"):
        assert forbidden not in call_kwargs


def test_generate_content_svg_layering_requests_text_and_image_modalities(client_wrapper):
    client_wrapper.client.models.generate_content.return_value = SimpleNamespace(candidates=[])
    client_wrapper.generate_content(
        contents=["Poster for Solaris Cold Brew"],
        task="SVG_LAYERING",
        resolution="2K",
    )
    cfg = client_wrapper.client.models.generate_content.call_args.kwargs["config"]
    assert cfg.response_modalities == ["TEXT", "IMAGE"]


def test_extract_outputs_handles_raster_and_svg(client_wrapper):
    svg_bytes = b"<svg xmlns='http://www.w3.org/2000/svg'><text>Hello</text></svg>"
    png_bytes = b"\x89PNG\r\n\x1a\nfake"
    resp = SimpleNamespace(
        candidates=[
            SimpleNamespace(
                content=SimpleNamespace(
                    parts=[
                        SimpleNamespace(
                            inline_data=SimpleNamespace(data=svg_bytes, mime_type="image/svg+xml"),
                            text=None,
                        ),
                        SimpleNamespace(
                            inline_data=SimpleNamespace(data=png_bytes, mime_type="image/png"),
                            text=None,
                        ),
                    ]
                )
            )
        ]
    )
    outputs = client_wrapper.extract_outputs(resp)
    assert len(outputs) == 2
    assert outputs[0].is_svg is True
    assert outputs[1].is_svg is False
    assert client_wrapper.extract_images(resp) == [png_bytes]


def test_interact_image_uses_interactions_api_with_previous_id(client_wrapper):
    png_b64 = base64.b64encode(b"fake-png").decode("utf-8")
    mock_resp = SimpleNamespace(
        id="int_turn2",
        output_image=SimpleNamespace(data=png_b64, mime_type="image/png"),
        steps=[],
        outputs=[],
        output_text="Updated vase",
    )
    client_wrapper.client.interactions.create.return_value = mock_resp

    assets, interaction_id, text_out = client_wrapper.interact_image(
        prompt="Add a cobalt-blue ceramic vase",
        previous_interaction_id="int_turn1",
        background="transparent",
    )

    assert interaction_id == "int_turn2"
    assert len(assets) == 1
    assert assets[0].data == b"fake-png"
    assert text_out == "Updated vase"
    create_kwargs = client_wrapper.client.interactions.create.call_args.kwargs
    assert create_kwargs["previous_interaction_id"] == "int_turn1"
    assert create_kwargs["response_format"]["background"] == "transparent"


def test_interact_image_falls_back_to_generate_content_when_interactions_missing(client_wrapper):
    del client_wrapper.client.interactions
    client_wrapper.client.models.generate_content.return_value = SimpleNamespace(
        candidates=[
            SimpleNamespace(
                content=SimpleNamespace(
                    parts=[
                        SimpleNamespace(
                            inline_data=SimpleNamespace(data=b"abc", mime_type="image/png"),
                            text=None,
                        )
                    ]
                )
            )
        ]
    )
    assets, interaction_id, _ = client_wrapper.interact_image(prompt="Simple edit")
    assert interaction_id is None
    assert len(assets) == 1
    assert assets[0].data == b"abc"


def test_server_config_onecli_allows_missing_gemini_key(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("ONECLI_ENABLED", "true")
    monkeypatch.setenv("ONECLI_GATEWAY_URL", "http://127.0.0.1:10255")
    monkeypatch.setenv("ONECLI_AGENT_TOKEN", "agent_tok_123")
    monkeypatch.setenv("IMAGE_OUTPUT_DIR", str(tmp_path))

    cfg = ServerConfig.from_env()
    assert cfg.onecli_enabled is True
    assert cfg.gemini_api_key == "onecli-managed"
    assert cfg.effective_onecli_proxy_url == "http://onecli:agent_tok_123@127.0.0.1:10255"


def test_gemini_client_configures_onecli_httpx_proxy(tmp_path, monkeypatch):
    import certifi

    ca_file = certifi.where()
    server_cfg = ServerConfig(
        gemini_api_key="onecli-managed",
        image_output_dir=str(tmp_path),
        onecli_enabled=True,
        onecli_gateway_url="http://127.0.0.1:10255",
        onecli_ca_cert=ca_file,
    )
    wrapper = GeminiClient(server_cfg, GeminiConfig())

    captured = {}

    def fake_client(**kwargs):
        captured.update(kwargs)
        return MagicMock()

    monkeypatch.setattr("nanobanana_mcp_server.services.gemini_client.genai.Client", fake_client)
    _ = wrapper.client
    assert captured["api_key"] == "onecli-managed"
    assert captured["http_options"]["api_version"] == "v1beta"
    assert "httpx_client" in captured["http_options"]
    assert "httpx_async_client" in captured["http_options"]


def test_legacy_preview_model_ids_map_to_current_ids():
    from nanobanana_mcp_server.config.constants import (
        MODEL_NANO_BANANA_2,
        MODEL_NANO_BANANA_3,
        MODEL_NANO_BANANA_PRO,
        normalize_model_name,
    )

    assert normalize_model_name("gemini-3-pro-image-preview") == MODEL_NANO_BANANA_PRO
    assert normalize_model_name("gemini-3.1-flash-image-preview") == MODEL_NANO_BANANA_2
    assert normalize_model_name(MODEL_NANO_BANANA_3) == MODEL_NANO_BANANA_3
    assert normalize_model_name(None) is None


@pytest.mark.parametrize(
    ("model", "requested", "expected"),
    [
        ("gemini-nano-banana-3", "low", "MINIMAL"),
        ("gemini-nano-banana-3", "medium", "MEDIUM"),
        ("gemini-3.1-flash-image", "low", "MINIMAL"),
        ("gemini-3.1-flash-image", "medium", "HIGH"),
        ("gemini-nano-banana-2.1", "low", "MINIMAL"),
        ("gemini-3.1-flash-lite-image", "high", "HIGH"),
        ("gemini-3-pro-image", "low", "LOW"),
        ("gemini-2.5-flash-image", "high", None),
    ],
)
def test_thinking_level_only_uses_levels_the_model_accepts(client_wrapper, model, requested, expected):
    cfg = client_wrapper._build_thinking_config(model, requested)
    if expected is None:
        assert cfg is None
    else:
        assert str(cfg.thinking_level).upper().endswith(expected)
