"""
Asset Catalog Service - REST API Integration with Asset Intelligence.

After generating/editing images, automatically catalogs them to the
central Asset Intelligence catalog via a simple REST endpoint.

Both services run locally, so this is just a simple HTTP POST to
localhost:8765/api/catalog - no MCP protocol complexity.

Optionally uses Gemini to generate rich visual descriptions of images
for better searchability and organization.
"""

import os
import logging
from typing import Optional, List, Dict, Any
from pathlib import Path

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False

try:
    from google import genai
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False


class AssetCatalogService:
    """
    Service for cataloging generated images to Asset Intelligence.

    Uses a simple REST API call to the Asset Intelligence MCP server
    at localhost:8765/api/catalog for cataloging, and /api/check for
    pre-generation similarity checks.
    """

    DEFAULT_API_URL = "http://localhost:8765/api/catalog"
    DEFAULT_CHECK_URL = "http://localhost:8765/api/check"

    def __init__(
        self,
        api_url: Optional[str] = None,
        enabled: bool = True,
        visual_analysis: bool = True,
        gemini_api_key: Optional[str] = None,
    ):
        """
        Initialize the asset catalog service.

        Args:
            api_url: URL of the Asset Intelligence REST API
                    Defaults to http://localhost:8765/api/catalog
            enabled: Whether to enable auto-cataloging (can be disabled for testing)
            visual_analysis: Whether to use Gemini for visual description generation
            gemini_api_key: Gemini API key (defaults to GEMINI_API_KEY env var)
        """
        self.logger = logging.getLogger(__name__)

        # API URLs — only enabled when explicitly configured via env or constructor
        configured_url = (
            api_url
            or os.environ.get("ASSET_CATALOG_URL", "").strip()
            or os.environ.get("ASSET_INTELLIGENCE_API_URL", "").strip()
        )
        self.api_url = configured_url or self.DEFAULT_API_URL
        self.check_url = self.api_url.replace("/api/catalog", "/api/check")

        if not HTTPX_AVAILABLE or not configured_url:
            if not HTTPX_AVAILABLE:
                self.logger.debug("httpx not installed - asset cataloging disabled")
            else:
                self.logger.debug("ASSET_CATALOG_URL not set - asset cataloging disabled")
            self.enabled = False
        else:
            self.enabled = enabled

        # Visual analysis setup
        self.visual_analysis = visual_analysis and GENAI_AVAILABLE
        self._genai_client = None

        if visual_analysis and GENAI_AVAILABLE:
            api_key = gemini_api_key or os.environ.get("GEMINI_API_KEY")
            if api_key:
                self._genai_client = genai.Client(api_key=api_key)
                self.logger.info("Visual analysis enabled with Gemini")
            else:
                self.visual_analysis = False
                self.logger.warning("No GEMINI_API_KEY - visual analysis disabled")
        elif visual_analysis and not GENAI_AVAILABLE:
            self.logger.warning("google-genai not available - visual analysis disabled")

        self.logger.info(f"Asset catalog service initialized: api={self.api_url}, enabled={self.enabled}, visual_analysis={self.visual_analysis}")

    async def close(self):
        """No-op for compatibility."""
        pass

    async def check_before_generate(
        self,
        description: str,
        subject: Optional[str] = None,
        concept: Optional[str] = None,
        aspect_ratio: Optional[str] = None,
        similarity_threshold: float = 0.7,
    ) -> Dict[str, Any]:
        """
        Check Asset Intelligence for similar existing assets before generating.

        Call this BEFORE generating a new image to see if a similar asset exists
        that could be reused or edited instead of generating new.

        Args:
            description: Description of the image to generate
            subject: Subject type (e.g., 'brand_mascot', 'generic_woman')
            concept: Concept type (e.g., 'woman_laptop', 'professional_headshot')
            aspect_ratio: Required aspect ratio (e.g., '16:9', '1:1')
            similarity_threshold: Minimum similarity score (0.0-1.0)

        Returns:
            Dict with:
                - action: 'reuse', 'edit', or 'generate'
                - reason: Explanation for the recommendation
                - matches: List of similar existing assets
                - suggestions: Alternative concept suggestions
        """
        if not self.enabled:
            return {
                "action": "generate",
                "reason": "Asset catalog service disabled",
                "matches": [],
                "suggestions": []
            }

        try:
            payload = {
                "description": description,
                "similarity_threshold": similarity_threshold,
            }
            if subject:
                payload["subject"] = subject
            if concept:
                payload["concept"] = concept
            if aspect_ratio:
                payload["aspect_ratio"] = aspect_ratio

            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(self.check_url, json=payload)

                if response.status_code == 200:
                    result = response.json()
                    self.logger.info(
                        f"Pre-generation check: action={result.get('action')}, "
                        f"matches={result.get('match_count', 0)}"
                    )
                    return result
                else:
                    self.logger.warning(
                        f"Pre-generation check failed: {response.status_code}"
                    )
                    return {
                        "action": "generate",
                        "reason": f"Check API error: {response.status_code}",
                        "matches": [],
                        "suggestions": []
                    }

        except httpx.ConnectError:
            self.logger.debug(
                f"Could not connect to Asset Intelligence check API at {self.check_url}"
            )
            return {
                "action": "generate",
                "reason": "Asset Intelligence not available",
                "matches": [],
                "suggestions": []
            }
        except Exception as e:
            self.logger.warning(f"Pre-generation check error: {e}")
            return {
                "action": "generate",
                "reason": f"Check error: {e}",
                "matches": [],
                "suggestions": []
            }

    async def analyze_image_visually(
        self,
        filepath: str,
        original_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Use Gemini to visually analyze an image and generate rich metadata.

        This provides better descriptions, subject/concept detection, and tags
        than relying solely on the generation prompt.

        Args:
            filepath: Path to the image file
            original_prompt: Original generation prompt for context

        Returns:
            Dict with 'description', 'subject', 'concept', 'tags', 'style'
        """
        if not self.visual_analysis or not self._genai_client:
            return {}

        try:
            # Read image and encode as base64
            with open(filepath, "rb") as f:
                image_data = f.read()

            # Create the analysis prompt
            analysis_prompt = """Analyze this image and provide structured metadata for a marketing asset catalog.

Return a JSON object with these fields:
{
  "description": "A detailed 2-3 sentence description of the image content, suitable for search",
  "subject": "Primary subject type: Use the character/brand name if recognizable from a reference image, otherwise generic_woman, generic_man, product, infographic, landscape, or null",
  "concept": "Scene concept: woman_laptop, professional_headshot, coaching_session, outdoor_nature, speaking_stage, meditation, celebration, travel, morning_routine, exercise_wellness, reading_learning, or null",
  "style": "Visual style: pixar_3d, photorealistic, illustrated, abstract",
  "mood": "Emotional mood: professional, warm, energetic, calm, joyful, inspirational",
  "tags": ["array", "of", "relevant", "searchable", "keywords"],
  "platforms": ["suggested platforms: linkedin, instagram, blog, twitter, email"]
}

Important for subject detection:
- Named characters should only be identified when a reference image was clearly used for consistency
- If the image is photorealistic with a generic-looking person, use "generic_woman" or "generic_man"
- Only use a character name for images that clearly match a known reference"""

            if original_prompt:
                analysis_prompt += f"\n\nOriginal generation prompt for context: {original_prompt}"

            # Call Gemini for analysis using proper Part format
            from google.genai import types

            # Detect mime type from file extension
            suffix = Path(filepath).suffix.lower()
            mime_types = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
            }
            mime_type = mime_types.get(suffix, "image/png")

            response = self._genai_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[
                    types.Part.from_bytes(data=image_data, mime_type=mime_type),
                    analysis_prompt
                ],
            )

            # Parse the JSON response
            response_text = response.text.strip()

            # Handle markdown code blocks
            if response_text.startswith("```"):
                lines = response_text.split("\n")
                response_text = "\n".join(lines[1:-1])

            import json
            analysis = json.loads(response_text)

            self.logger.debug(f"Visual analysis completed for {filepath}")
            return analysis

        except Exception as e:
            self.logger.warning(f"Visual analysis failed for {filepath}: {e}")
            return {}

    async def catalog_image(
        self,
        filepath: str,
        prompt: str,
        subject: Optional[str] = None,
        concept: Optional[str] = None,
        tags: Optional[List[str]] = None,
        generation_model: Optional[str] = None,
        reference_images: Optional[List[str]] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        use_visual_analysis: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """
        Catalog a generated image to Asset Intelligence via REST API.

        Makes a simple HTTP POST to localhost:8765/api/catalog.
        The Asset Intelligence server handles all the heavy lifting:
        - Computing file hash
        - Generating CLIP embeddings
        - Storing in SQLite

        Args:
            filepath: Full path to the generated image file
            prompt: The generation prompt (used as description)
            subject: Subject classification (e.g., 'brand_mascot', 'generic_woman')
            concept: Concept classification (e.g., 'woman_laptop', 'outdoor_nature')
            tags: List of tags for categorization
            generation_model: Model used for generation
            reference_images: List of reference image paths used
            width: Image width in pixels (optional, server will detect)
            height: Image height in pixels (optional, server will detect)
            use_visual_analysis: Whether to use Gemini for visual description

        Returns:
            Dict with asset_id and status, or None if failed/disabled
        """
        if not self.enabled:
            self.logger.debug("Asset cataloging disabled, skipping")
            return None

        try:
            # Use visual analysis if enabled and requested
            description = prompt
            if use_visual_analysis and self.visual_analysis:
                self.logger.debug(f"Running visual analysis for {filepath}")
                analysis = await self.analyze_image_visually(filepath, prompt)

                if analysis:
                    description = analysis.get('description', prompt)
                    subject = subject or analysis.get('subject')
                    concept = concept or analysis.get('concept')

                    # Merge tags
                    visual_tags = analysis.get('tags', [])
                    if analysis.get('style'):
                        visual_tags.append(f"style:{analysis['style']}")
                    if analysis.get('mood'):
                        visual_tags.append(f"mood:{analysis['mood']}")
                    if analysis.get('platforms'):
                        visual_tags.extend([f"platform:{p}" for p in analysis['platforms']])

                    tags = list(set((tags or []) + visual_tags))

            # Fallback to prompt-based detection
            if not subject:
                subject = self._detect_subject(prompt)
            if not concept:
                concept = self._detect_concept(prompt)
            if not tags:
                tags = self._extract_tags(prompt)

            # Add model tags for filtering by generation source
            if generation_model:
                tags = tags or []
                tags.append('gemini')  # All nanobanana images are from Gemini
                tags.append(generation_model)  # e.g., 'gemini-3-pro-image'
                # Add simplified model tag
                if "nano-banana-3" in generation_model:
                    tags.append("nano-banana-3")
                elif 'gemini-3-pro' in generation_model:
                    tags.append('gemini-3-pro')
                elif 'gemini-3.1-flash' in generation_model:
                    tags.append('gemini-3.1-flash')
                    tags.append('nano-banana-2')
                elif 'gemini-2.5-flash' in generation_model:
                    tags.append('gemini-2.5-flash')
                tags = list(set(tags))  # Deduplicate

            # Check file exists
            filepath_obj = Path(filepath)
            if not filepath_obj.exists():
                self.logger.warning(f"File not found: {filepath}")
                return None

            # Build the catalog request payload
            payload = {
                "filepath": str(filepath),
                "description": description[:2000] if description else prompt[:2000],
                "prompt": prompt,
                "subject": subject,
                "concept": concept,
                "tags": tags or [],
                "generation_model": generation_model,
                "reference_images": reference_images or [],
            }

            # Make HTTP POST to Asset Intelligence REST API
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(self.api_url, json=payload)

                if response.status_code == 200:
                    result = response.json()
                    self.logger.info(
                        f"Successfully cataloged image: {filepath_obj.name} "
                        f"(id: {result.get('asset_id', 'unknown')})"
                    )
                    return result
                else:
                    self.logger.error(
                        f"Asset catalog API error: {response.status_code} - {response.text}"
                    )
                    return None

        except httpx.ConnectError:
            self.logger.warning(
                f"Could not connect to Asset Intelligence API at {self.api_url}. "
                "Is the server running?"
            )
            return None
        except Exception as e:
            self.logger.error(f"Error cataloging image: {e}")
            return None

    def _detect_subject(self, prompt: str) -> Optional[str]:
        """Detect subject from prompt text."""
        prompt_lower = prompt.lower()

        if any(x in prompt_lower for x in ['woman', 'female', 'lady', 'girl', 'she', 'her']):
            return 'generic_woman'
        elif any(x in prompt_lower for x in ['man', 'male', 'guy', 'he', 'him']):
            return 'generic_man'
        elif 'infographic' in prompt_lower:
            return 'infographic'
        elif 'product' in prompt_lower:
            return 'product'
        elif any(x in prompt_lower for x in ['landscape', 'nature', 'scenery']):
            return 'landscape'

        return None

    def _detect_concept(self, prompt: str) -> Optional[str]:
        """Detect concept from prompt text."""
        prompt_lower = prompt.lower()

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
            'peace_framework': ['peace', 'framework', 'abundance', 'money mindset'],
        }

        for concept, keywords in concept_patterns.items():
            if any(kw in prompt_lower for kw in keywords):
                return concept

        return None

    def _extract_tags(self, prompt: str) -> List[str]:
        """Extract relevant tags from prompt."""
        tags = []
        prompt_lower = prompt.lower()

        # Mood/style tags
        if any(x in prompt_lower for x in ['warm', 'cozy', 'friendly']):
            tags.append('warm_mood')
        if any(x in prompt_lower for x in ['professional', 'business', 'corporate']):
            tags.append('professional')
        if any(x in prompt_lower for x in ['magical', 'sparkle', 'glow']):
            tags.append('magical')

        # Platform hints
        if 'linkedin' in prompt_lower:
            tags.append('linkedin')
        if 'instagram' in prompt_lower:
            tags.append('instagram')
        if 'blog' in prompt_lower:
            tags.append('blog')
        if 'social media' in prompt_lower:
            tags.append('social_media')

        # Style indicators
        if any(x in prompt_lower for x in ['pixar', '3d animated', 'cartoon']):
            tags.append('style:pixar_3d')
        elif any(x in prompt_lower for x in ['photorealistic', 'realistic', 'photograph']):
            tags.append('style:photorealistic')

        return tags


# Module-level singleton for easy access
_catalog_service: Optional[AssetCatalogService] = None


def get_asset_catalog_service() -> AssetCatalogService:
    """Get or create the asset catalog service singleton."""
    global _catalog_service
    if _catalog_service is None:
        _catalog_service = AssetCatalogService()
    return _catalog_service
