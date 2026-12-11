"""Start here tool - returns workflow documentation for Claude and remote MCP clients."""

import logging
from fastmcp import FastMCP


def register_start_here_tool(server: FastMCP):
    """Register the start_here tool with the FastMCP server."""

    @server.tool(
        annotations={
            "title": "Get started with Nano Banana 3 remote MCP workflows",
            "readOnlyHint": True,
            "openWorldHint": False,
        }
    )
    def start_here() -> str:
        """Call this FIRST to understand available Nano Banana 3 tools and remote MCP workflows."""
        logging.getLogger(__name__).info("start_here called - returning NB3 workflow guide")

        return """# Nano Banana 3 MCP Server — Remote Workflow Guide

Default model: **`gemini-nano-banana-3`** (Nano Banana 3), with native alpha transparency, hard-mask editing, stateful multi-turn interactions, layer decomposition, editable layered SVGs, object segmentation, 8K upscaling, and dense perception.

## Available Tools

| Tool | Purpose |
|------|---------|
| `generate_image` | Generate or edit images (supports `background="transparent"`, `resolution` 0.5K–8K, 14 aspect ratios, `brand_colors`, `thinking_level`, `use_grounding`) |
| `edit_image` | Dedicated editor: natural-language edits, **binary hard masks** (`mask_image_url`/`mask_image_base64`/`mask_asset_id`), and **stateful multi-turn edits** (`previous_interaction_id`) |
| `decompose_layers` | Split a scene or image into Layer 0 (inpainted background plate) + 3–6 transparent RGBA foreground layers |
| `generate_svg` | Generate editable layered SVG (`image/svg+xml` with live `<text>` and `<g>` groups) + PNG preview |
| `segment_object` | Isolate single or multiple objects onto a true transparent RGBA PNG background |
| `upscale_image` | Directly upscale an image to `2K`, `4K`, or `8K` while preserving composition |
| `dense_perception` | Generate pixel-aligned `metric_depth`, `surface_normals`, or `instance_segmentation` maps |
| `generate_icon` | UI/app icons (native RGBA transparency enabled by default) |
| `generate_pattern` | Seamless tileable patterns |
| `generate_diagram` | Technical diagrams & wireframes |
| `restore_image` | Repair and enhance old/damaged photos |
| `generate_story` | Multi-panel visual narratives with character consistency |
| `list_reference_images` | List named server references (`references.yaml`) |
| `show_output_stats` / `maintenance` | Inspect output directory & clean up expired Files API/local files |

## Remote Input Methods (No Local Disk Access Needed)

Every image input tool accepts **any** of:
1. `asset_id` — ID returned by a prior tool call (e.g. `"img_a1b2c3d4e5f6"`). Easiest for chaining!
2. `image_url` — Public HTTPS URL of an image.
3. `image_base64` — Base64 or `data:image/...;base64,...` string.
4. `file_id` — Gemini Files API ID (`files/...`).
5. `reference_name` — Named server reference from `list_reference_images`.
6. `image_path` — Server-side path or upload from `POST /ul`.

## Multi-Turn Iterative Editing (Zero Re-Upload)

Every Nano Banana 3 generation/edit returns an `interaction_id` and `asset_id`:
1. Call `generate_image(prompt="Sunlit Scandinavian living room, 16:9")` -> returns `interaction_id: "int_..."`, `asset_id: "img_..."`
2. Call `edit_image(instruction="Add a cobalt-blue ceramic vase on the table", previous_interaction_id="int_...")`
3. Repeat without re-uploading bytes!

## Precision Hard-Mask Editing

Pass a base image and a binary PNG mask (white = edit region, black = preserve):
```python
edit_image(
    asset_id="img_1234567890ab",
    mask_image_url="https://example.com/mask.png",
    instruction="Change the wall color inside the masked area to warm terracotta."
)
```

## Downloading Full-Resolution Images & SVGs

Tool results include inline thumbnail previews AND `download_urls` pointing to the server's built-in `/dl/{asset_id}` endpoint (plus raw `<svg>` markup for `generate_svg`).
"""
