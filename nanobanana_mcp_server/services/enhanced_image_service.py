"""
Enhanced Image Service supporting Gemini Nano Banana 3 (gemini-nano-banana-3)
and backward-compatible Gemini image models.

Supports:
- Standard & transparent RGBA generation (background="auto|opaque|transparent")
- Brand color & style guidance
- Natural-language, hard-mask (BASE_IMAGE + MASK), and stateful multi-turn (previous_interaction_id) editing
- Layer decomposition (background plate + transparent RGBA foreground layers)
- Layered SVG generation (task="SVG_LAYERING") with live <text> and <g> layers
- Object segmentation & cutouts onto transparent backgrounds
- Direct upscaling up to 8K (task="UPSCALE")
- Promptable dense visual perception (metric depth, 3D normals, dense instance segmentation)
"""

from __future__ import annotations

import base64
from datetime import datetime
import hashlib
from io import BytesIO
import logging
import mimetypes
import os
from typing import Any, Dict, List, Optional, Tuple

from fastmcp.utilities.types import Image as MCPImage
from PIL import Image as PILImage

from ..config.constants import MODEL_NANO_BANANA_3, TEMP_FILE_SUFFIX, THUMBNAIL_SIZE
from ..config.settings import GeminiConfig
from ..utils.image_utils import create_thumbnail, validate_image_format
from .files_api_service import FilesAPIService
from .gemini_client import ExtractedAsset, GeminiClient
from .image_database_service import ImageDatabaseService


