"""Core image generation and multi-modal conditioning tool for Nano Banana 3."""

import json
from typing import Annotated, List, Literal, Optional

from fastmcp import Context, FastMCP
try:
    from fastmcp.tools import ToolResult
except ImportError:  # older fastmcp releases
    from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent
from pydantic import Field

from ..config.constants import (
    MAX_INPUT_IMAGES,
    MODEL_NANO_BANANA_3,
    normalize_model_name,
)
from ..config.references import load_references, resolve_reference
from ..core.exceptions import ValidationError
from .tool_helpers import (
    build_asset_tool_result,
    build_download_url,
    get_enhanced_service,
    maybe_catalog_external,
    maybe_check_asset_catalog,
    resolve_input_source,
)

AspectRatioType = Literal[
    "1:1",
    "2:3",
    "3:2",
    "3:4",
    "4:3",
    "4:5",
    "5:4",
    "9:16",
    "16:9",
    "21:9",
    "1:4",
    "4:1",
    "1:8",
    "8:1",
]
ResolutionType = Literal["0.5K", "1K", "2K", "4K", "8K"]
BackgroundType = Literal["auto", "opaque", "transparent"]
ThinkingLevelType = Literal["minimal", "low", "medium", "high"]
ModelType = Literal[
    "gemini-nano-banana-3",
    "gemini-nano-banana-2.1",
    "gemini-3.1-flash-image",
    "gemini-3.1-flash-lite-image",
    "gemini-3-pro-image",
    "gemini-2.5-flash-image",
    # Legacy aliases (mapped to the current IDs above)
    "gemini-3.1-flash-image-preview",
    "gemini-3-pro-image-preview",
]


