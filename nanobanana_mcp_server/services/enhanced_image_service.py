"""Image generation, editing, and Nano Banana 3 workflows over the Interactions API.

One model (gemini-nano-banana-3) does everything:
- Generation with optional reference images, transparent RGBA output, grounding, thinking levels
- Editing: natural language, hard binary masks, and multi-turn (previous_interaction_id)
- Layer decomposition, layered SVG, object segmentation, upscaling to 8K, dense perception
- Optional image catalog: outputs are saved into the catalog and get a catalog id
"""

from __future__ import annotations

from datetime import datetime
import hashlib
from io import BytesIO
import logging
import os
from typing import Any, Dict, List, Optional, Tuple

from fastmcp.utilities.types import Image as MCPImage
from PIL import Image as PILImage

from ..config.constants import ASPECT_RATIOS, TEMP_FILE_SUFFIX, THUMBNAIL_SIZE
from ..config.settings import GeminiConfig
from ..utils import pixel_ops
from ..utils.image_utils import validate_image_format
from .catalog_client import CatalogClient
from .files_api_service import FilesAPIService
from .gemini_client import ExtractedAsset, GeminiClient
from .image_database_service import ImageDatabaseService
from .job_service import current_tool

Thumbs = List[MCPImage]
Metas = List[Dict[str, Any]]


def nearest_aspect_ratio(width: int, height: int) -> Optional[str]:
    """Closest supported aspect ratio string for an image size."""
    if not width or not height:
        return None
    target = width / height

    def ratio(label: str) -> float:
        w, h = label.split(":")
        return int(w) / int(h)

    return min(ASPECT_RATIOS, key=lambda label: abs(ratio(label) - target))


