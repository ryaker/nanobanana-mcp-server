---
name: image-generation-workflow
description: "Master image generation orchestrator for Nano Banana MCP. Triggers: 'generate image', 'create picture', 'make visual'. Handles model selection, asset reuse, reference images, and generation."
---
# Image Generation Workflow

Master orchestrator for AI image generation with intelligent routing, asset reuse, and multi-model support.

## Setup

Before using these skills, set your server URL in your Claude Code configuration:

```bash
# In your .env or environment
NANOBANANA_URL=https://mcp.yourdomain.com    # your Cloudflare tunnel URL
NANOBANANA_OUTPUT=~/nanobanana-images        # where images are saved locally
```

Or replace `YOUR_SERVER_URL` throughout these skills with your actual domain.

---

## Routing Logic

### Character Detection (Priority 1)
If you've defined named reference images (via `REFERENCE_REGISTRY`), route requests that
mention your character names to a character-specific sub-workflow that injects the reference.

### User Photo Reference (Priority 2)
If user provides "use this photo" or an image URL:
→ See `image-reference-workflow.md`

### Direct Generation (Priority 3)
For all other requests, follow the workflow below.

---

## Core Workflow

### Step 1: Choose Model

Quick reference — see `ai-image-model-selector.md` for full decision logic:

| Goal | Model |
|------|-------|
| Default (most tasks) | `gemini-3.1-flash-image-preview` (Nano Banana 2) |
| **Object / product / brand consistency** | Nano Banana 2 + up to 10 object refs |
| **Character / person consistency** | `gemini-3-pro-image-preview` (Nano Banana Pro) + up to 5 char refs |
| Max lighting/texture fidelity | Nano Banana Pro |
| Budget / fast drafts | `gemini-2.5-flash-image` |

---

### Step 2: Generate Image

```python
mcp__nanobanana__generate_image(
    prompt="Detailed description of what you want",
    model="gemini-3.1-flash-image-preview",  # optional, this is the default
    aspect_ratio="16:9",  # see aspect ratios below
    resolution="2K",       # "2K" (default) or "4K"
)
```

**Aspect ratios available:**
`21:9`, `16:9`, `4:3`, `3:2`, `1:1`, `2:3`, `3:4`, `9:16`, `4:5`, `5:4`

**Platform quick reference:**
| Platform | Ratio |
|----------|-------|
| Desktop wallpaper | `16:9` or `21:9` |
| Instagram square | `1:1` |
| Instagram portrait | `4:5` |
| Instagram/TikTok story | `9:16` |
| Twitter/X banner | `3:1` → use `21:9` |
| LinkedIn post | `1.91:1` → use `16:9` |
| Facebook post | `4:3` |
| Print portrait | `3:4` |

---

### Step 3: Generation with Reference Image

**Two different use cases — pick the right model:**

- **Object fidelity** (products, logos, props) → Nano Banana 2, up to 10 refs
- **Character consistency** (people, characters) → Nano Banana Pro, up to 5 chars

Up to **14 total references** combined (object + character) on either model.

Always explicitly label references in your prompt: *"this shoe"*, *"this character"*, *"the logo in image 2"* — don't assume the model infers which image is which.

```python
mcp__nanobanana__generate_image(
    input_image_path_1="/path/to/reference.png",  # absolute path on server
    prompt="PRESERVE EXACTLY: [specific features to keep]. NEW: [what to change/add]",
    model="gemini-3.1-flash-image-preview",
    aspect_ratio="1:1",
)
```

**Prompt structure for consistency:**
```
PRESERVE EXACTLY: [hair color, eye color, facial structure, style].
NEW: [new pose, setting, action, background].
AVOID: [anything you don't want carried over].
```

**Named references** (if configured via `REFERENCE_REGISTRY`):
```python
mcp__nanobanana__generate_image(
    reference_name="mycharacter",  # name defined in your REFERENCE_REGISTRY
    prompt="PRESERVE EXACTLY: character's features. NEW: ...",
)
```

---

### Step 4: Advanced Options

