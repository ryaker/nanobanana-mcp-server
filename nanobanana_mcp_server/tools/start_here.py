"""Start here tool - returns workflow documentation for any LLM using this MCP."""

from fastmcp import FastMCP
import logging


def register_start_here_tool(server: FastMCP):
    """Register the start_here tool with the FastMCP server."""

    @server.tool(
        annotations={
            "title": "Get started with image generation workflows",
            "readOnlyHint": True,
            "openWorldHint": False,
        }
    )
    def start_here() -> str:
        """
        Call this FIRST to understand how to use this image generation server.

        Returns complete workflow documentation for:
        - Uploading user images
        - Editing photos
        - Generating new images
        - Character consistency (named reference images)
        - Grounding (real-time data)
        - Downloading results
        """
        logger = logging.getLogger(__name__)
        logger.info("start_here called - returning workflow documentation")

        return """# NanoBanana Image Generation - Workflow Guide

## ⚠️ IMPORTANT: Asset Intelligence Pre-Check

**Before generating any image**, the system automatically checks Asset Intelligence for similar existing images.

- If a **>80% match** is found → Returns existing asset (no generation)
- If a **70-80% match** is found → Logs warning but proceeds with generation
- If **no match** → Proceeds with generation

**This saves API costs and prevents duplicate images!**

To bypass: `generate_image(prompt="...", skip_asset_check=True)`

Log keywords for monitoring: `ASSET_CHECK_HIT` (match found), `ASSET_CHECK_MISS` (no match)

---

## Quick Reference

| Task | How |
|------|-----|
| Check existing assets first | **Automatic!** (or use `asset_search` manually) |
| User sends photo to edit | `curl` upload to `/ul` → `generate_image(mode="edit")` |
| Generate new image | `generate_image(prompt="...")` |
| Character consistency | `generate_image(reference_name="yourcharacter", ...)` |
| Infographic/real-time data | `generate_image(model="gemini-3-pro-image-preview", use_grounding=True, ...)` |
| Download result | Use `download_urls` from response |
| Force new generation | `generate_image(prompt="...", skip_asset_check=True)` |

---

## 1. User Sends a Photo to Edit

When user sends you an image they want modified:

**RECOMMENDED: Using curl (avoids token/rate limits)**
```bash
# Upload directly - image never passes through Claude's context
# Replace YOUR_SERVER_URL and YOUR_UPLOAD_TOKEN with your configured values
curl -s -X POST "https://YOUR_SERVER_URL/ul?token=YOUR_UPLOAD_TOKEN" \
  -F "file=@/path/to/user_image.jpg"
```

Response: `{"file_path": "/home/youruser/nanobanana-images/uploads/upload_xxx.jpg", ...}`

Then use that `file_path` with generate_image:
```python
generate_image(
    input_image_path_1="/home/youruser/nanobanana-images/uploads/upload_xxx.jpg",
    prompt="Add a golden retriever to the scene",
    mode="edit"
)
```


---

## 2. Generate New Image (No Reference)

```python
generate_image(
    prompt="A sunset over mountains, photorealistic, golden hour lighting",
    aspect_ratio="16:9"
)
```

---

## 3. Character Consistency (Named Reference)

For consistent character across images, configure named references in `REFERENCE_REGISTRY`:

```python
generate_image(
    reference_name="mycharacter",  # name from your REFERENCE_REGISTRY
    prompt="PRESERVE EXACTLY: character's facial features, hair, eyes. NEW: Professional headshot in modern office",
    model="gemini-3-pro-image-preview"
)
```

Use `list_references` to see available named references on your server.

---

## 4. Composite: User's Photo + New Elements

```bash
# Upload the user's landscape photo first
curl -s -X POST "https://YOUR_SERVER_URL/ul?token=YOUR_UPLOAD_TOKEN" \
  -F "file=@landscape.jpg"
# Returns: {"file_path": "/home/youruser/nanobanana-images/uploads/upload_xxx.jpg"}
```

```python
generate_image(
    input_image_path_1="/home/youruser/nanobanana-images/uploads/upload_xxx.jpg",
    prompt="Place a majestic elk in the foreground of this landscape",
    mode="generate"  # generate mode for compositing, not edit
)
```

---

## 5. Grounding (Real-Time Data, Infographics)

For charts, infographics, current events, or statistics:

**MUST use BOTH parameters:**

```python
generate_image(
    prompt="Create an infographic showing today's weather in New York",
    use_grounding=True  # Works with default model (Nano Banana 2) or gemini-3-pro-image-preview
)
```

Grounding works with `gemini-3.1-flash-image-preview` (default) and `gemini-3-pro-image-preview`. Does NOT work with `gemini-2.5-flash-image`.

---

## 6. Downloading Generated Images

Every `generate_image` response includes:
- `asset_ids`: List of asset IDs for each image
- `download_urls`: Ready-to-use download URLs

```bash
# If using asset catalog with download endpoint:
curl -s "https://YOUR_SERVER_URL/dl/{ASSET_ID}?token=YOUR_DOWNLOAD_TOKEN" -o image.png
```

Configure `YOUR_SERVER_URL` and `YOUR_DOWNLOAD_TOKEN` in your `.env` file.

---

## Available Tools

| Tool | Purpose |
|------|---------|
| `start_here` | This guide |
| `generate_image` | Generate or edit images |
| `list_references` | Show available character references |
| `explain_workflow` | Deep dive on specific workflows |
| `get_examples` | Copy-paste examples by category |
| `get_best_practices` | Tips for prompting, quality, etc. |

---

## Common Mistakes to Avoid

1. **Ignoring asset check results**: If you get a "EXISTING ASSET FOUND" response, USE that asset - don't bypass with `skip_asset_check=True` unless the user explicitly wants something new
2. **Grounding without proper model**: Works with default model (Nano Banana 2) — no need to override unless you specifically want Nano Banana Pro
3. **Editing without upload**: User's image must be uploaded first via curl to `/ul` endpoint
4. **Missing download URL**: Always check response for `download_urls` to give user their image
5. **Uploading via MCP context**: DON'T pass base64 through MCP - wastes tokens. Use curl instead.
6. **Generating duplicates**: The asset check is there to prevent duplicates. Check logs for `ASSET_CHECK_HIT` to understand reuse patterns.

---

## Claude Code Skills (Detailed Workflows)

If using Claude Code, these skills provide comprehensive guidance:

| Skill | When to Use |
|-------|-------------|
| `image-generation-workflow` | Main workflow - model selection, reference images, generation |
| `image-reference-workflow` | Uploading NEW user images (from phone, URLs) for reference |
| `ai-image-model-selector` | Choosing between Nano Banana 2, Pro, and budget models |

Install skills from the `skills/` directory in this repo. See `skills/README.md`.

Invoke a skill with: `/skill:image-generation-workflow`
"""
