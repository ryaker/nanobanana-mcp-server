"""Core image generation tool for Nano Banana 3."""

import base64
import json
import os
from typing import Annotated, List, Optional

from fastmcp import Context, FastMCP
try:
    from fastmcp.tools import ToolResult
except ImportError:  # older fastmcp releases
    from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent
from pydantic import Field

from ..config.constants import MAX_INPUT_IMAGES
from ..config.references import load_references, resolve_reference
from ..core.exceptions import ValidationError
from ..services.catalog_client import get_catalog_client
from .job_runner import as_job
from .tool_helpers import (
    build_asset_tool_result,
    project_tags,
    get_enhanced_service,
    reference_paths_of,
    resolve_input_source,
)
from .tool_types import (
    RESOLUTION_HELP,
    AspectRatioType,
    BackgroundType,
    ResolutionType,
    TagsType,
    ThinkingLevelType,
)

_MAX_PDF_BYTES = 20 * 1024 * 1024


def _media_inputs(video_url: Optional[str], pdf: Optional[str]) -> List[dict]:
    """Video and document blocks used to ground a generation."""
    blocks = []
    if video_url:
        if not video_url.startswith("https://"):
            raise ValidationError("input_video_url must be an https URL (a YouTube link works)")
        blocks.append({"type": "video", "uri": video_url})
    if pdf:
        if pdf.startswith("https://"):
            blocks.append({"type": "document", "uri": pdf, "mime_type": "application/pdf"})
            return blocks
        if os.path.isfile(os.path.expanduser(pdf)):
            with open(os.path.expanduser(pdf), "rb") as f:
                data = f.read(_MAX_PDF_BYTES + 1)
        else:
            try:
                data = base64.b64decode(pdf.split("base64,", 1)[-1], validate=True)
            except ValueError as e:
                raise ValidationError(
                    "input_pdf must be an https URL, a server path, or base64 data"
                ) from e
        if not data.startswith(b"%PDF") or len(data) > _MAX_PDF_BYTES:
            raise ValidationError("input_pdf is not a PDF of 20 MB or less")
        blocks.append(
            {
                "type": "document",
                "data": base64.b64encode(data).decode(),
                "mime_type": "application/pdf",
            }
        )
    return blocks


