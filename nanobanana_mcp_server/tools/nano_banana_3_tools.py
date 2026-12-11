"""Nano Banana 3 editing and workflow tools: edit (text, hard mask, multi-turn), layer
decomposition, layered SVG, object segmentation, upscaling, and dense visual perception."""

import logging
from typing import Annotated, Literal, Optional

from fastmcp import Context, FastMCP
try:
    from fastmcp.tools import ToolResult
except ImportError:  # older fastmcp releases
    from fastmcp.tools.tool import ToolResult
from pydantic import Field

from ..core.exceptions import ValidationError
from .tool_helpers import (
    build_asset_tool_result,
    get_enhanced_service,
    reference_paths_of,
    resolve_input_source,
)
from .tool_types import AspectRatioType, BackgroundType, ResolutionType, ThinkingLevelType

logger = logging.getLogger(__name__)

SOURCE_HELP = "Provide one of: image_url, image_base64, asset_id, catalog_id, or image_path."


def _require_input_image(label: str = "input image", **sources):
    resolved = resolve_input_source(**sources)
    if not resolved:
        raise ValidationError(f"Missing {label}. {SOURCE_HELP}")
    return resolved


def register_nano_banana_3_tools(server: FastMCP):
    """Register the editing and workflow tools."""

    @server.tool(
        annotations={
            "title": "Edit an image (natural language, hard mask, or multi-turn)",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def edit_image(
        instruction: Annotated[
            str,
            Field(
                description="What to change, e.g. 'Make the lighting warmer and add a ceramic mug on the desk', "
                "or 'Replace the mug inside the mask with a terracotta one'.",
                min_length=1,
                max_length=8192,
            ),
        ],
        image_url: Annotated[
            Optional[str], Field(description="Remote HTTPS URL of the image to edit.")
        ] = None,
        image_base64: Annotated[
            Optional[str], Field(description="Base64 or data URI of the image to edit.")
        ] = None,
        asset_id: Annotated[
            Optional[str],
            Field(description="asset_id from an earlier call (an image catalog id also works)."),
        ] = None,
        catalog_id: Annotated[
            Optional[str],
            Field(description="Id of an image in the image catalog; it is fetched from the catalog and edited."),
        ] = None,
        image_path: Annotated[
            Optional[str], Field(description="Server file path or filename of the image to edit.")
        ] = None,
        previous_interaction_id: Annotated[
            Optional[str],
            Field(
                description="interaction_id from an earlier generation or edit. Continues editing that image "
                "without sending it again."
            ),
        ] = None,
        mask_image_url: Annotated[
            Optional[str],
            Field(description="URL of a binary PNG mask (white = area to edit, black = keep exactly)."),
        ] = None,
        mask_image_base64: Annotated[
            Optional[str], Field(description="Base64 or data URI of a binary PNG mask.")
        ] = None,
        mask_asset_id: Annotated[
            Optional[str], Field(description="asset_id of a binary PNG mask.")
        ] = None,
        mask_catalog_id: Annotated[
            Optional[str], Field(description="Image catalog id of a binary PNG mask.")
        ] = None,
        mask_image_path: Annotated[
            Optional[str], Field(description="Server file path of a binary PNG mask.")
        ] = None,
        aspect_ratio: Annotated[
            Optional[AspectRatioType],
            Field(description="Optional aspect ratio (ignored for mask edits, which keep the base size)."),
        ] = None,
        resolution: Annotated[
            Optional[ResolutionType], Field(description="Optional output resolution: 1K, 2K, 4K, 8K.")
        ] = None,
        background: Annotated[
            Optional[BackgroundType],
            Field(description="'auto', 'opaque', or 'transparent' (RGBA PNG)."),
        ] = None,
        thinking_level: Annotated[
            Optional[ThinkingLevelType],
            Field(description="Reasoning level: 'minimal', 'medium' (default), or 'high'."),
        ] = None,
        use_grounding: Annotated[
            bool, Field(description="Ground the edit in Google Web + Image Search.")
        ] = False,
        output_name: Annotated[
            Optional[str], Field(description="Optional output filename base.")
        ] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Edit an image with Nano Banana 3, from any source including the image catalog."""
        base = resolve_input_source(
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
            catalog_id=catalog_id,
        )
        if not base and not previous_interaction_id:
            raise ValidationError(
                f"Provide the image to edit or a previous_interaction_id. {SOURCE_HELP}"
            )

        mask = resolve_input_source(
            image_path=mask_image_path,
            image_url=mask_image_url,
            image_base64=mask_image_base64,
            asset_id=mask_asset_id,
            catalog_id=mask_catalog_id,
        )
        if mask and not base:
            raise ValidationError("A mask edit needs the base image as well as the mask.")

        thumbnails, metadata = get_enhanced_service().edit_image(
            instruction=instruction,
            base_image_bytes=base.data if base else None,
            base_mime_type=base.mime_type if base else "image/png",
            mask_image_bytes=mask.data if mask else None,
            mask_mime_type=mask.mime_type if mask else "image/png",
            previous_interaction_id=previous_interaction_id,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            background=background,
            thinking_level=thinking_level,
            use_grounding=use_grounding,
            output_name=output_name,
            reference_paths=reference_paths_of([base] if base else []),
            source_label=base.source_label if base else None,
        )

        extra_lines = []
        if base:
            extra_lines.append(f"🖼️ **Edited from:** {base.source_label}")
        if mask:
            extra_lines.append("🎭 **Mode:** hard binary mask (unmasked pixels preserved)")
        elif previous_interaction_id:
            extra_lines.append(f"🔗 **Continued from:** {previous_interaction_id}")
        return build_asset_tool_result(
            title=f"Edited {len(metadata)} image(s)",
            thumbnails=thumbnails,
            metadata=metadata,
            extra_lines=extra_lines,
            extra_structured={
                "masked_edit": bool(mask),
                "previous_interaction_id": previous_interaction_id,
                "source": base.source_label if base else None,
            },
        )

    @server.tool(
        annotations={
            "title": "Split an image into a background plus transparent layers",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def decompose_layers(
        prompt: Annotated[
            Optional[str],
            Field(
                description="Name the elements to separate (best results), or describe a scene to generate as layers."
            ),
        ] = None,
        layer_count: Annotated[
            int, Field(description="Target number of layers (3 to 6).", ge=3, le=6)
        ] = 4,
        image_url: Annotated[Optional[str], Field(description="URL of the image to decompose.")] = None,
        image_base64: Annotated[Optional[str], Field(description="Base64 or data URI of the image.")] = None,
        asset_id: Annotated[Optional[str], Field(description="asset_id of the image.")] = None,
        catalog_id: Annotated[Optional[str], Field(description="Image catalog id of the image.")] = None,
        image_path: Annotated[Optional[str], Field(description="Server path of the image.")] = None,
        aspect_ratio: Annotated[
            Optional[AspectRatioType],
            Field(description="Aspect ratio when generating layers from a prompt only."),
        ] = None,
        resolution: Annotated[
            Literal["1K", "2K", "4K"], Field(description="Output resolution (default 2K).")
        ] = "2K",
        thinking_level: Annotated[
            ThinkingLevelType, Field(description="Reasoning level (default 'high' for clean separation).")
        ] = "high",
        output_name: Annotated[Optional[str], Field(description="Optional base filename.")] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Split an image into Layer 0 (inpainted background) plus transparent RGBA foreground layers."""
        resolved = resolve_input_source(
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
            catalog_id=catalog_id,
        )
        if not resolved and not prompt:
            raise ValidationError("Provide a prompt or an image to decompose.")

        thumbnails, metadata, interaction_id = get_enhanced_service().decompose_layers(
            prompt=prompt,
            image_bytes=resolved.data if resolved else None,
            mime_type=resolved.mime_type if resolved else "image/png",
            layer_count=layer_count,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            thinking_level=thinking_level,
            output_name=output_name,
        )
        return build_asset_tool_result(
            title=f"Decomposed into {len(metadata)} layers",
            thumbnails=thumbnails,
            metadata=metadata,
            extra_lines=["🧩 Layer 0 = background plate; layers 1+ = transparent RGBA elements"],
            extra_structured={"layer_count": len(metadata)},
        )

    @server.tool(
        annotations={
            "title": "Generate an editable layered SVG with live text",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def generate_svg(
        prompt: Annotated[
            str,
            Field(
                description="The poster, diagram, UI, or illustration to render as layered SVG.",
                min_length=1,
                max_length=8192,
            ),
        ],
        image_url: Annotated[Optional[str], Field(description="Optional source image URL.")] = None,
        image_base64: Annotated[Optional[str], Field(description="Optional source image base64.")] = None,
        asset_id: Annotated[Optional[str], Field(description="Optional source asset_id.")] = None,
        catalog_id: Annotated[Optional[str], Field(description="Optional source image catalog id.")] = None,
        image_path: Annotated[Optional[str], Field(description="Optional source image path.")] = None,
        aspect_ratio: Annotated[Optional[AspectRatioType], Field(description="Optional aspect ratio.")] = None,
        resolution: Annotated[
            Literal["1K", "2K", "4K"], Field(description="Preview resolution (default 2K).")
        ] = "2K",
        thinking_level: Annotated[
            ThinkingLevelType, Field(description="Reasoning level (default 'medium').")
        ] = "medium",
        output_name: Annotated[Optional[str], Field(description="Optional base filename.")] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Generate a self-contained SVG with editable <text> and <g> layers, plus a PNG preview."""
        resolved = resolve_input_source(
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
            catalog_id=catalog_id,
        )
        thumbnails, metadata, svg_content = get_enhanced_service().generate_svg(
            prompt=prompt,
            image_bytes=resolved.data if resolved else None,
            mime_type=resolved.mime_type if resolved else "image/png",
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            thinking_level=thinking_level,
            output_name=output_name,
        )
        return build_asset_tool_result(
            title=f"Generated layered SVG ({len(metadata)} file(s))",
            thumbnails=thumbnails,
            metadata=metadata,
            svg_content=svg_content,
            extra_structured={"task": "svg_layering"},
        )

    @server.tool(
        annotations={
            "title": "Cut an object out onto a transparent background",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def segment_object(
        target: Annotated[
            str,
            Field(
                description="Object(s) to isolate onto a transparent background, e.g. 'the ceramic coffee mug'.",
                min_length=1,
            ),
        ],
        image_url: Annotated[Optional[str], Field(description="URL of the source image.")] = None,
        image_base64: Annotated[Optional[str], Field(description="Base64 or data URI of the source image.")] = None,
        asset_id: Annotated[Optional[str], Field(description="asset_id of the source image.")] = None,
        catalog_id: Annotated[Optional[str], Field(description="Image catalog id of the source image.")] = None,
        image_path: Annotated[Optional[str], Field(description="Server path of the source image.")] = None,
        markup_image_url: Annotated[
            Optional[str], Field(description="Optional URL of a markup image (for example a red box).")
        ] = None,
        markup_image_base64: Annotated[
            Optional[str], Field(description="Optional markup image as base64.")
        ] = None,
        markup_image_path: Annotated[
            Optional[str], Field(description="Optional server path of a markup image.")
        ] = None,
        resolution: Annotated[
            Literal["1K", "2K", "4K"], Field(description="Output resolution (default 2K).")
        ] = "2K",
        output_name: Annotated[Optional[str], Field(description="Optional output filename.")] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Isolate one or more objects onto a true transparent RGBA PNG."""
        base = _require_input_image(
            "source image",
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
            catalog_id=catalog_id,
        )
        markup = resolve_input_source(
            image_path=markup_image_path,
            image_url=markup_image_url,
            image_base64=markup_image_base64,
        )
        thumbnails, metadata = get_enhanced_service().segment_object(
            image_bytes=base.data,
            mime_type=base.mime_type,
            target=target,
            markup_bytes=markup.data if markup else None,
            markup_mime_type=markup.mime_type if markup else "image/png",
            resolution=resolution,
            output_name=output_name,
        )
        return build_asset_tool_result(
            title=f"Cut out '{target}' on a transparent background",
            thumbnails=thumbnails,
            metadata=metadata,
            extra_structured={"target": target, "background": "transparent"},
        )

    @server.tool(
        annotations={
            "title": "Upscale an image to 2K, 4K, or 8K",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def upscale_image(
        target_resolution: Annotated[
            Literal["2K", "4K", "8K"], Field(description="Target resolution: 2K, 4K, or 8K.")
        ] = "4K",
        image_url: Annotated[Optional[str], Field(description="URL of the image to upscale.")] = None,
        image_base64: Annotated[Optional[str], Field(description="Base64 or data URI of the image.")] = None,
        asset_id: Annotated[Optional[str], Field(description="asset_id of the image.")] = None,
        catalog_id: Annotated[Optional[str], Field(description="Image catalog id of the image.")] = None,
        image_path: Annotated[Optional[str], Field(description="Server path of the image.")] = None,
        output_name: Annotated[Optional[str], Field(description="Optional output filename.")] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Upscale an image, keeping its composition and aspect ratio. 8K needs an input of about 2K or larger."""
        base = _require_input_image(
            "image to upscale",
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
            catalog_id=catalog_id,
        )
        thumbnails, metadata = get_enhanced_service().upscale_image(
            image_bytes=base.data,
            mime_type=base.mime_type,
            target_resolution=target_resolution,
            output_name=output_name,
        )
        return build_asset_tool_result(
            title=f"Upscaled to {target_resolution}",
            thumbnails=thumbnails,
            metadata=metadata,
            extra_structured={"task": "upscale", "target_resolution": target_resolution},
        )

    @server.tool(
        annotations={
            "title": "Depth, surface-normal, or segmentation map of an image",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def dense_perception(
        perception_type: Annotated[
            Literal["metric_depth", "surface_normals", "instance_segmentation"],
            Field(
                description="'metric_depth' (depth in meters as a color gradient), 'surface_normals' "
                "(camera-space 3D normals), or 'instance_segmentation' (one flat color per object)."
            ),
        ] = "metric_depth",
        focus_prompt: Annotated[
            Optional[str],
            Field(description="Optional steering text, e.g. 'only the foreground furniture'."),
        ] = None,
        image_url: Annotated[Optional[str], Field(description="URL of the source image.")] = None,
        image_base64: Annotated[Optional[str], Field(description="Base64 or data URI of the image.")] = None,
        asset_id: Annotated[Optional[str], Field(description="asset_id of the image.")] = None,
        catalog_id: Annotated[Optional[str], Field(description="Image catalog id of the image.")] = None,
        image_path: Annotated[Optional[str], Field(description="Server path of the image.")] = None,
        resolution: Annotated[
            Literal["1K", "2K", "4K"], Field(description="Output resolution (default 2K).")
        ] = "2K",
        output_name: Annotated[Optional[str], Field(description="Optional output filename.")] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Generate a pixel-aligned depth, surface-normal, or instance-segmentation map."""
        base = _require_input_image(
            "source image",
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
            catalog_id=catalog_id,
        )
        thumbnails, metadata = get_enhanced_service().dense_perception(
            image_bytes=base.data,
            mime_type=base.mime_type,
            perception_type=perception_type,
            focus_prompt=focus_prompt,
            resolution=resolution,
            output_name=output_name,
        )
        return build_asset_tool_result(
            title=f"Generated {perception_type.replace('_', ' ')} map",
            thumbnails=thumbnails,
            metadata=metadata,
            extra_structured={"perception_type": perception_type},
        )
