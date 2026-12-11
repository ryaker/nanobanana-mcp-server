"""Reference image registry for character consistency."""

import os
import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# Default config location
DEFAULT_REFERENCES_PATH = os.path.expanduser("~/.config/nanobanana/references.yaml")


def load_references(config_path: Optional[str] = None) -> Dict[str, str]:
    """
    Load reference image registry from YAML config.

    Args:
        config_path: Path to references.yaml (defaults to ~/.config/nanobanana/references.yaml)

    Returns:
        Dict mapping reference names to local file paths
    """
    path = config_path or DEFAULT_REFERENCES_PATH

    if not os.path.exists(path):
        logger.warning(f"References config not found at {path}, using empty registry")
        return {}

    try:
        import yaml
        with open(path, 'r') as f:
            data = yaml.safe_load(f) or {}

        # Filter to only string values (skip comments loaded as None)
        references = {k: v for k, v in data.items() if isinstance(v, str)}
        logger.info(f"Loaded {len(references)} reference images from {path}")
        return references

    except ImportError:
        # Fallback: simple parsing if PyYAML not installed
        logger.warning("PyYAML not installed, using simple parser")
        references = {}
        with open(path, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and ':' in line:
                    key, value = line.split(':', 1)
                    key = key.strip()
                    value = value.strip()
                    if value and not value.startswith('#'):
                        references[key] = value
        return references

    except Exception as e:
        logger.error(f"Failed to load references from {path}: {e}")
        return {}


def resolve_reference(name: str, references: Optional[Dict[str, str]] = None) -> Optional[str]:
    """
    Resolve a reference name to its local file path.

    Args:
        name: Reference name (e.g., "mycharacter")
        references: Optional pre-loaded references dict

    Returns:
        Local file path or None if not found
    """
    if references is None:
        references = load_references()

    path = references.get(name)

    if path and path.startswith("catalog:"):
        return path

    if path:
        # Expand ~ and validate exists
        expanded = os.path.expanduser(path)
        if os.path.exists(expanded):
            return expanded
        else:
            logger.warning(f"Reference '{name}' path does not exist: {expanded}")
            return None

    return None


def list_references(references: Optional[Dict[str, str]] = None) -> Dict[str, dict]:
    """
    List all available references with their status.

    Returns:
        Dict with reference info including path and exists status
    """
    if references is None:
        references = load_references()

    result = {}
    for name, path in references.items():
        if path.startswith("catalog:"):
            result[name] = {"path": path, "exists": True, "size_mb": None}
            continue
        expanded = os.path.expanduser(path)
        exists = os.path.exists(expanded)
        result[name] = {
            "path": expanded,
            "exists": exists,
            "size_mb": round(os.path.getsize(expanded) / (1024 * 1024), 2) if exists else None
        }

    return result
