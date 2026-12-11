"""Specialized generation tools powered by Gemini Nano Banana 3."""

import json
import logging
import os
from typing import Annotated, List, Literal, Optional, Tuple

from fastmcp import Context, FastMCP
try:
    from fastmcp.tools import ToolResult
except ImportError:  # older fastmcp releases
    from fastmcp.tools.tool import ToolResult
from pydantic import Field

from ..config.constants import MODEL_NANO_BANANA_3
from ..core.exceptions import ValidationError
from .tool_helpers import (
    build_asset_tool_result,
    get_enhanced_service,
    maybe_catalog_external,
    resolve_input_source,
)

logger = logging.getLogger(__name__)


def _collect_reference_inputs(
    *,
    reference_name: Optional[str] = None,
    reference_names: Optional[str] = None,
    input_image_path_1: Optional[str] = None,
    input_image_path_2: Optional[str] = None,
    input_image_path_3: Optional[str] = None,
    image_url: Optional[str] = None,
    asset_id: Optional[str] = None,
) -> Tuple[Optional[List[Tuple[str, str]]], List[str]]:
    """Collect optional reference images from local paths, URLs, asset_ids, or named refs."""
    pairs: List[Tuple[str, str]] = []
    paths: List[str] = []

    if image_url or asset_id:
        resolved = resolve_input_source(image_url=image_url, asset_id=asset_id)
        if resolved:
            pairs.append((resolved.base64_data, resolved.mime_type))

    if reference_name:
        resolved = resolve_input_source(reference_name=reference_name)
        if resolved:
            pairs.append((resolved.base64_data, resolved.mime_type))
            if resolved.file_path:
                paths.append(resolved.file_path)

    if reference_names:
        try:
            names = json.loads(reference_names)
            if isinstance(names, list):
                for name in names:
                    if isinstance(name, str) and name.strip():
                        resolved = resolve_input_source(reference_name=name.strip())
                        if resolved:
                            pairs.append((resolved.base64_data, resolved.mime_type))
                            if resolved.file_path:
                                paths.append(resolved.file_path)
        except json.JSONDecodeError:
            logger.warning(f"Invalid reference_names JSON: {reference_names}")

    for path in (input_image_path_1, input_image_path_2, input_image_path_3):
        if path:
            resolved = resolve_input_source(image_path=path)
            if resolved:
                pairs.append((resolved.base64_data, resolved.mime_type))
                if resolved.file_path:
                    paths.append(resolved.file_path)

    return (pairs or None), paths


