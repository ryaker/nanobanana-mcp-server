"""Statistics about the image output directory."""

import logging
from pathlib import Path
from typing import Any, Dict


class OutputStatsService:
    """Reports what is in the configured image output directory."""

    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)
        self.logger = logging.getLogger(__name__)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def get_output_stats(self) -> Dict[str, Any]:
        """Get statistics about the output directory."""
        try:
            image_files = [
                f
                for pattern in ("*.png", "*.jpg", "*.jpeg", "*.webp")
                for f in self.output_dir.glob(pattern)
                if not f.name.endswith("_thumb.jpeg")
            ]
            total_size = sum(f.stat().st_size for f in image_files)
            return {
                "output_directory": str(self.output_dir),
                "total_images": len(image_files),
                "total_size_bytes": total_size,
                "total_size_mb": round(total_size / (1024 * 1024), 2),
                "recent_images": [
                    f.name for f in sorted(image_files, key=lambda x: x.stat().st_mtime, reverse=True)[:5]
                ],
            }
        except Exception as e:
            self.logger.error(f"Failed to get output stats: {e}")
            return {"output_directory": str(self.output_dir), "error": str(e)}
