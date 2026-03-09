from typing import Literal
from fastmcp import FastMCP
from ..config.constants import ASPECT_RATIOS
import logging


def register_design_prompts(server: FastMCP):
    """Register design-related prompts with the FastMCP server."""

    @server.prompt
    def logo_text(
        brand: str,
        text: str,
        font_style: str,
        style_desc: str,
        color_scheme: str,
    ) -> str:
        """Generate a prompt for logo creation with accurate text rendering.

        IMPORTANT: For best text quality, use TWO-STEP workflow:
        1. First generate base logo WITHOUT text
        2. Then edit to add text using this prompt

        Args:
            brand: Brand name/context (e.g., "tech startup", "coffee shop")
            text: Exact text to display (e.g., "ACME Corp", "Brew & Beans")
            font_style: Font style (e.g., "bold sans-serif", "elegant script")
            style_desc: Design style (e.g., "minimalist, geometric", "organic, hand-drawn")
            color_scheme: Colors (e.g., "navy blue and gold", "forest green", "#00D9FF cyan")

        Two-Step Workflow Example:
            # Step 1: Generate base logo design
            base = generate_image(
                prompt="Modern tech logo, abstract geometric shape, navy blue and cyan colors,
                       clean minimalist design, 1:1 square"
            )

            # Step 2: Add text using this prompt
            final = generate_image(
                input_image_path_1=base,
                mode="edit",
                prompt=logo_text(
                    brand="tech startup",
                    text="TechCo",
                    font_style="bold modern sans-serif",
                    style_desc="integrated with geometric shape",
                    color_scheme="navy blue primary, cyan accent"
                )
            )
        """
        logger = logging.getLogger(__name__)

        try:
            prompt = (
                f"Add text to the logo design for {brand}. "
                f"The text must read EXACTLY: '{text}' "
                f"Font style: {font_style}. "
                f"Integration style: {style_desc}. "
                f"Use color scheme: {color_scheme}. "
                f"PRESERVE: all existing logo elements, shapes, and design. "
                f"CHANGE ONLY: add the text '{text}' with precise typography. "
                f"Ensure text is crisp, readable, and professionally rendered."
            )

            logger.debug(f"Generated logo_text prompt: {prompt[:100]}...")
            return prompt

        except Exception as e:
            logger.error(f"Error generating logo_text prompt: {e}")
            return f"Add text '{text}' to the logo for {brand} in {font_style} font. Color scheme: {color_scheme}."

    @server.prompt
    def product_shot(
        product: str,
        background: str,
        lighting_setup: str,
        angle: str,
        aspect_hint: Literal[
            "1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"
        ] = "1:1",
    ) -> str:
        """Generate a prompt for studio product photography.

        Perfect for e-commerce listings, catalogs, and marketing materials.
        Use 1:1 (square) for most versatile e-commerce format.

        Args:
            product: Product description (e.g., "wireless headphones, matte black finish")
            background: Background style (e.g., "pure white", "soft gray gradient", "marble surface")
            lighting_setup: Lighting description (e.g., "soft diffused studio lighting", "dramatic side lighting")
            angle: Camera angle (e.g., "45-degree hero shot", "top-down flat lay", "straight-on front view")
            aspect_hint: Aspect ratio (1:1 for e-commerce, 4:5 for Instagram, etc.)

        Platform Recommendations:
            - E-commerce (Amazon, Shopify): 1:1 square
            - Instagram feed: 1:1 or 4:5
            - Pinterest: 2:3 portrait
            - Website banners: 16:9 or 21:9

        Example:
            product_shot(
                product="premium wireless headphones, matte black with silver accents",
                background="pure white, floating with soft shadow below",
                lighting_setup="soft diffused key light from 45 degrees, subtle rim light",
                angle="three-quarter angle showing ear cups and headband",
                aspect_hint="1:1"
            )
        """
        logger = logging.getLogger(__name__)

        try:
            prompt = (
                f"Professional studio product photography: {product}. "
                f"BACKGROUND: {background}. "
                f"LIGHTING: {lighting_setup}. "
                f"CAMERA ANGLE: {angle}. "
                f"Ultra high-resolution, 8K quality, commercial product photography, "
                f"sharp focus, detailed textures, professional studio shot. "
                f"Aspect ratio: {aspect_hint}"
            )

            logger.debug(f"Generated product_shot prompt: {prompt[:100]}...")
            return prompt

        except Exception as e:
            logger.error(f"Error generating product_shot prompt: {e}")
            return f"Professional product photograph: {product} on {background}. Aspect ratio: {aspect_hint}"

    @server.prompt
    def sticker_flat(character: str, accessory: str, palette: str) -> str:
        """Generate a prompt for flat/kawaii style stickers.

        Perfect for die-cut stickers, emoji-style graphics, and playful illustrations.
        Always renders on white background for easy cutting/transparency.

        Args:
            character: Character or subject (e.g., "cute cat", "smiling coffee cup", "happy cactus")
            accessory: Additional elements (e.g., "wearing sunglasses", "holding balloon", "with hearts")
            palette: Color scheme (e.g., "pastel pink and blue", "vibrant rainbow", "mint green and coral")

        Style Characteristics:
            - Bold, clean black outlines (2-3px)
            - Flat colors with minimal shading
            - Kawaii/cute aesthetic
            - Simple, iconic design
            - White background for cutting

        Example:
            sticker_flat(
                character="adorable corgi puppy",
                accessory="wearing tiny crown and holding a bone",
                palette="soft peach, cream, and golden yellow"
            )
        """
        logger = logging.getLogger(__name__)

        try:
            prompt = (
                f"Flat kawaii-style sticker design: {character} with {accessory}. "
                f"STYLE: Bold black outlines (2-3px thick), flat colors, minimal cel-shading, "
                f"cute chibi proportions, simplified iconic design. "
                f"COLOR PALETTE: {palette}. "
                f"BACKGROUND: Pure white (#FFFFFF) for die-cut sticker production. "
                f"Clean, professional vector-style appearance, playful and charming. "
                f"Square composition (1:1 aspect ratio)."
            )

            logger.debug(f"Generated sticker_flat prompt: {prompt[:100]}...")
            return prompt

        except Exception as e:
            logger.error(f"Error generating sticker_flat prompt: {e}")
            return f"Kawaii flat sticker: {character} with {accessory}. Colors: {palette}. White background."