def register_specialized_tools(server: FastMCP):
    """Register specialized generation tools (icon, pattern, diagram, restore, story)."""

    @server.tool(
        annotations={
            "title": "Generate UI/app icon (supports native transparent PNG)",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def generate_icon(
        prompt: Annotated[str, Field(description="Description of the icon subject (e.g., 'a friendly robot')")],
        style: Annotated[
            Literal["flat", "3d", "glassmorphism", "outline", "isometric", "gradient", "minimalist"],
            Field(description="Visual style of the icon"),
        ] = "flat",
        shape: Annotated[
            Literal["square", "circle", "squircle", "none"],
            Field(description="Background shape of the icon"),
        ] = "none",
        transparent_background: Annotated[
            bool,
            Field(description="Generate native RGBA PNG transparency via Nano Banana 3 (default True when shape='none')."),
        ] = True,
        size: Annotated[
            Literal["16", "32", "64", "128", "256", "512", "1024"],
            Field(description="Target design size hint in pixels"),
        ] = "512",
        reference_name: Annotated[Optional[str], Field(description="Named character/style reference")] = None,
        image_url: Annotated[Optional[str], Field(description="Remote URL of reference image")] = None,
        asset_id: Annotated[Optional[str], Field(description="Asset ID of reference image")] = None,
        input_image_path_1: Annotated[Optional[str], Field(description="Path to reference image")] = None,
        output_name: Optional[str] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Generate clean UI icons, favicons, or app icons with optional native RGBA alpha transparency."""
        input_images, input_paths = _collect_reference_inputs(
            reference_name=reference_name,
            image_url=image_url,
            asset_id=asset_id,
            input_image_path_1=input_image_path_1,
        )
        shape_instr = f" inside a {shape} container" if shape != "none" else ""
        system_instruction = (
            f"You are a professional UI/UX designer specializing in {style} icons. "
            f"Create a crisp, balanced icon of {prompt}{shape_instr} optimized for {size}px display. "
            "Use clean edges, centered silhouette, and clear visual hierarchy."
        )
        prompt_text = f"A {style} icon of {prompt}, professional UI design"
        if reference_name:
            prompt_text = f"PRESERVE STYLE REFERENCE '{reference_name}'. {prompt_text}"

        bg_mode = "transparent" if (transparent_background and shape == "none") else "auto"
        enhanced_service = get_enhanced_service()
        thumbnails, metadata = enhanced_service.generate_images(
            prompt=prompt_text,
            n=1,
            system_instruction=system_instruction,
            aspect_ratio="1:1",
            background=bg_mode,
            model=MODEL_NANO_BANANA_3,
            output_name=output_name or f"icon-{prompt.replace(' ', '-')[:30]}",
            input_images=input_images,
        )
        maybe_catalog_external(metadata, prompt, MODEL_NANO_BANANA_3, input_paths)
        return build_asset_tool_result(
            title=f"Generated {style} icon",
            thumbnails=thumbnails,
            metadata=metadata,
            model=MODEL_NANO_BANANA_3,
            extra_structured={"style": style, "shape": shape, "background": bg_mode},
        )

    @server.tool(
        annotations={
            "title": "Generate seamless tileable pattern",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def generate_pattern(
        prompt: Annotated[str, Field(description="Description of pattern elements")],
        style: Annotated[
            Literal["geometric", "organic", "minimalist", "vintage", "watercolor", "vector"],
            Field(description="Artistic style of the pattern"),
        ] = "organic",
        density: Annotated[
            Literal["sparse", "medium", "dense"],
            Field(description="How crowded the elements are"),
        ] = "medium",
        reference_name: Annotated[Optional[str], Field(description="Named style reference")] = None,
        image_url: Annotated[Optional[str], Field(description="Remote URL of reference image")] = None,
        asset_id: Annotated[Optional[str], Field(description="Asset ID of reference image")] = None,
        input_image_path_1: Annotated[Optional[str], Field(description="Path to reference image")] = None,
        output_name: Optional[str] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Generate seamless-style patterns and textures for backgrounds."""
        input_images, input_paths = _collect_reference_inputs(
            reference_name=reference_name,
            image_url=image_url,
            asset_id=asset_id,
            input_image_path_1=input_image_path_1,
        )
        system_instruction = (
            f"You are a surface pattern designer. Create a {density} {style} seamless tileable pattern of {prompt}. "
            "Avoid perspective, 3D drop shadows, or non-repeating edge artifacts."
        )
        prompt_text = f"A {density} {style} seamless pattern of {prompt}, surface design"
        if reference_name:
            prompt_text = f"PRESERVE STYLE REFERENCE '{reference_name}'. {prompt_text}"

        enhanced_service = get_enhanced_service()
        thumbnails, metadata = enhanced_service.generate_images(
            prompt=prompt_text,
            n=1,
            system_instruction=system_instruction,
            aspect_ratio="1:1",
            model=MODEL_NANO_BANANA_3,
            output_name=output_name or f"pattern-{prompt.replace(' ', '-')[:30]}",
            input_images=input_images,
        )
        maybe_catalog_external(metadata, prompt, MODEL_NANO_BANANA_3, input_paths)
        return build_asset_tool_result(
            title=f"Generated {style} pattern",
            thumbnails=thumbnails,
            metadata=metadata,
            model=MODEL_NANO_BANANA_3,
        )

    @server.tool(
        annotations={
            "title": "Generate technical diagram or wireframe",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def generate_diagram(
        prompt: Annotated[str, Field(description="What the diagram represents")],
        type: Annotated[
            Literal["flowchart", "architecture", "mindmap", "wireframe", "sequence", "network"],
            Field(description="Type of technical diagram"),
        ] = "architecture",
        theme: Annotated[
            Literal["professional", "hand-drawn", "dark", "blueprint", "clean"],
            Field(description="Visual theme"),
        ] = "professional",
        reference_name: Annotated[Optional[str], Field(description="Named style reference")] = None,
        image_url: Annotated[Optional[str], Field(description="Remote URL of reference image")] = None,
        asset_id: Annotated[Optional[str], Field(description="Asset ID of reference image")] = None,
        input_image_path_1: Annotated[Optional[str], Field(description="Path to reference image")] = None,
        output_name: Optional[str] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Generate crisp technical diagrams and wireframes with legible labels."""
        input_images, input_paths = _collect_reference_inputs(
            reference_name=reference_name,
            image_url=image_url,
            asset_id=asset_id,
            input_image_path_1=input_image_path_1,
        )
        system_instruction = (
            f"You are a technical architect and illustrator. Create a {theme} {type} diagram showing {prompt}. "
            "Use crisp, legible typography, clear directional connectors, and high contrast."
        )
        prompt_text = f"A {theme} {type} diagram of {prompt}, technical illustration"
        if reference_name:
            prompt_text = f"PRESERVE STYLE REFERENCE '{reference_name}'. {prompt_text}"

        enhanced_service = get_enhanced_service()
        thumbnails, metadata = enhanced_service.generate_images(
            prompt=prompt_text,
            n=1,
            system_instruction=system_instruction,
            aspect_ratio="16:9",
            thinking_level="high",
            model=MODEL_NANO_BANANA_3,
            output_name=output_name or f"diagram-{prompt.replace(' ', '-')[:30]}",
            input_images=input_images,
        )
        maybe_catalog_external(metadata, prompt, MODEL_NANO_BANANA_3, input_paths)
        return build_asset_tool_result(
            title=f"Generated {type} diagram",
            thumbnails=thumbnails,
            metadata=metadata,
            model=MODEL_NANO_BANANA_3,
        )

    @server.tool(
        annotations={
            "title": "Restore and repair damaged photograph",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def restore_image(
        image_path: Annotated[Optional[str], Field(description="Server path or filename of image to restore")] = None,
        image_url: Annotated[Optional[str], Field(description="Remote HTTPS URL of image to restore")] = None,
        image_base64: Annotated[Optional[str], Field(description="Base64/data URI of image to restore")] = None,
        asset_id: Annotated[Optional[str], Field(description="Asset ID of image to restore")] = None,
        file_id: Annotated[Optional[str], Field(description="Files API ID of image to restore")] = None,
        instruction: Annotated[
            Optional[str],
            Field(description="Specific restoration needs (e.g., 'remove scratches', 'colorize')"),
        ] = None,
        output_name: Optional[str] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Restore, enhance, and repair old or damaged photographs."""
        resolved = resolve_input_source(
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
            file_id=file_id,
        )
        if not resolved:
            raise ValidationError(
                "Provide one of image_url, image_base64, asset_id, file_id, or image_path."
            )

        restore_prompt = "Restore this photograph to crisp high quality. "
        if instruction:
            restore_prompt += f"Focus on: {instruction}. "
        restore_prompt += (
            "Remove noise, repair scratches and creases, enhance clarity, and balance colors "
            "while preserving original facial identity and composition."
        )

        enhanced_service = get_enhanced_service()
        thumbnails, metadata = enhanced_service.edit_image(
            instruction=restore_prompt,
            base_image_bytes=resolved.data,
            base_mime_type=resolved.mime_type,
            parent_file_id=resolved.file_id or file_id,
            model=MODEL_NANO_BANANA_3,
            thinking_level="high",
            output_name=output_name
            or (f"restored-{os.path.basename(resolved.file_path)}" if resolved.file_path else "restored"),
        )
        maybe_catalog_external(
            metadata, restore_prompt, MODEL_NANO_BANANA_3, [resolved.file_path] if resolved.file_path else []
        )
        return build_asset_tool_result(
            title="Restored image",
            thumbnails=thumbnails,
            metadata=metadata,
            model=MODEL_NANO_BANANA_3,
        )

    @server.tool(
        annotations={
            "title": "Generate multi-panel visual story",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def generate_story(
        prompt: Annotated[str, Field(description="Story or sequence to visualize")],
        steps: Annotated[int, Field(description="Number of panels/steps", ge=2, le=6)] = 4,
        style: Annotated[
            Literal["pixar", "comic-book", "watercolor", "photorealistic", "sketch"],
            Field(description="Visual style for all panels"),
        ] = "pixar",
        reference_name: Annotated[Optional[str], Field(description="Named character reference")] = None,
        reference_names: Annotated[Optional[str], Field(description="JSON array of named character references")] = None,
        reference_file_ids: Annotated[Optional[str], Field(description="JSON array of Files API IDs")] = None,
        input_image_path_1: Annotated[Optional[str], Field(description="First reference image path")] = None,
        input_image_path_2: Annotated[Optional[str], Field(description="Second reference image path")] = None,
        input_image_path_3: Annotated[Optional[str], Field(description="Third reference image path")] = None,
        output_name: Optional[str] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Generate a sequence of images with consistent characters and style."""
        input_images, input_paths = _collect_reference_inputs(
            reference_name=reference_name,
            reference_names=reference_names,
            input_image_path_1=input_image_path_1,
            input_image_path_2=input_image_path_2,
            input_image_path_3=input_image_path_3,
        )

        ref_file_ids = None
        if reference_file_ids:
            try:
                ref_file_ids = json.loads(reference_file_ids)
            except json.JSONDecodeError:
                logger.warning(f"Invalid reference_file_ids JSON: {reference_file_ids}")

        system_instruction = (
            f"You are a storyboard artist. Create a {steps}-panel visual story about {prompt} in a {style} style. "
            "Maintain strict character, wardrobe, and environment consistency across all panels."
        )
        prompt_with_refs = f"A {steps}-panel story sequence of {prompt}, {style} style, consistent characters"
        if reference_name:
            prompt_with_refs = f"PRESERVE CHARACTER REFERENCE '{reference_name}'. {prompt_with_refs}"
        elif reference_names:
            prompt_with_refs = f"PRESERVE CHARACTER REFERENCES {reference_names}. {prompt_with_refs}"

        enhanced_service = get_enhanced_service()
        thumbnails, metadata = enhanced_service.generate_images(
            prompt=prompt_with_refs,
            n=steps,
            system_instruction=system_instruction,
            aspect_ratio="16:9",
            model=MODEL_NANO_BANANA_3,
            thinking_level="medium",
            output_name=output_name or f"story-{prompt.replace(' ', '-')[:30]}",
            input_images=input_images,
            reference_file_ids=ref_file_ids,
        )
        maybe_catalog_external(metadata, prompt, MODEL_NANO_BANANA_3, input_paths)
        return build_asset_tool_result(
            title=f"Generated {len(metadata)}-panel story",
            thumbnails=thumbnails,
            metadata=metadata,
            model=MODEL_NANO_BANANA_3,
        )
