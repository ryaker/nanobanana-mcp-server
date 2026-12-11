"""Dedicated Nano Banana 3 tools: masked/multi-turn editing, layer decomposition,
editable layered SVGs, object segmentation, upscaling, and dense visual perception."""

import logging
from typing import Annotated, Literal, Optional

from fastmcp import Context, FastMCP
try:
    from fastmcp.tools import ToolResult
except ImportError:  # older fastmcp releases
    from fastmcp.tools.tool import ToolResult
from pydantic import Field

from ..config.constants import MODEL_NANO_BANANA_3
from ..core.exceptions import ValidationError
from .generate_image import AspectRatioType, BackgroundType, ModelType, ResolutionType, ThinkingLevelType
from .tool_helpers import build_asset_tool_result, get_enhanced_service, resolve_input_source

logger = logging.getLogger(__name__)


def _require_input_image(
    *,
    image_path: Optional[str] = None,
    image_url: Optional[str] = None,
    image_base64: Optional[str] = None,
    asset_id: Optional[str] = None,
    file_id: Optional[str] = None,
    reference_name: Optional[str] = None,
    label: str = "input image",
):
    resolved = resolve_input_source(
        image_path=image_path,
        image_url=image_url,
        image_base64=image_base64,
        asset_id=asset_id,
        file_id=file_id,
        reference_name=reference_name,
    )
    if not resolved:
        raise ValidationError(
            f"Missing {label}. Provide one of: image_url, image_base64, asset_id, file_id, reference_name, or image_path."
        )
    return resolved


