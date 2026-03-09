from fastmcp import FastMCP
import logging


def register_editing_prompts(server: FastMCP):
    """Register editing-related prompts with the FastMCP server."""

    @server.prompt
    def iterative_edit_instruction(
        preserve_elements: str,
        what_to_change: str,
        how_it_should_blend: str
    ) -> str:
        """Generate an instruction for precise image editing using PRESERVE/CHANGE pattern.

        IMPORTANT: Always explicitly state what must NOT change to maintain consistency.
        This is critical for character consistency, brand identity, and targeted edits.

        Args:
            preserve_elements: What must remain EXACTLY the same (e.g., "facial features, hair color, body proportions, lighting")
            what_to_change: Specific element to modify (e.g., "outfit to red dress", "background to beach scene")
            how_it_should_blend: Blending requirements (e.g., "seamlessly matches lighting", "naturally integrates")

        Best Practices:
            - Be explicit about facial features for character consistency
            - Specify ALL elements that should not change
            - Use detailed descriptions for changes
            - Consider lighting, perspective, and style matching

        Example:
            iterative_edit_instruction(
                preserve_elements="character's facial features (eye color, expression, hair style),
                                  body proportions, overall composition, image quality",
                what_to_change="outfit from navy blazer to casual white t-shirt and jeans",
                how_it_should_blend="naturally matches the existing lighting and maintains photorealistic quality"
            )
        """
        logger = logging.getLogger(__name__)

        try:
            prompt = (
                f"Edit the provided image with precise control: "
                f"PRESERVE EXACTLY: {preserve_elements}. "
                f"CHANGE ONLY: {what_to_change}. "
                f"BLENDING: Ensure the change {how_it_should_blend}. "
                f"Maintain original style, lighting quality, and perspective. "
                f"Seamless integration with photorealistic quality."
            )

            logger.debug(f"Generated iterative_edit_instruction: {prompt[:100]}...")
            return prompt

        except Exception as e:
            logger.error(f"Error generating iterative_edit_instruction: {e}")
            return f"Edit image: PRESERVE: {preserve_elements}. CHANGE: {what_to_change}."

    @server.prompt
    def composition_and_style_transfer(
        target_subject: str,
        style_reference: str,
        style_desc: str,
        preserve_composition: bool = True
    ) -> str:
        """Generate an instruction for style transfer and composition blending.

        Apply artistic styles (oil painting, watercolor, comic book, etc.) to photographs
        while optionally preserving the original composition and subject.

        Args:
            target_subject: Subject description (e.g., "woman in business suit", "mountain landscape")
            style_reference: Style to apply (e.g., "Van Gogh Starry Night", "Japanese anime", "oil painting")
            style_desc: Detailed style characteristics (e.g., "visible brushstrokes, impressionist colors", "cel-shaded with bold outlines")
            preserve_composition: If True, keeps exact composition; if False, allows artistic interpretation

        Common Style References:
            - Oil painting (Rembrandt, Monet, Van Gogh)
            - Watercolor (soft washes, flowing colors)
            - Comic book (bold outlines, pop art colors)
            - Anime/Manga (cel-shading, large eyes)
            - Pencil sketch (graphite, cross-hatching)
            - Digital art (smooth gradients, vibrant)

        Example:
            composition_and_style_transfer(
                target_subject="corporate executive at desk",
                style_reference="oil painting in the style of John Singer Sargent",
                style_desc="visible brushstrokes, rich color palette, dramatic chiaroscuro lighting, classical portrait style",
                preserve_composition=True
            )
        """
        logger = logging.getLogger(__name__)

        try:
            if preserve_composition:
                prompt = (
                    f"Apply artistic style transfer to the provided photograph of {target_subject}. "
                    f"TARGET STYLE: {style_reference}. "
                    f"STYLE CHARACTERISTICS: {style_desc}. "
                    f"PRESERVE EXACTLY: composition, subject positioning, framing, perspective. "
                    f"TRANSFORM ONLY: rendering style, artistic technique, color treatment. "
                    f"Maintain recognizable subject while applying {style_reference} aesthetic."
                )
            else:
                prompt = (
                    f"Reinterpret the provided photograph of {target_subject} in the style of {style_reference}. "
                    f"STYLE: {style_desc}. "
                    f"Allow artistic freedom in composition while maintaining subject identity. "
                    f"Full artistic transformation with {style_reference} aesthetic."
                )

            logger.debug(f"Generated composition_and_style_transfer: {prompt[:100]}...")
            return prompt

        except Exception as e:
            logger.error(f"Error generating composition_and_style_transfer: {e}")
            return f"Transform photograph of {target_subject} into style of {style_reference}. Style: {style_desc}."