def register_generate_image_tool(server: FastMCP):
    """Register the generate_image tool with the FastMCP server."""

    @server.tool(
        annotations={
            "title": "Generate or edit images with Nano Banana 3",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def generate_image(
        prompt: Annotated[
            str,
            Field(
                description="Detailed image prompt (subject, composition, lighting, style, exact text, HEX colors).",
                min_length=1,
                max_length=8192,
            ),
        ],
        n: Annotated[
            int, Field(description="Number of images to generate (1-14).", ge=1, le=14)
        ] = 1,
        negative_prompt: Annotated[
            Optional[str],
            Field(description="Elements or styles to avoid.", max_length=1024),
        ] = None,
        system_instruction: Annotated[
            Optional[str],
            Field(description="Optional system tone/style instruction.", max_length=512),
        ] = None,
        aspect_ratio: Annotated[
            Optional[AspectRatioType],
            Field(
                description="Output aspect ratio (1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9, 1:4, 4:1, 1:8, 8:1)."
            ),
        ] = None,
        resolution: Annotated[
            Optional[ResolutionType],
            Field(
                description="Output resolution: 0.5K (NB2 draft), 1K (base), 2K (default high quality), 4K, or 8K (NB3)."
            ),
        ] = None,
        background: Annotated[
            Optional[BackgroundType],
            Field(
                description="Background transparency mode (Nano Banana 3): 'auto', 'opaque', or 'transparent' (RGBA PNG)."
            ),
        ] = None,
        brand_colors: Annotated[
            Optional[List[str]],
            Field(
                description="Optional list of exact HEX color codes for brand consistency (e.g., ['#0F172A', '#38BDF8'])."
            ),
        ] = None,
        thinking_level: Annotated[
            Optional[ThinkingLevelType],
            Field(
                description="Reasoning level: NB3 supports 'minimal', 'medium' (default), 'high'; NB2 supports 'low', 'high'."
            ),
        ] = None,
        use_grounding: Annotated[
            bool,
            Field(
                description="Enable Google Web + Image Search grounding for real-time data, landmarks, or infographics."
            ),
        ] = False,
        model: Annotated[
            Optional[ModelType],
            Field(
                description="Model: 'gemini-nano-banana-3' (Nano Banana 3, DEFAULT), 'gemini-3.1-flash-image' (NB2), 'gemini-nano-banana-2.1' (NB2.1), 'gemini-3.1-flash-lite-image' (NB2 Lite), "
                "'gemini-3-pro-image' (NB Pro), or 'gemini-2.5-flash-image' (NB1)."
            ),
        ] = None,
        # Remote & local reference/edit inputs
        image_url: Annotated[
            Optional[str],
            Field(description="Remote HTTPS URL of an input/reference image (ideal for remote Claude clients)."),
        ] = None,
        image_base64: Annotated[
            Optional[str],
            Field(description="Base64 or data URI of an input/reference image."),
        ] = None,
        asset_id: Annotated[
            Optional[str],
            Field(description="Previously returned asset_id (e.g. 'img_abc123def456') to edit or condition on."),
        ] = None,
        file_id: Annotated[
            Optional[str],
            Field(description="Gemini Files API ID (e.g. 'files/abc123') for editing or conditioning."),
        ] = None,
        reference_name: Annotated[
            Optional[str],
            Field(description="Named character/brand reference from server registry."),
        ] = None,
        reference_names: Annotated[
            Optional[str],
            Field(description="JSON array of named references from server registry."),
        ] = None,
        input_image_path_1: Annotated[
            Optional[str],
            Field(description="Server path or filename of first input image."),
        ] = None,
        input_image_path_2: Annotated[
            Optional[str],
            Field(description="Server path or filename of second input image."),
        ] = None,
        input_image_path_3: Annotated[
            Optional[str],
            Field(description="Server path or filename of third input image."),
        ] = None,
        reference_images: Annotated[
            Optional[str],
            Field(description="JSON array of additional reference image paths/filenames (up to 14 total)."),
        ] = None,
        reference_file_ids: Annotated[
            Optional[str],
            Field(description="JSON array of Gemini Files API IDs for multi-reference conditioning."),
        ] = None,
        mode: Annotated[
            Literal["auto", "generate", "edit"],
            Field(
                description="Operation mode: 'auto' (default), 'generate', or 'edit'. "
                "For advanced masked or multi-turn editing, prefer the dedicated `edit_image` tool."
            ),
        ] = "auto",
        skip_asset_check: Annotated[
            bool,
            Field(description="Skip optional Asset Intelligence pre-generation similarity check."),
        ] = False,
        output_name: Annotated[
            Optional[str],
            Field(description="Optional base filename for saved asset(s)."),
        ] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Generate new images or run single-image edits with Nano Banana 3 (default)."""
        selected_model = normalize_model_name(model) or MODEL_NANO_BANANA_3

        enhanced_service = get_enhanced_service()
        references_registry = load_references()

        # Collect input images from remote & local sources
        resolved_inputs = []
        used_named_references = False

        if image_url or image_base64 or asset_id:
            resolved = resolve_input_source(
                image_url=image_url,
                image_base64=image_base64,
                asset_id=asset_id,
            )
            if resolved:
                resolved_inputs.append(resolved)

        if reference_name:
            ref_path = resolve_reference(reference_name, references_registry)
            if not ref_path:
                raise ValidationError(
                    f"Unknown reference name '{reference_name}'. Available: {list(references_registry.keys())}"
                )
            resolved = resolve_input_source(image_path=ref_path)
            if resolved:
                resolved_inputs.append(resolved)
                used_named_references = True

        if reference_names:
            try:
                parsed_names = json.loads(reference_names)
                if not isinstance(parsed_names, list):
                    raise ValidationError("reference_names must be a JSON array of strings")
                for name in parsed_names:
                    if isinstance(name, str) and name.strip():
                        ref_path = resolve_reference(name.strip(), references_registry)
                        if not ref_path:
                            raise ValidationError(f"Unknown reference name '{name}'")
                        resolved = resolve_input_source(image_path=ref_path)
                        if resolved:
                            resolved_inputs.append(resolved)
                            used_named_references = True
            except json.JSONDecodeError as e:
                raise ValidationError(f"Invalid JSON in reference_names: {e}") from e

        for path in (input_image_path_1, input_image_path_2, input_image_path_3):
            if path:
                resolved = resolve_input_source(image_path=path)
                if resolved:
                    resolved_inputs.append(resolved)

        if reference_images:
            try:
                parsed_refs = json.loads(reference_images)
                if not isinstance(parsed_refs, list):
                    raise ValidationError("reference_images must be a JSON array of strings")
                for ref_path in parsed_refs:
                    if isinstance(ref_path, str) and ref_path.strip():
                        resolved = resolve_input_source(image_path=ref_path.strip())
                        if resolved:
                            resolved_inputs.append(resolved)
            except json.JSONDecodeError as e:
                raise ValidationError(f"Invalid JSON in reference_images: {e}") from e

        parsed_file_ids: List[str] = []
        if reference_file_ids:
            try:
                parsed_file_ids = json.loads(reference_file_ids)
                if not isinstance(parsed_file_ids, list) or not all(
                    isinstance(f, str) and f.strip() for f in parsed_file_ids
                ):
                    raise ValidationError("reference_file_ids must be a JSON array of non-empty strings")
            except json.JSONDecodeError as e:
                raise ValidationError(f"Invalid JSON in reference_file_ids: {e}") from e

        total_refs = len(resolved_inputs) + len(parsed_file_ids) + (1 if file_id else 0)
        if total_refs > MAX_INPUT_IMAGES:
            raise ValidationError(
                f"Maximum {MAX_INPUT_IMAGES} reference images allowed (received {total_refs})."
            )

        # Auto-detect mode
        detected_mode = mode
        if mode == "auto":
            if used_named_references:
                detected_mode = "generate"
            elif file_id and not resolved_inputs:
                detected_mode = "edit"
            elif len(resolved_inputs) == 1 and not parsed_file_ids:
                detected_mode = "edit"
            else:
                detected_mode = "generate"

        # Optional Asset Intelligence similarity pre-check
        asset_check_result = None
        if not skip_asset_check and detected_mode == "generate":
            asset_check_result = maybe_check_asset_catalog(
                prompt,
                subject=reference_name if used_named_references else None,
                aspect_ratio=aspect_ratio,
            )
            if asset_check_result and asset_check_result.get("action") == "reuse":
                matches = asset_check_result.get("matches") or []
                if matches and matches[0].get("similarity", 0) >= 0.8:
                    best = matches[0]
                    matched_id = best.get("id") or best.get("asset_id") or ""
                    dl_url = build_download_url(matched_id) if matched_id else ""
                    summary = (
                        f"🎯 **Existing Asset Found** (similarity {best['similarity']:.0%})\n"
                        f"- File: `{best.get('filepath', '')}`\n"
                        f"- Asset ID: `{matched_id}`\n"
                        + (f"- Download: `{dl_url}`\n" if dl_url else "")
                        + "\nSet `skip_asset_check=True` to force a new generation."
                    )
                    return ToolResult(
                        content=[TextContent(type="text", text=summary)],
                        structured_content={
                            "action": "reuse_existing",
                            "asset_check_hit": True,
                            "existing_asset": best,
                            "asset_id": matched_id,
                            "download_url": dl_url,
                        },
                    )

        # Execute edit or generate
        if detected_mode == "edit":
            if file_id and not resolved_inputs:
                thumbnails, metadata = enhanced_service.edit_image_by_file_id(
                    file_id=file_id,
                    edit_prompt=prompt,
                    aspect_ratio=aspect_ratio,
                    resolution=resolution,
                    background=background,
                    use_grounding=use_grounding,
                    model=selected_model,
                    thinking_level=thinking_level,
                    output_name=output_name,
                )
            elif resolved_inputs:
                primary = resolved_inputs[0]
                thumbnails, metadata = enhanced_service.edit_image(
                    instruction=prompt,
                    base_image_bytes=primary.data,
                    base_mime_type=primary.mime_type,
                    parent_file_id=primary.file_id or file_id,
                    aspect_ratio=aspect_ratio,
                    resolution=resolution,
                    background=background,
                    thinking_level=thinking_level,
                    use_grounding=use_grounding,
                    model=selected_model,
                    output_name=output_name,
                )
            else:
                raise ValidationError("Edit mode requires an input image or file_id.")
        else:
            input_pairs = [(img.base64_data, img.mime_type) for img in resolved_inputs] or None
            thumbnails, metadata = enhanced_service.generate_images(
                prompt=prompt,
                n=n,
                negative_prompt=negative_prompt,
                system_instruction=system_instruction,
                input_images=input_pairs,
                reference_file_ids=parsed_file_ids or None,
                aspect_ratio=aspect_ratio,
                resolution=resolution,
                background=background,
                brand_colors=brand_colors,
                use_grounding=use_grounding,
                model=selected_model,
                thinking_level=thinking_level,
                output_name=output_name,
            )

        input_paths = [img.file_path for img in resolved_inputs if img.file_path]
        maybe_catalog_external(metadata, prompt, selected_model, input_paths)

        verb = "Edited" if detected_mode == "edit" else "Generated"
        extra_lines = []
        if background:
            extra_lines.append(f"🎨 **Background:** {background}")
        if resolution:
            extra_lines.append(f"📐 **Resolution:** {resolution}")
        if use_grounding:
            extra_lines.append("🔍 **Grounding:** Google Search enabled")

        return build_asset_tool_result(
            title=f"{verb} {len(metadata)} image(s)",
            thumbnails=thumbnails,
            metadata=metadata,
            model=selected_model,
            extra_lines=extra_lines,
            extra_structured={
                "mode": detected_mode,
                "requested": n,
                "returned": len(metadata),
                "aspect_ratio": aspect_ratio,
                "resolution": resolution,
                "background": background,
                "grounding_enabled": use_grounding,
                "asset_check": asset_check_result,
            },
        )
