"""Main FastMCP server assembly for local stdio and remote Streamable HTTP MCP."""

from __future__ import annotations

import inspect
import logging
from typing import Any, Dict

from fastmcp import FastMCP

from ..config.constants import SERVER_VERSION
from ..config.settings import ServerConfig


class NanoBananaMCP:
    """Main FastMCP server class for Nano Banana 3."""

    def __init__(self, config: ServerConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.image_service = None

        fastmcp_kwargs: Dict[str, Any] = {
            "name": config.server_name,
            "version": SERVER_VERSION,
            "instructions": self._get_server_instructions(),
            "mask_error_details": config.mask_error_details,
        }

        self.server = FastMCP(**fastmcp_kwargs)

        self._register_tools()
        self._register_resources()
        self._register_prompts()

    def _get_server_instructions(self) -> str:
        """Concise instructions for MCP clients."""
        return """Nano Banana 3 MCP server. One model (gemini-nano-banana-3) handles generation and editing. Call start_here first.

## Tools
- generate_image: new images, optionally guided by reference images (url, base64, asset_id, catalog_id, server path). Supports transparent RGBA output, 1K-8K, 14 aspect ratios, grounding, and thinking levels.
- edit_image: change an existing image with plain language, a binary hard mask, or a previous_interaction_id for multi-turn edits. The image can come from any source, including the image catalog (catalog_id).
- decompose_layers, generate_svg, segment_object, upscale_image, dense_perception: Nano Banana 3 workflows.
- search_catalog, get_catalog_image: find and fetch images already in the image catalog (when the server has one).
- make_mask: black-and-white edit mask from words. edit_image can also do this itself with mask_target.
- preview_image: large previews to judge faces, text and transparency.
- get_job, show_job_stats: results of long calls, and time and token use.
- catalog_update: tag catalog images.
- list_reference_images, show_output_stats, maintenance: housekeeping.

## Tips
1. Every result has an asset_id and an interaction_id. Pass interaction_id as previous_interaction_id to keep editing without re-uploading.
2. When the catalog is on, every output also gets a catalog_id. Use catalog_id as the image input to edit or reuse anything generated earlier.
3. Full-size files come back as download links in download_urls.
4. A long call returns a job_id instead of images. Call get_job with it; never call the tool again for the same request.
5. Pass idempotency_key on a generating call if you might need to repeat it.
6. Edits keep the source size. Change one thing per turn and say what must stay the same."""

    def _register_tools(self):
        from ..tools.catalog_tools import register_catalog_tools
        from ..tools.generate_image import register_generate_image_tool
        from ..tools.job_runner import register_job_tools
        from ..tools.list_references import register_list_references_tool
        from ..tools.maintenance import register_maintenance_tool
        from ..tools.nano_banana_3_tools import register_nano_banana_3_tools
        from ..tools.output_stats import register_output_stats_tool
        from ..tools.start_here import register_start_here_tool

        register_start_here_tool(self.server)
        register_generate_image_tool(self.server)
        register_nano_banana_3_tools(self.server)
        register_catalog_tools(self.server)
        register_list_references_tool(self.server)
        register_output_stats_tool(self.server)
        register_maintenance_tool(self.server)
        register_job_tools(self.server)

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