def register_nano_banana_3_tools(server: FastMCP):
    """Register all Nano Banana 3 editing, vector, decomposition, and vision tools."""

    @server.tool(
        annotations={
            "title": "Edit image (natural language, binary mask, or multi-turn)",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def edit_image(
        instruction: Annotated[
            str,
            Field(
                description="Editing instruction (e.g., 'Change wall color to warm terracotta inside the mask' "
                "or 'Make the lighting warmer and add a ceramic mug on the desk').",
                min_length=1,
                max_length=8192,
            ),
        ],
        # Primary image sources (optional if continuing via previous_interaction_id)
        image_url: Annotated[
            Optional[str], Field(description="Remote HTTPS URL of the base image to edit.")
        ] = None,
        image_base64: Annotated[
            Optional[str], Field(description="Base64 or data URI of the base image to edit.")
        ] = None,
        asset_id: Annotated[
            Optional[str], Field(description="Previously returned asset_id (e.g. 'img_abc123def456').")
        ] = None,
        file_id: Annotated[
            Optional[str], Field(description="Gemini Files API ID (e.g. 'files/abc123').")
        ] = None,
        image_path: Annotated[
            Optional[str], Field(description="Server file path or filename of the base image.")
        ] = None,
        # Optional binary hard-mask sources (Nano Banana 3 BASE_IMAGE + MASK)
        mask_image_url: Annotated[
            Optional[str],
            Field(description="Remote HTTPS URL of a binary PNG mask (white = edit region, black = preserve)."),
        ] = None,
        mask_image_base64: Annotated[
            Optional[str],
            Field(description="Base64 or data URI of a binary PNG mask."),
        ] = None,
        mask_asset_id: Annotated[
            Optional[str],
            Field(description="Asset ID of a binary PNG mask."),
        ] = None,
        mask_image_path: Annotated[
            Optional[str],
            Field(description="Server file path of a binary PNG mask."),
        ] = None,
        # Stateful multi-turn editing
        previous_interaction_id: Annotated[
            Optional[str],
            Field(
                description="Interaction ID from a prior Nano Banana 3 generation/edit for stateful multi-turn editing "
                "without re-sending image bytes."
            ),
        ] = None,
        aspect_ratio: Annotated[
            Optional[AspectRatioType],
            Field(description="Optional aspect ratio (ignored during binary mask edits; pins to base image)."),
        ] = None,
        resolution: Annotated[
            Optional[ResolutionType],
            Field(description="Optional output resolution ('1K', '2K', '4K', '8K')."),
        ] = None,
        background: Annotated[
            Optional[BackgroundType],
            Field(description="Background mode: 'auto', 'opaque', or 'transparent' (RGBA PNG)."),
        ] = None,
        thinking_level: Annotated[
            Optional[ThinkingLevelType],
            Field(description="NB3 reasoning level: 'minimal', 'medium', or 'high'."),
        ] = None,
        use_grounding: Annotated[
            bool, Field(description="Enable Google Search grounding during edit.")
        ] = False,
        model: Annotated[
            Optional[ModelType],
            Field(description="Model override (defaults to 'gemini-nano-banana-3')."),
        ] = None,
        output_name: Annotated[
            Optional[str], Field(description="Optional output filename base.")
        ] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Edit an existing image using natural language, a binary hard mask, or multi-turn interaction state."""
        selected_model = model or MODEL_NANO_BANANA_3
        enhanced_service = get_enhanced_service()

        base_resolved = resolve_input_source(
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
            file_id=file_id,
        )
        if not base_resolved and not previous_interaction_id:
            if file_id:
                thumbnails, metadata = enhanced_service.edit_image_by_file_id(
                    file_id=file_id,
                    edit_prompt=instruction,
                    aspect_ratio=aspect_ratio,
                    resolution=resolution,
                    background=background,
                    use_grounding=use_grounding,
                    model=selected_model,
                    thinking_level=thinking_level,
                    output_name=output_name,
                )
                return build_asset_tool_result(
                    title=f"Edited {len(metadata)} image(s)",
                    thumbnails=thumbnails,
                    metadata=metadata,
                    model=selected_model,
                )
            raise ValidationError(
                "Provide a base image (image_url, image_base64, asset_id, file_id, or image_path) "
                "or a previous_interaction_id."
            )

        mask_resolved = resolve_input_source(
            image_path=mask_image_path,
            image_url=mask_image_url,
            image_base64=mask_image_base64,
            asset_id=mask_asset_id,
        )

        thumbnails, metadata = enhanced_service.edit_image(
            instruction=instruction,
            base_image_bytes=base_resolved.data if base_resolved else None,
            base_mime_type=base_resolved.mime_type if base_resolved else "image/png",
            mask_image_bytes=mask_resolved.data if mask_resolved else None,
            mask_mime_type=mask_resolved.mime_type if mask_resolved else "image/png",
            previous_interaction_id=previous_interaction_id,
            parent_file_id=(base_resolved.file_id if base_resolved else None) or file_id,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            background=background,
            thinking_level=thinking_level,
            use_grounding=use_grounding,
            model=selected_model,
            output_name=output_name,
        )

        extra_lines = []
        if mask_resolved:
            extra_lines.append("🎭 **Mode:** Hard binary mask edit (unmasked pixels preserved)")
        elif previous_interaction_id:
            extra_lines.append(f"🔗 **Continued from:** `{previous_interaction_id}`")

        return build_asset_tool_result(
            title=f"Edited {len(metadata)} image(s)",
            thumbnails=thumbnails,
            metadata=metadata,
            model=selected_model,
            extra_lines=extra_lines,
            extra_structured={
                "masked_edit": bool(mask_resolved),
                "previous_interaction_id": previous_interaction_id,
            },
        )

    @server.tool(
        annotations={
            "title": "Decompose scene or image into transparent layers",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def decompose_layers(
        prompt: Annotated[
            Optional[str],
            Field(
                description="Scene description (for text-to-layers) or guidance for decomposing an existing image."
            ),
        ] = None,
        layer_count: Annotated[
            int,
            Field(description="Target number of raster layers (3 to 6).", ge=3, le=6),
        ] = 4,
        image_url: Annotated[Optional[str], Field(description="Remote URL of image to decompose.")] = None,
        image_base64: Annotated[Optional[str], Field(description="Base64/data URI of image to decompose.")] = None,
        asset_id: Annotated[Optional[str], Field(description="Asset ID of image to decompose.")] = None,
        file_id: Annotated[Optional[str], Field(description="Files API ID of image to decompose.")] = None,
        image_path: Annotated[Optional[str], Field(description="Local path of image to decompose.")] = None,
        aspect_ratio: Annotated[
            Optional[AspectRatioType],
            Field(description="Aspect ratio for text-to-layers generation."),
        ] = None,
        resolution: Annotated[
            Literal["1K", "2K", "4K"],
            Field(description="Output resolution for decomposed layers (default '2K')."),
        ] = "2K",
        thinking_level: Annotated[
            ThinkingLevelType,
            Field(description="Reasoning level (default 'high' for clean layer separation)."),
        ] = "high",
        output_name: Annotated[Optional[str], Field(description="Optional base filename.")] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Split a scene or flat image into Layer 0 (inpainted background plate) + transparent RGBA foreground layers."""
        resolved = resolve_input_source(
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
            file_id=file_id,
        )
        if not resolved and not prompt:
            raise ValidationError("Provide either a prompt or an input image to decompose.")

        enhanced_service = get_enhanced_service()
        thumbnails, metadata, interaction_id = enhanced_service.decompose_layers(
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
            title=f"Decomposed into {len(metadata)} raster layers",
            thumbnails=thumbnails,
            metadata=metadata,
            model=MODEL_NANO_BANANA_3,
            extra_lines=["🧩 Layer 0 = inpainted background plate; Layers 1+ = transparent RGBA elements"],
            extra_structured={"layer_count": len(metadata), "interaction_id": interaction_id},
        )

    @server.tool(
        annotations={
            "title": "Generate editable layered SVG with live text",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def generate_svg(
        prompt: Annotated[
            str,
            Field(
                description="Description of the graphic, poster, diagram, UI, or illustration to render as layered SVG.",
                min_length=1,
                max_length=8192,
            ),
        ],
        image_url: Annotated[Optional[str], Field(description="Optional source image URL to vectorize/layer.")] = None,
        image_base64: Annotated[Optional[str], Field(description="Optional source image base64.")] = None,
        asset_id: Annotated[Optional[str], Field(description="Optional source asset_id.")] = None,
        image_path: Annotated[Optional[str], Field(description="Optional source image path.")] = None,
        aspect_ratio: Annotated[Optional[AspectRatioType], Field(description="Optional aspect ratio.")] = None,
        resolution: Annotated[
            Literal["1K", "2K", "4K"],
            Field(description="Preview resolution (default '2K')."),
        ] = "2K",
        background: Annotated[
            BackgroundType,
            Field(description="Background mode: 'auto', 'opaque', or 'transparent'."),
        ] = "auto",
        thinking_level: Annotated[
            ThinkingLevelType, Field(description="Reasoning level (default 'medium').")
        ] = "medium",
        output_name: Annotated[Optional[str], Field(description="Optional base filename.")] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Generate self-contained editable SVG (image/svg+xml) with live <text> and <g> layers + PNG preview."""
        resolved = resolve_input_source(
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
        )
        enhanced_service = get_enhanced_service()
        thumbnails, metadata, svg_content = enhanced_service.generate_svg(
            prompt=prompt,
            image_bytes=resolved.data if resolved else None,
            mime_type=resolved.mime_type if resolved else "image/png",
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            background=background,
            thinking_level=thinking_level,
            output_name=output_name,
        )
        return build_asset_tool_result(
            title=f"Generated layered SVG ({len(metadata)} artifact(s))",
            thumbnails=thumbnails,
            metadata=metadata,
            model=MODEL_NANO_BANANA_3,
            svg_content=svg_content,
            extra_structured={"task": "SVG_LAYERING"},
        )

    @server.tool(
        annotations={
            "title": "Segment object onto transparent background",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def segment_object(
        target: Annotated[
            str,
            Field(
                description="What object(s) to isolate onto a transparent background (e.g., 'the ceramic coffee mug').",
                min_length=1,
            ),
        ],
        image_url: Annotated[Optional[str], Field(description="Remote URL of source image.")] = None,
        image_base64: Annotated[Optional[str], Field(description="Base64/data URI of source image.")] = None,
        asset_id: Annotated[Optional[str], Field(description="Asset ID of source image.")] = None,
        file_id: Annotated[Optional[str], Field(description="Files API ID of source image.")] = None,
        image_path: Annotated[Optional[str], Field(description="Server path of source image.")] = None,
        markup_image_url: Annotated[Optional[str], Field(description="Optional visual markup image URL (e.g., red box).")] = None,
        markup_image_base64: Annotated[Optional[str], Field(description="Optional visual markup image base64.")] = None,
        markup_image_path: Annotated[Optional[str], Field(description="Optional visual markup image path.")] = None,
        resolution: Annotated[Literal["1K", "2K", "4K"], Field(description="Output resolution.")] = "2K",
        output_name: Annotated[Optional[str], Field(description="Optional output filename.")] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Isolate single or multiple objects from an image onto a true transparent RGBA PNG background."""
        base_img = _require_input_image(
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
            file_id=file_id,
        )
        markup_img = resolve_input_source(
            image_path=markup_image_path,
            image_url=markup_image_url,
            image_base64=markup_image_base64,
        )
        enhanced_service = get_enhanced_service()
        thumbnails, metadata = enhanced_service.segment_object(
            image_bytes=base_img.data,
            mime_type=base_img.mime_type,
            target=target,
            markup_bytes=markup_img.data if markup_img else None,
            markup_mime_type=markup_img.mime_type if markup_img else "image/png",
            resolution=resolution,
            output_name=output_name,
        )
        return build_asset_tool_result(
            title=f"Segmented '{target}' onto transparent RGBA PNG",
            thumbnails=thumbnails,
            metadata=metadata,
            model=MODEL_NANO_BANANA_3,
            extra_structured={"target": target, "background": "transparent"},
        )

    @server.tool(
        annotations={
            "title": "Upscale image to 2K, 4K, or 8K",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def upscale_image(
        target_resolution: Annotated[
            Literal["2K", "4K", "8K"],
            Field(description="Target upscaled resolution: '2K', '4K', or '8K'."),
        ] = "4K",
        image_url: Annotated[Optional[str], Field(description="Remote URL of image to upscale.")] = None,
        image_base64: Annotated[Optional[str], Field(description="Base64/data URI of image to upscale.")] = None,
        asset_id: Annotated[Optional[str], Field(description="Asset ID of image to upscale.")] = None,
        file_id: Annotated[Optional[str], Field(description="Files API ID of image to upscale.")] = None,
        image_path: Annotated[Optional[str], Field(description="Server path of image to upscale.")] = None,
        instruction: Annotated[
            Optional[str],
            Field(description="Optional detail preservation / sharpening guidance."),
        ] = None,
        output_name: Annotated[Optional[str], Field(description="Optional output filename.")] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Directly upscale an image to 2K, 4K, or 8K while preserving composition and aspect ratio."""
        base_img = _require_input_image(
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
            file_id=file_id,
        )
        enhanced_service = get_enhanced_service()
        thumbnails, metadata = enhanced_service.upscale_image(
            image_bytes=base_img.data,
            mime_type=base_img.mime_type,
            target_resolution=target_resolution,
            instruction=instruction,
            output_name=output_name,
        )
        return build_asset_tool_result(
            title=f"Upscaled image to {target_resolution}",
            thumbnails=thumbnails,
            metadata=metadata,
            model=MODEL_NANO_BANANA_3,
            extra_structured={"task": "UPSCALE", "target_resolution": target_resolution},
        )

    @server.tool(
        annotations={
            "title": "Generate pixel-aligned dense perception map",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def dense_perception(
        perception_type: Annotated[
            Literal["metric_depth", "surface_normals", "instance_segmentation"],
            Field(
                description="Type of dense pixel-aligned map: 'metric_depth' (monocular depth), "
                "'surface_normals' (camera-space 3D normals), or 'instance_segmentation'."
            ),
        ] = "metric_depth",
        focus_prompt: Annotated[
            Optional[str],
            Field(description="Optional steering prompt (e.g. 'focus on foreground furniture')."),
        ] = None,
        image_url: Annotated[Optional[str], Field(description="Remote URL of source scene.")] = None,
        image_base64: Annotated[Optional[str], Field(description="Base64/data URI of source scene.")] = None,
        asset_id: Annotated[Optional[str], Field(description="Asset ID of source scene.")] = None,
        file_id: Annotated[Optional[str], Field(description="Files API ID of source scene.")] = None,
        image_path: Annotated[Optional[str], Field(description="Server path of source scene.")] = None,
        resolution: Annotated[Literal["1K", "2K", "4K"], Field(description="Output resolution.")] = "2K",
        output_name: Annotated[Optional[str], Field(description="Optional output filename.")] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Generate pixel-aligned RGB maps for monocular metric depth, 3D surface normals, or dense instance segmentation."""
        base_img = _require_input_image(
            image_path=image_path,
            image_url=image_url,
            image_base64=image_base64,
            asset_id=asset_id,
            file_id=file_id,
        )
        enhanced_service = get_enhanced_service()
        thumbnails, metadata = enhanced_service.dense_perception(
            image_bytes=base_img.data,
            mime_type=base_img.mime_type,
            perception_type=perception_type,
            focus_prompt=focus_prompt,
            resolution=resolution,
            output_name=output_name,
        )
        return build_asset_tool_result(
            title=f"Generated dense perception map ({perception_type})",
            thumbnails=thumbnails,
            metadata=metadata,
            model=MODEL_NANO_BANANA_3,
            extra_structured={"perception_type": perception_type},
        )
