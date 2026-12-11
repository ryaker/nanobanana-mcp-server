"""Main FastMCP server assembly for local stdio and remote Streamable HTTP MCP."""

from __future__ import annotations

import inspect
import logging
from typing import Any, Dict

from fastmcp import FastMCP

from ..config.settings import ServerConfig


class NanoBananaMCP:
    """Main FastMCP server class for Nano Banana 3."""

    def __init__(self, config: ServerConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.image_service = None

        fastmcp_kwargs: Dict[str, Any] = {
            "name": config.server_name,
            "instructions": self._get_server_instructions(),
            "mask_error_details": config.mask_error_details,
        }

        self.server = FastMCP(**fastmcp_kwargs)

        self._register_tools()
        self._register_resources()
        self._register_prompts()

    def _get_server_instructions(self) -> str:
        """Get concise instructions for Claude and remote MCP clients."""
        return """Nano Banana 3 Remote MCP Server (Streamable HTTP) powered by Gemini Nano Banana 3 (`gemini-nano-banana-3`).

## Core Capabilities & Tools
- `generate_image`: Generate images (supports `background="transparent"` RGBA PNGs, `resolution` 0.5K–8K, 14 aspect ratios, `brand_colors`, `thinking_level`, `use_grounding`, and remote `image_url`/`image_base64`/`asset_id` references).
- `edit_image`: Precision editing via natural language, **binary hard masks** (`mask_image_url`/`mask_image_base64`/`mask_asset_id`), or **stateful multi-turn editing** (`previous_interaction_id`).
- `decompose_layers`: Split a scene or image into Layer 0 (inpainted background plate) + 3–6 transparent RGBA foreground layers.
- `generate_svg`: Generate self-contained editable layered SVGs (`image/svg+xml` with live `<text>` and `<g>` tags) + PNG preview.
- `segment_object`: Isolate single or multiple objects onto a transparent RGBA PNG background.
- `upscale_image`: Directly upscale images to `2K`, `4K`, or `8K`.
- `dense_perception`: Generate pixel-aligned `metric_depth`, `surface_normals`, or `instance_segmentation` maps.
- Specialized tools: `generate_icon`, `generate_pattern`, `generate_diagram`, `restore_image`, `generate_story`, `list_reference_images`, `show_output_stats`, `maintenance`, `start_here`.

## Remote Workflow Tips
1. Pass `asset_id` (from any prior tool response) or `image_url` / `image_base64` directly — no local filesystem access required.
2. Chain multi-turn edits with `previous_interaction_id` from the prior tool response to refine results without re-uploading bytes.
3. Full-resolution images and SVGs are available via the returned `download_urls` (`/dl/{asset_id}`)."""

    def _register_tools(self):
        from ..tools.documentation_tools import register_documentation_tools
        from ..tools.generate_image import register_generate_image_tool
        from ..tools.list_references import register_list_references_tool
        from ..tools.maintenance import register_maintenance_tool
        from ..tools.nano_banana_3_tools import register_nano_banana_3_tools
        from ..tools.output_stats import register_output_stats_tool
        from ..tools.specialized_generation import register_specialized_tools
        from ..tools.start_here import register_start_here_tool

        register_start_here_tool(self.server)
        register_generate_image_tool(self.server)
        register_nano_banana_3_tools(self.server)
        register_specialized_tools(self.server)
        register_list_references_tool(self.server)
        register_output_stats_tool(self.server)
        register_maintenance_tool(self.server)
        register_documentation_tools(self.server)

    def _register_resources(self):
        from ..resources.file_metadata import register_file_metadata_resource
        from ..resources.operation_status import register_operation_status_resources
        from ..resources.stored_images import register_stored_image_resources
        from ..resources.template_catalog import register_template_catalog_resource

        register_file_metadata_resource(self.server)
        register_template_catalog_resource(self.server)
        register_operation_status_resources(self.server)
        register_stored_image_resources(self.server)

    def _register_prompts(self):
        from ..prompts.design import register_design_prompts
        from ..prompts.editing import register_editing_prompts
        from ..prompts.photography import register_photography_prompts

        register_photography_prompts(self.server)
        register_design_prompts(self.server)
        register_editing_prompts(self.server)

    def build_http_app(self):
        """Build the FastMCP Streamable HTTP ASGI application."""
        sig = inspect.signature(self.server.http_app)
        kwargs: Dict[str, Any] = {}

        if "stateless_http" in sig.parameters:
            kwargs["stateless_http"] = self.config.stateless_http

        if "transport" in sig.parameters:
            kwargs["transport"] = "streamable-http"

        # FastMCP 4.x host/origin protection controls
        if "host_origin_protection" in sig.parameters:
            raw_hop = self.config.host_origin_protection
            if raw_hop in ("true", "1", "yes"):
                kwargs["host_origin_protection"] = True
            elif raw_hop in ("false", "0", "no"):
                kwargs["host_origin_protection"] = False
            else:
                kwargs["host_origin_protection"] = raw_hop

        if "allowed_hosts" in sig.parameters and self.config.allowed_hosts:
            kwargs["allowed_hosts"] = self.config.allowed_hosts
        if "allowed_origins" in sig.parameters and self.config.allowed_origins:
            kwargs["allowed_origins"] = self.config.allowed_origins

        return self.server.http_app(**kwargs)

    def run(self):
        """Start the server using stdio or Streamable HTTP."""
        if self.config.transport in ("http", "streamable-http"):
            sig = inspect.signature(self.server.run)
            run_kwargs: Dict[str, Any] = {
                "transport": "streamable-http" if self.config.transport == "streamable-http" else "http",
                "host": self.config.host,
                "port": self.config.port,
            }
            if "stateless_http" in sig.parameters:
                run_kwargs["stateless_http"] = self.config.stateless_http
            self.server.run(**run_kwargs)
        else:
            self.server.run()
