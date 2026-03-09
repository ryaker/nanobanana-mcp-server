from dataclasses import dataclass
import os
from pathlib import Path
from dotenv import load_dotenv


@dataclass
class ServerConfig:
    """Server configuration settings."""

    gemini_api_key: str
    server_name: str = "nanobanana-mcp-server"
    transport: str = "stdio"  # stdio or http
    host: str = "127.0.0.1"
    port: int = 9000
    mask_error_details: bool = False
    max_concurrent_requests: int = 10
    image_output_dir: str = ""

    @classmethod
    def from_env(cls) -> "ServerConfig":
        """Load configuration from environment variables."""
        load_dotenv(override=True)  # .env / Doppler values take precedence over shell env

        # Prefer GEMINI_API_KEY strictly — GOOGLE_API_KEY may be a Workspace key in the shell env
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY or GOOGLE_API_KEY must be set")

        # Handle image output directory
        output_dir = os.getenv("IMAGE_OUTPUT_DIR", "").strip()
        if not output_dir:
            # Default to ~/nanobanana-images in user's home directory for better compatibility
            output_dir = str(Path.home() / "nanobanana-images")

        # Convert to absolute path and ensure it exists
        output_path = Path(output_dir).resolve()
        output_path.mkdir(parents=True, exist_ok=True)

        return cls(
            gemini_api_key=api_key,
            transport=os.getenv("FASTMCP_TRANSPORT", "stdio"),
            host=os.getenv("FASTMCP_HOST", "127.0.0.1"),
            port=int(os.getenv("FASTMCP_PORT", "9000")),
            mask_error_details=os.getenv("FASTMCP_MASK_ERRORS", "false").lower() == "true",
            image_output_dir=str(output_path),
        )


@dataclass
class GeminiConfig:
    """Gemini API specific configuration.

    Supports Nano Banana 2 (gemini-3.1-flash-image-preview) as default and
    Nano Banana Pro (gemini-3-pro-image-preview) for high-quality production use.
    """

    # Model selection - default to Nano Banana 2 (fast, high-quality)
    # Updated 2026-02-26: Google released Nano Banana 2 = gemini-3.1-flash-image-preview
    model_name: str = "gemini-3.1-flash-image-preview"

    # Alternative models available:
    # - "gemini-2.5-flash-image": Original Nano Banana (slower, older)
    # - "gemini-3-pro-image-preview": Nano Banana Pro (highest quality, 14 refs, 4K)
    # - "gemini-3.1-flash-image-preview": Nano Banana 2 (NEW default - fast + quality)

    # Maximum reference images (14 for Gemini 3 Pro, 4 for 2.5 Flash)
    max_images_per_request: int = 14

    # Image configuration
    max_inline_image_size: int = 20 * 1024 * 1024  # 20MB
    default_image_format: str = "png"
    default_resolution: str = "2K"  # Options: "2K" or "4K" (for Gemini 3 Pro) - 2K default, 4K optional

    # Request timeout - longer for high-res generation
    request_timeout: int = 120  # seconds - increased for 4K image generation

    # Supported aspect ratios (all models)
    # 1:4, 4:1, 1:8, 8:1 are new in Nano Banana 2 (gemini-3.1-flash-image-preview)
    supported_aspect_ratios: tuple = (
        "1:1",    # Square (1024×1024)
        "2:3",    # Portrait (832×1248)
        "3:2",    # Landscape (1248×832)
        "3:4",    # Portrait (864×1184)
        "4:3",    # Landscape (1184×864)
        "4:5",    # Portrait (896×1152)
        "5:4",    # Landscape (1152×896)
        "9:16",   # Mobile portrait (768×1344)
        "16:9",   # Widescreen (1344×768)
        "21:9",   # Ultra-wide (1536×672)
        "1:4",    # Tall vertical (NB2+)
        "4:1",    # Wide horizontal (NB2+)
        "1:8",    # Ultra-tall vertical (NB2+)
        "8:1",    # Ultra-wide horizontal (NB2+)
    )

    # Image Search Grounding (NB2 exclusive - Pro does NOT support it)
    enable_grounding: bool = False
