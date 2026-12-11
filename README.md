<p align="center">
  <img src="docs/assets/banner.png" alt="Nano Banana 3 MCP Server" width="100%">
</p>

# Nano Banana 3 MCP Server

A remote-ready **Model Context Protocol (MCP)** server (Streamable HTTP + stdio) for AI image generation, precision editing, layer decomposition, layered vector SVGs, and dense visual perception powered by **Gemini Nano Banana 3 (`gemini-nano-banana-3`)**.

Designed to connect cleanly to **Claude** (Claude.ai Custom Connectors, Claude iOS, Claude Desktop, and Claude Code) — including behind a **Cloudflare Worker OAuth + Cloudflare Access + Cloudflare Tunnel** gateway.

## What's New in v0.3.0

- **Latest Remote MCP Spec (Streamable HTTP):** Stateless `/mcp` transport (`stateless_http=True`), proxy-safe `Host`/`Origin` configuration for Cloudflare Workers & Tunnels, `MCP_AUTH_MODE=none|bearer`, plus built-in `/health`, `/ul`, and `/dl/{asset_id}` HTTP routes.
- **Remote-Friendly Tool I/O:** Every image tool accepts `asset_id`, `image_url`, `image_base64`, `file_id`, `reference_name`, or server file paths — no local filesystem access required from Claude.
- **Nano Banana 3 (`gemini-nano-banana-3`) Default:** Uses `v1beta` API and the stateful **Interactions API** (`previous_interaction_id`), automatically stripping unsupported sampling parameters (`temperature`, `top_p`, `top_k`, `seed`, `logprobs`).
- **New Production & Editing Tools:**
  - `edit_image` — Natural-language edits, **hard binary mask editing** (`BASE_IMAGE` + `MASK`), and **stateful multi-turn editing** (`previous_interaction_id`).
  - `decompose_layers` — Split a scene or flat image into Layer 0 (inpainted background plate) + 3–6 transparent RGBA foreground layers.
  - `generate_svg` — Self-contained editable layered SVGs (`image/svg+xml` with live `<text>` and `<g>` groups) + PNG preview (`task="SVG_LAYERING"`).
  - `segment_object` — Single/multi-object cutouts onto transparent RGBA PNGs (with optional visual markup).
  - `upscale_image` — Direct upsampling to `2K`, `4K`, or `8K` (`task="UPSCALE"`).
  - `dense_perception` — Pixel-aligned `metric_depth`, `surface_normals`, or `instance_segmentation` maps.

## Supported Models

| Model | ID | Highlights |
|-------|----|------------|
| **Nano Banana 3** *(default)* | `gemini-nano-banana-3` | Native RGBA transparency, layer decomposition, editable SVGs, hard-mask & multi-turn editing, 1K–8K, 14 aspect ratios, dense perception, SynthID + C2PA |
| **Nano Banana 2** | `gemini-3.1-flash-image` | Fast generation, 0.5K–4K, 14 aspect ratios, Google Search grounding |
| **Nano Banana Pro** | `gemini-3-pro-image` | Multi-character consistency (up to 14 references), 4K |
| **Nano Banana** | `gemini-2.5-flash-image` | Legacy fast drafts |

## Quick Start (Remote MCP for Claude)

### 1. Install Dependencies

Requires Python 3.11+, `fastmcp>=4.0.0`, and `google-genai>=3.8.0`:

```bash
uv sync
cp .env.example .env
# Either enable OneCLI gateway (ONECLI_ENABLED=true, ONECLI_GATEWAY_URL=http://127.0.0.1:10255)
# OR set GEMINI_API_KEY directly in .env
```

### 2. Run the Streamable HTTP Server

```bash
FASTMCP_TRANSPORT=http uvicorn asgi:app --host 0.0.0.0 --port 9000
```

Endpoints exposed:
- `POST/GET/DELETE /mcp` — Streamable HTTP MCP endpoint
- `GET /health` — Health & model status probe
- `POST /ul` — Multipart image upload (returns `asset_id` & `file_path`)
- `GET /dl/{asset_id}` — Full-resolution PNG/JPEG/SVG download

### 3. Connect Behind Cloudflare Worker OAuth + Access + Tunnel

When fronting your Mac/origin server with a Cloudflare Worker OAuth server (`mcp.yaker.org`) and Cloudflare Access + `cloudflared` tunnel:
- Leave `MCP_AUTH_MODE=none` (default) so the origin does not enforce a second OAuth challenge after your Worker strips `Authorization` and adds Cloudflare Access service tokens.
- Keep `FASTMCP_HOST_ORIGIN_PROTECTION=false` (or configure `FASTMCP_ALLOWED_HOSTS` / `FASTMCP_ALLOWED_ORIGINS` explicitly).
- Set `PUBLIC_BASE_URL` if you want returned `download_urls` to use your public origin URL.

See [docs/CLOUDFLARE_TUNNEL.md](docs/CLOUDFLARE_TUNNEL.md) for full details.

### Local `stdio` Mode (Claude Desktop / Claude Code)

```json
{
  "mcpServers": {
    "nanobanana": {
      "command": "uv",
      "args": ["run", "python", "-m", "nanobanana_mcp_server.server"],
      "env": {
        "GEMINI_API_KEY": "your-gemini-api-key-here"
      }
    }
  }
}
```

Or via HTTP directly in Claude Code:

```bash
claude mcp add --transport http nanobanana https://your-mcp-endpoint/mcp
```

## Development & Tests

```bash
pytest -v
ruff check nanobanana_mcp_server asgi.py tests
```

## License

MIT License.
