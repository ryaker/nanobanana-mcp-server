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

# Model identifiers
MODEL_NANO_BANANA_3 = "gemini-nano-banana-3"
MODEL_NANO_BANANA_2_1 = "gemini-nano-banana-2.1"
MODEL_NANO_BANANA_2 = "gemini-3.1-flash-image"
MODEL_NANO_BANANA_2_LITE = "gemini-3.1-flash-lite-image"
MODEL_NANO_BANANA_PRO = "gemini-3-pro-image"
MODEL_NANO_BANANA_1 = "gemini-2.5-flash-image"

# Older "-preview" IDs now return 404 from the Gemini API; map them to the current IDs.
LEGACY_MODEL_ALIASES = {
    "gemini-3.1-flash-image-preview": MODEL_NANO_BANANA_2,
    "gemini-3-pro-image-preview": MODEL_NANO_BANANA_PRO,
}


def normalize_model_name(model):
    """Return the current Gemini API model ID for a possibly legacy model name."""
    if not model:
        return model
    return LEGACY_MODEL_ALIASES.get(model, model)


SUPPORTED_MODELS = (
    MODEL_NANO_BANANA_3,
    MODEL_NANO_BANANA_2_1,
    MODEL_NANO_BANANA_2,
    MODEL_NANO_BANANA_2_LITE,
    MODEL_NANO_BANANA_PRO,
    MODEL_NANO_BANANA_1,
)

# Parameters that Nano Banana 3 rejects if passed in GenerateContentConfig
NB3_UNSUPPORTED_SAMPLING_PARAMS = (
    "temperature",
    "top_p",
    "top_k",
    "seed",
    "logprobs",
    "presence_penalty",
    "frequency_penalty",
)

# File processing constants
THUMBNAIL_SIZE = 256
TEMP_FILE_SUFFIX = ".tmp"
MAX_INPUT_IMAGES = 14  # NB3 / Gemini 3 Pro support up to 14 reference images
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