class EnhancedImageService:
    """High-level image generation, editing, decomposition, vector, and perception service."""

    def __init__(
        self,
        gemini_client: GeminiClient,
        files_api_service: FilesAPIService,
        db_service: ImageDatabaseService,
        config: GeminiConfig,
        out_dir: Optional[str] = None,
        catalog: Optional[CatalogClient] = None,
    ):
        self.gemini_client = gemini_client
        self.files_api = files_api_service
        self.db_service = db_service
        self.config = config
        self.out_dir = out_dir or "output"
        self.catalog = catalog
        self.logger = logging.getLogger(__name__)
        os.makedirs(self.out_dir, exist_ok=True)

    @property
    def model(self) -> str:
        return self.config.model_name

    # ------------------------------------------------------------------
    # Persistence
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

    def _reserve_name(self, filename: str, extension: str) -> Tuple[str, str]:
        """Claim an unused name, so a reused output_name never overwrites an earlier image."""
        candidate, number = filename, 1
        while True:
            path = os.path.join(self.out_dir, f"{candidate}.{extension}")
            try:
                with open(path, "xb"):
                    return candidate, path
            except FileExistsError:
                number += 1
                candidate = f"{filename}-{number}"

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
        output_name: Optional[str] = None,
        parent_file_id: Optional[str] = None,
        interaction_id: Optional[str] = None,
        extra_metadata: Optional[Dict[str, Any]] = None,
        reference_paths: Optional[List[str]] = None,
        save_to_catalog: bool = True,
        tags: Optional[List[str]] = None,
        subject: Optional[str] = None,
    ) -> Tuple[Optional[MCPImage], Dict[str, Any]]:
        """Save an image or SVG, make a thumbnail, record it in the DB, and save it to the catalog."""
        actual_format = self._detect_image_format(asset.data, asset.mime_type)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        digest = hashlib.md5(asset.data).hexdigest()[:8]

        if output_name:
            filename = self._sanitize_output_name(output_name, index)
        else:
            filename = f"{prefix}_{timestamp}_{index}_{digest}"

        os.makedirs(self.out_dir, exist_ok=True)
        filename, full_path = self._reserve_name(filename, actual_format)
        self._save_atomic(full_path, asset.data)

        width = 0
        height = 0
        has_alpha = False
        transparent_percent = 0.0
        thumb_path = ""
        thumbnail_image: Optional[MCPImage] = None

        if actual_format == "svg":
            mime_type = "image/svg+xml"
        else:
            mime_type = f"image/{actual_format}"
            with PILImage.open(BytesIO(asset.data)) as img:
                width, height = img.size
                has_alpha = pixel_ops.has_alpha(img)
                transparent_percent = pixel_ops.transparent_percent(img)

            thumb_path = os.path.join(self.out_dir, f"{filename}_thumb.jpeg")
            preview = pixel_ops.preview_jpeg(asset.data, THUMBNAIL_SIZE)
            with open(thumb_path, "wb") as f:
                f.write(preview)
            thumbnail_image = MCPImage(data=preview, format="jpeg")

        asset_id = self.db_service.generate_asset_id()
        meta_payload: Dict[str, Any] = {
            "type": operation_type,
            "prompt": prompt,
            "model": self.model,
            "has_alpha": has_alpha,
            "transparent_percent": transparent_percent,
            "source_tool": current_tool(),
            "tags": tags or [],
            "subject": subject,
            "synthid_watermark": actual_format != "svg",
            **(extra_metadata or {}),
        }

        record_id = self.db_service.upsert_image(
            path=full_path,
            thumb_path=thumb_path,
            mime_type=mime_type,
            width=width,
            height=height,
            size_bytes=len(asset.data),
            parent_file_id=parent_file_id,
            metadata=meta_payload,
            asset_id=asset_id,
            interaction_id=interaction_id,
        )

        metadata: Dict[str, Any] = {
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
        }

        # Save raster outputs into the image catalog (when configured).
        if (
            save_to_catalog
            and self.catalog is not None
            and self.catalog.enabled
            and actual_format != "svg"
        ):
            catalog_id = self.catalog.save_output(
                full_path,
                prompt=prompt,
                model=self.model,
                reference_images=reference_paths,
                tags=(tags or []) + ([f"tool:{current_tool()}"] if current_tool() else []),
                subject=subject,
            )
            if catalog_id:
                metadata["catalog_id"] = catalog_id
                self.db_service.set_metadata(asset_id, catalog_id=catalog_id)
                link = self.catalog.download_link(catalog_id)
                if link:
                    metadata["catalog_download_url"] = link

        return thumbnail_image, metadata

    def _persist_assets(
        self,
        assets: List[ExtractedAsset],
        *,
        prefix: str,
        prompt: str,
        operation_type: str,
        empty_error: str,
        output_name: Optional[str] = None,
        interaction_id: Optional[str] = None,
        parent_file_id: Optional[str] = None,
        extra_metadata: Optional[Dict[str, Any]] = None,
        reference_paths: Optional[List[str]] = None,
        include_svg: bool = False,
        tags: Optional[List[str]] = None,
        subject: Optional[str] = None,
    ) -> Tuple[Thumbs, Metas]:
        kept = [a for a in assets if include_svg or not a.is_svg]
        if not kept:
            raise ValueError(empty_error)
        thumbs: Thumbs = []
        metas: Metas = []
        for idx, asset in enumerate(kept, 1):
            thumb, meta = self._save_and_record_asset(
                asset,
                prefix=prefix,
                index=idx,
                prompt=prompt,
                operation_type=operation_type,
                output_name=output_name,
                parent_file_id=parent_file_id,
                interaction_id=interaction_id,
                extra_metadata={**(extra_metadata or {}), "output_index": idx},
                reference_paths=reference_paths,
                tags=tags,
                subject=subject,
            )
            if thumb is not None:
                thumbs.append(thumb)
            metas.append(meta)
        return thumbs, metas

    def import_image(
        self,
        data: bytes,
        mime_type: str,
        *,
        catalog_id: str,
        filename: Optional[str] = None,
    ) -> Tuple[Thumbs, Metas]:
        """Store an image fetched from the catalog locally so it has an asset_id and a thumbnail."""
        thumb, meta = self._save_and_record_asset(
            ExtractedAsset(data=data, mime_type=mime_type),
            prefix=f"catalog_{catalog_id}",
            index=1,
            prompt=f"Imported from catalog: {filename or catalog_id}",
            operation_type="catalog_import",
            extra_metadata={"catalog_id": catalog_id, "source": f"catalog:{catalog_id}"},
            save_to_catalog=False,
        )
        return ([thumb] if thumb is not None else []), [meta]

    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------

    def generate_images(
        self,
        prompt: str,
        n: int = 1,
        negative_prompt: Optional[str] = None,
        system_instruction: Optional[str] = None,
        input_images: Optional[List[Tuple[bytes, str]]] = None,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        background: Optional[str] = None,
        brand_colors: Optional[List[str]] = None,
        use_grounding: bool = False,
        thinking_level: Optional[str] = None,
        output_name: Optional[str] = None,
        reference_paths: Optional[List[str]] = None,
        extra_inputs: Optional[List[Dict[str, Any]]] = None,
        tags: Optional[List[str]] = None,
        subject: Optional[str] = None,
    ) -> Tuple[Thumbs, Metas]:
        """Generate n images, optionally conditioned on reference images (bytes, mime_type)."""
        self.logger.info(f"Generating {n} image(s) with {self.model}: '{prompt[:50]}...'")

        full_prompt = f"{system_instruction}\n\n{prompt}" if system_instruction else prompt
        if brand_colors:
            full_prompt += f"\n\nBrand color palette (use exact HEX colors): {', '.join(brand_colors)}"
        if negative_prompt:
            full_prompt += f"\n\nConstraints (avoid): {negative_prompt}"

        images = [{"data": data, "mime_type": mime} for data, mime in input_images or []]

        all_thumbs: Thumbs = []
        all_metas: Metas = []
        last_error: Optional[Exception] = None
        for i in range(n):
            try:
                result = self.gemini_client.interact(
                    full_prompt,
                    input_images=images or None,
                    aspect_ratio=aspect_ratio,
                    resolution=resolution,
                    background=background,
                    use_grounding=use_grounding,
                    thinking_level=thinking_level,
                    extra_inputs=extra_inputs,
                )
                thumbs, metas = self._persist_assets(
                    result.assets,
                    prefix="gen",
                    prompt=prompt,
                    operation_type="generation",
                    empty_error="Gemini returned no image",
                    output_name=output_name if n == 1 else (f"{output_name}-{i + 1}" if output_name else None),
                    interaction_id=result.interaction_id,
                    extra_metadata={
                        "response_index": i + 1,
                        "negative_prompt": negative_prompt,
                        "background": background,
                        "aspect_ratio": aspect_ratio,
                        "resolution": resolution,
                    },
                    reference_paths=reference_paths,
                    tags=tags,
                    subject=subject,
                )
                all_thumbs.extend(thumbs)
                all_metas.extend(metas)
            except Exception as e:
                last_error = e
                self.logger.error(f"Failed to generate image {i + 1}: {e}")
        if not all_metas and last_error is not None:
            raise last_error
        return all_thumbs, all_metas

    # ------------------------------------------------------------------
    # Editing (natural language, hard mask, multi-turn)
    # ------------------------------------------------------------------

    def _source_size(
        self, base_image_bytes: Optional[bytes], previous_interaction_id: Optional[str]
    ) -> Optional[Tuple[int, int]]:
        if base_image_bytes:
            return pixel_ops.image_size(base_image_bytes)
        record = self.db_service.get_by_interaction_id(previous_interaction_id)
        return (record.width, record.height) if record and record.width else None

    def edit_image(
        self,
        instruction: str,
        *,
        base_image_bytes: Optional[bytes] = None,
        base_mime_type: str = "image/png",
        mask_image_bytes: Optional[bytes] = None,
        mask_mime_type: str = "image/png",
        markup_bytes: Optional[bytes] = None,
        markup_mime_type: str = "image/png",
        previous_interaction_id: Optional[str] = None,
        parent_file_id: Optional[str] = None,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        background: Optional[str] = None,
        thinking_level: Optional[str] = None,
        use_grounding: bool = False,
        output_name: Optional[str] = None,
        reference_paths: Optional[List[str]] = None,
        source_label: Optional[str] = None,
        tags: Optional[List[str]] = None,
        subject: Optional[str] = None,
    ) -> Tuple[Thumbs, Metas]:
        """Edit an image from a base image (optionally with a hard mask) or a previous interaction.

        Without resolution or aspect_ratio the output matches the source's size.
        """
        if not base_image_bytes and not previous_interaction_id:
            raise ValueError("Provide a base image or a previous_interaction_id to edit")
        if mask_image_bytes and not base_image_bytes:
            raise ValueError("A mask edit needs the base image as well as the mask")

        source_size = self._source_size(base_image_bytes, previous_interaction_id)
        keep_size = bool(source_size) and not resolution and not aspect_ratio
        if source_size:
            resolution = resolution or pixel_ops.resolution_for(*source_size)
            if keep_size:
                aspect_ratio = nearest_aspect_ratio(*source_size)

        input_images: List[Dict[str, Any]] = []
        if base_image_bytes:
            validate_image_format(base_mime_type)
            entry: Dict[str, Any] = {"data": base_image_bytes, "mime_type": base_mime_type}
            if mask_image_bytes:
                entry["reference_type"] = "base_image"
            input_images.append(entry)
        if mask_image_bytes:
            validate_image_format(mask_mime_type)
            input_images.append(
                {"data": mask_image_bytes, "mime_type": mask_mime_type, "reference_type": "mask"}
            )
        prompt = instruction
        if markup_bytes:
            validate_image_format(markup_mime_type)
            input_images.append({"data": markup_bytes, "mime_type": markup_mime_type})
            prompt += (
                "\n\nThe last image is an annotated copy marking where to make the change "
                "(circles, arrows, callouts). Follow it, and do not draw the annotations."
            )

        result = self.gemini_client.interact(
            prompt,
            input_images=input_images or None,
            previous_interaction_id=previous_interaction_id,
            # With a mask, the output size is pinned to the base image.
            aspect_ratio=None if mask_image_bytes else aspect_ratio,
            resolution=resolution,
            background=background,
            thinking_level=thinking_level,
            use_grounding=use_grounding and not mask_image_bytes,
        )

        assets = [a for a in result.assets if not a.is_svg]
        if mask_image_bytes:
            # The model does not promise to leave the rest alone, so paste its work through the mask.
            assets = [
                ExtractedAsset(
                    pixel_ops.composite_masked(base_image_bytes, a.data, mask_image_bytes),
                    "image/png",
                )
                for a in assets
            ]
        elif keep_size:
            for i, a in enumerate(assets):
                if pixel_ops.image_size(a.data) != source_size:
                    resized = pixel_ops.resize_if_same_shape(a.data, source_size)
                    if resized:
                        assets[i] = ExtractedAsset(resized, "image/png")

        thumbs, metas = self._persist_assets(
            assets,
            prefix="edit",
            prompt=instruction,
            operation_type="edit",
            empty_error="No edited image was returned by the Gemini API",
            output_name=output_name,
            interaction_id=result.interaction_id,
            parent_file_id=parent_file_id,
            extra_metadata={
                "instruction": instruction,
                "masked_edit": bool(mask_image_bytes),
                "previous_interaction_id": previous_interaction_id,
                "source": source_label,
                "source_size": list(source_size) if source_size else None,
            },
            reference_paths=reference_paths,
            tags=tags,
            subject=subject,
        )
        return thumbs, metas

    def make_mask(
        self,
        image_bytes: bytes,
        mime_type: str,
        target: str,
        *,
        grow_px: int = 0,
        include_shadow: bool = False,
        inverse: bool = False,
    ) -> bytes:
        """Binary PNG at the source size: white = area to edit, black = keep."""
        size = pixel_ops.image_size(image_bytes)
        shadow = (
            "Include the shadows and reflections it casts."
            if include_shadow
            else "Exclude shadows and reflections."
        )
        result = self.gemini_client.interact(
            f"Create a segmentation mask for {target} in this image: that area solid pure white, "
            f"every other pixel solid pure black. {shadow} Pixel-aligned with the input, same "
            "framing, no gray, no outlines, no text.",
            input_images=[{"data": image_bytes, "mime_type": mime_type}],
            aspect_ratio=nearest_aspect_ratio(*size),
            resolution="1K",
            output_mime_type="image/png",
        )
        raster = [a for a in result.assets if not a.is_svg]
        if not raster:
            raise ValueError("The model returned no mask image")
        return pixel_ops.build_mask(raster[0].data, size, grow_px=grow_px, inverse=inverse)

    def save_mask(
        self, mask: bytes, *, target: str, output_name: Optional[str] = None
    ) -> Tuple[Thumbs, Metas]:
        """Keep a mask as an asset. Masks are working files, so they stay out of the catalog."""
        thumb, meta = self._save_and_record_asset(
            ExtractedAsset(mask, "image/png"),
            prefix="mask",
            index=1,
            prompt=f"Mask of {target}",
            operation_type="mask",
            output_name=output_name,
            extra_metadata={"target": target},
            save_to_catalog=False,
        )
        return ([thumb] if thumb is not None else []), [meta]

    # ------------------------------------------------------------------
    # Nano Banana 3 workflows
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
        layer_names: Optional[List[str]] = None,
    ) -> Tuple[Thumbs, Metas, Optional[str]]:
        """Split an image (or a described scene) into a background plate plus transparent layers."""
        target_desc = prompt or "Decompose the provided image"
        full_prompt = (
            f"{target_desc}. Decompose this into {layer_count} separate full-canvas registered layers, "
            "keeping every element at its exact original pixel coordinates and scale. "
            "Layer 0 is the clean, fully inpainted background with all foreground subjects and text "
            "removed. Each following layer isolates one foreground element on a transparent background."
        )
        if layer_names:
            full_prompt += " The foreground layers, in order, are: " + ", ".join(layer_names) + "."
        ratio = aspect_ratio
        if image_bytes:
            with PILImage.open(BytesIO(image_bytes)) as img:
                ratio = nearest_aspect_ratio(*img.size)
        result = self.gemini_client.interact(
            full_prompt,
            input_images=[{"data": image_bytes, "mime_type": mime_type}] if image_bytes else None,
            aspect_ratio=ratio,
            resolution=resolution,
            output_mime_type="image/png",
            thinking_level=thinking_level,
        )

        thumbs: Thumbs = []
        metas: Metas = []
        raster = [a for a in result.assets if not a.is_svg]
        if not raster:
            raise ValueError("Layer decomposition returned no image layers")
        for idx, asset in enumerate(raster):
            role = "background_plate" if idx == 0 else f"foreground_layer_{idx}"
            thumb, meta = self._save_and_record_asset(
                asset,
                prefix=f"layer{idx}",
                # A given name already carries the layer number.
                index=1 if output_name else idx + 1,
                prompt=full_prompt,
                operation_type="layer_decomposition",
                output_name=f"{output_name}-layer-{idx}" if output_name else None,
                interaction_id=result.interaction_id,
                extra_metadata={
                    "layer_index": idx,
                    "layer_role": role,
                    "layer_name": "background"
                    if idx == 0
                    else (layer_names[idx - 1] if layer_names and idx <= len(layer_names) else None),
                },
            )
            if thumb is not None:
                thumbs.append(thumb)
            metas.append(meta)
        return thumbs, metas, result.interaction_id

    def generate_svg(
        self,
        prompt: str,
        *,
        image_bytes: Optional[bytes] = None,
        mime_type: str = "image/png",
        aspect_ratio: Optional[str] = None,
        resolution: str = "2K",
        thinking_level: str = "medium",
        output_name: Optional[str] = None,
    ) -> Tuple[Thumbs, Metas, Optional[str]]:
        """Generate an editable layered SVG (live text and groups) plus a PNG preview."""
        result = self.gemini_client.interact(
            prompt,
            input_images=[{"data": image_bytes, "mime_type": mime_type}] if image_bytes else None,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            task="svg_layering",
            thinking_level=thinking_level,
        )
        assets = list(result.assets)
        svg_content: Optional[str] = None
        for asset in assets:
            if asset.is_svg:
                svg_content = asset.data.decode("utf-8", errors="replace")
                break
        if svg_content is None and "<svg" in result.text:
            start = result.text.find("<svg")
            end = result.text.rfind("</svg>")
            if start != -1 and end != -1:
                svg_content = result.text[start : end + 6]
                assets.append(ExtractedAsset(data=svg_content.encode("utf-8"), mime_type="image/svg+xml"))

        thumbs, metas = self._persist_assets(
            assets,
            prefix="svg",
            prompt=prompt,
            operation_type="svg_layering",
            empty_error="SVG layering returned neither SVG markup nor a preview image",
            output_name=output_name,
            interaction_id=result.interaction_id,
            extra_metadata={"task": "svg_layering"},
            include_svg=True,
        )
        return thumbs, metas, svg_content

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
    ) -> Tuple[Thumbs, Metas]:
        """Isolate target object(s) onto transparent RGBA PNG cutouts."""
        prompt = (
            f"Segment and extract only {target} onto a transparent background. "
            "Keep each object at its original canvas position, scale, lighting, and edge detail. "
            "Remove all other objects, shadows, and background."
        )
        images: List[Dict[str, Any]] = [{"data": image_bytes, "mime_type": mime_type}]
        if markup_bytes:
            images.append({"data": markup_bytes, "mime_type": markup_mime_type})
            prompt += " The second image marks the region to extract."
        result = self.gemini_client.interact(
            prompt,
            input_images=images,
            resolution=resolution,
            background="transparent",
            output_mime_type="image/png",
            thinking_level=thinking_level,
        )
        return self._persist_assets(
            result.assets,
            prefix="cutout",
            prompt=prompt,
            operation_type="object_segmentation",
            empty_error="Object segmentation returned no cutout images",
            output_name=output_name,
            interaction_id=result.interaction_id,
            extra_metadata={"target": target, "background": "transparent"},
        )

    def upscale_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        *,
        target_resolution: str = "4K",
        output_name: Optional[str] = None,
    ) -> Tuple[Thumbs, Metas]:
        """Upscale an image to 2K, 4K, or 8K, preserving composition and aspect ratio."""
        # Upscaling takes the image alone: no text prompt and no aspect_ratio.
        result = self.gemini_client.interact(
            None,
            input_images=[{"data": image_bytes, "mime_type": mime_type}],
            resolution=target_resolution,
            output_mime_type="image/png",
            task="upscale",
        )
        return self._persist_assets(
            result.assets,
            prefix=f"upscale_{target_resolution.lower()}",
            prompt=f"Upscale to {target_resolution}",
            operation_type="upscale",
            empty_error="Upscale returned no output image",
            output_name=output_name,
            interaction_id=result.interaction_id,
            extra_metadata={"task": "upscale", "target_resolution": target_resolution},
        )

    DENSE_PROMPTS = {
        "metric_depth": (
            "Produce a metric depth map of this image using a continuous rainbow gradient: black at "
            "0m, then dark red, red, orange, yellow, green, cyan, blue, violet, and white for the "
            "farthest distances. Pixel-aligned with the input, no text or labels."
        ),
        "surface_normals": (
            "Produce a camera-space 3D surface normal map of this image as an RGB image, where each "
            "pixel's color encodes the direction its surface faces. Pixel-aligned, no text or labels."
        ),
        "instance_segmentation": (
            "Segment every distinct object instance in this image in its own distinct solid color; "
            "all other pixels solid black. No gradients, no borders, just solid colors."
        ),
    }

    def dense_perception(
        self,
        image_bytes: bytes,
        mime_type: str,
        perception_type: str = "metric_depth",
        *,
        focus_prompt: Optional[str] = None,
        resolution: str = "2K",
        output_name: Optional[str] = None,
    ) -> Tuple[Thumbs, Metas]:
        """Pixel-aligned depth, surface-normal, or instance-segmentation maps."""
        prompt = self.DENSE_PROMPTS.get(perception_type, self.DENSE_PROMPTS["metric_depth"])
        if focus_prompt:
            prompt += f" Focus specifically on: {focus_prompt}"
        result = self.gemini_client.interact(
            prompt,
            input_images=[{"data": image_bytes, "mime_type": mime_type}],
            resolution=resolution,
            output_mime_type="image/png",
            thinking_level="high",
        )
        return self._persist_assets(
            result.assets,
            prefix=f"dense_{perception_type}",
            prompt=prompt,
            operation_type="dense_perception",
            empty_error=f"Dense perception ({perception_type}) returned no map image",
            output_name=output_name,
            interaction_id=result.interaction_id,
            extra_metadata={"perception_type": perception_type},
        )
