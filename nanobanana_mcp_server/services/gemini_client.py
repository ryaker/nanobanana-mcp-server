from google import genai
from google.genai import types as gx
from typing import List, Optional
import base64
import logging
from ..config.settings import GeminiConfig, ServerConfig


class GeminiClient:
    """Wrapper for Google Gemini API client with error handling."""

    def __init__(self, config: ServerConfig, gemini_config: GeminiConfig):
        self.config = config
        self.gemini_config = gemini_config
        self.logger = logging.getLogger(__name__)
        self._client = None

    @property
    def client(self) -> genai.Client:
        """Lazy initialization of Gemini client."""
        if self._client is None:
            self._client = genai.Client(api_key=self.config.gemini_api_key)
        return self._client

    def create_image_parts(self, images_b64: List[str], mime_types: List[str]) -> List[gx.Part]:
        """Convert base64 images to Gemini Part objects."""
        if not images_b64 or not mime_types:
            return []
        
        if len(images_b64) != len(mime_types):
            raise ValueError(f"Images and MIME types count mismatch: {len(images_b64)} vs {len(mime_types)}")
        
        parts = []
        for i, (b64, mime_type) in enumerate(zip(images_b64, mime_types)):
            if not b64 or not mime_type:
                self.logger.warning(f"Skipping empty image or MIME type at index {i}")
                continue
                
            try:
                raw_data = base64.b64decode(b64)
                if len(raw_data) == 0:
                    self.logger.warning(f"Skipping empty image data at index {i}")
                    continue
                    
                part = gx.Part.from_bytes(data=raw_data, mime_type=mime_type)
                parts.append(part)
            except Exception as e:
                self.logger.error(f"Failed to process image at index {i}: {e}")
                raise ValueError(f"Invalid image data at index {i}: {e}")
        return parts

    def generate_content(
        self,
        contents: List,
        aspect_ratio: Optional[str] = None,
        resolution: Optional[str] = None,
        use_grounding: bool = False,
        model: Optional[str] = None,
        thinking_level: Optional[str] = None,
        **kwargs,
    ) -> any:
        """Generate content using Gemini API with error handling.

        Args:
            contents: List of content parts (text, images)
            aspect_ratio: Optional aspect ratio (e.g., "1:1", "16:9")
            resolution: Optional resolution ("1K", "2K", or "4K" - Gemini 3 Pro Image only)
                       Controls actual output pixel dimensions:
                       - 1K: Base resolution (e.g., 16:9 = 1376×768, 1210 tokens)
                       - 2K: 2× pixel dimensions (e.g., 16:9 = 2752×1536, 1210 tokens)
                       - 4K: 4× pixel dimensions (e.g., 16:9 = 5504×3072, 2000 tokens)
            use_grounding: Enable Google Search grounding (Gemini 3 Pro Image only)
                          Allows model to search Google for real-time information before generating.
                          Use for weather forecasts, stock charts, recent events, current data.
                          Note: Automatically sets responseModalities to ["Text", "Image"] when enabled.
            model: Optional model override
            **kwargs: Additional arguments passed to generate_content

        Returns:
            Gemini API response
        """
        try:
            # Remove unsupported request_options parameter
            kwargs.pop("request_options", None)

            # Create config with ImageConfig
            # Note: When grounding is enabled, must use both Text and Image modalities
            config_kwargs = {
                "responseModalities": ["Text", "Image"] if use_grounding else ["Image"],
            }

            # Configure image settings
            image_config = {}
            if aspect_ratio:
                image_config["aspect_ratio"] = aspect_ratio
            if resolution:
                # Use image_size parameter (Gemini 3 Pro Image only)
                # Accepts "1K" (default), "2K", or "4K" - must be uppercase
                # Controls actual pixel dimensions (2K = 2×, 4K = 4× vs 1K base)
                image_config["image_size"] = resolution

            if image_config:
                config_kwargs["imageConfig"] = gx.ImageConfig(**image_config)

            # Configure Google Search grounding
            # Per docs: use tools parameter with google_search, and responseModalities must include Text
            if use_grounding:
                config_kwargs["tools"] = [{"google_search": {}}]

            # Configure thinking level (Nano Banana 2 / gemini-3.1-flash-image-preview)
            if thinking_level:
                level_map = {"low": gx.ThinkingLevel.LOW, "high": gx.ThinkingLevel.HIGH}
                if thinking_level.lower() in level_map:
                    config_kwargs["thinking_config"] = gx.ThinkingConfig(
                        thinking_level=level_map[thinking_level.lower()]
                    )

            kwargs["config"] = gx.GenerateContentConfig(**config_kwargs)

            # Use model override if provided, otherwise use default from config
            model_name = model or self.gemini_config.model_name

            response = self.client.models.generate_content(
                model=model_name, contents=contents, **kwargs
            )
            return response
        except Exception as e:
            self.logger.error(f"Gemini API error: {e}")
            raise

    def extract_images(self, response) -> List[bytes]:
        """Extract image bytes from Gemini response."""
        images = []
        candidates = getattr(response, "candidates", None)
        if not candidates or len(candidates) == 0:
            return images

        first_candidate = candidates[0]
        if not hasattr(first_candidate, "content") or not first_candidate.content:
            return images

        content_parts = getattr(first_candidate.content, "parts", [])
        for part in content_parts:
            inline_data = getattr(part, "inline_data", None)
            if inline_data and hasattr(inline_data, "data") and inline_data.data:
                images.append(inline_data.data)

        return images

    def upload_file(self, file_path: str, display_name: Optional[str] = None):
        """Upload file to Gemini Files API.

        Note: display_name is kept for API compatibility but ignored as the
        Gemini Files API does not support display_name parameter in upload.
        """
        try:
            # Gemini Files API only accepts file parameter
            return self.client.files.upload(file=file_path)
        except Exception as e:
            self.logger.error(f"File upload error: {e}")
            raise

    def get_file_metadata(self, file_name: str):
        """Get file metadata from Gemini Files API."""
        try:
            return self.client.files.get(name=file_name)
        except Exception as e:
            self.logger.error(f"File metadata error: {e}")
            raise
