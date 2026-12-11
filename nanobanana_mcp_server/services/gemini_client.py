"""Wrapper for Google Gemini API client with full Nano Banana 3 support."""

from __future__ import annotations

import base64
import logging
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from google import genai
from google.genai import types as gx
import httpx

from ..config.constants import (
    MODEL_NANO_BANANA_1,
    MODEL_NANO_BANANA_3,
    MODEL_NANO_BANANA_PRO,
    NB3_UNSUPPORTED_SAMPLING_PARAMS,
    normalize_model_name,
)
from ..config.settings import GeminiConfig, ServerConfig


@dataclass
class ExtractedAsset:
    """Represents an image or SVG asset extracted from a Gemini response."""

    data: bytes
    mime_type: str

    @property
    def is_svg(self) -> bool:
        return "svg" in self.mime_type.lower()


class GeminiClient:
    """Wrapper for Google Gemini API client supporting Nano Banana 3, 2, Pro, and 1."""

    def __init__(self, config: ServerConfig, gemini_config: GeminiConfig):
        self.config = config
        self.gemini_config = gemini_config
        self.logger = logging.getLogger(__name__)
        self._client: Optional[genai.Client] = None

    @property
    def client(self) -> genai.Client:
        """Lazy initialization of Gemini client pinned to v1beta (with optional OneCLI proxy)."""
        if self._client is None:
            http_options: Dict[str, Any] = {"api_version": self.gemini_config.api_version}
            proxy_url = self.config.effective_onecli_proxy_url
            if proxy_url:
                verify: Any = True
                if self.config.onecli_ca_cert:
                    ca_path = os.path.expanduser(self.config.onecli_ca_cert)
                    verify = ca_path if os.path.exists(ca_path) else True
                timeout = float(self.gemini_config.request_timeout)
                http_options["httpx_client"] = httpx.Client(
                    proxy=proxy_url,
                    verify=verify,
                    timeout=timeout,
                )
                http_options["httpx_async_client"] = httpx.AsyncClient(
                    proxy=proxy_url,
                    verify=verify,
                    timeout=timeout,
                )
                self.logger.info(f"Routing Gemini API requests through OneCLI gateway: {self.config.onecli_gateway_url or 'http://127.0.0.1:10255'}")

            if self.gemini_config.use_vertexai:
                self._client = genai.Client(
                    vertexai=True,
                    location=self.gemini_config.location,
                    http_options=http_options,
                )
            else:
                self._client = genai.Client(
                    api_key=self.config.gemini_api_key,
                    http_options=http_options,
                )
        return self._client

    def _build_image_metadata(self, reference_type: str) -> Any:
        """Build ImageMetadata for BASE_IMAGE or MASK parts when supported by SDK."""
        ref_upper = reference_type.upper()
        if hasattr(gx, "ImageMetadata"):
            ref_enum = getattr(gx, "ImageReferenceType", None)
            ref_val = getattr(ref_enum, ref_upper, ref_upper) if ref_enum else ref_upper
            return gx.ImageMetadata(reference_type=ref_val)
        return {"reference_type": ref_upper}

    def create_image_parts(
        self,
        images_b64: List[str],
        mime_types: List[str],
        reference_types: Optional[List[Optional[str]]] = None,
    ) -> List[gx.Part]:
        """Convert base64 images to Gemini Part objects, optionally attaching ImageMetadata."""
        if not images_b64 or not mime_types:
            return []

        if len(images_b64) != len(mime_types):
            raise ValueError(
                f"Images and MIME types count mismatch: {len(images_b64)} vs {len(mime_types)}"
            )
        if reference_types is not None and len(reference_types) != len(images_b64):
            raise ValueError(
                f"Images and reference_types count mismatch: {len(images_b64)} vs {len(reference_types)}"
            )

        parts: List[gx.Part] = []
        for i, (b64, mime_type) in enumerate(zip(images_b64, mime_types, strict=False)):
            if not b64 or not mime_type:
                self.logger.warning(f"Skipping empty image or MIME type at index {i}")
                continue

            try:
                raw_data = base64.b64decode(b64)
                if len(raw_data) == 0:
                    self.logger.warning(f"Skipping empty image data at index {i}")
                    continue

                ref_type = reference_types[i] if reference_types else None
                if ref_type and "image_metadata" in getattr(gx.Part, "model_fields", {}):
                    part = gx.Part(
                        inline_data=gx.Blob(data=raw_data, mime_type=mime_type),
                        image_metadata=self._build_image_metadata(ref_type),
                    )
                else:
                    part = gx.Part.from_bytes(data=raw_data, mime_type=mime_type)
                    if ref_type and hasattr(part, "image_metadata"):
                        part.image_metadata = self._build_image_metadata(ref_type)
                parts.append(part)
            except Exception as e:
                self.logger.error(f"Failed to process image at index {i}: {e}")
                raise ValueError(f"Invalid image data at index {i}: {e}") from e
        return parts

    def create_masked_edit_parts(
        self,
        base_image_bytes: bytes,
        base_mime_type: str,
        mask_image_bytes: bytes,
        mask_mime_type: str = "image/png",
    ) -> List[gx.Part]:
        """Build BASE_IMAGE and MASK Part objects for Nano Banana 3 hard-mask editing."""
        base_b64 = base64.b64encode(base_image_bytes).decode("utf-8")
        mask_b64 = base64.b64encode(mask_image_bytes).decode("utf-8")
        return self.create_image_parts(
            [base_b64, mask_b64],
            [base_mime_type, mask_mime_type],
            reference_types=["BASE_IMAGE", "MASK"],
        )

    def _build_thinking_config(
        self, model_name: str, thinking_level: Optional[str]
    ) -> Optional[gx.ThinkingConfig]:
        """Build ThinkingConfig appropriate for the selected model."""
        if not thinking_level:
            return None

        level_lower = thinking_level.strip().lower()
        thinking_enum = getattr(gx, "ThinkingLevel", None)

        if model_name == MODEL_NANO_BANANA_3:
            # NB3 supports MINIMAL, MEDIUM (default), HIGH
            nb3_map = {"minimal": "MINIMAL", "low": "MINIMAL", "medium": "MEDIUM", "high": "HIGH"}
            target = nb3_map.get(level_lower)
            if not target:
                return None
            val = getattr(thinking_enum, target, target) if thinking_enum else target
            return gx.ThinkingConfig(thinking_level=val)

        def _resolve(mapping):
            target = mapping.get(level_lower)
            if not target:
                return None
            val = getattr(thinking_enum, target, target) if thinking_enum else target
            return gx.ThinkingConfig(thinking_level=val)

        if model_name == MODEL_NANO_BANANA_1:
            # Nano Banana 1 (2.5 Flash Image) has no thinking levels; the API rejects them.
            return None

        if model_name == MODEL_NANO_BANANA_PRO:
            # Pro accepts MINIMAL, LOW and HIGH (verified live).
            return _resolve({"minimal": "MINIMAL", "low": "LOW", "medium": "HIGH", "high": "HIGH"})

        # NB2 / NB2.1 / NB2 Lite accept only MINIMAL and HIGH (the API rejects LOW, verified live).
        return _resolve({"minimal": "MINIMAL", "low": "MINIMAL", "medium": "HIGH", "high": "HIGH"})

    def _build_image_config(
        self,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        background: Optional[str] = None,
        task: Optional[str] = None,
        output_mime_type: Optional[str] = None,
    ) -> Optional[gx.ImageConfig]:
        """Build ImageConfig safely across google-genai versions."""
        image_config_kwargs: Dict[str, Any] = {}
        supported_fields = set(getattr(gx.ImageConfig, "model_fields", {}).keys())

        if aspect_ratio:
            image_config_kwargs["aspect_ratio"] = aspect_ratio
        if resolution:
            image_config_kwargs["image_size"] = resolution
        if background:
            bg_upper = background.strip().upper()
            if "background" in supported_fields:
                image_config_kwargs["background"] = bg_upper
            else:
                self.logger.debug(
                    "Installed google-genai ImageConfig does not expose 'background'; skipping field"
                )
        if task:
            task_upper = task.strip().upper()
            if "task" in supported_fields:
                image_config_kwargs["task"] = task_upper
            else:
                self.logger.debug(
                    "Installed google-genai ImageConfig does not expose 'task'; skipping field"
                )
        if output_mime_type and "output_mime_type" in supported_fields:
            # NB3 transparent output requires unset output_mime_type or image/png
            if not (background and background.strip().lower() == "transparent" and output_mime_type != "image/png"):
                image_config_kwargs["output_mime_type"] = output_mime_type

        if not image_config_kwargs:
            return None
        return gx.ImageConfig(**image_config_kwargs)

    def generate_content(
        self,
        contents: List[Any],
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        background: Optional[str] = None,
        task: Optional[str] = None,
        output_mime_type: Optional[str] = None,
        use_grounding: bool = False,
        model: Optional[str] = None,
        thinking_level: Optional[str] = None,
        **kwargs: Any,
    ) -> Any:
        """Generate content using Gemini generateContent API with Nano Banana 3 support."""
        try:
            kwargs.pop("request_options", None)
            model_name = normalize_model_name(model or self.gemini_config.model_name)

            # Strip unsupported sampling parameters for Nano Banana 3
            if model_name == MODEL_NANO_BANANA_3:
                for param in NB3_UNSUPPORTED_SAMPLING_PARAMS:
                    if param in kwargs:
                        kwargs.pop(param)
                        self.logger.debug(
                            f"Stripped unsupported NB3 parameter '{param}' from generate_content call"
                        )

            include_text = use_grounding or (task and task.strip().upper() == "SVG_LAYERING")
            config_kwargs: Dict[str, Any] = {
                "response_modalities": ["TEXT", "IMAGE"] if include_text else ["IMAGE"],
            }

            image_cfg = self._build_image_config(
                aspect_ratio=aspect_ratio,
                resolution=resolution,
                background=background,
                task=task,
                output_mime_type=output_mime_type,
            )
            if image_cfg is not None:
                config_kwargs["image_config"] = image_cfg

            if use_grounding:
                config_kwargs["tools"] = [{"google_search": {}}]

            thinking_cfg = self._build_thinking_config(model_name, thinking_level)
            if thinking_cfg is not None:
                config_kwargs["thinking_config"] = thinking_cfg

            kwargs["config"] = gx.GenerateContentConfig(**config_kwargs)
            return self.client.models.generate_content(
                model=model_name,
                contents=contents,
                **kwargs,
            )
        except Exception as e:
            self.logger.error(f"Gemini API error: {e}")
            raise

    def interact_image(
        self,
        prompt: str,
        input_images: Optional[List[Dict[str, Any]]] = None,
        previous_interaction_id: Optional[str] = None,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        background: Optional[str] = None,
        task: Optional[str] = None,
        thinking_level: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Tuple[List[ExtractedAsset], Optional[str], str]:
        """Execute stateful/multimodal image generation or editing via Interactions API.

        Falls back to generate_content when Interactions API is unavailable in the SDK
        and no previous_interaction_id is required.

        Args:
            prompt: Text instruction or prompt.
            input_images: Optional list of dicts with keys:
                - data: bytes
                - mime_type: str
                - reference_type: Optional["base_image" | "mask"]
            previous_interaction_id: Optional ID from a prior interaction for multi-turn editing.
            aspect_ratio: Optional aspect ratio string.
            resolution: Optional image size ("1K", "2K", "4K", "8K").
            background: Optional background mode ("auto", "opaque", "transparent").
            task: Optional NB3 task ("UPSCALE", "SVG_LAYERING").
            thinking_level: Optional reasoning level ("minimal", "medium", "high").
            model: Optional model override (defaults to configured model).

        Returns:
            Tuple of (extracted_assets, interaction_id, text_output)
        """
        model_name = normalize_model_name(model or self.gemini_config.model_name)
        interactions_api = getattr(self.client, "interactions", None)

        if interactions_api is None:
            if previous_interaction_id:
                raise RuntimeError(
                    "Interactions API (client.interactions) requires google-genai>=3.8.0 "
                    "for previous_interaction_id multi-turn editing."
                )
            return self._interact_fallback_generate_content(
                prompt=prompt,
                input_images=input_images,
                aspect_ratio=aspect_ratio,
                resolution=resolution,
                background=background,
                task=task,
                thinking_level=thinking_level,
                model_name=model_name,
            )

        # Build Interactions API input items
        content_items: List[Dict[str, Any]] = []
        if input_images:
            for item in input_images:
                img_b64 = base64.b64encode(item["data"]).decode("utf-8")
                entry: Dict[str, Any] = {
                    "type": "image",
                    "data": img_b64,
                    "mime_type": item.get("mime_type", "image/png"),
                }
                if item.get("reference_type"):
                    entry["image_metadata"] = {
                        "reference_type": item["reference_type"].lower()
                    }
                content_items.append(entry)

        content_items.append({"type": "text", "text": prompt})

        response_format: Dict[str, Any] = {"type": "image"}
        if aspect_ratio:
            response_format["aspect_ratio"] = aspect_ratio
        if resolution:
            response_format["image_size"] = resolution
        if background:
            response_format["background"] = background.lower()
        if task:
            response_format["task"] = task.lower()

        create_kwargs: Dict[str, Any] = {
            "model": model_name,
            "input": [{"type": "user_input", "content": content_items}],
            "response_format": response_format,
        }
        if previous_interaction_id:
            create_kwargs["previous_interaction_id"] = previous_interaction_id

        thinking_cfg = self._build_thinking_config(model_name, thinking_level)
        if thinking_cfg is not None:
            create_kwargs["generation_config"] = gx.GenerateContentConfig(
                thinking_config=thinking_cfg
            )

        response = interactions_api.create(**create_kwargs)
        assets, text_output = self._extract_interaction_outputs(response)
        interaction_id = getattr(response, "id", None)
        return assets, interaction_id, text_output

    def _interact_fallback_generate_content(
        self,
        prompt: str,
        input_images: Optional[List[Dict[str, Any]]],
        aspect_ratio: Optional[str],
        resolution: Optional[str],
        background: Optional[str],
        task: Optional[str],
        thinking_level: Optional[str],
        model_name: str,
    ) -> Tuple[List[ExtractedAsset], Optional[str], str]:
        """Stateless fallback to generate_content when interactions API is unavailable."""
        contents: List[Any] = []
        if input_images:
            b64s = [base64.b64encode(item["data"]).decode("utf-8") for item in input_images]
            mimes = [item.get("mime_type", "image/png") for item in input_images]
            refs = [item.get("reference_type") for item in input_images]
            has_refs = any(refs)
            contents.extend(
                self.create_image_parts(b64s, mimes, reference_types=refs if has_refs else None)
            )
        contents.append(prompt)

        response = self.generate_content(
            contents=contents,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            background=background,
            task=task,
            thinking_level=thinking_level,
            model=model_name,
        )
        return self.extract_outputs(response), None, self.extract_text(response)

    def _extract_interaction_outputs(
        self, response: Any
    ) -> Tuple[List[ExtractedAsset], str]:
        """Extract images/SVGs and text from an Interactions API response."""
        assets: List[ExtractedAsset] = []
        texts: List[str] = []

        def _decode_maybe_b64(raw: Any) -> bytes:
            if isinstance(raw, bytes):
                return raw
            if isinstance(raw, str):
                return base64.b64decode(raw)
            return b""

        output_image = getattr(response, "output_image", None)
        if output_image is not None and getattr(output_image, "data", None):
            assets.append(
                ExtractedAsset(
                    data=_decode_maybe_b64(output_image.data),
                    mime_type=getattr(output_image, "mime_type", "image/png") or "image/png",
                )
            )

        for step in getattr(response, "steps", None) or []:
            step_img = getattr(step, "output_image", None)
            if step_img is not None and getattr(step_img, "data", None):
                assets.append(
                    ExtractedAsset(
                        data=_decode_maybe_b64(step_img.data),
                        mime_type=getattr(step_img, "mime_type", "image/png") or "image/png",
                    )
                )
            step_text = getattr(step, "output_text", None) or getattr(step, "text", None)
            if step_text:
                texts.append(str(step_text))

        for out in getattr(response, "outputs", None) or []:
            out_type = getattr(out, "type", "")
            if out_type == "image" and getattr(out, "data", None):
                assets.append(
                    ExtractedAsset(
                        data=_decode_maybe_b64(out.data),
                        mime_type=getattr(out, "mime_type", "image/png") or "image/png",
                    )
                )
            elif out_type == "text" and getattr(out, "text", None):
                texts.append(str(out.text))

        if getattr(response, "output_text", None):
            texts.append(str(response.output_text))

        # Some SDK wrappers also attach candidates
        if not assets and getattr(response, "candidates", None):
            assets.extend(self.extract_outputs(response))

        return assets, "\n".join(texts).strip()

    def extract_outputs(self, response: Any) -> List[ExtractedAsset]:
        """Extract all raster image and SVG assets from a generateContent response."""
        assets: List[ExtractedAsset] = []
        candidates = getattr(response, "candidates", None)
        if not candidates:
            return assets

        first_candidate = candidates[0]
        content = getattr(first_candidate, "content", None)
        if not content:
            return assets

        for part in getattr(content, "parts", None) or []:
            inline_data = getattr(part, "inline_data", None)
            if inline_data and getattr(inline_data, "data", None):
                raw = inline_data.data
                if isinstance(raw, str):
                    raw = base64.b64decode(raw)
                mime_type = getattr(inline_data, "mime_type", None) or "image/png"
                assets.append(ExtractedAsset(data=raw, mime_type=mime_type))

        return assets

    def extract_images(self, response: Any) -> List[bytes]:
        """Extract raw image bytes from Gemini response (backward-compatible helper)."""
        return [asset.data for asset in self.extract_outputs(response) if not asset.is_svg]

    def extract_text(self, response: Any) -> str:
        """Extract concatenated text parts from a generateContent response."""
        texts: List[str] = []
        candidates = getattr(response, "candidates", None)
        if not candidates:
            return ""
        content = getattr(candidates[0], "content", None)
        if not content:
            return ""
        for part in getattr(content, "parts", None) or []:
            text_val = getattr(part, "text", None)
            if text_val:
                texts.append(str(text_val))
        return "\n".join(texts).strip()

    def upload_file(self, file_path: str, display_name: Optional[str] = None) -> Any:
        """Upload file to Gemini Files API."""
        try:
            return self.client.files.upload(file=file_path)
        except Exception as e:
            self.logger.error(f"File upload error: {e}")
            raise

    def get_file_metadata(self, file_name: str) -> Any:
        """Get file metadata from Gemini Files API."""
        try:
            return self.client.files.get(name=file_name)
        except Exception as e:
            self.logger.error(f"File metadata error: {e}")
            raise