def _json_list(raw: Optional[str], name: str) -> List[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValidationError(f"Invalid JSON in {name}: {e}") from e
    if not isinstance(parsed, list) or not all(isinstance(x, str) and x.strip() for x in parsed):
        raise ValidationError(f"{name} must be a JSON array of non-empty strings")
    return [x.strip() for x in parsed]


def register_generate_image_tool(server: FastMCP):
    """Register the generate_image tool with the FastMCP server."""

    @server.tool(
        annotations={
            "title": "Generate images with Nano Banana 3",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    @as_job()
    def generate_image(
        prompt: Annotated[
            str,
            Field(
                description="Detailed image prompt (subject, composition, lighting, style, exact text, HEX colors).",
                min_length=1,
                max_length=8192,
            ),
        ],
        n: Annotated[int, Field(description="Number of images to generate (1-14).", ge=1, le=14)] = 1,
        negative_prompt: Annotated[
            Optional[str], Field(description="Elements or styles to avoid.", max_length=1024)
        ] = None,
        system_instruction: Annotated[
            Optional[str], Field(description="Optional tone/style instruction.", max_length=512)
        ] = None,
        aspect_ratio: Annotated[
            Optional[AspectRatioType],
            Field(
                description="Output aspect ratio: these 14 are all the API accepts (custom ratios "
                "such as 2:1 are rejected)."
            ),
        ] = None,
        resolution: Annotated[
            Optional[ResolutionType],
            Field(description="Output resolution (default 1K). " + RESOLUTION_HELP),
        ] = None,
        background: Annotated[
            Optional[BackgroundType],
            Field(description="'auto', 'opaque', or 'transparent' (true RGBA PNG)."),
        ] = None,
        brand_colors: Annotated[
            Optional[List[str]],
            Field(description="Exact HEX colors for brand consistency, e.g. ['#0F172A', '#38BDF8']."),
        ] = None,
        thinking_level: Annotated[
            Optional[ThinkingLevelType],
            Field(
                description="'minimal', 'medium' (default), or 'high'. Use high for dense text and "
                "exact layouts; it takes longer and returns a job_id."
            ),
        ] = None,
        use_grounding: Annotated[
            bool,
            Field(description="Ground the image in Google Web + Image Search (real places, current facts)."),
        ] = False,
        # Reference images: any source, up to 14 in total
        image_url: Annotated[
            Optional[str], Field(description="Remote HTTPS URL of a reference image.")
        ] = None,
        image_base64: Annotated[
            Optional[str], Field(description="Base64 or data URI of a reference image.")
        ] = None,
        asset_id: Annotated[
            Optional[str],
            Field(description="asset_id returned by an earlier call (or an image catalog id)."),
        ] = None,
        catalog_id: Annotated[
            Optional[str],
            Field(description="Image catalog id of an existing image to use as a reference."),
        ] = None,
        catalog_ids: Annotated[
            Optional[str], Field(description="JSON array of image catalog ids to use as references.")
        ] = None,
        reference_name: Annotated[
            Optional[str], Field(description="Named character/brand reference from the server registry.")
        ] = None,
        reference_names: Annotated[
            Optional[str], Field(description="JSON array of named references from the registry.")
        ] = None,
        input_image_path_1: Annotated[
            Optional[str], Field(description="Server path or filename of a reference image.")
        ] = None,
        input_image_path_2: Annotated[
            Optional[str], Field(description="Server path or filename of a second reference image.")
        ] = None,
        input_image_path_3: Annotated[
            Optional[str], Field(description="Server path or filename of a third reference image.")
        ] = None,
        reference_images: Annotated[
            Optional[str],
            Field(description="JSON array of more reference image paths or filenames (14 total max)."),
        ] = None,
        skip_asset_check: Annotated[
            bool,
            Field(description="Skip the image catalog similarity check that suggests reusing an existing image."),
        ] = False,
        output_name: Annotated[
            Optional[str], Field(description="Optional base filename for saved image(s).")
        ] = None,
        input_video_url: Annotated[
            Optional[str], Field(description="https video or YouTube link to ground the image in.")
        ] = None,
        input_pdf: Annotated[
            Optional[str],
            Field(description="PDF to ground the image in: https URL, server path, or base64."),
        ] = None,
        tags: Annotated[TagsType, Field(description="Catalog tags for the outputs.")] = None,
        project: Annotated[
            Optional[str], Field(description="Project name, saved as the tag project:<name>.")
        ] = None,
        subject: Annotated[
            Optional[str], Field(description="Catalog subject, e.g. a character name.")
        ] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Generate images with Nano Banana 3, optionally guided by reference images from any source.

        To change an existing image, use edit_image (it supports masks and multi-turn edits).
        """
        enhanced_service = get_enhanced_service()
        registry = load_references()

        resolved_inputs = []
        used_named_references = False

        if image_url or image_base64 or asset_id or catalog_id:
            resolved = resolve_input_source(
                image_url=image_url,
                image_base64=image_base64,
                asset_id=asset_id,
                catalog_id=catalog_id,
            )
            if resolved:
                resolved_inputs.append(resolved)

        for cid in _json_list(catalog_ids, "catalog_ids"):
            resolved = resolve_input_source(catalog_id=cid)
            if resolved:
                resolved_inputs.append(resolved)

        names = ([reference_name] if reference_name else []) + _json_list(
            reference_names, "reference_names"
        )
        for name in names:
            ref_path = resolve_reference(name, registry)
            if not ref_path:
                raise ValidationError(
                    f"Unknown reference name '{name}'. Available: {list(registry.keys())}"
                )
            if ref_path.startswith("catalog:"):
                resolved = resolve_input_source(catalog_id=ref_path)
            else:
                resolved = resolve_input_source(image_path=ref_path)
            if resolved:
                resolved_inputs.append(resolved)
                used_named_references = True

        for path in [input_image_path_1, input_image_path_2, input_image_path_3] + _json_list(
            reference_images, "reference_images"
        ):
            if path:
                resolved = resolve_input_source(image_path=path)
                if resolved:
                    resolved_inputs.append(resolved)

        if len(resolved_inputs) > MAX_INPUT_IMAGES:
            raise ValidationError(
                f"Maximum {MAX_INPUT_IMAGES} reference images allowed (received {len(resolved_inputs)})."
            )

        # Offer an existing catalog image instead of generating a near-duplicate.
        extra_inputs = _media_inputs(input_video_url, input_pdf)
        if not skip_asset_check and not resolved_inputs and not extra_inputs:
            check = get_catalog_client().check_similar(
                prompt,
                subject=reference_name if used_named_references else None,
                aspect_ratio=aspect_ratio,
            )
            matches = (check or {}).get("matches") or []
            if check and check.get("action") == "reuse" and matches:
                best = matches[0]
                if best.get("similarity", 0) >= 0.8:
                    matched_id = best.get("id") or best.get("asset_id") or ""
                    link = get_catalog_client().download_link(matched_id) if matched_id else None
                    summary = (
                        f"🎯 **Existing image found in the catalog** (similarity {best['similarity']:.0%})\n"
                        f"- Catalog id: {matched_id}\n"
                        + (f"- Download: {link}\n" if link else "")
                        + "\nUse it as an input with catalog_id, or set skip_asset_check=true to generate a new one."
                    )
                    return ToolResult(
                        content=[TextContent(type="text", text=summary)],
                        structured_content={
                            "action": "reuse_existing",
                            "asset_check_hit": True,
                            "existing_asset": best,
                            "catalog_id": matched_id,
                            "download_url": link,
                        },
                    )

        thumbnails, metadata = enhanced_service.generate_images(
            prompt=prompt,
            n=n,
            negative_prompt=negative_prompt,
            system_instruction=system_instruction,
            input_images=[(img.data, img.mime_type) for img in resolved_inputs] or None,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            background=background,
            brand_colors=brand_colors,
            use_grounding=use_grounding,
            thinking_level=thinking_level,
            output_name=output_name,
            reference_paths=reference_paths_of(resolved_inputs),
            extra_inputs=extra_inputs or None,
            tags=project_tags(tags, project) or None,
            subject=subject,
        )
        return build_asset_tool_result(
            title=f"Generated {len(metadata)} image(s)",
            thumbnails=thumbnails,
            metadata=metadata,
            extra_structured={"used_named_references": used_named_references},
        )