**Google Search Grounding** (Nano Banana 2 only — NOT supported on Pro):

> ⚠️ **Active regression (March 3, 2026+)**: Grounding returning no data. [Issue reported](https://discuss.ai.google.dev/t/regression-image-search-grounding-returns-no-data-since-3-mar-2026-worked-on-2-mar-2026-gemini-3-1-flash-image-preview/128462). Test before using in production.

```python
mcp__nanobanana__generate_image(
    prompt="Infographic showing current renewable energy stats worldwide",
    use_grounding=True,
    # model defaults to NB2 — do not add model="gemini-3-pro-image-preview"
)
```

**Thinking mode** (Nano Banana 2 only — `"low"` or `"high"`):
```python
mcp__nanobanana__generate_image(
    prompt="Complex multi-element scene with precise layout requirements",
    thinking_level="high",
)
```

**4K resolution** (available on both models, different pricing):
```python
# NB2: $0.151/image
mcp__nanobanana__generate_image(prompt="...", resolution="4K")

# Pro: $0.240/image — use for final print production
mcp__nanobanana__generate_image(prompt="...", model="gemini-3-pro-image-preview", resolution="4K")
```

**0.5K draft tier** (Nano Banana 2 only — $0.045, fastest preview):
```python
mcp__nanobanana__generate_image(prompt="...", resolution="0.5K")
```

---

### Step 5: Image Editing

Edit an existing image with natural language:

```python
mcp__nanobanana__generate_image(
    mode="edit",
    input_image_path_1="/path/to/existing.png",
    prompt="Change the background to a sunset beach. Keep the subject exactly the same.",
)
```

---

## Downloading Generated Images

Images are saved to your configured output directory (`IMAGE_OUTPUT_DIR`) on the server.
The response includes:
- `file_path` — absolute path on the server
- `thumbnail` — base64 preview in the MCP response

If running remotely via Cloudflare tunnel and you want to download images:

```bash
# If you've set up an asset catalog with download endpoint:
curl "https://YOUR_SERVER_URL/dl/{asset_id}?token=YOUR_DOWNLOAD_TOKEN" -o image.png

# Or directly via SSH/file sync if on local network:
scp user@your-mac.local:~/nanobanana-images/gen_xxx.png ./
```

---

## Prompt Engineering Tips

**Be specific about style:**
```
✓ "Pixar 3D animation style, warm lighting, soft shadows, professional studio background"
✗ "a nice picture"
```

**Use photographic / cinematic language for precise composition control:**
```
"Wide-angle shot, low camera angle looking up, subject in foreground,
85mm portrait lens, Dutch angle, golden hour sidelight, shallow depth of field"
```

**For text in images — use JSON-structured prompts:**

Prose prompts lose specific text requirements. Structured JSON dramatically improves accuracy:
```
{
  "image_type": "promotional banner",
  "style": "modern, bold, dark background",
  "text_elements": [
    {"content": "20% OFF", "position": "upper center", "color": "white", "size": "large headline"},
    {"content": "This weekend only", "position": "below headline", "color": "#ffd700"}
  ],
  "negative": "no lorem ipsum, no placeholder text"
}
```
Pair with `thinking_level="high"` for best results. Avoid `$` — use "USD" or spell out the amount.

**Spatial relationships — be explicit:**
```
"Red ball on LEFT side, magnifying glass in CENTER, silhouette BEHIND frosted door in background"
```
Use: left/right/center/foreground/background/above/below/overlapping — don't assume the model infers layout.

**For photorealistic images:**
```
"Shot on Sony A7R V, 85mm f/1.4 lens, golden hour lighting, shallow depth of field,
subject in sharp focus, bokeh background, natural skin tones"
```

**For brand/marketing:**
```
"Professional marketing photo, clean white background, studio lighting,
product centered, high-key lighting, commercial photography style"
```

**For consistent character across multiple images:**
Always use the same reference image and use the PRESERVE EXACTLY / NEW structure.
Gemini 3 Pro gives ~95% facial consistency; Nano Banana 2 gives ~80%.
