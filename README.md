<p align="center">
  <img src="docs/assets/banner.png" alt="Nano Banana 3 MCP Server" width="100%">
</p>

# Nano Banana 3 MCP Server

A remote-ready **Model Context Protocol (MCP)** server (Streamable HTTP + stdio) for AI image generation and editing, powered by one model: **Gemini Nano Banana 3 (gemini-nano-banana-3)**. It talks to Gemini through the **Interactions API**.

There is no model to pick. Nano Banana 3 generates, edits, makes true transparent images, splits layers, writes editable SVG, cuts objects out, upscales to 8K, and produces depth and segmentation maps.

## Tools

| Tool | What it does |
|------|--------------|
| generate_image | New images, optionally guided by reference images. Transparent RGBA, 1K-8K, 14 aspect ratios, brand colors, grounding, thinking level |
| edit_image | Plain-language edits, binary hard-mask edits, and multi-turn edits with previous_interaction_id |
| decompose_layers | Background plate plus transparent foreground layers |
| generate_svg | Self-contained layered SVG with live text, plus a PNG preview |
| segment_object | Cut one or more objects out onto a transparent background |
| upscale_image | Upscale to 2K, 4K, or 8K, keeping the composition |
| dense_perception | Metric depth, surface normals, or instance segmentation maps |
| search_catalog, get_catalog_image | Find and fetch images in the optional image catalog |
| list_reference_images, show_output_stats, maintenance, start_here | Housekeeping and the in-server guide |

Every image tool takes its input from any one of: image_url, image_base64, asset_id, catalog_id, or a server path.

## Long calls and retries

Generating tools run as jobs. A call that does not finish within `NANOBANANA_SYNC_WAIT_SECONDS`
(default 18, below a 25 s proxy timeout) returns a `job_id` for `get_job`. Identical calls in flight are
joined, and `idempotency_key` returns the first result for 24 hours. Job records live in
`IMAGE_OUTPUT_DIR/jobs.db`.

Also available: `make_mask` (and `edit_image(mask_target=...)`), `preview_image`, `show_job_stats`,
`catalog_update`. Edits keep the source size by default. Outdated client skills: see
[docs/SKILL_MIGRATION.md](docs/SKILL_MIGRATION.md).

## Image catalog (optional)

Set ASSET_CATALOG_URL (for example http://localhost:8765/api/catalog) to connect an Asset Intelligence image catalog. Then:

- every output is saved into the catalog, and results include a catalog_id;
- search_catalog finds existing images; get_catalog_image pulls one onto the server;
- every image tool accepts catalog_id (and edit_image accepts mask_catalog_id), so you can edit anything generated earlier or already in the catalog;
- generate_image checks the catalog for a near-duplicate first (skip_asset_check=true turns that off).

| Variable | Purpose |
|----------|---------|
| ASSET_CATALOG_URL | Catalog API URL. Turns the integration on |
| CATALOG_BEARER_TOKEN | Sent to the catalog as a Bearer token and added to public download links |
| CATALOG_DOWNLOAD_URL | Public base for catalog download links, e.g. https://catalog.example.com/dl |

## Quick start

Requires Python 3.11+, fastmcp 4, and google-genai 3.8+.

```bash
uv sync
cp .env.example .env     # set GEMINI_API_KEY, or use the OneCLI gateway
FASTMCP_TRANSPORT=http uvicorn asgi:app --host 127.0.0.1 --port 9000
```

Endpoints:
- POST/GET/DELETE /mcp: Streamable HTTP MCP endpoint
- GET /health: health and model status
- POST /ul: multipart image upload (returns asset_id)
- GET /dl/{asset_id}: full-size download

### Configuration

| Variable | Purpose |
|----------|---------|
| GEMINI_API_KEY (or GOOGLE_API_KEY) | Gemini API key |
| NANOBANANA_MODEL | Escape hatch: use a different model ID than gemini-nano-banana-3 |
| IMAGE_OUTPUT_DIR | Where images are saved (default ~/nanobanana-images) |
| PUBLIC_BASE_URL | Public address of this server, used to build /dl links. Without it, links use the bind address |
| MCP_AUTH_MODE | none (default, for use behind an OAuth edge) or bearer with MCP_BEARER_TOKEN |
| UPLOAD_TOKEN, DOWNLOAD_TOKEN | Optional tokens for /ul and /dl |

### Behind a Cloudflare Worker OAuth gateway and tunnel

- Keep MCP_AUTH_MODE=none so the origin does not ask for a second login.
- Bind the origin to 127.0.0.1 (the tunnel connects to localhost) so only the tunnel can reach it.
- Set PUBLIC_BASE_URL to the public MCP address so returned links are not 127.0.0.1.

See [docs/CLOUDFLARE_TUNNEL.md](docs/CLOUDFLARE_TUNNEL.md).

### Local stdio mode

```json
{
  "mcpServers": {
    "nanobanana": {
      "command": "uv",
      "args": ["run", "python", "-m", "nanobanana_mcp_server.server"],
      "env": { "GEMINI_API_KEY": "your-gemini-api-key-here" }
    }
  }
}
```

## Development and tests

```bash
pytest -v
```

The tests use a fake in-process catalog and a mocked Gemini client; they make no network calls.

## License

MIT License.