class EnhancedImageService:
    """High-level image generation, editing, decomposition, vector, and perception service."""

    def __init__(
        self,
        gemini_client: GeminiClient,
        files_api_service: FilesAPIService,
        db_service: ImageDatabaseService,
        config: GeminiConfig,
        out_dir: Optional[str] = None,
    ):
        self.gemini_client = gemini_client
        self.files_api = files_api_service
        self.db_service = db_service
        self.config = config
        self.out_dir = out_dir or "output"
        self.logger = logging.getLogger(__name__)
        os.makedirs(self.out_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # Unified asset persistence & preview creation
    # ------------------------------------------------------------------

    def _detect_image_format(self, image_bytes: bytes, mime_hint: Optional[str] = None) -> str:
        """Detect actual format ('png', 'jpeg', 'webp', 'svg')."""
        if mime_hint and "svg" in mime_hint.lower():
            return "svg"
        stripped = image_bytes.lstrip()[:200]
        if stripped.startswith(b"<svg") or b"<svg" in stripped:
            return "svg"
        try:
            with PILImage.open(BytesIO(image_bytes)) as img:
                fmt = img.format.lower() if img.format else self.config.default_image_format
                return "jpeg" if fmt == "jpg" else fmt
        except Exception as e:
            self.logger.warning(f"Failed to detect image format, using default: {e}")
            return self.config.default_image_format

    @staticmethod
    def _sanitize_output_name(output_name: str, index: int) -> str:
        safe_name = "".join(c if c.isalnum() or c in "-_" else "-" for c in output_name).strip("-_")
        if not safe_name:
            safe_name = "asset"
        return f"{safe_name}_{index}" if index > 1 else safe_name

    def _save_atomic(self, full_path: str, data: bytes) -> None:
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        temp_path = f"{full_path}{TEMP_FILE_SUFFIX}"
        try:
            with open(temp_path, "wb") as f:
                f.write(data)
            os.replace(temp_path, full_path)
        except Exception as e:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
            raise ValueError(f"Failed to save asset: {e}") from e

    def _save_and_record_asset(
        self,
        asset: ExtractedAsset,
        *,
        prefix: str,
        index: int,
        prompt: str,
        operation_type: str,
        model: str,
        output_name: Optional[str] = None,
        parent_file_id: Optional[str] = None,
        interaction_id: Optional[str] = None,
        extra_metadata: Optional[Dict[str, Any]] = None,
        upload_to_files_api: bool = True,
    ) -> Tuple[Optional[MCPImage], Dict[str, Any]]:
        """Persist a raster image or SVG asset, generate thumbnail, optionally upload, and record in DB."""
        actual_format = self._detect_image_format(asset.data, asset.mime_type)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        digest = hashlib.md5(asset.data).hexdigest()[:8]

        if output_name:
            filename = self._sanitize_output_name(output_name, index)
        else:
            filename = f"{prefix}_{timestamp}_{index}_{digest}"

        full_path = os.path.join(self.out_dir, f"{filename}.{actual_format}")
        self._save_atomic(full_path, asset.data)

        width = 0
        height = 0
        has_alpha = False
        thumb_path = ""
        thumbnail_image: Optional[MCPImage] = None

        if actual_format == "svg":
            mime_type = "image/svg+xml"
        else:
            mime_type = f"image/{actual_format}"
            try:
                with PILImage.open(BytesIO(asset.data)) as img:
                    width, height = img.size
                    has_alpha = img.mode in ("RGBA", "LA") or "transparency" in img.info
            except Exception as e:
                self.logger.warning(f"Fallback dimension read for {full_path}: {e}")
                with PILImage.open(full_path) as img:
                    width, height = img.size
                    has_alpha = img.mode in ("RGBA", "LA")

            thumb_path = os.path.join(self.out_dir, f"{filename}_thumb.jpeg")
            create_thumbnail(full_path, thumb_path, size=THUMBNAIL_SIZE)
            with open(thumb_path, "rb") as f:
                thumbnail_image = MCPImage(data=f.read(), format="jpeg")

        file_id: Optional[str] = None
        file_uri: Optional[str] = None
        if upload_to_files_api and actual_format != "svg":
            try:
                file_id, file_uri = self.files_api.upload_and_track(
                    full_path, display_name=f"{operation_type}: {prompt[:30]}"
                )
            except Exception as e:
                self.logger.warning(f"Failed to upload to Files API: {e}")

        asset_id = self.db_service.generate_asset_id()
        meta_payload: Dict[str, Any] = {
            "type": operation_type,
            "prompt": prompt,
            "model": model,
            "has_alpha": has_alpha,
            "synthid_watermark": actual_format != "svg",
            "c2pa_credentials": model == MODEL_NANO_BANANA_3 and actual_format != "svg",
            **(extra_metadata or {}),
        }

        record_id = self.db_service.upsert_image(
            path=full_path,
            thumb_path=thumb_path,
            mime_type=mime_type,
            width=width,
            height=height,
            size_bytes=len(asset.data),
            file_id=file_id,
            file_uri=file_uri,
            parent_file_id=parent_file_id,
            metadata=meta_payload,
            asset_id=asset_id,
            interaction_id=interaction_id,
        )

        metadata = {
            **meta_payload,
            "asset_id": asset_id,
            "database_id": record_id,
            "filename": os.path.basename(full_path),
            "full_path": full_path,
            "thumb_path": thumb_path or None,
            "mime_type": mime_type,
            "width": width,
            "height": height,
            "size_bytes": len(asset.data),
            "interaction_id": interaction_id,
            "files_api": {"name": file_id, "uri": file_uri} if file_id else None,
        }
        return thumbnail_image, metadata

    # ------------------------------------------------------------------
    # Core generation
    # ------------------------------------------------------------------

    def generate_images(
        self,
        prompt: str,
        n: int = 1,
        negative_prompt: Optional[str] = None,
        system_instruction: Optional[str] = None,
        input_images: Optional[List[Tuple[str, str]]] = None,
        reference_file_ids: Optional[List[str]] = None,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        background: Optional[str] = None,
        brand_colors: Optional[List[str]] = None,
        use_grounding: bool = False,
        model: Optional[str] = None,
        thinking_level: Optional[str] = None,
        output_name: Optional[str] = None,
    ) -> Tuple[List[MCPImage], List[Dict[str, Any]]]:
        """Generate images using Gemini Nano Banana 3 (default) or legacy Gemini image models."""
        resolved_model = model or self.config.model_name
        self.logger.info(
            f"Starting image generation: model={resolved_model}, n={n}, prompt='{prompt[:50]}...'"
        )

        contents: List[Any] = []
        if system_instruction:
            contents.append(system_instruction)

        full_prompt = prompt
        if brand_colors:
            full_prompt += f"\n\nBrand color palette (use exact HEX colors): {', '.join(brand_colors)}"
        if negative_prompt:
            full_prompt += f"\n\nConstraints (avoid): {negative_prompt}"
        contents.append(full_prompt)

        if input_images:
            images_b64, mime_types = zip(*input_images, strict=False)
            image_parts = self.gemini_client.create_image_parts(
                list(images_b64), list(mime_types)
            )
            contents = image_parts + contents

        if reference_file_ids:
            from google.genai import types as gx

            for file_id in reference_file_ids:
                try:
                    file_meta = self.gemini_client.get_file_metadata(file_id)
                    if getattr(file_meta, "uri", None):
                        file_part = gx.Part.from_uri(
                            file_uri=file_meta.uri,
                            mime_type=getattr(file_meta, "mime_type", None) or "image/png",
                        )
                        contents.insert(0, file_part)
                except Exception as e:
                    self.logger.error(f"Failed to add reference file {file_id}: {e}")

        all_thumbnails: List[MCPImage] = []
        all_metadata: List[Dict[str, Any]] = []

        for i in range(n):
            try:
                response = self.gemini_client.generate_content(
                    contents,
                    aspect_ratio=aspect_ratio,
                    resolution=resolution,
                    background=background,
                    use_grounding=use_grounding,
                    model=resolved_model,
                    thinking_level=thinking_level,
                )
                assets = self.gemini_client.extract_outputs(response)
                for j, asset in enumerate(assets):
                    if asset.is_svg:
                        continue
                    idx = (i * max(len(assets), 1)) + j + 1
                    thumb, meta = self._save_and_record_asset(
                        asset,
                        prefix="gen",
                        index=idx,
                        prompt=prompt,
                        operation_type="generation",
                        model=resolved_model,
                        output_name=output_name,
                        extra_metadata={
                            "response_index": i + 1,
                            "image_index": j + 1,
                            "negative_prompt": negative_prompt,
                            "system_instruction": system_instruction,
                            "background": background,
                            "aspect_ratio": aspect_ratio,
                            "resolution": resolution,
                        },
                    )
                    if thumb is not None:
                        all_thumbnails.append(thumb)
                    all_metadata.append(meta)
            except Exception as e:
                self.logger.error(f"Failed to generate image {i + 1}: {e}")
                continue

        return all_thumbnails, all_metadata

    # ------------------------------------------------------------------
    # Unified Editing (natural language, hard mask, multi-turn stateful)
    # ------------------------------------------------------------------

    def edit_image(
        self,
        instruction: str,
        *,
        base_image_bytes: Optional[bytes] = None,
        base_mime_type: str = "image/png",
        mask_image_bytes: Optional[bytes] = None,
        mask_mime_type: str = "image/png",
        previous_interaction_id: Optional[str] = None,
        parent_file_id: Optional[str] = None,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        background: Optional[str] = None,
        thinking_level: Optional[str] = None,
        use_grounding: bool = False,
        model: Optional[str] = None,
        output_name: Optional[str] = None,
    ) -> Tuple[List[MCPImage], List[Dict[str, Any]]]:
        """Edit an image via natural-language prompt, binary mask, or stateful interaction ID."""
        resolved_model = model or self.config.model_name

        # Stateful multi-turn editing via Interactions API
        if previous_interaction_id:
            input_images: List[Dict[str, Any]] = []
            if base_image_bytes and mask_image_bytes:
                input_images = [
                    {
                        "data": base_image_bytes,
                        "mime_type": base_mime_type,
                        "reference_type": "base_image",
                    },
                    {
                        "data": mask_image_bytes,
                        "mime_type": mask_mime_type,
                        "reference_type": "mask",
                    },
                ]
            elif base_image_bytes:
                input_images = [{"data": base_image_bytes, "mime_type": base_mime_type}]

            assets, new_interaction_id, _ = self.gemini_client.interact_image(
                prompt=instruction,
                input_images=input_images or None,
                previous_interaction_id=previous_interaction_id,
                aspect_ratio=None if mask_image_bytes else aspect_ratio,
                resolution=None if mask_image_bytes else resolution,
                background=background,
                thinking_level=thinking_level,
                model=resolved_model,
            )
            return self._persist_edit_assets(
                assets=assets,
                instruction=instruction,
                model=resolved_model,
                parent_file_id=parent_file_id,
                interaction_id=new_interaction_id,
                output_name=output_name,
                has_mask=bool(mask_image_bytes),
            )

        if not base_image_bytes:
            raise ValueError("base_image_bytes is required when previous_interaction_id is not set")

        validate_image_format(base_mime_type)

        # Hard mask-based edit uses ImageMetadata(BASE_IMAGE / MASK) and pins dimensions to base image
        if mask_image_bytes:
            validate_image_format(mask_mime_type)
            parts = self.gemini_client.create_masked_edit_parts(
                base_image_bytes=base_image_bytes,
                base_mime_type=base_mime_type,
                mask_image_bytes=mask_image_bytes,
                mask_mime_type=mask_mime_type,
            )
            contents: List[Any] = [*parts, instruction]
            response = self.gemini_client.generate_content(
                contents,
                # Note: aspect_ratio/resolution are pinned to BASE_IMAGE during mask edits
                background=background,
                use_grounding=use_grounding,
                model=resolved_model,
                thinking_level=thinking_level,
            )
            assets = self.gemini_client.extract_outputs(response)
            return self._persist_edit_assets(
                assets=assets,
                instruction=instruction,
                model=resolved_model,
                parent_file_id=parent_file_id,
                interaction_id=None,
                output_name=output_name,
                has_mask=True,
            )

        # Standard single-turn edit — prefer Interactions API when available on NB3 so caller gets interaction_id for follow-ups
        if resolved_model == MODEL_NANO_BANANA_3 and not use_grounding:
            assets, new_interaction_id, _ = self.gemini_client.interact_image(
                prompt=instruction,
                input_images=[{"data": base_image_bytes, "mime_type": base_mime_type}],
                aspect_ratio=aspect_ratio,
                resolution=resolution,
                background=background,
                thinking_level=thinking_level,
                model=resolved_model,
            )
            if assets:
                return self._persist_edit_assets(
                    assets=assets,
                    instruction=instruction,
                    model=resolved_model,
                    parent_file_id=parent_file_id,
                    interaction_id=new_interaction_id,
                    output_name=output_name,
                    has_mask=False,
                )

        b64 = base64.b64encode(base_image_bytes).decode("utf-8")
        image_parts = self.gemini_client.create_image_parts([b64], [base_mime_type])
        response = self.gemini_client.generate_content(
            [*image_parts, instruction],
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            background=background,
            use_grounding=use_grounding,
            model=resolved_model,
            thinking_level=thinking_level,
        )
        assets = self.gemini_client.extract_outputs(response)
        return self._persist_edit_assets(
            assets=assets,
            instruction=instruction,
            model=resolved_model,
            parent_file_id=parent_file_id,
            interaction_id=None,
            output_name=output_name,
            has_mask=False,
        )

    def _persist_edit_assets(
        self,
        *,
        assets: List[ExtractedAsset],
        instruction: str,
        model: str,
        parent_file_id: Optional[str],
        interaction_id: Optional[str],
        output_name: Optional[str],
        has_mask: bool,
    ) -> Tuple[List[MCPImage], List[Dict[str, Any]]]:
        raster_assets = [a for a in assets if not a.is_svg]
        if not raster_assets:
            raise ValueError("No edited images returned from Gemini API")

        thumbnails: List[MCPImage] = []
        metadata_list: List[Dict[str, Any]] = []
        for idx, asset in enumerate(raster_assets, 1):
            thumb, meta = self._save_and_record_asset(
                asset,
                prefix="edit",
                index=idx,
                prompt=instruction,
                operation_type="edit",
                model=model,
                output_name=output_name,
                parent_file_id=parent_file_id,
                interaction_id=interaction_id,
                extra_metadata={
                    "instruction": instruction,
                    "edit_index": idx,
                    "parent_file_id": parent_file_id,
                    "masked_edit": has_mask,
                },
            )
            if thumb is not None:
                thumbnails.append(thumb)
            metadata_list.append(meta)
        return thumbnails, metadata_list

    # Backward-compatible edit wrappers used by existing callers
    def edit_image_by_file_id(
        self,
        file_id: str,
        edit_prompt: str,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        background: Optional[str] = None,
        use_grounding: bool = False,
        model: Optional[str] = None,
        thinking_level: Optional[str] = None,
        output_name: Optional[str] = None,
    ) -> Tuple[List[MCPImage], List[Dict[str, Any]]]:
        resolved_model = model or self.config.model_name
        file_data_part = self.files_api.create_file_data_part(file_id)
        response = self.gemini_client.generate_content(
            [file_data_part, edit_prompt],
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            background=background,
            use_grounding=use_grounding,
            model=resolved_model,
            thinking_level=thinking_level,
        )
        assets = self.gemini_client.extract_outputs(response)
        return self._persist_edit_assets(
            assets=assets,
            instruction=edit_prompt,
            model=resolved_model,
            parent_file_id=file_id,
            interaction_id=None,
            output_name=output_name,
            has_mask=False,
        )

    def edit_image_by_path(
        self,
        instruction: str,
        file_path: str,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        background: Optional[str] = None,
        use_grounding: bool = False,
        model: Optional[str] = None,
        thinking_level: Optional[str] = None,
        output_name: Optional[str] = None,
    ) -> Tuple[List[MCPImage], List[Dict[str, Any]]]:
        if not os.path.exists(file_path):
            raise ValueError(f"Image file not found: {file_path}")
        with open(file_path, "rb") as f:
            image_bytes = f.read()
        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type or not mime_type.startswith("image/"):
            mime_type = "image/png"
        return self.edit_image(
            instruction=instruction,
            base_image_bytes=image_bytes,
            base_mime_type=mime_type,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            background=background,
            use_grounding=use_grounding,
            model=model,
            thinking_level=thinking_level,
            output_name=output_name,
        )

    # ------------------------------------------------------------------
    # Nano Banana 3 Production Workflows
    # ------------------------------------------------------------------

    def decompose_layers(
        self,
        prompt: Optional[str] = None,
        *,
        image_bytes: Optional[bytes] = None,
        mime_type: str = "image/png",
        layer_count: int = 4,
        aspect_ratio: Optional[str] = None,
        resolution: str = "2K",
        thinking_level: str = "high",
        output_name: Optional[str] = None,
    ) -> Tuple[List[MCPImage], List[Dict[str, Any]], Optional[str]]:
        """Decompose a scene or image into background plate + transparent RGBA foreground layers."""
        target_desc = prompt or "Decompose the provided image"
        full_prompt = (
            f"{target_desc}. Perform layer decomposition into {layer_count} full-canvas raster layers "
            "(between 3 and 6 layers): Layer 0 must be a clean, completely inpainted background plate "
            "with foreground subjects removed; subsequent layers must be pixel-registered transparent "
            "RGBA PNG foreground elements ordered back-to-front."
        )

        input_imgs = [{"data": image_bytes, "mime_type": mime_type}] if image_bytes else None
        assets, interaction_id, _ = self.gemini_client.interact_image(
            prompt=full_prompt,
            input_images=input_imgs,
            aspect_ratio=None if image_bytes else aspect_ratio,
            resolution=resolution,
            background="transparent",
            thinking_level=thinking_level,
            model=MODEL_NANO_BANANA_3,
        )

        raster_assets = [a for a in assets if not a.is_svg]
        if not raster_assets:
            raise ValueError("Layer decomposition returned no image layers")

        thumbnails: List[MCPImage] = []
        metadata_list: List[Dict[str, Any]] = []
        for idx, asset in enumerate(raster_assets):
            role = "background_plate" if idx == 0 else f"foreground_layer_{idx}"
            thumb, meta = self._save_and_record_asset(
                asset,
                prefix=f"layer{idx}",
                index=idx + 1,
                prompt=full_prompt,
                operation_type="layer_decomposition",
                model=MODEL_NANO_BANANA_3,
                output_name=f"{output_name}-layer-{idx}" if output_name else None,
                interaction_id=interaction_id,
                extra_metadata={"layer_index": idx, "layer_role": role},
            )
            if thumb is not None:
                thumbnails.append(thumb)
            metadata_list.append(meta)

        return thumbnails, metadata_list, interaction_id

    def generate_svg(
        self,
        prompt: str,
        *,
        image_bytes: Optional[bytes] = None,
        mime_type: str = "image/png",
        aspect_ratio: Optional[str] = None,
        resolution: str = "2K",
        background: str = "auto",
        thinking_level: str = "medium",
        output_name: Optional[str] = None,
    ) -> Tuple[List[MCPImage], List[Dict[str, Any]], Optional[str]]:
        """Generate an editable layered SVG (image/svg+xml) with live <text>/<g> tags + PNG preview."""
        contents: List[Any] = []
        if image_bytes:
            b64 = base64.b64encode(image_bytes).decode("utf-8")
            contents.extend(self.gemini_client.create_image_parts([b64], [mime_type]))
        contents.append(prompt)

        response = self.gemini_client.generate_content(
            contents=contents,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            background=background,
            task="SVG_LAYERING",
            model=MODEL_NANO_BANANA_3,
            thinking_level=thinking_level,
        )
        assets = self.gemini_client.extract_outputs(response)
        text_output = self.gemini_client.extract_text(response)

        # Fallback: extract inline <svg> markup from text if model returned SVG inside text part
        svg_content: Optional[str] = None
        for asset in assets:
            if asset.is_svg:
                svg_content = asset.data.decode("utf-8", errors="replace")
                break
        if svg_content is None and "<svg" in text_output:
            start = text_output.find("<svg")
            end = text_output.rfind("</svg>")
            if start != -1 and end != -1:
                svg_content = text_output[start : end + 6]
                assets.append(ExtractedAsset(data=svg_content.encode("utf-8"), mime_type="image/svg+xml"))

        if not assets:
            raise ValueError("SVG layering returned neither SVG markup nor preview image")

        thumbnails: List[MCPImage] = []
        metadata_list: List[Dict[str, Any]] = []
        for idx, asset in enumerate(assets, 1):
            thumb, meta = self._save_and_record_asset(
                asset,
                prefix="svg",
                index=idx,
                prompt=prompt,
                operation_type="svg_layering",
                model=MODEL_NANO_BANANA_3,
                output_name=output_name,
                extra_metadata={"task": "SVG_LAYERING", "is_svg": asset.is_svg},
            )
            if thumb is not None:
                thumbnails.append(thumb)
            metadata_list.append(meta)

        return thumbnails, metadata_list, svg_content

    def segment_object(
        self,
        image_bytes: bytes,
        mime_type: str,
        target: str,
        *,
        markup_bytes: Optional[bytes] = None,
        markup_mime_type: str = "image/png",
        resolution: str = "2K",
        thinking_level: str = "medium",
        output_name: Optional[str] = None,
    ) -> Tuple[List[MCPImage], List[Dict[str, Any]]]:
        """Segment and isolate target object(s) onto a transparent RGBA PNG background."""
        prompt = (
            f"Perform precise object segmentation on the input image to isolate: {target}. "
            "Output clean cutout(s) on a transparent alpha background with crisp edges."
        )
        input_imgs: List[Dict[str, Any]] = [{"data": image_bytes, "mime_type": mime_type}]
        if markup_bytes:
            input_imgs.append({"data": markup_bytes, "mime_type": markup_mime_type})
            prompt += " Use the second visual-markup image to target the marked region."

        assets, interaction_id, _ = self.gemini_client.interact_image(
            prompt=prompt,
            input_images=input_imgs,
            resolution=resolution,
            background="transparent",
            thinking_level=thinking_level,
            model=MODEL_NANO_BANANA_3,
        )
        raster_assets = [a for a in assets if not a.is_svg]
        if not raster_assets:
            raise ValueError("Object segmentation returned no cutout images")

        thumbnails: List[MCPImage] = []
        metadata_list: List[Dict[str, Any]] = []
        for idx, asset in enumerate(raster_assets, 1):
            thumb, meta = self._save_and_record_asset(
                asset,
                prefix="cutout",
                index=idx,
                prompt=prompt,
                operation_type="object_segmentation",
                model=MODEL_NANO_BANANA_3,
                output_name=output_name,
                interaction_id=interaction_id,
                extra_metadata={"target": target, "background": "transparent"},
            )
            if thumb is not None:
                thumbnails.append(thumb)
            metadata_list.append(meta)
        return thumbnails, metadata_list

    def upscale_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        *,
        target_resolution: str = "4K",
        instruction: Optional[str] = None,
        output_name: Optional[str] = None,
    ) -> Tuple[List[MCPImage], List[Dict[str, Any]]]:
        """Upscale an image to 2K, 4K, or 8K while preserving composition and aspect ratio."""
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        parts = self.gemini_client.create_image_parts([b64], [mime_type])
        prompt = instruction or (
            f"Upscale this image to {target_resolution} resolution, enhancing fine details "
            "and sharpness while strictly preserving the exact composition, colors, and aspect ratio."
        )
        # Note: Do not pass aspect_ratio on UPSCALE — NB3 inherits from input image
        response = self.gemini_client.generate_content(
            contents=[*parts, prompt],
            resolution=target_resolution,
            task="UPSCALE",
            model=MODEL_NANO_BANANA_3,
        )
        assets = [a for a in self.gemini_client.extract_outputs(response) if not a.is_svg]
        if not assets:
            raise ValueError("Upscale operation returned no output image")

        thumbnails: List[MCPImage] = []
        metadata_list: List[Dict[str, Any]] = []
        for idx, asset in enumerate(assets, 1):
            thumb, meta = self._save_and_record_asset(
                asset,
                prefix=f"upscale_{target_resolution.lower()}",
                index=idx,
                prompt=prompt,
                operation_type="upscale",
                model=MODEL_NANO_BANANA_3,
                output_name=output_name,
                extra_metadata={"task": "UPSCALE", "target_resolution": target_resolution},
            )
            if thumb is not None:
                thumbnails.append(thumb)
            metadata_list.append(meta)
        return thumbnails, metadata_list

    def dense_perception(
        self,
        image_bytes: bytes,
        mime_type: str,
        perception_type: str = "metric_depth",
        *,
        focus_prompt: Optional[str] = None,
        resolution: str = "2K",
        output_name: Optional[str] = None,
    ) -> Tuple[List[MCPImage], List[Dict[str, Any]]]:
        """Generate pixel-aligned dense perception maps (depth, 3D surface normals, or instance segmentation)."""
        type_prompts = {
            "metric_depth": "Generate a pixel-aligned steerable monocular metric depth map for this scene.",
            "surface_normals": "Generate a pixel-aligned camera-space 3D surface normal RGB map for this scene.",
            "instance_segmentation": "Generate a pixel-aligned dense instance segmentation RGB map separating every object instance.",
        }
        prompt = type_prompts.get(perception_type, type_prompts["metric_depth"])
        if focus_prompt:
            prompt += f" Focus specifically on: {focus_prompt}"

        assets, interaction_id, _ = self.gemini_client.interact_image(
            prompt=prompt,
            input_images=[{"data": image_bytes, "mime_type": mime_type}],
            resolution=resolution,
            background="opaque",
            thinking_level="high",
            model=MODEL_NANO_BANANA_3,
        )
        raster_assets = [a for a in assets if not a.is_svg]
        if not raster_assets:
            raise ValueError(f"Dense perception ({perception_type}) returned no map image")

        thumbnails: List[MCPImage] = []
        metadata_list: List[Dict[str, Any]] = []
        for idx, asset in enumerate(raster_assets, 1):
            thumb, meta = self._save_and_record_asset(
                asset,
                prefix=f"dense_{perception_type}",
                index=idx,
                prompt=prompt,
                operation_type="dense_perception",
                model=MODEL_NANO_BANANA_3,
                output_name=output_name,
                interaction_id=interaction_id,
                extra_metadata={"perception_type": perception_type},
            )
            if thumb is not None:
                thumbnails.append(thumb)
            metadata_list.append(meta)
        return thumbnails, metadata_list
