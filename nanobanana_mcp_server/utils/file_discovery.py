import os
import logging
from typing import Optional, List
from ..config.settings import ServerConfig

logger = logging.getLogger(__name__)

def find_image_file(filename: str, search_dirs: Optional[List[str]] = None) -> Optional[str]:
    """
    Search for an image file in common locations.
    
    If filename is an absolute path that exists, returns it directly.
    Otherwise, searches in search_dirs and common user directories.
    """
    if not filename:
        return None

    # 1. If absolute path or exists relative to CWD
    if os.path.isabs(filename) and os.path.exists(filename):
        return filename
    
    if os.path.exists(filename):
        return os.path.abspath(filename)

    # 2. Prepare search directories
    if search_dirs is None:
        search_dirs = []
    
    # Add project-specific dirs
    search_dirs.extend([
        ".",
        "images",
        "input",
        "nanobanana-output",
        "tmp/attachments"
    ])
    
    # Add user-specific dirs
    home = os.path.expanduser("~")
    search_dirs.extend([
        os.path.join(home, "Downloads"),
        os.path.join(home, "Desktop"),
        os.path.join(home, "nanobanana-images")
    ])
    
    # Add configured output dir from settings
    try:
        config = ServerConfig.from_env()
        if config.output_dir:
            search_dirs.append(config.output_dir)
    except Exception:
        pass

    # 3. Search for the file
    for directory in search_dirs:
        # Skip if directory doesn't exist
        expanded_dir = os.path.expanduser(directory)
        if not os.path.exists(expanded_dir):
            continue
            
        target_path = os.path.join(expanded_dir, filename)
        if os.path.exists(target_path) and os.path.isfile(target_path):
            logger.info(f"Found image file: {target_path}")
            return os.path.abspath(target_path)
            
        # Try adding common extensions if missing
        base, ext = os.path.splitext(filename)
        if not ext:
            for common_ext in [".png", ".jpg", ".jpeg", ".webp"]:
                extended_path = os.path.join(expanded_dir, filename + common_ext)
                if os.path.exists(extended_path) and os.path.isfile(extended_path):
                    logger.info(f"Found image file with extension: {extended_path}")
                    return os.path.abspath(extended_path)

    logger.warning(f"Could not find image file: {filename}")
    return None
