# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this is

A remote-ready MCP server (Streamable HTTP + stdio, FastMCP 4, google-genai 3.8+) for image generation and editing. It uses one model, Nano Banana 3 (gemini-nano-banana-3), through the Gemini Interactions API. There is no model selection; NANOBANANA_MODEL is the only override.

## Commands

```bash
uv sync
cp .env.example .env                       # set GEMINI_API_KEY
FASTMCP_TRANSPORT=http uvicorn asgi:app --host 127.0.0.1 --port 9000
python -m nanobanana_mcp_server.server     # stdio
pytest -v                                  # tests use IMAGE_OUTPUT_DIR; point it at a temp dir
ruff check nanobanana_mcp_server asgi.py tests
```

Always run tests with IMAGE_OUTPUT_DIR set to a temp directory, so the real image database is not touched.

## Layout

- asgi.py: ASGI app. Mounts /mcp and adds /health, /ul, /dl/{asset_id}.
- nanobanana_mcp_server/core/server.py: builds the FastMCP server and registers the tools.
- services/gemini_client.py: the only code that calls Gemini (client.interactions.create). Returns InteractionResult with assets, interaction_id, text.
- services/enhanced_image_service.py: generate, edit, decompose, svg, segment, upscale, dense perception. Saves outputs and, when configured, files them in the catalog.
- services/catalog_client.py: REST client for the Asset Intelligence catalog (search, fetch by id, save output, similar check, download link).
- services/image_input_resolver.py: turns any input (url, base64, asset_id, catalog_id, path) into an image.
- services/job_service.py + tools/job_runner.py: every generating tool is wrapped in @as_job (returns job_id when slow, dedupes retries). Wrap new generating tools the same way.
- utils/pixel_ops.py: source-size matching, masks, mask compositing, transparency previews.
- tools/: MCP tool definitions. tool_helpers.py builds download URLs and results; tool_types.py holds the shared parameter enums.
- config/: constants.py (single model constant, limits) and settings.py (env loading).

## Rules

- Every image tool must accept catalog_id as an input source.
- Tools that write files or call the API must not be marked readOnlyHint (tests/test_server_contract.py checks this).
- Do not add model parameters or model registries. NB3 is the model.
- Never commit keys. Tests must not hit the network; the catalog is faked with a local HTTP server and Gemini is mocked.
