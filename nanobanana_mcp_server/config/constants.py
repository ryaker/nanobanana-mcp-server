"""Application constants."""

# Supported image formats
SUPPORTED_IMAGE_TYPES = [
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
    "image/gif",
]

SUPPORTED_OUTPUT_MIME_TYPES = [
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/svg+xml",
]

# Default aspect ratio options
ASPECT_RATIOS = [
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

SERVER_VERSION = "3.0.0"

# The one model this server uses. Override with the NANOBANANA_MODEL environment variable.
MODEL_NANO_BANANA_3 = "gemini-nano-banana-3"

SUPPORTED_RESOLUTIONS = ("1K", "2K", "4K", "8K")
SUPPORTED_BACKGROUNDS = ("auto", "opaque", "transparent")
SUPPORTED_THINKING_LEVELS = ("minimal", "medium", "high")

# File processing constants
THUMBNAIL_SIZE = 256
TEMP_FILE_SUFFIX = ".tmp"
MAX_INPUT_IMAGES = 14  # up to 14 input images per request
MAX_REMOTE_IMAGE_BYTES = 25 * 1024 * 1024  # 25 MB limit for URL/base64 inputs

# Image processing defaults
DEFAULT_IMAGE_FORMAT = "png"
THUMBNAIL_FORMAT = "jpeg"

# Template categories
TEMPLATE_CATEGORIES = {
    "photography": "High-quality photographic images",
    "design": "Logos, branding, and graphic design",
    "commercial": "Product shots and commercial photography",
    "illustration": "Artistic illustrations and drawings",
    "editing": "Photo editing, masking, and retouching",
    "artistic": "Creative and artistic rendering",
    "vector": "Layered SVG graphics with live editable text",
    "decomposition": "Multi-layer decomposition and object segmentation",
}

# Error messages
ERROR_MESSAGES = {
    "missing_api_key": "GEMINI_API_KEY or GOOGLE_API_KEY must be set in environment",
    "invalid_image_format": "Unsupported image format. Supported types: {types}",
    "image_too_large": "Image size ({size}) exceeds maximum limit ({limit})",
    "validation_error": "Parameter validation failed: {details}",
    "api_error": "Gemini API error: {details}",
    "unknown_error": "An unexpected error occurred: {details}",
}
