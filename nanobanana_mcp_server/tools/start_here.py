"""Start here tool - returns the guide for Nano Banana 3 workflows."""

import logging

from fastmcp import FastMCP

GUIDE = """# Nano Banana 3 MCP Server

One model, **Nano Banana 3** (gemini-nano-banana-3), does all generation and editing. There is no model to pick.
It makes transparent RGBA images, edits with plain language or hard masks, keeps context across edits, and goes up to 8K.

## Tools

| Tool | What it does |
|------|--------------|
| generate_image | New images, optionally guided by reference images. Options: transparent background, 1K/2K/4K/8K, 14 aspect ratios, brand colors, grounding, thinking level |
| edit_image | Change an existing image: plain language, a binary hard mask, or a previous_interaction_id for follow-up edits |
| decompose_layers | Split an image into a clean background plus transparent layers |
| generate_svg | Editable layered SVG with live text, plus a PNG preview |
| segment_object | Cut an object out onto a transparent background |
| upscale_image | Upscale to 2K, 4K, or 8K, keeping the composition |
| dense_perception | Depth, surface-normal, or instance-segmentation maps |
| search_catalog | Find images already in the image catalog |
| get_catalog_image | Pull a catalog image onto the server and preview it |
| list_reference_images | Named references for character and brand consistency |
| make_mask | Black-and-white edit mask from words |
| preview_image | Large previews to judge faces, text and transparency |
| get_job, show_job_stats | Result of a long call; time and token use |
| catalog_update | Tag catalog images |
| show_output_stats, maintenance | Housekeeping |

## Long calls, retries and duplicates

A call that takes longer than a few seconds returns a job_id (layer splits, SVG, upscaling, 4K/8K and high
thinking do so almost at once). Call get_job(job_id=..., wait_seconds=15) until it is done. Do not call the tool again.
An identical call made while the first is running joins it. For a repeat-safe request, pass idempotency_key:
the same key returns the first result for 24 hours.

## Where an input image can come from

Every tool that takes an image accepts any one of: image_url, image_base64, asset_id (from an earlier result),
catalog_id (from search_catalog or an earlier result), or image_path (a path on the server).

## Using the image catalog

When the server has a catalog, every output is saved into it and the result includes a catalog_id and a download link.
To work with something made earlier, or anything else already in the catalog:

1. search_catalog(query="woman at laptop in a home office")  (leave query empty to list the newest)
2. edit_image(catalog_id="<id from the search>", instruction="Make the lighting warmer")

You can also pass catalog_id to generate_image as a reference, or to upscale_image, segment_object, and the others.

## Edit an image again without re-uploading

Every result has an interaction_id.
1. generate_image(prompt="Sunlit Scandinavian living room, 16:9")  -> interaction_id: "abc..."
2. edit_image(instruction="Add a cobalt-blue vase on the table", previous_interaction_id="abc...")

## Keeping things the same

- Edits keep the source's size unless you pass resolution or aspect_ratio.
- Change one thing per turn and end with a keep clause: "Keep the face, pose, clothing and layout exactly."
- To change the background only: edit_image(asset_id=..., instruction="...", mask_target="the person", mask_inverse=true)
- To point at a spot, send an annotated copy (circles, arrows, callouts) as markup_image_url / _base64 / _path.

## Hard-mask edits

Give a base image and a binary PNG mask (white = edit here, black = keep exactly):
edit_image(asset_id="img_123", mask_image_url="https://example.com/mask.png",
           instruction="Replace the mug inside the mask with a matte terracotta one")

## Finding images again

search_catalog(filename="<output_name>") lists the files made with that name. created_after, tag and source_tool
narrow further. Plain query text searches descriptions and prompts, not filenames.

## Recipes

- Icon or sticker: generate_image(prompt=..., background="transparent", aspect_ratio="1:1")
- Restore an old photo: edit_image(instruction="Restore and sharpen this photo, fix scratches, keep faces unchanged")
- Seamless pattern or diagram: generate_image with a prompt that says so; use resolution="2K" or higher for text
- Real places or current facts: add use_grounding=true

## Notes

- Aspect ratios are fixed to the 14 listed; custom ratios such as 2:1 are rejected by the API.
- 1K and 2K are rendered natively; 4K and 8K are upscaled by the model.
- generate_image can ground on input_video_url (a YouTube link works) or input_pdf.
- Transparent output is always PNG. Upscaling takes the image only (no prompt) and keeps its aspect ratio.
- 8K upscaling needs an input of about 2K or larger. Layer splits and SVGs can take a few minutes.
- Full-size files come back as links in download_urls; the catalog link works without this server's login.
"""


def register_start_here_tool(server: FastMCP):
    """Register the start_here tool with the FastMCP server."""

    @server.tool(
        annotations={
            "title": "Get started with Nano Banana 3",
            "readOnlyHint": True,
            "openWorldHint": False,
        }
    )
    def start_here() -> str:
        """Call this first for the tool list, the catalog workflow, and how to keep editing an image."""
        logging.getLogger(__name__).info("start_here called")
        return GUIDE
