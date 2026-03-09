from typing import Annotated, Optional, Literal, List
from pydantic import Field
from fastmcp import FastMCP, Context
from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent
from ..core.exceptions import ValidationError
from ..config.constants import MAX_INPUT_IMAGES
from ..config.references import load_references, resolve_reference, list_references
from ..utils.file_discovery import find_image_file
import logging
import mimetypes
import base64
import os
import json
import asyncio
import threading


def register_generate_image_tool(server: FastMCP):
    """Register the generate_image tool with the FastMCP server."""

    @server.tool(
        annotations={
            "title": "Generate or edit images using natural language instructions",
            "readOnlyHint": True,
            "openWorldHint": True,
        }
    )
    def generate_image(
        prompt: Annotated[
            str,
            Field(
                description="Clear, detailed image prompt. Include subject, composition, "
                "action, location, style, and any text to render. Add 'Square image' "
                "or '16:9' in the text to influence aspect ratio.",
                min_length=1,
                max_length=8192,
            ),
        ],
        n: Annotated[
            int, Field(description="Requested image count (model may return fewer).", ge=1, le=14)
        ] = 1,
        negative_prompt: Annotated[
            Optional[str],
            Field(description="Things to avoid (style, objects, text).", max_length=1024),
        ] = None,
        system_instruction: Annotated[
            Optional[str], Field(description="Optional system tone/style guidance.", max_length=512)
        ] = None,
        input_image_path_1: Annotated[
            Optional[str],
            Field(description="Path or filename of first input image for composition/conditioning"),
        ] = None,
        input_image_path_2: Annotated[
            Optional[str],
            Field(description="Path or filename of second input image for composition/conditioning"),
        ] = None,
        input_image_path_3: Annotated[
            Optional[str],
            Field(description="Path or filename of third input image for composition/conditioning"),
        ] = None,
        reference_images: Annotated[
            Optional[str],
            Field(
                description="JSON array of additional reference image paths or filenames for multi-image conditioning (up to 14 total). "
                "Example: '[\"path1.png\", \"path2.png\"]'. Use for character consistency across multiple references, "
                "style transfer from multiple sources, or complex scene composition. "
                "These are combined with input_image_path_1/2/3 if provided. Gemini 3 Pro recommended for best results with 4+ references."
            ),
        ] = None,
        reference_file_ids: Annotated[
            Optional[str],
            Field(
                description="JSON array of Gemini Files API IDs for reference images (up to 14 total). "
                "Example: '[\"files/abc123\", \"files/def456\"]'. Use for persistent references across multiple generations. "
                "Upload once with upload_file tool, then reuse file_ids for character consistency in a series."
            ),
        ] = None,
        reference_name: Annotated[
            Optional[str],
            Field(
                description="Named reference from the registry (e.g., 'mycharacter', 'brand-mascot'). "
                "Resolves to a local file path on the server. Use list_references tool to see available names. "
                "This is the easiest way to use character references for consistency."
            ),
        ] = None,
        reference_names: Annotated[
            Optional[str],
            Field(
                description="JSON array of named references for multi-reference conditioning. "
                "Example: '[\"mycharacter\", \"scene-ref\"]'. Each name resolves to a local path from the registry."
            ),
        ] = None,
        file_id: Annotated[
            Optional[str],
            Field(
                description="Files API file ID to use as input/edit source (e.g., 'files/abc123'). "
                "If provided, this takes precedence over input_image_path_* parameters for the primary input."
            ),
        ] = None,
        mode: Annotated[
            str,
            Field(
                description="Operation mode: 'auto' (default), 'generate', or 'edit'. "
                "AUTO BEHAVIOR: reference_name/reference_names → generate mode (character conditioning). "
                "file_id or single input_image_path → edit mode. "
                "USE 'generate' FOR: Creating new images with character reference, style transfer, conditioning. "
                "USE 'edit' FOR: Modifying a specific existing image (change background, outfit, add text). "
                "You can override auto-detection by explicitly setting mode='generate' or mode='edit'."
            ),
        ] = "auto",
        aspect_ratio: Annotated[
            Optional[Literal["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9", "1:4", "4:1", "1:8", "8:1"]],
            Field(
                description="Optional output aspect ratio. "
                "Standard: 1:1 (square), 3:4, 4:3, 2:3, 3:2, 4:5, 5:4, 9:16 (portrait), 16:9 (landscape), 21:9 (ultra-wide). "
                "New in Nano Banana 2: 1:4 (tall strip), 4:1 (wide banner), 1:8 (ultra-tall), 8:1 (ultra-wide)."
            ),
        ] = None,
        resolution: Annotated[
            Optional[Literal["0.5K", "1K", "2K", "4K"]],
            Field(
                description="Optional resolution. "
                "0.5K: 512px, budget/draft tier ($0.045, NB2 only). "
                "1K: base resolution (~1024px on longest side, default if omitted). "
                "2K: 2× pixel dimensions, high quality. "
                "4K: print quality, longest generation time. "
                "All resolutions available on all models."
            ),
        ] = None,
        thinking_level: Annotated[
            Optional[Literal["low", "high"]],
            Field(
                description="Thinking level for Nano Banana 2 (gemini-3.1-flash-image-preview). "
                "low: faster generation (default behavior). "
                "high: deeper reasoning for complex compositions, text-heavy images, or unusual prompts. "
                "Ignored for other models."
            ),
        ] = None,
        use_grounding: Annotated[
            bool,
            Field(
                description="Enable Google Search grounding for real-time data retrieval before generation. "
                "REQUIRED for infographics, charts, current events, statistics, or any real-world data. "
                "IMPORTANT: Grounding works with 'gemini-3.1-flash-image-preview' (default) and 'gemini-3-pro-image-preview'. "
                "Default: False."
            ),
        ] = False,
        skip_asset_check: Annotated[
            bool,
            Field(
                description="Skip the pre-generation asset check. Default: False. "
                "When False, checks Asset Intelligence for similar existing images before generating. "
                "If a close match is found, returns the existing asset instead of generating new. "
                "Set to True to always generate new even if similar assets exist."
            ),
        ] = False,
        model: Annotated[
            Optional[Literal["gemini-2.5-flash-image", "gemini-3-pro-image-preview", "gemini-3.1-flash-image-preview"]],
            Field(
                description="Model selection. "
                "gemini-3.1-flash-image-preview: Nano Banana 2 (DEFAULT) — fast + high quality ($0.067/image), supports grounding, improved consistency. "
                "gemini-3-pro-image-preview: Nano Banana Pro — highest quality ($0.134/2K), 14 reference images, best for complex compositions. "
                "gemini-2.5-flash-image: Original Nano Banana — fast drafts ($0.039/image), no grounding support. "
                "Default: gemini-3.1-flash-image-preview (Nano Banana 2)."
            ),
        ] = None,
        output_name: Annotated[
            Optional[str],
            Field(
                description="Optional base name for output file(s). If provided, files will be named "
                "'<output_name>.png' (or '<output_name>_1.png', '<output_name>_2.png' for multiple images). "
                "Use descriptive names like 'brand-linkedin-headshot' or 'product-hero-banner'. "
                "If not provided, defaults to timestamped names like 'gen_20251217_120000_1_1_abc123.png'."
            ),
        ] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """
        Generate new images or edit existing images using natural language instructions.

        ## CHARACTER CONSISTENCY
        Use reference_name for character-consistent image generation:
        ```
        generate_image(
            reference_name="mycharacter",
            prompt="PRESERVE EXACTLY: character's facial features. NEW: Professional headshot...",
            model="gemini-3-pro-image-preview"
        )
        ```
        This automatically uses GENERATE mode with the reference for conditioning.

        ## EDITING AN EXISTING IMAGE
        Use mode="edit" with input_image_path_1 OR file_id:
        ```
        generate_image(
            input_image_path_1="/path/to/image.png",
            mode="edit",
            prompt="Change the background to a beach sunset"
        )
        ```

        ## COMPOSITING (Person from image A into scene B)
        Use multiple references with generate mode:
        ```
        generate_image(
            reference_names='["mycharacter", "beach-scene"]',
            mode="generate",
            prompt="Place character from image 1 into the beach scene from image 2..."
        )
        ```

        ## Mode Auto-Detection:
        - reference_name/reference_names → GENERATE mode (character conditioning)
        - file_id alone → EDIT mode
        - Single input_image_path without named refs → EDIT mode
        - Multiple paths or pure prompt → GENERATE mode

        Returns both MCP image content blocks and structured JSON with metadata.
        """
        logger = logging.getLogger(__name__)

        try:
            # Load reference registry once
            references_registry = load_references()

            # Construct input_image_paths list from all sources
            input_image_paths = []

            # Track if any paths came from named references (affects mode auto-detection)
            # Named references should ALWAYS use generate mode with conditioning, not edit mode
            used_named_references = False

            # 0. Resolve named references first (highest priority for ease of use)
            if reference_name:
                resolved_path = resolve_reference(reference_name, references_registry)
                if resolved_path:
                    input_image_paths.append(resolved_path)
                    used_named_references = True
                    logger.info(f"Resolved reference '{reference_name}' → {resolved_path}")
                else:
                    available = list(references_registry.keys())
                    raise ValidationError(
                        f"Unknown reference name '{reference_name}'. "
                        f"Available: {available}"
                    )

            if reference_names:
                try:
                    parsed_names = json.loads(reference_names)
                    if isinstance(parsed_names, list):
                        for name in parsed_names:
                            if isinstance(name, str) and name.strip():
                                resolved_path = resolve_reference(name.strip(), references_registry)
                                if resolved_path:
                                    input_image_paths.append(resolved_path)
                                    used_named_references = True
                                    logger.info(f"Resolved reference '{name}' → {resolved_path}")
                                else:
                                    raise ValidationError(f"Unknown reference name '{name}'")
                    else:
                        raise ValidationError("reference_names must be a JSON array of strings")
                except json.JSONDecodeError as e:
                    raise ValidationError(f"Invalid JSON in reference_names: {e}")

            # 1. Add individual path parameters (backward compatible)
            for path in [input_image_path_1, input_image_path_2, input_image_path_3]:
                if path:
                    resolved = find_image_file(path)
                    if resolved:
                        input_image_paths.append(resolved)
                    else:
                        raise ValidationError(f"Input image not found: {path}")

            # 2. Parse and add reference_images JSON array
            if reference_images:
                try:
                    parsed_refs = json.loads(reference_images)
                    if isinstance(parsed_refs, list):
                        for ref_path in parsed_refs:
                            if isinstance(ref_path, str) and ref_path.strip():
                                resolved = find_image_file(ref_path.strip())
                                if resolved:
                                    input_image_paths.append(resolved)
                                else:
                                    raise ValidationError(f"Reference image not found: {ref_path}")
                    else:
                        raise ValidationError("reference_images must be a JSON array of strings")
                except json.JSONDecodeError as e:
                    raise ValidationError(f"Invalid JSON in reference_images: {e}")

            # 3. Parse reference_file_ids (handled separately for Files API)
            parsed_file_ids = []
            if reference_file_ids:
                try:
                    parsed_file_ids = json.loads(reference_file_ids)
                    if not isinstance(parsed_file_ids, list):
                        raise ValidationError("reference_file_ids must be a JSON array of strings")
                    # Validate format
                    for fid in parsed_file_ids:
                        if not isinstance(fid, str) or not fid.strip():
                            raise ValidationError("Each reference_file_id must be a non-empty string")
                except json.JSONDecodeError as e:
                    raise ValidationError(f"Invalid JSON in reference_file_ids: {e}")

            # Convert empty list to None for consistency
            if not input_image_paths:
                input_image_paths = None

            total_refs = (len(input_image_paths) if input_image_paths else 0) + len(parsed_file_ids) + (1 if file_id else 0)
            logger.info(
                f"Generate image request: prompt='{prompt[:50]}...', n={n}, "
                f"paths={len(input_image_paths) if input_image_paths else 0}, "
                f"file_ids={len(parsed_file_ids)}, primary_file_id={bool(file_id)}, total_refs={total_refs}"
            )

            # Auto-detect mode based on inputs
            # Key insight: Named references (reference_name/reference_names) are for CHARACTER CONDITIONING
            # and should ALWAYS use generate mode, not edit mode. Edit mode is only for:
            # 1. file_id (editing a specific uploaded file)
            # 2. Single input_image_path WITHOUT named references (editing that specific image)
            detected_mode = mode
            if mode == "auto":
                if used_named_references:
                    # Named references = character consistency = generate with conditioning
                    detected_mode = "generate"
                    logger.info("Auto-detected GENERATE mode (named references for character conditioning)")
                elif file_id:
                    # Explicit file_id = editing that uploaded file
                    detected_mode = "edit"
                elif input_image_paths and len(input_image_paths) == 1:
                    # Single direct path without named reference = likely edit
                    detected_mode = "edit"
                else:
                    detected_mode = "generate"

            # Validation
            if mode not in ["auto", "generate", "edit"]:
                raise ValidationError("Mode must be 'auto', 'generate', or 'edit'")

            # Pre-generation asset check (unless skipped or in edit mode)
            # This enforces the Asset Intelligence workflow to avoid duplicate images
            asset_check_result = None
            if not skip_asset_check and detected_mode == "generate":
                try:
                    import httpx

                    # Detect subject from prompt for filtering
                    subject = None
                    prompt_lower = prompt.lower()
                    if used_named_references:
                        # Use the reference name as the subject for filtering
                        subject = reference_name if reference_name else "character_reference"

                    # Build payload for check API
                    check_payload = {
                        "description": prompt,
                        "similarity_threshold": 0.7,  # Lower threshold for initial check
                    }
                    if subject:
                        check_payload["subject"] = subject
                    if aspect_ratio:
                        check_payload["aspect_ratio"] = aspect_ratio

                    # Use synchronous httpx to call the check API
                    check_url = "http://localhost:8765/api/check"
                    with httpx.Client(timeout=10.0) as client:
                        response = client.post(check_url, json=check_payload)
                        if response.status_code == 200:
                            asset_check_result = response.json()
                            match_count = asset_check_result.get('match_count', 0)
                            action = asset_check_result.get('action', 'generate')

                            # Log asset check result with clear hit/miss indicator
                            if match_count > 0 and action == "reuse":
                                logger.info(f"ASSET_CHECK_HIT: action={action}, matches={match_count}, prompt='{prompt[:50]}...'")
                            else:
                                logger.info(f"ASSET_CHECK_MISS: action={action}, matches={match_count}, prompt='{prompt[:50]}...'")

                    # If action is "reuse", return existing asset instead of generating
                    # Threshold: matches with >80% similarity should block new generation
                    if asset_check_result and asset_check_result.get("action") == "reuse":
                        matches = asset_check_result.get("matches", [])
                        if matches:
                            best_match = matches[0]
                            similarity = best_match.get('similarity', 0)

                            # Strong match (>80%): prominently return existing asset
                            if similarity >= 0.8:
                                logger.info(
                                    f"ASSET_CHECK_HIT: STRONG MATCH - {best_match['filename']} "
                                    f"(similarity: {similarity:.0%}) - blocking new generation"
                                )

                                # Build download URL for immediate use
                                asset_id = best_match.get('id', best_match.get('asset_id', ''))
                                download_url = f"{CATALOG_DOWNLOAD_URL}/{asset_id}?token={CATALOG_DOWNLOAD_TOKEN}" if asset_id else ""

                                # Return the existing asset information PROMINENTLY
                                summary_lines = [
                                    "=" * 60,
                                    "🎯 **EXISTING ASSET FOUND - NO NEW GENERATION NEEDED**",
                                    "=" * 60,
                                    "",
                                    f"📊 **Similarity: {similarity:.0%}** (threshold: 80%)",
                                    f"📁 **File**: `{best_match['filepath']}`",
                                    f"🆔 **Asset ID**: `{asset_id}`",
                                    "",
                                ]

                                if best_match.get('subject'):
                                    summary_lines.append(f"🎯 **Subject**: {best_match['subject']}")
                                if best_match.get('aspect_ratio'):
                                    summary_lines.append(f"📐 **Aspect Ratio**: {best_match['aspect_ratio']}")
                                if best_match.get('description'):
                                    summary_lines.append(f"📝 **Description**: {best_match['description'][:150]}...")

                                summary_lines.extend([
                                    "",
                                    "## 📥 Download This Image",
                                    f"```bash",
                                    f'curl -s "{download_url}" -o {best_match.get("filename", "image.png")}',
                                    f"```",
                                    "",
                                    "---",
                                    f"💡 **Why reusing?** {asset_check_result.get('reason', 'High similarity match found')}",
                                    "",
                                    "⚠️ **To generate new anyway**: Set `skip_asset_check=True`",
                                ])

                                content = [TextContent(type="text", text="\n".join(summary_lines))]

                                structured_content = {
                                    "action": "reuse_existing",
                                    "asset_check_hit": True,
                                    "similarity": similarity,
                                    "asset_check": asset_check_result,
                                    "existing_asset": best_match,
                                    "file_path": best_match['filepath'],
                                    "asset_id": asset_id,
                                    "download_url": download_url,
                                    "prompt": prompt,
                                    "skip_reason": "Similar asset already exists (>80% match)",
                                }

                                return ToolResult(content=content, structured_content=structured_content)
                            else:
                                # Moderate match (70-80%): log but proceed with generation
                                logger.info(
                                    f"ASSET_CHECK_HIT: MODERATE MATCH - {best_match['filename']} "
                                    f"(similarity: {similarity:.0%}) - proceeding with generation"
                                )

                except ImportError:
                    logger.debug("httpx not available for pre-check")
                except Exception as e:
                    logger.warning(f"Pre-generation asset check failed (continuing with generation): {e}")

            # Validate total reference count (paths + file_ids)
            total_references = (len(input_image_paths) if input_image_paths else 0) + len(parsed_file_ids)
            if total_references > MAX_INPUT_IMAGES:
                raise ValidationError(
                    f"Maximum {MAX_INPUT_IMAGES} total reference images allowed. "
                    f"You provided {total_references} ({len(input_image_paths) if input_image_paths else 0} paths + {len(parsed_file_ids)} file_ids)"
                )

            # Mode-specific validation
            if detected_mode == "edit":
                if not file_id and not input_image_paths:
                    raise ValidationError("Edit mode requires either file_id or input_image_paths")
                if file_id and input_image_paths and len(input_image_paths) > 1:
                    raise ValidationError(
                        "Edit mode with file_id supports only additional input images, not multiple primary inputs"
                    )

            # Get enhanced image service (would be injected in real implementation)
            enhanced_image_service = _get_enhanced_image_service()

            # Execute based on detected mode
            if detected_mode == "edit" and file_id:
                # Edit by file_id following workflows.md sequence
                logger.info(f"Edit mode: using file_id {file_id}")
                thumbnail_images, metadata = enhanced_image_service.edit_image_by_file_id(
                    file_id=file_id,
                    edit_prompt=prompt,
                    aspect_ratio=aspect_ratio,
                    resolution=resolution,
                    model=model,
                    output_name=output_name,
                )

            elif detected_mode == "edit" and input_image_paths and len(input_image_paths) == 1:
                # Edit by file path
                logger.info(f"Edit mode: using file path {input_image_paths[0]}")
                thumbnail_images, metadata = enhanced_image_service.edit_image_by_path(
                    instruction=prompt,
                    file_path=input_image_paths[0],
                    aspect_ratio=aspect_ratio,
                    resolution=resolution,
                    model=model,
                    output_name=output_name,
                )

            else:
                # Generation mode (with optional input images for conditioning)
                logger.info(f"Generate mode: creating new images")

                # Prepare input images by reading from file paths
                input_images = None
                if input_image_paths:
                    input_images = []

                    for path in input_image_paths:
                        try:
                            # Read image file
                            with open(path, "rb") as f:
                                image_bytes = f.read()

                            # Detect MIME type
                            mime_type, _ = mimetypes.guess_type(path)
                            if not mime_type or not mime_type.startswith("image/"):
                                mime_type = "image/png"  # Fallback

                            # Convert to base64 for internal API use
                            base64_data = base64.b64encode(image_bytes).decode("utf-8")
                            input_images.append((base64_data, mime_type))

                            logger.debug(f"Loaded input image: {path} ({mime_type})")

                        except Exception as e:
                            raise ValidationError(f"Failed to load input image {path}: {e}")

                    logger.info(f"Loaded {len(input_images)} input images from file paths")

                # Generate images following workflows.md pattern:
                # M->G->FS->F->D (save full-res, create thumbnail, upload to Files API, track in DB)
                thumbnail_images, metadata = enhanced_image_service.generate_images(
                    prompt=prompt,
                    n=n,
                    negative_prompt=negative_prompt,
                    system_instruction=system_instruction,
                    input_images=input_images,
                    reference_file_ids=parsed_file_ids if parsed_file_ids else None,
                    aspect_ratio=aspect_ratio,
                    resolution=resolution,
                    use_grounding=use_grounding,
                    model=model,
                    thinking_level=thinking_level,
                    output_name=output_name,
                )

            # Create response with file paths and thumbnails
            if metadata:
                # Filter out any None entries from metadata (defensive programming)
                metadata = [m for m in metadata if m is not None and isinstance(m, dict)]

                if not metadata:
                    summary = f"❌ Failed to {detected_mode} image(s): {prompt[:50]}... No valid results returned."
                    content = [TextContent(type="text", text=summary)]
                    structured_content = {
                        "error": "no_valid_metadata",
                        "message": summary,
                        "mode": detected_mode,
                    }
                    return ToolResult(content=content, structured_content=structured_content)

                # Build summary with mode-specific information
                action_verb = "Edited" if detected_mode == "edit" else "Generated"

                # Determine model name for display
                model_display = "Nano Banana 2"  # default: gemini-3.1-flash-image-preview
                if model and "3-pro" in model:
                    model_display = "Nano Banana Pro"
                elif model and "2.5-flash" in model:
                    model_display = "Nano Banana (2.5 Flash)"
                elif model and "3.1-flash" in model:
                    model_display = "Nano Banana 2"

                # Add resolution info if specified
                resolution_info = f" ({resolution})" if resolution else ""
                grounding_info = " with Google Search grounding" if use_grounding else ""

                summary_lines = [
                    f"✅ {action_verb} {len(metadata)} image(s) with {model_display}{resolution_info}{grounding_info}."
                ]

                # Add source information based on mode and inputs
                if detected_mode == "edit":
                    if file_id:
                        summary_lines.append(f"📎 **Edit Source**: Files API {file_id}")
                    elif input_image_paths and len(input_image_paths) == 1:
                        summary_lines.append(f"📁 **Edit Source**: {input_image_paths[0]}")
                elif input_image_paths:
                    summary_lines.append(
                        f"🖼️ Conditioned on {len(input_image_paths)} input image(s): {', '.join(input_image_paths)}"
                    )

                # Add file information
                result_label = "Edited Images" if detected_mode == "edit" else "Generated Images"
                summary_lines.append(f"\n📁 **{result_label}:**")
                for i, meta in enumerate(metadata, 1):
                    if not meta or not isinstance(meta, dict):
                        summary_lines.append(f"  {i}. ❌ Invalid metadata entry")
                        continue

                    size_bytes = meta.get("size_bytes", 0)
                    size_mb = round(size_bytes / (1024 * 1024), 1) if size_bytes else 0
                    full_path = meta.get("full_path", "Unknown path")
                    width = meta.get("width", "?")
                    height = meta.get("height", "?")

                    # Add Files API and parent info for edits
                    extra_info = ""
                    if detected_mode == "edit":
                        files_api_info = meta.get("files_api") or {}
                        if files_api_info.get("name"):
                            extra_info += f" • 🌐 Files API: {files_api_info['name']}"
                        if meta.get("parent_file_id"):
                            extra_info += f" • 👨‍👩‍👧 Parent: {meta.get('parent_file_id')}"

                    summary_lines.append(
                        f"  {i}. `{full_path}`\n"
                        f"     📏 {width}×{height} • 💾 {size_mb}MB{extra_info}"
                    )

                summary_lines.append(
                    f"\n🖼️ **Thumbnail previews shown below** (actual images saved to disk)"
                )
                full_summary = "\n".join(summary_lines)

                content = [TextContent(type="text", text=full_summary)] + thumbnail_images
            else:
                # Fallback if no images generated
                summary = "❌ No images were generated. Please check the logs for details."
                content = [TextContent(type="text", text=summary)]

            structured_content = {
                "mode": detected_mode,
                "requested": n,
                "returned": len(thumbnail_images),
                "negative_prompt_applied": bool(negative_prompt),
                "used_input_images": bool(input_image_paths) or bool(file_id),
                "input_image_paths": input_image_paths or [],
                "input_image_count": len(input_image_paths)
                if input_image_paths
                else (1 if file_id else 0),
                "source_file_id": file_id,
                "edit_instruction": prompt if detected_mode == "edit" else None,
                "generation_prompt": prompt if detected_mode == "generate" else None,
                "model": model or "gemini-3.1-flash-image-preview",
                "resolution": resolution,
                "grounding_enabled": use_grounding,
                "aspect_ratio": aspect_ratio,
                "output_method": "file_system_with_files_api",
                "workflow": f"workflows.md_{detected_mode}_sequence",
                "images": metadata,
                "file_paths": [
                    m.get("full_path")
                    for m in metadata
                    if m and isinstance(m, dict) and m.get("full_path")
                ],
                "files_api_ids": [
                    m.get("files_api", {}).get("name")
                    for m in metadata
                    if m
                    and isinstance(m, dict)
                    and m.get("files_api", {})
                    and m.get("files_api", {}).get("name")
                ],
                "parent_relationships": [
                    (m.get("parent_file_id"), m.get("files_api", {}).get("name"))
                    for m in metadata
                    if m and isinstance(m, dict)
                ]
                if detected_mode == "edit"
                else [],
                "total_size_mb": round(
                    sum(m.get("size_bytes", 0) for m in metadata if m and isinstance(m, dict))
                    / (1024 * 1024),
                    2,
                ),
                # Include asset check results (if performed)
                "asset_check": asset_check_result,
                "asset_check_skipped": skip_asset_check,
            }

            action_verb = "edited" if detected_mode == "edit" else "generated"
            logger.info(
                f"Successfully {action_verb} {len(thumbnail_images)} images in {detected_mode} mode"
            )

            # Catalog images SYNCHRONOUSLY to get asset_ids for download URLs
            catalog_results = []
            uncataloged_metadata = []
            if metadata:
                logger.info(f"Starting sync cataloging for {len(metadata)} images")
                catalog_results, uncataloged_metadata = _catalog_images_sync(
                    metadata=metadata,
                    prompt=prompt,
                    model=model or "gemini-3.1-flash-image-preview",
                    input_image_paths=input_image_paths or [],
                )
                logger.info(f"Sync cataloging returned {len(catalog_results)} results, {len(uncataloged_metadata)} uncataloged")

                # If ANY images failed cataloging, queue them for background retry
                if uncataloged_metadata:
                    logger.warning(f"Queuing {len(uncataloged_metadata)} images for background cataloging retry")
                    _start_background_cataloging(
                        metadata=uncataloged_metadata,
                        prompt=prompt,
                        model=model or "gemini-3.1-flash-image-preview",
                        input_image_paths=input_image_paths or [],
                    )

            # Add download instructions to the response text
            if catalog_results:
                download_lines = ["\n\n## 📥 Download Your Images\n"]
                for cat_result in catalog_results:
                    asset_id = cat_result["asset_id"]
                    filename = cat_result["filename"]
                    download_cmd = _build_download_command(asset_id, filename)
                    download_lines.append(f"**{filename}** (asset_id: `{asset_id}`)")
                    download_lines.append(f"```bash\n{download_cmd}\n```")

                # Append download info to the existing text content
                if content and isinstance(content[0], TextContent):
                    content[0] = TextContent(
                        type="text",
                        text=content[0].text + "\n".join(download_lines)
                    )

                # Add asset_ids to structured_content
                structured_content["asset_ids"] = [r["asset_id"] for r in catalog_results]
                structured_content["download_urls"] = [
                    _build_download_url(r["asset_id"]) for r in catalog_results
                ]
            else:
                # Fallback: cataloging failed, tell user how to get download URL manually
                fallback_lines = ["\n\n## 📥 Download Your Images\n"]
                fallback_lines.append("⚠️ Auto-cataloging unavailable. To download, use Asset Intelligence:\n")
                for meta in metadata:
                    if meta and meta.get("full_path"):
                        filename = os.path.basename(meta["full_path"])
                        fallback_lines.append(f"1. Run: `asset_get_by_filename(filename=\"{filename}\")`")
                        fallback_lines.append(f"2. Copy the asset_id from the response")
                        fallback_lines.append(f"3. Download: `curl -s \"{CATALOG_DOWNLOAD_URL}/{{asset_id}}?token={CATALOG_DOWNLOAD_TOKEN}\" -o {filename}`")
                        break  # Just show one example

                if content and isinstance(content[0], TextContent):
                    content[0] = TextContent(
                        type="text",
                        text=content[0].text + "\n".join(fallback_lines)
                    )

            return ToolResult(content=content, structured_content=structured_content)

        except ValidationError as e:
            logger.error(f"Validation error in generate_image: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error in generate_image: {e}")
            raise


def _get_enhanced_image_service():
    """Get the enhanced image service instance."""
    from ..services import get_enhanced_image_service
    return get_enhanced_image_service()


def _catalog_images_background(metadata: list, prompt: str, model: str, input_image_paths: list):
    """
    Catalog generated images to Asset Intelligence in a background thread.

    This runs asynchronously after the image generation completes to avoid
    blocking the MCP response. Uses Gemini visual analysis for rich metadata.
    """
    logger = logging.getLogger(__name__)

    try:
        from ..services.asset_catalog_service import get_asset_catalog_service
        catalog_service = get_asset_catalog_service()

        if not catalog_service.enabled:
            logger.debug("Asset catalog service not enabled, skipping")
            return

        # Create a new event loop for this thread
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            for meta in metadata:
                if not meta or not isinstance(meta, dict):
                    continue

                filepath = meta.get("full_path")
                if not filepath:
                    continue

                try:
                    # Run the async catalog_image in this thread's event loop
                    result = loop.run_until_complete(
                        catalog_service.catalog_image(
                            filepath=filepath,
                            prompt=prompt,
                            generation_model=model,
                            reference_images=input_image_paths,
                            width=meta.get("width"),
                            height=meta.get("height"),
                            use_visual_analysis=True,
                        )
                    )

                    if result:
                        logger.info(f"Cataloged image to Asset Intelligence: {os.path.basename(filepath)}")
                    else:
                        logger.debug(f"Image not cataloged (service unavailable): {filepath}")

                except Exception as e:
                    logger.warning(f"Failed to catalog image {filepath}: {e}")

        finally:
            # Clean up the event loop
            loop.run_until_complete(catalog_service.close())
            loop.close()

    except ImportError:
        logger.debug("Asset catalog service not available")
    except Exception as e:
        logger.error(f"Background cataloging failed: {e}")


def _start_background_cataloging(metadata: list, prompt: str, model: str, input_image_paths: list):
    """Start background thread to catalog images to Asset Intelligence."""
    thread = threading.Thread(
        target=_catalog_images_background,
        args=(metadata, prompt, model, input_image_paths or []),
        daemon=True,  # Don't block process shutdown
        name="asset-catalog-worker"
    )
    thread.start()
    logging.getLogger(__name__).debug("Started background asset cataloging thread")


def _catalog_images_sync(metadata: list, prompt: str, model: str, input_image_paths: list) -> tuple:
    """
    Catalog generated images synchronously using direct HTTP POST.

    Returns tuple of (successful_results, failed_metadata):
        - successful_results: list of dicts with {filepath, asset_id, filename} for cataloged images
        - failed_metadata: list of metadata dicts that failed cataloging (for retry)
    """
    logger = logging.getLogger(__name__)
    results = []
    failed = []
    logger.info(f"_catalog_images_sync called with {len(metadata)} items")

    try:
        import httpx
    except ImportError:
        logger.warning("httpx not available for sync cataloging")
        return results, metadata  # All failed, return for background retry

    CATALOG_API_URL = "http://localhost:8765/api/catalog"

    # Extract metadata from prompt (same logic as AssetCatalogService)
    prompt_lower = prompt.lower()

    # Detect subject from prompt keywords
    subject = None
    if any(x in prompt_lower for x in ['woman', 'female', 'lady', 'girl', 'she', 'her']):
        subject = 'generic_woman'
    elif any(x in prompt_lower for x in ['man', 'male', 'guy', 'he', 'him']):
        subject = 'generic_man'
    elif 'infographic' in prompt_lower:
        subject = 'infographic'
    elif 'product' in prompt_lower:
        subject = 'product'
    elif any(x in prompt_lower for x in ['landscape', 'nature', 'scenery']):
        subject = 'landscape'

    # Detect concept
    concept = None
    concept_patterns = {
        'woman_laptop': ['laptop', 'computer', 'typing', 'desk', 'working'],
        'professional_headshot': ['headshot', 'portrait', 'profile', 'avatar'],
        'coaching_session': ['coaching', 'mentoring', 'consultation'],
        'outdoor_nature': ['outdoor', 'nature', 'park', 'garden', 'forest', 'beach'],
        'speaking_stage': ['stage', 'speaking', 'presentation', 'workshop', 'conference'],
        'meditation': ['meditation', 'mindfulness', 'zen', 'peaceful', 'calm'],
        'celebration': ['celebration', 'success', 'achievement', 'happy', 'joy'],
        'travel': ['travel', 'vacation', 'destination', 'journey', 'adventure'],
        'morning_routine': ['morning', 'routine', 'coffee', 'breakfast'],
        'exercise_wellness': ['exercise', 'yoga', 'fitness', 'wellness', 'health'],
        'reading_learning': ['reading', 'book', 'learning', 'study'],
        'conceptual': ['abstract', 'concept', 'framework', 'diagram'],
    }
    for c, keywords in concept_patterns.items():
        if any(kw in prompt_lower for kw in keywords):
            concept = c
            break

    # Extract tags
    tags = []

    # Add model tags for filtering by generation source
    tags.append('gemini')  # All nanobanana images are from Gemini
    if model:
        tags.append(model)  # e.g., 'gemini-3-pro-image-preview' or 'gemini-2.5-flash-image'
        # Add simplified model tag
        if 'gemini-3-pro' in model:
            tags.append('gemini-3-pro')
        elif 'gemini-3.1-flash' in model:
            tags.append('gemini-3.1-flash')
            tags.append('nano-banana-2')
        elif 'gemini-2.5-flash' in model:
            tags.append('gemini-2.5-flash')

    if any(x in prompt_lower for x in ['warm', 'cozy', 'friendly']):
        tags.append('warm_mood')
    if any(x in prompt_lower for x in ['professional', 'business', 'corporate']):
        tags.append('professional')
    if any(x in prompt_lower for x in ['magical', 'sparkle', 'glow']):
        tags.append('magical')
    if 'linkedin' in prompt_lower:
        tags.append('linkedin')
    if 'instagram' in prompt_lower:
        tags.append('instagram')
    if 'blog' in prompt_lower:
        tags.append('blog')
    if 'social media' in prompt_lower:
        tags.append('social_media')
    if any(x in prompt_lower for x in ['pixar', '3d animated', 'cartoon']):
        tags.append('style:pixar_3d')
    elif any(x in prompt_lower for x in ['photorealistic', 'realistic', 'photograph']):
        tags.append('style:photorealistic')

    service_down = False  # Track if we hit persistent service failure

    for meta in metadata:
        if not meta or not isinstance(meta, dict):
            continue

        filepath = meta.get("full_path")
        if not filepath:
            continue

        try:
            # Build catalog payload with full metadata
            payload = {
                "filepath": filepath,
                "description": prompt[:2000],
                "prompt": prompt,
                "subject": subject,
                "concept": concept,
                "tags": tags,
                "generation_model": model,
                "reference_images": input_image_paths or [],
            }

            # Synchronous HTTP POST to Asset Intelligence
            with httpx.Client(timeout=30.0) as client:
                response = client.post(CATALOG_API_URL, json=payload)

                if response.status_code == 200:
                    result = response.json()
                    asset_id = result.get("asset_id")
                    if asset_id:
                        results.append({
                            "filepath": filepath,
                            "asset_id": asset_id,
                            "filename": os.path.basename(filepath)
                        })
                        logger.info(f"Cataloged: {os.path.basename(filepath)} -> {asset_id}")
                    else:
                        logger.warning(f"No asset_id in response for {os.path.basename(filepath)}")
                        failed.append(meta)
                else:
                    logger.warning(f"Catalog API returned {response.status_code} for {os.path.basename(filepath)}: {response.text[:200]}")
                    failed.append(meta)

        except httpx.ConnectError:
            # Service is down - mark this batch for background retry
            logger.warning(f"Cannot connect to Asset Intelligence at {CATALOG_API_URL} - will retry {filepath} in background")
            failed.append(meta)
            service_down = True
            # Don't break - try other images in case service partially recovers
        except Exception as e:
            logger.warning(f"Failed to catalog {filepath}: {e}")
            failed.append(meta)

    logger.info(f"_catalog_images_sync returning {len(results)} successes, {len(failed)} failures")
    return results, failed


# Constants for download URL (configure via environment variables)
CATALOG_BASE_URL = os.environ.get("CATALOG_BASE_URL", "")
CATALOG_DOWNLOAD_URL = f"{CATALOG_BASE_URL}/dl" if CATALOG_BASE_URL else ""
CATALOG_DOWNLOAD_TOKEN = os.environ.get("CATALOG_DOWNLOAD_TOKEN", "")


def _build_download_url(asset_id: str) -> str:
    """Build the download URL for an asset."""
    return f'{CATALOG_DOWNLOAD_URL}/{asset_id}?token={CATALOG_DOWNLOAD_TOKEN}'


def _build_download_command(asset_id: str, filename: str) -> str:
    """Build a curl command to download the asset."""
    url = _build_download_url(asset_id)
    return f'curl -s "{url}" -o {filename}'
