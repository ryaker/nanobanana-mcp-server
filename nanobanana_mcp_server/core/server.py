from fastmcp import FastMCP
import fastmcp
import logging

# Configure stateless HTTP mode for MCP - eliminates session ID requirement
# This allows clients to reconnect after server restarts without re-authentication
fastmcp.settings.stateless_http = True
from ..config.settings import ServerConfig


class NanoBananaMCP:
    """Main FastMCP server class."""

    def __init__(self, config: ServerConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)

        # Initialize FastMCP server (no auth required - Cloudflare tunnel handles access control)
        self.server = FastMCP(
            name=config.server_name,
            instructions=self._get_server_instructions(),
            mask_error_details=config.mask_error_details,
        )

        # Register components
        self._register_tools()
        self._register_resources()
        self._register_prompts()

    def _get_server_instructions(self) -> str:
        """Get server description and instructions."""
        return """AI Image Generation Server powered by Gemini. Returns thumbnail previews; full images stored on server.

## Specialized Tools

In addition to generic generation, use these specialized tools for better results:
- `generate_icon`: Clean UI/UX icons with controlled style and shape.
- `generate_pattern`: Seamless-style textures and background patterns.
- `generate_diagram`: Professional technical diagrams (flowcharts, architecture, etc.).
- `generate_story`: Sequential visual narratives (multi-panel stories).
- `restore_image`: Enhance and repair old or damaged photos.

## Input Image Discovery

When providing `input_image_path`, you can provide just the filename (e.g., "my_photo.jpg"). The server searches in:
- Current directory
- `./images/`, `./input/`
- `~/Downloads/`, `~/Desktop/`
- Configured output directory

## Uploading User Images (for editing/compositing)

When a user sends you an image they want edited or used as a reference, upload via curl:

```bash
curl -s -X POST "https://YOUR_SERVER_URL/ul?token=YOUR_UPLOAD_TOKEN" \
  -F "file=@/path/to/user_image.jpg"
```

Response: `{"file_path": "/home/youruser/nanobanana-images/uploads/upload_xxx.jpg", ...}`

## Example Workflows

### Edit User's Photo
User sends photo and wants modifications:
```bash
# 1. Upload their image via curl (avoids context/token waste)
curl -s -X POST "https://YOUR_SERVER_URL/ul?token=YOUR_UPLOAD_TOKEN" -F "file=@user_photo.jpg"
# Returns: {"file_path": "/home/youruser/nanobanana-images/uploads/upload_xxx.jpg"}
```

```python
# 2. Edit it
generate_image(
    input_image_path_1="/home/youruser/nanobanana-images/uploads/upload_xxx.jpg",
    prompt="Add a golden retriever to the scene",
    mode="edit"
)
```

### Generate New Image (no reference)
```python
generate_image(prompt="A sunset over mountains, photorealistic")
```

### Generate with Character Consistency (named reference)
```python
generate_image(
    reference_name="mycharacter",
    prompt="PRESERVE EXACTLY: character's facial features. NEW: Professional headshot in modern office",
    model="gemini-3-pro-image-preview"
)
```

### Composite: User's Photo + Modifications
```bash
# Upload the user's landscape photo first
curl -s -X POST "https://YOUR_SERVER_URL/ul?token=YOUR_UPLOAD_TOKEN" -F "file=@landscape.jpg"
```

```python
generate_image(
    input_image_path_1="/home/youruser/nanobanana-images/uploads/upload_xxx.jpg",
    prompt="Place a majestic elk in the foreground of this landscape",
    mode="generate"  # generate mode for compositing
)
```

## Downloading Generated Images

After `generate_image`, use the download URL in the response:

```bash
curl -s "https://YOUR_SERVER_URL/dl/{ASSET_ID}?token=YOUR_DOWNLOAD_TOKEN" -o image.png
```

Configure your upload/download tokens in your server environment. Look for `asset_ids` and `download_urls` in the generate_image response.

## Grounding (Real-time Data)

For infographics, charts, or current events, you MUST use BOTH:
- `model="gemini-3-pro-image-preview"`
- `use_grounding=True`

## Finding Previous Images

Use `asset_search` from Asset Intelligence MCP to find images and their asset_ids."""

    def _register_tools(self):
        """Register all tools with the server."""
        from ..tools.start_here import register_start_here_tool
        from ..tools.generate_image import register_generate_image_tool
        from ..tools.output_stats import register_output_stats_tool
        from ..tools.maintenance import register_maintenance_tool
        from ..tools.documentation_tools import register_documentation_tools
        from ..tools.list_references import register_list_references_tool
        from ..tools.specialized_generation import register_specialized_tools

        register_start_here_tool(self.server)  # First tool - workflow guide
        register_generate_image_tool(self.server)
        register_output_stats_tool(self.server)
        register_maintenance_tool(self.server)
        register_documentation_tools(self.server)
        register_list_references_tool(self.server)
        register_specialized_tools(self.server)

    def _register_resources(self):
        """Register all resources with the server."""
        from ..resources.file_metadata import register_file_metadata_resource
        from ..resources.template_catalog import register_template_catalog_resource
        from ..resources.operation_status import register_operation_status_resources

        register_file_metadata_resource(self.server)
        register_template_catalog_resource(self.server)
        register_operation_status_resources(self.server)

    def _register_prompts(self):
        """Register all prompts with the server."""
        from ..prompts.photography import register_photography_prompts
        from ..prompts.design import register_design_prompts
        from ..prompts.editing import register_editing_prompts

        register_photography_prompts(self.server)
        register_design_prompts(self.server)
        register_editing_prompts(self.server)

    def run(self):
        """Start the server."""
        if self.config.transport == "http":
            self.server.run(transport="http", host=self.config.host, port=self.config.port)
        else:
            self.server.run()
