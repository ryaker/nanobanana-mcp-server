from typing import Annotated, Optional, Literal
from pydantic import Field
from fastmcp import FastMCP, Context
from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent
from .generate_image import (
    _get_enhanced_image_service,
    _catalog_images_sync,
    _build_download_command,
    _build_download_url
)
import logging
import os
import mimetypes

def register_specialized_tools(server: FastMCP):
    """Register specialized generation tools (icon, pattern, diagram, restore, story)."""
    
    @server.tool()
    def generate_icon(
        prompt: Annotated[str, Field(description="Description of the icon subject (e.g., 'a friendly robot')")],
        style: Annotated[Literal["flat", "3d", "glassmorphism", "outline", "isometric", "gradient", "minimalist"],
                         Field(description="Visual style of the icon")] = "flat",
        shape: Annotated[Literal["square", "circle", "squircle", "none"],
                         Field(description="Background shape of the icon")] = "none",
        size: Annotated[Literal["16", "32", "64", "128", "256", "512", "1024"],
                        Field(description="Target size in pixels")] = "512",
        reference_name: Annotated[Optional[str], Field(description="Named character/style reference")] = None,
        input_image_path_1: Annotated[Optional[str], Field(description="Path to reference image for style consistency")] = None,
        output_name: Optional[str] = None,
        ctx: Context = None
    ) -> ToolResult:
        """
        Generate high-quality UI icons, favicons, or app icons.

        This tool uses a specialized system instruction to ensure the output is suitable
        for use as an icon (clean edges, centered subject, icon-appropriate composition).
        Supports character references for consistency.
        """
        logger = logging.getLogger(__name__)
        logger.info(f"Generating icon: {prompt} (style={style}, shape={shape}, size={size})")

        from ..utils.file_discovery import find_image_file
        import base64

        # Process reference
        input_images = []
        input_image_paths = []
        if input_image_path_1:
            resolved_path = find_image_file(input_image_path_1)
            if resolved_path:
                with open(resolved_path, 'rb') as f:
                    image_data = f.read()
                    mime_type = mimetypes.guess_type(resolved_path)[0] or 'image/jpeg'
                    input_images.append((base64.b64encode(image_data).decode('utf-8'), mime_type))
                    input_image_paths.append(resolved_path)
            else:
                logger.warning(f"Could not find reference image: {input_image_path_1}")

        # Build specialized system instruction
        shape_instr = f" inside a {shape} container" if shape != "none" else ""
        system_instruction = (
            f"You are a professional UI/UX designer specializing in {style} icons. "
            f"Create a high-quality, clean, and modern icon of {prompt}{shape_instr}. "
            "The subject must be perfectly centered on a solid or transparent-look background. "
            "Use clean lines, balanced composition, and ensure the icon works well at small sizes. "
            "Avoid complex scenes, photographic backgrounds, or tiny details that would disappear."
        )

        # Add reference preservation to prompt if reference provided
        prompt_text = f"A {style} icon of {prompt}, professional UI design, high resolution"
        if reference_name:
            prompt_text = f"PRESERVE STYLE REFERENCE '{reference_name}'. " + prompt_text

        # Call the core generation logic
        enhanced_image_service = _get_enhanced_image_service()
        thumbnail_images, metadata = enhanced_image_service.generate_images(
            prompt=prompt_text,
            n=1,
            system_instruction=system_instruction,
            aspect_ratio="1:1",
            output_name=output_name or f"icon-{prompt.replace(' ', '-')}",
            input_images=input_images if input_images else None,
        )

        return _handle_tool_result(thumbnail_images, metadata, prompt, "gemini-3.1-flash-image-preview", input_image_paths)

    @server.tool()
    def generate_pattern(
        prompt: Annotated[str, Field(description="Description of the pattern elements (e.g., 'tropical leaves and hibiscus')")],
        style: Annotated[Literal["geometric", "organic", "minimalist", "vintage", "watercolor", "vector"],
                         Field(description="Artistic style of the pattern")] = "organic",
        density: Annotated[Literal["sparse", "medium", "dense"],
                          Field(description="How crowded the elements are")] = "medium",
        reference_name: Annotated[Optional[str], Field(description="Named style reference")] = None,
        input_image_path_1: Annotated[Optional[str], Field(description="Path to reference image for style consistency")] = None,
        output_name: Optional[str] = None,
        ctx: Context = None
    ) -> ToolResult:
        """
        Generate seamless-style patterns and textures for backgrounds.
        Supports style references for consistency.
        """
        logger = logging.getLogger(__name__)
        logger.info(f"Generating pattern: {prompt} (style={style}, density={density})")

        from ..utils.file_discovery import find_image_file
        import base64

        # Process reference
        input_images = []
        input_image_paths = []
        if input_image_path_1:
            resolved_path = find_image_file(input_image_path_1)
            if resolved_path:
                with open(resolved_path, 'rb') as f:
                    image_data = f.read()
                    mime_type = mimetypes.guess_type(resolved_path)[0] or 'image/jpeg'
                    input_images.append((base64.b64encode(image_data).decode('utf-8'), mime_type))
                    input_image_paths.append(resolved_path)
            else:
                logger.warning(f"Could not find reference image: {input_image_path_1}")

        system_instruction = (
            f"You are a surface pattern designer. Create a {density} {style} seamless pattern of {prompt}. "
            "The composition should be balanced and tileable. Avoid perspective, 3D shadows, or non-repeating elements. "
            "Focus on the rhythm and flow of the design across the entire canvas."
        )

        # Add reference preservation to prompt if reference provided
        prompt_text = f"A {density} {style} pattern of {prompt}, seamless texture, surface design"
        if reference_name:
            prompt_text = f"PRESERVE STYLE REFERENCE '{reference_name}'. " + prompt_text

        enhanced_image_service = _get_enhanced_image_service()
        thumbnail_images, metadata = enhanced_image_service.generate_images(
            prompt=prompt_text,
            n=1,
            system_instruction=system_instruction,
            aspect_ratio="1:1",
            output_name=output_name or f"pattern-{prompt.replace(' ', '-')}",
            input_images=input_images if input_images else None,
        )

        return _handle_tool_result(thumbnail_images, metadata, prompt, "gemini-3.1-flash-image-preview", input_image_paths)

    @server.tool()
    def generate_diagram(
        prompt: Annotated[str, Field(description="What the diagram represents (e.g., 'cloud architecture for a web app')")],
        type: Annotated[Literal["flowchart", "architecture", "mindmap", "wireframe", "sequence", "network"],
                        Field(description="Type of technical diagram")] = "architecture",
        theme: Annotated[Literal["professional", "hand-drawn", "dark", "blueprint", "clean"],
                         Field(description="Visual theme")] = "professional",
        reference_name: Annotated[Optional[str], Field(description="Named style reference")] = None,
        input_image_path_1: Annotated[Optional[str], Field(description="Path to reference image for style consistency")] = None,
        output_name: Optional[str] = None,
        ctx: Context = None
    ) -> ToolResult:
        """
        Generate clean, professional technical diagrams and wireframes.
        Supports style references for consistency.
        """
        logger = logging.getLogger(__name__)
        logger.info(f"Generating diagram: {prompt} (type={type}, theme={theme})")

        from ..utils.file_discovery import find_image_file
        import base64

        # Process reference
        input_images = []
        input_image_paths = []
        if input_image_path_1:
            resolved_path = find_image_file(input_image_path_1)
            if resolved_path:
                with open(resolved_path, 'rb') as f:
                    image_data = f.read()
                    mime_type = mimetypes.guess_type(resolved_path)[0] or 'image/jpeg'
                    input_images.append((base64.b64encode(image_data).decode('utf-8'), mime_type))
                    input_image_paths.append(resolved_path)
            else:
                logger.warning(f"Could not find reference image: {input_image_path_1}")

        system_instruction = (
            f"You are a technical architect and illustrator. Create a {theme} {type} diagram showing {prompt}. "
            "Use clear labels, professional icons, and logical flow lines. "
            "The design should be legible, organized, and use a consistent color palette. "
            "Ensure enough contrast for text and lines."
        )

        # Add reference preservation to prompt if reference provided
        prompt_text = f"A {theme} {type} diagram of {prompt}, high quality technical illustration"
        if reference_name:
            prompt_text = f"PRESERVE STYLE REFERENCE '{reference_name}'. " + prompt_text

        enhanced_image_service = _get_enhanced_image_service()
        model = "gemini-3-pro-image-preview"
        thumbnail_images, metadata = enhanced_image_service.generate_images(
            prompt=prompt_text,
            n=1,
            system_instruction=system_instruction,
            aspect_ratio="16:9",
            model=model, # Diagrams benefit from Pro
            output_name=output_name or f"diagram-{prompt.replace(' ', '-')}",
            input_images=input_images if input_images else None,
        )

        return _handle_tool_result(thumbnail_images, metadata, prompt, model, input_image_paths)

    @server.tool()
    def restore_image(
        image_path: Annotated[str, Field(description="Path or filename of the image to restore")],
        instruction: Annotated[Optional[str], Field(description="Specific restoration needs (e.g., 'remove scratches', 'fix colors')")] = None,
        output_name: Optional[str] = None,
        ctx: Context = None
    ) -> ToolResult:
        """
        Restore, enhance, and repair old or damaged photographs.
        """
        logger = logging.getLogger(__name__)
        from ..utils.file_discovery import find_image_file
        
        resolved_path = find_image_file(image_path)
        if not resolved_path:
            from ..core.exceptions import ValidationError
            raise ValidationError(f"Image not found: {image_path}")
            
        logger.info(f"Restoring image: {resolved_path}")
        
        restore_prompt = "Restore this photograph to high quality. "
        if instruction:
            restore_prompt += f"Focus on: {instruction}. "
        restore_prompt += "Remove noise, repair scratches, enhance clarity, and balance colors while preserving original details."
        
        enhanced_image_service = _get_enhanced_image_service()
        thumbnail_images, metadata = enhanced_image_service.edit_image_by_path(
            instruction=restore_prompt,
            file_path=resolved_path,
            output_name=output_name or f"restored-{os.path.basename(resolved_path)}"
        )
        
        return _handle_tool_result(thumbnail_images, metadata, restore_prompt, "gemini-3.1-flash-image-preview", [resolved_path])

    @server.tool()
    def generate_story(
        prompt: Annotated[str, Field(description="The overall story or sequence to visualize (e.g., 'a cat learning to fly')")],
        steps: Annotated[int, Field(description="Number of panels/steps in the story", ge=2, le=6)] = 4,
        style: Annotated[Literal["pixar", "comic-book", "watercolor", "photorealistic", "sketch"],
                         Field(description="Visual style for all panels")] = "pixar",
        reference_name: Annotated[Optional[str], Field(description="Named character reference (e.g., 'mycharacter', 'brand-mascot')")] = None,
        reference_names: Annotated[Optional[str], Field(description="JSON array of named character references (e.g., '[\"mycharacter\", \"brand-mascot\"]')")] = None,
        reference_file_ids: Annotated[Optional[str], Field(description="JSON array of Gemini Files API IDs (e.g., '[\"files/abc123\", \"files/def456\"]')")] = None,
        input_image_path_1: Annotated[Optional[str], Field(description="Path to first reference image for character consistency")] = None,
        input_image_path_2: Annotated[Optional[str], Field(description="Path to second reference image")] = None,
        input_image_path_3: Annotated[Optional[str], Field(description="Path to third reference image")] = None,
        output_name: Optional[str] = None,
        ctx: Context = None
    ) -> ToolResult:
        """
        Generate a sequence of images to tell a visual story, process, or tutorial.

        This tool generates multiple images that share a consistent style and subject
        to create a cohesive visual narrative. Supports character references for consistency
        across all panels (same as generate_image).
        """
        logger = logging.getLogger(__name__)
        logger.info(f"Generating story: {prompt} ({steps} steps, style={style})")

        # Import at function level to avoid circular imports
        from ..utils.file_discovery import find_image_file
        import json
        import base64

        # Process reference parameters
        input_images = []
        ref_file_ids = []

        # Handle named references
        if reference_name:
            # Single named reference - will be used to build prompt preservation instruction
            pass  # Handled in prompt below

        if reference_names:
            # Multiple named references - will be used in prompt
            pass  # Handled in prompt below

        # Handle file API references
        if reference_file_ids:
            try:
                ref_file_ids = json.loads(reference_file_ids) if isinstance(reference_file_ids, str) else reference_file_ids
            except json.JSONDecodeError:
                logger.warning(f"Invalid reference_file_ids JSON: {reference_file_ids}")

        # Handle input image paths
        input_image_paths = [p for p in [input_image_path_1, input_image_path_2, input_image_path_3] if p]
        for path in input_image_paths:
            resolved_path = find_image_file(path)
            if resolved_path:
                with open(resolved_path, 'rb') as f:
                    image_data = f.read()
                    mime_type = mimetypes.guess_type(resolved_path)[0] or 'image/jpeg'
                    input_images.append((base64.b64encode(image_data).decode('utf-8'), mime_type))
            else:
                logger.warning(f"Could not find reference image: {path}")

        # Build system instruction with character preservation if references provided
        system_instruction = (
            f"You are a storyboard artist. Create a {steps}-panel visual story about {prompt} in a {style} style. "
            "Maintain strict character and style consistency across all panels. "
            "Each image should represent a clear progression in the narrative."
        )

        # Add reference preservation to prompt if references provided
        prompt_with_refs = f"A {steps}-panel story sequence of {prompt}, {style} style, consistent characters"
        if reference_name:
            prompt_with_refs = f"PRESERVE CHARACTER REFERENCE '{reference_name}'. " + prompt_with_refs
        elif reference_names:
            prompt_with_refs = f"PRESERVE CHARACTER REFERENCES {reference_names}. " + prompt_with_refs

        enhanced_image_service = _get_enhanced_image_service()
        model = "gemini-3-pro-image-preview"

        thumbnail_images, metadata = enhanced_image_service.generate_images(
            prompt=prompt_with_refs,
            n=steps,
            system_instruction=system_instruction,
            aspect_ratio="16:9",
            model=model, # Stories definitely need Pro for consistency
            output_name=output_name or f"story-{prompt.replace(' ', '-')[:30]}",
            input_images=input_images if input_images else None,
            reference_file_ids=ref_file_ids if ref_file_ids else None,
        )

        return _handle_tool_result(thumbnail_images, metadata, prompt, model, input_image_paths)

