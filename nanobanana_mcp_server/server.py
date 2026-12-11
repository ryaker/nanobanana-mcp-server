#!/usr/bin/env python3
"""
Nano Banana 3 MCP Server - Main Entry Point

Remote-ready MCP server (Streamable HTTP + stdio) powered by Gemini Nano Banana 3
(gemini-nano-banana-3), with backward support for Nano Banana 2, Pro, and 1.
"""

import logging
import os
import sys

from . import services
from .config.settings import GeminiConfig, ServerConfig
from .core.exceptions import ConfigurationError
from .core.server import NanoBananaMCP
from .utils.logging_utils import setup_logging


def _ensure_logging() -> None:
    if not logging.getLogger().hasHandlers():
        log_level = os.getenv("LOG_LEVEL", "INFO")
        log_format = os.getenv("LOG_FORMAT", "standard")
        setup_logging(level=log_level, format_type=log_format)


def create_wrapper_app() -> NanoBananaMCP:
    """Create the complete application wrapper (used by direct execution and ASGI)."""
    _ensure_logging()
    logger = logging.getLogger(__name__)
    logger.info("Initializing Nano Banana 3 MCP Server...")

    server_config = ServerConfig.from_env()
    gemini_config = GeminiConfig()

    logger.info(f"Server transport: {server_config.transport}")
    logger.info(f"Gemini model: {gemini_config.model_name} (api_version={gemini_config.api_version})")

    services.initialize_services(server_config, gemini_config)
    image_service = services.get_image_service()

    app = NanoBananaMCP(server_config)
    app.image_service = image_service

    logger.info("Server initialized successfully")
    return app


def create_app():
    """Application factory returning the inner FastMCP server instance (FastMCP CLI)."""
    return create_wrapper_app().server


def main():
    """Main CLI entry point for stdio or HTTP server execution."""
    _ensure_logging()
    logger = logging.getLogger(__name__)

    try:
        logger.info("Starting Nano Banana 3 MCP Server...")
        logger.info(f"Python version: {sys.version}")
        app = create_wrapper_app()
        app.run()
    except ConfigurationError as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        logger.info("Server shutdown requested by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
