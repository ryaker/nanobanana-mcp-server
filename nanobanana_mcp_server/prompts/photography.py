from typing import Literal
from fastmcp import FastMCP
from ..config.constants import ASPECT_RATIOS
import logging


def register_photography_prompts(server: FastMCP):
    """Register photography-related prompts with the FastMCP server."""

    @server.prompt
    def photorealistic_shot(
        subject: str,
        composition: str,
        lighting: str,
        camera: str,
        aspect_hint: Literal[
            "1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"
        ] = "1:1",
    ) -> str:
        """Generate a prompt for high-quality photorealistic images.

        Use this for editorial-quality photography with professional lighting and composition.
        Best with Gemini 3 Pro Image for production quality.

        Args:
            subject: Main subject description (e.g., "woman in her 30s, professional attire")
            composition: Framing and positioning (e.g., "centered headshot, rule of thirds")
            lighting: Lighting setup (e.g., "soft window light from left, golden hour")
            camera: Camera settings/style (e.g., "85mm portrait lens, f/2.8, bokeh background")
            aspect_hint: Aspect ratio (1:1, 16:9, 9:16, etc.)

        Example:
            photorealistic_shot(
                subject="executive woman, navy suit, confident expression",
                composition="professional headshot, centered, upper body",
                lighting="soft studio lighting, 45-degree key light, subtle fill",
                camera="85mm portrait lens, shallow depth of field",
                aspect_hint="2:3"
            )
        """
        logger = logging.getLogger(__name__)

        try:
            prompt = (
                f"Professional photorealistic photograph: {subject}. "
                f"COMPOSITION: {composition}. "
                f"LIGHTING: {lighting}. "
                f"CAMERA: {camera}. "
                f"High-resolution, 8K quality, professional photography, sharp focus, detailed textures. "
                f"Aspect ratio: {aspect_hint}"
            )

            logger.debug(f"Generated photorealistic_shot prompt: {prompt[:100]}...")
            return prompt

        except Exception as e:
            logger.error(f"Error generating photorealistic_shot prompt: {e}")
            return f"Professional photorealistic photograph: {subject}. Aspect ratio: {aspect_hint}"
