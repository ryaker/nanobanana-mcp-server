<p align="center">
  <img src="docs/assets/banner.png" alt="Nano Banana 3 MCP Server" width="100%">
</p>

# Nano Banana 3 MCP Server

A remote-ready **Model Context Protocol (MCP)** server (Streamable HTTP and stdio) for AI image generation and editing. It is powered by one model: **Gemini Nano Banana 3** (\`gemini-nano-banana-3\`), through the **Interactions API**.

There is no model to pick and no model parameter. Nano Banana 3 generates, edits, makes true transparent images, splits layers, writes editable SVG, cuts objects out, upscales to 8K, and produces depth and segmentation maps.

## Tools

| Tool | What it does |
|------|--------------|
| \`start_here\` | In-server guide: tools, job flow, input sources, and editing rules |
| \`generate_image\` | New images, optionally guided by reference images, a PDF, or a video link. Supports \`n\` (1-14), \`negative_prompt\`, \`system_instruction\` |
| \`edit_image\` | Plain-language edits, binary mask edits (a mask image or \`mask_target\`), markup-guided edits, and multi-turn edits with \`previous_interaction_id\` |
| \`make_mask\` | Black-and-white edit mask from words (white = edit, black = keep). Options: \`grow_px\`, \`include_shadow\`, \`inverse\`. Saved as a working file, not cataloged |
| \`decompose_layers\` | Splits an image (or a described scene) into a clean background plate plus transparent foreground layers (3-6 layers). Returns a manifest mapping each layer to its \`catalog_id\` or \`asset_id\`; \`layer_names\` names the foreground layers |
| \`generate_svg\` | Self-contained layered SVG with live text, plus a PNG preview. SVG files are not saved to the catalog |
| \`segment_object\` | Cuts one or more objects out onto a transparent background; an optional markup image can point at the object |
| \`upscale_image\` | Upscales an existing image to 2K, 4K, or 8K, keeping the composition. 8K needs a source of roughly 2K or larger |
| \`dense_perception\` | Metric depth, surface-normal, or instance-segmentation maps |
| \`preview_image\` | Larger previews (1-8 images, by \`asset_id\` or \`catalog_id\`) to judge faces, text, and transparency |
| \`search_catalog\` | Finds catalog images by text, or lists the newest. Filters: \`filename\` prefix, \`created_after\`, \`tag\`, \`source_tool\` |
| \`get_catalog_image\` | Pulls a catalog image onto the server and previews it |
| \`catalog_update\` | Adds \`tags\`, a \`project\` (stored as \`project:<name>\`), or a \`subject\` to a catalog image. Kept by this server, since the catalog has no update endpoint |
| \`get_job\` | Checks a job and returns its result; \`wait_seconds\` (0-18) waits for it to finish |
| \`show_job_stats\` | Recent generating calls with status, duration, and model token use |
| \`list_reference_images\` | Named references from the reference registry |
| \`show_output_stats\` | Statistics about the output directory and recent images |
| \`maintenance\` | Cleanup and housekeeping (\`dry_run\` defaults to true) |

Every image tool takes its input from any one of: \`image_url\`, \`image_base64\`, \`asset_id\`, \`catalog_id\`, or a server path (\`image_path\`). \`generate_image\` also accepts \`catalog_ids\`, \`reference_images\`, and up to three server paths.

## Generation options

| Option | Values |
|--------|--------|
| \`resolution\` | \`1K\` (default), \`2K\`, \`4K\`, \`8K\`. 1K and 2K are rendered natively; 4K and 8K are upscaled by the model. \`decompose_layers\`, \`generate_svg\`, \`segment_object\`, and \`dense_perception\` accept 1K-4K |
| \`aspect_ratio\` | 14 ratios: \`1:1\`, \`2:3\`, \`3:2\`, \`3:4\`, \`4:3\`, \`4:5\`, \`5:4\`, \`9:16\`, \`16:9\`, \`21:9\`, \`1:4\`, \`4:1\`, \`1:8\`, \`8:1\`. Custom ratios such as \`2:1\` are rejected by the API |
| \`background\` | \`auto\`, \`opaque\`, or \`transparent\` (true transparent PNG) |
| \`brand_colors\` | Exact HEX colors to use (\`generate_image\`) |
| \`thinking_level\` | \`minimal\`, \`medium\` (default), or \`high\`. High suits dense text and exact layouts and takes longer |
| \`use_grounding\` | Ground the result in Google Web and Image Search |
| \`input_pdf\` | Ground a generation in a PDF: an https URL, a server path, or base64 (20 MB max) |
| \`input_video_url\` | Ground a generation in an https video or YouTube link |
| \`tags\`, \`project\`, \`subject\` | Catalog tags for the output (\`project\` is stored as \`project:<name>\`) |
| \`output_name\` | Base filename. A reused name never overwrites an earlier file; a number is added instead |

Results report \`has_alpha\` and \`transparent_percent\`, and previews show transparency as a checkerboard.

## Editing

- **Size:** edits keep the source image's size and aspect ratio unless you pass \`resolution\` or \`aspect_ratio\`. Mask edits always keep the base size.
- **Change one thing per turn** and end with a keep clause, for example "Keep the face, pose, clothing and layout exactly."
- **Masked edits:** give a base image and a binary PNG mask (white = edit, black = keep), or let \`edit_image\` build the mask from words with \`mask_target\`. The result is composited locally, so pixels outside the mask are identical to the source. \`mask_target\` also takes \`mask_grow_px\`, \`mask_inverse\`, and \`mask_include_shadow\`. To change only the background: \`mask_target="<the subject>", mask_inverse=true\`.
- **Markup:** send an annotated copy (circles, arrows, callouts) as \`markup_image_url\`, \`markup_image_base64\`, or \`markup_image_path\`. The model follows the markup and does not draw it.
- **Continuing an edit:** every result includes an \`interaction_id\`. Pass it to \`edit_image\` as \`previous_interaction_id\` to keep editing that image without sending it again. You can also edit an earlier result by \`asset_id\`, or any cataloged image by \`catalog_id\`.

\`\`\`text
generate_image(prompt="Sunlit Scandinavian living room", aspect_ratio="16:9")   -> interaction_id
edit_image(instruction="Add a cobalt-blue vase. Keep everything else exactly.", previous_interaction_id="<interaction_id>")
edit_image(catalog_id="<id>", instruction="Replace the background with a beach", mask_target="the vase", mask_inverse=true)
\`\`\`

## Long calls and retries

Every generating tool runs as a job. A call that does not finish within \`NANOBANANA_SYNC_WAIT_SECONDS\` (default 18, below a typical 25 s proxy timeout) returns a \`job_id\` instead of images. Layer splits, SVG generation, upscaling, 4K/8K, and high thinking return a \`job_id\` almost at once.

- Call \`get_job(job_id="...", wait_seconds=15)\` until the job is done. Do not call the original tool again.
- An identical call that arrives while the first is still running joins it instead of running twice.
- \`idempotency_key\`: the same key with the same arguments returns the first result for 24 hours, across restarts. Reusing a key with different arguments is an error.
- Job records live in \`IMAGE_OUTPUT_DIR/jobs.db\`.

## Reference registry

Named references let you reuse a character or brand image by name with \`reference_name\` or \`reference_names\` in \`generate_image\`. The registry is a YAML file at \`~/.config/nanobanana/references.yaml\`:

\`\`\`yaml
my_character: /path/to/character-sheet.png
my_logo: catalog:<catalog_id>
\`\`\`

Each value is a local file path or \`catalog:<id>\`. \`list_reference_images\` shows the registry.

## Image catalog (optional)

Set \`ASSET_CATALOG_URL\` (for example \`http://localhost:8765/api/catalog\`) to connect an Asset Intelligence image catalog. Then:

- every raster output is saved into the catalog, and results include a \`catalog_id\` and a catalog download link;
- \`search_catalog\` finds existing images and \`get_catalog_image\` pulls one onto the server;
- every image tool accepts \`catalog_id\` (and \`edit_image\` accepts \`mask_catalog_id\`), so you can edit anything generated earlier or already in the catalog;
- \`generate_image\` checks the catalog for a near-duplicate first (\`skip_asset_check=true\` turns that off).

| Variable | Purpose |
|----------|---------|
| \`ASSET_CATALOG_URL\` | Catalog API URL. Turns the integration on |
| \`CATALOG_BEARER_TOKEN\` | Sent to the catalog as a Bearer token and added to public download links |
| \`CATALOG_DOWNLOAD_URL\` | Public base for catalog download links, e.g. \`https://catalog.example.com/dl\` |

## Quick start

Requires Python 3.11+, fastmcp 4, and google-genai 3.8+.

\`\`\`bash
uv sync
cp .env.example .env     # set GEMINI_API_KEY, or use the OneCLI gateway
FASTMCP_TRANSPORT=http uvicorn asgi:app --host 127.0.0.1 --port 9000
\`\`\`

You can also start the server with Doppler, for example \`doppler run -- uvicorn asgi:app --host 127.0.0.1 --port 9000\`.

### HTTP transport and endpoints

- \`POST\`/\`GET\`/\`DELETE\` \`/mcp\`: Streamable HTTP MCP endpoint
- \`GET /health\`: health and model status
- \`POST /ul\`: multipart image upload (returns an \`asset_id\`)
- \`GET /dl/{asset_id}\`: full-size image or SVG

**Download links.** Results include \`/dl/{asset_id}\` links built from \`PUBLIC_BASE_URL\`. On this version the server sends these files as an attachment (\`Content-Disposition: attachment\`), so a browser downloads them. \`DOWNLOAD_TOKEN\` optionally protects \`/dl\`; if the server sits behind an auth proxy, the links also need that proxy's authentication.

### Configuration

| Variable | Purpose |
|----------|---------|
| \`GEMINI_API_KEY\` (or \`GOOGLE_API_KEY\`) | Gemini API key |
| \`NANOBANANA_MODEL\` | Escape hatch: use a different model ID than \`gemini-nano-banana-3\`. Not needed normally |
| \`IMAGE_OUTPUT_DIR\` | Where images are saved (default \`~/nanobanana-images\`) |
| \`NANOBANANA_SYNC_WAIT_SECONDS\` | How long a generating call waits for its job before returning a \`job_id\` (default 18) |
| \`PUBLIC_BASE_URL\` | Public address of this server, used to build \`/dl\` links. Without it, links use the bind address |
| \`MCP_AUTH_MODE\` | \`none\` (default, for use behind an authenticating edge) or \`bearer\` with \`MCP_BEARER_TOKEN\` |
| \`UPLOAD_TOKEN\`, \`DOWNLOAD_TOKEN\` | Optional tokens for \`/ul\` and \`/dl\` |

### Behind an authenticating edge and tunnel

- Keep \`MCP_AUTH_MODE=none\` so the origin does not ask for a second login when an edge proxy already authenticates clients.
- Bind the origin to \`127.0.0.1\` so only the tunnel can reach it.
- Set \`PUBLIC_BASE_URL\` to the public MCP address so returned links are not \`127.0.0.1\`.

See [docs/CLOUDFLARE_TUNNEL.md](docs/CLOUDFLARE_TUNNEL.md).

### Local stdio mode

\`\`\`json
{
  "mcpServers": {
    "nanobanana": {
      "command": "uv",
      "args": ["run", "python", "-m", "nanobanana_mcp_server.server"],
      "env": { "GEMINI_API_KEY": "your-gemini-api-key-here" }
    }
  }
}
\`\`\`

## Migrating older skills

Skills written for earlier versions may pass a \`model\` parameter or old model IDs. Remove them; there is one model. See [docs/SKILL_MIGRATION.md](docs/SKILL_MIGRATION.md).

## Development and tests

\`\`\`bash
pytest -v
\`\`\`

The tests use a fake in-process catalog and a mocked Gemini client; they make no network calls.

## License

MIT License.
