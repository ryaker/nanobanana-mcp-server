"""Gemini API client for Nano Banana 3, using the Interactions API only."""

from __future__ import annotations

import base64
from dataclasses import dataclass
import logging
import os
from typing import Any, Dict, List, Optional, Tuple

from google import genai
import httpx

from ..config.settings import GeminiConfig, ServerConfig
from .job_service import record_usage


@dataclass
class ExtractedAsset:
    """An image or SVG asset extracted from an interaction."""

    data: bytes
    mime_type: str

    @property
    def is_svg(self) -> bool:
        return "svg" in self.mime_type.lower()


@dataclass
class InteractionResult:
    """Outputs of one Interactions API call."""

    assets: List[ExtractedAsset]
    interaction_id: Optional[str]
    text: str


class GeminiClient:
    """Thin wrapper over `client.interactions.create` for the single configured model."""

    def __init__(self, config: ServerConfig, gemini_config: GeminiConfig):
        self.config = config
        self.gemini_config = gemini_config
        self.logger = logging.getLogger(__name__)
        self._client: Optional[genai.Client] = None

    @property
    def model(self) -> str:
        return self.gemini_config.model_name

    @property
    def client(self) -> genai.Client:
        """Lazy Gemini client pinned to v1beta (with optional OneCLI proxy)."""
        if self._client is None:
            timeout = float(self.gemini_config.request_timeout)
            http_options: Dict[str, Any] = {
                "api_version": self.gemini_config.api_version,
                "timeout": int(timeout * 1000),
            }
            proxy_url = self.config.effective_onecli_proxy_url
            if proxy_url:
                verify: Any = True
                if self.config.onecli_ca_cert:
                    ca_path = os.path.expanduser(self.config.onecli_ca_cert)
                    verify = ca_path if os.path.exists(ca_path) else True
                http_options["httpx_client"] = httpx.Client(
                    proxy=proxy_url, verify=verify, timeout=timeout
                )
                http_options["httpx_async_client"] = httpx.AsyncClient(
                    proxy=proxy_url, verify=verify, timeout=timeout
                )
                self.logger.info("Routing Gemini API requests through the OneCLI gateway")

            if self.gemini_config.use_vertexai:
                self._client = genai.Client(
                    vertexai=True,
                    location=self.gemini_config.location,
                    http_options=http_options,
                )
            else:
                self._client = genai.Client(
                    api_key=self.config.gemini_api_key, http_options=http_options
                )
        return self._client

    def interact(
        self,
        prompt: Optional[str] = None,
        *,
        input_images: Optional[List[Dict[str, Any]]] = None,
        previous_interaction_id: Optional[str] = None,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        background: Optional[str] = None,
        output_mime_type: Optional[str] = None,
        task: Optional[str] = None,
        thinking_level: Optional[str] = None,
        use_grounding: bool = False,
        extra_inputs: Optional[List[Dict[str, Any]]] = None,
    ) -> InteractionResult:
        """Generate or edit images with one Interactions API call.

        `input_images` items: {"data": bytes, "mime_type": str, "reference_type": "base_image" | "mask" | None}.
        `task` is "upscale" or "svg_layering" (or None).
        """
        content: List[Dict[str, Any]] = []
        for item in input_images or []:
            entry: Dict[str, Any] = {
                "type": "image",
                "data": base64.b64encode(item["data"]).decode("utf-8"),
                "mime_type": item.get("mime_type", "image/png"),
            }
            if item.get("reference_type"):
                entry["annotations"] = [
                    {"type": "image_metadata", "reference_type": item["reference_type"].lower()}
                ]
            content.append(entry)
        content.extend(extra_inputs or [])  # video and document blocks, passed through
        if prompt:
            content.append({"type": "text", "text": prompt})

        response_format: Dict[str, Any] = {"type": "image"}
        if aspect_ratio:
            response_format["aspect_ratio"] = aspect_ratio
        if resolution:
            response_format["image_size"] = resolution
        if background:
            response_format["background"] = background.lower()
        if output_mime_type:
            response_format["mime_type"] = output_mime_type

        generation_config: Dict[str, Any] = {}
        if task:
            generation_config["image_config"] = {"task": task.lower()}
        if thinking_level:
            generation_config["thinking_level"] = thinking_level.lower()

        kwargs: Dict[str, Any] = {
            "model": self.model,
            "input": content if len(content) != 1 or content[0]["type"] != "text" else prompt,
            "response_format": response_format,
        }
        if task and task.lower() == "svg_layering" or any(
            i.get("reference_type") for i in input_images or []
        ):
            kwargs["response_modalities"] = ["text", "image"]
        if generation_config:
            kwargs["generation_config"] = generation_config
        if previous_interaction_id:
            kwargs["previous_interaction_id"] = previous_interaction_id
        if use_grounding:
            kwargs["tools"] = [{"type": "google_search"}]

        try:
            interaction = self.client.interactions.create(**kwargs)
        except Exception as e:
            self.logger.error(f"Gemini Interactions API error: {e}")
            raise

        usage = getattr(interaction, "usage", None)
        counts = {
            name: getattr(usage, name, None)
            for name in ("total_input_tokens", "total_output_tokens", "total_thought_tokens", "total_tokens")
        }
        record_usage({k: v for k, v in counts.items() if isinstance(v, int)})
        assets, text = self.extract_outputs(interaction)
        return InteractionResult(
            assets=assets, interaction_id=getattr(interaction, "id", None), text=text
        )

    @staticmethod
    def extract_outputs(interaction: Any) -> Tuple[List[ExtractedAsset], str]:
        """Collect images/SVGs and text from the model_output steps of an interaction."""
        assets: List[ExtractedAsset] = []
        texts: List[str] = []
        for step in getattr(interaction, "steps", None) or []:
            if getattr(step, "type", None) != "model_output":
                continue
            for item in getattr(step, "content", None) or []:
                kind = getattr(item, "type", None)
                if kind == "image" and getattr(item, "data", None):
                    raw = item.data
                    if isinstance(raw, str):
                        raw = base64.b64decode(raw)
                    assets.append(
                        ExtractedAsset(
                            data=raw, mime_type=getattr(item, "mime_type", None) or "image/png"
                        )
                    )
                elif kind == "text" and getattr(item, "text", None):
                    texts.append(str(item.text))
        return assets, "\n".join(texts).strip()

    def upload_file(self, file_path: str, display_name: Optional[str] = None) -> Any:
        """Upload a file to the Gemini Files API."""
        try:
            return self.client.files.upload(file=file_path)
        except Exception as e:
            self.logger.error(f"File upload error: {e}")
            raise

    def get_file_metadata(self, file_name: str) -> Any:
        """Get file metadata from the Gemini Files API."""
        try:
            return self.client.files.get(name=file_name)
        except Exception as e:
            self.logger.error(f"File metadata error: {e}")
            raise