def _handle_tool_result(thumbnail_images, metadata, prompt, model, input_image_paths=None) -> ToolResult:
    """Helper to catalog images and build consistent ToolResult."""
    logger = logging.getLogger(__name__)
    
    # 1. Build initial content with thumbnails
    content = thumbnail_images
    
    # 2. Catalog images
    catalog_results = []
    if metadata:
        try:
            catalog_results = _catalog_images_sync(
                metadata=metadata,
                prompt=prompt,
                model=model,
                input_image_paths=input_image_paths or [],
            )
        except Exception as e:
            logger.warning(f"Failed to catalog images: {e}")
    
    # 3. Build summary and download info
    summary_lines = [f"✅ Successfully processed {len(metadata)} image(s)."]
    
    if catalog_results:
        summary_lines.append("\n## 📥 Download Your Images\n")
        for cat_result in catalog_results:
            asset_id = cat_result["asset_id"]
            filename = cat_result["filename"]
            download_cmd = _build_download_command(asset_id, filename)
            summary_lines.append(f"**{filename}** (asset_id: `{asset_id}`)")
            summary_lines.append(f"```bash\n{download_cmd}\n```")
    else:
        summary_lines.append("\n⚠️ Auto-cataloging to Asset Intelligence was skipped or failed.")
        
    # Prepend summary to content
    content = [TextContent(type="text", text="\n".join(summary_lines))] + content
    
    # 4. Build structured content
    structured_content = {
        "metadata": metadata,
        "catalog_results": catalog_results,
        "asset_ids": [r["asset_id"] for r in catalog_results] if catalog_results else []
    }
    
    return ToolResult(content=content, structured_content=structured_content)