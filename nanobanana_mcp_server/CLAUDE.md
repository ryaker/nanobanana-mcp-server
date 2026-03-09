# Nanobanana MCP Server - Agent Instructions

## Purpose

This is the core MCP server package for AI image generation using Gemini image models. You are working inside the main Python package.

## Package Structure

```
nanobanana_mcp_server/
├── server.py          # Entry point, create_app() factory
├── core/
│   └── server.py      # NanoBananaMCP class, tool/resource/prompt registration
├── config/
│   └── settings.py    # ServerConfig, GeminiConfig, environment handling
├── services/
│   ├── gemini_client.py       # Low-level Gemini API wrapper
│   ├── image_service.py       # High-level image operations
│   ├── file_service.py        # Gemini Files API integration
│   ├── asset_catalog_service.py  # Integration with Asset Intelligence
│   └── template_service.py    # Prompt template management
├── tools/
│   ├── generate_image.py      # Main generation tool (generation + editing)
│   ├── upload_file.py         # Files API upload
│   ├── output_stats.py        # Output directory stats
│   ├── maintenance.py         # Cleanup operations
│   ├── documentation_tools.py # Workflow/examples/best practices
│   └── list_references.py     # Named reference images
├── resources/                 # MCP resources (file metadata, templates)
├── prompts/                   # Reusable prompt templates
└── utils/                     # Shared utilities
```

## Key Files to Know

### `tools/generate_image.py`
The main tool. Handles both generation and editing via `mode` parameter:
- `mode="generate"` - Create new images from prompt
- `mode="edit"` - Modify existing images with instructions
- Supports reference images via `reference_name`, `reference_names`, `reference_file_ids`

### `services/asset_catalog_service.py`
Integration with Asset Intelligence MCP for auto-cataloging generated images.
- Uses Gemini visual analysis for metadata extraction
- **IMPORTANT**: Uses `types.Part.from_bytes()` format for Gemini API (not dict format)

### `config/settings.py`
Environment-based configuration:
- `GEMINI_API_KEY` / `GOOGLE_API_KEY` - Required
- `OUTPUT_DIR` - Where images are saved (default: `./output/`)
- `REFERENCE_REGISTRY` - JSON map of named references to file paths

## Development Commands

```bash
# Run server
python -m nanobanana_mcp_server.server

# Or with FastMCP CLI
fastmcp dev nanobanana_mcp_server.server:create_app

# Linting
ruff format .
ruff check .

# Tests
pytest
```

## Common Tasks

### Adding a New Tool
1. Create `tools/my_tool.py`
2. Implement `register_my_tool(server: FastMCP)` function
3. Register in `core/server.py` `_register_tools()` method

### Modifying Image Generation
- Generation logic: `tools/generate_image.py`
- Gemini API calls: `services/gemini_client.py`
- Post-processing: `services/image_service.py`

### Updating Server Instructions
Edit `core/server.py` `_get_server_instructions()` method.

## Gotchas

1. **Gemini API Format**: Always use `types.Part.from_bytes(data=image_data, mime_type=mime_type)` not dict format
2. **Logging**: Use `stderr` not `stdout` (STDIO transport reserves stdout for JSON-RPC)
3. **FastMCP Imports**: Use `from fastmcp.utilities.types import Image` (not `from fastmcp import Image`)

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `GEMINI_API_KEY` | Yes | Gemini API key |
| `OUTPUT_DIR` | No | Image output directory |
| `ASSET_CATALOG_URL` | No | Asset Intelligence MCP URL for auto-cataloging |
| `LOG_LEVEL` | No | DEBUG, INFO, WARNING, ERROR |
