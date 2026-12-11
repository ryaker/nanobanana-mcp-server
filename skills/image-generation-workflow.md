# Nano Banana 3: image workflow

Use this when you are generating or editing images with the Nano Banana MCP server. One model (Nano Banana 3) does all of it.

## Pick the tool

| You want | Tool |
|----------|------|
| A new image | generate_image |
| To change an existing image | edit_image |
| A transparent PNG (icon, sticker, cutout) | generate_image with background="transparent", or segment_object on an existing image |
| Editable vector art with live text | generate_svg |
| The parts of an image separated | decompose_layers |
| A bigger, sharper copy | upscale_image (2K, 4K, 8K) |
| Depth, normals, or object masks | dense_perception |

## Prompting

- Say subject, setting, light, camera or style, and any exact text in quotes.
- Give exact colors as HEX codes (brand_colors=["#0F172A", "#38BDF8"]).
- Use resolution="2K" or higher when the image has small text.
- Use use_grounding=true for real places, products, or current events.
- thinking_level: "minimal" is fastest, "medium" is the default, "high" for dense layouts.

## Editing

- Keep going on the last result: pass its interaction_id as previous_interaction_id. You do not need to upload the image again.
- Precise local edits: pass a binary PNG mask (white = change, black = keep) with the base image.
- Anything already in the image catalog: search_catalog, then pass catalog_id to edit_image.
- Say what to keep: "Change only the wall color. Do not change anything else."

## Results

Each result has asset_id, interaction_id, download_urls and, when the catalog is on, catalog_id.
