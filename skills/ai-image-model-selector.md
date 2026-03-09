---
name: ai-image-model-selector
description: "Choose best Nano Banana model for the task. Use BEFORE generating images. Triggers on 'which model', 'best model for', 'character consistency', 'object fidelity', 'high quality', 'fastest model'."
---
# AI Image Model Selector

Use this skill before generating to select the optimal model. Sources: [Google AI Docs](https://ai.google.dev/gemini-api/docs/image-generation), [NB2 Model Card](https://deepmind.google/models/model-cards/gemini-3-1-flash-image/), [14 References Guide](https://help.apiyi.com/en/gemini-14-reference-images-object-fidelity-character-consistency-guide-en.html) (verified Feb–Mar 2026).

---

## Available Models

| Model ID | Alias | Speed | 1K / 2K / 4K | Best For |
|----------|-------|-------|---------------|----------|
| `gemini-3.1-flash-image-preview` | Nano Banana 2 | 4–6s | $0.067 / $0.101 / $0.151 | **DEFAULT** — object fidelity, grounding, thinking |
| `gemini-3-pro-image-preview` | Nano Banana Pro | 10–20s | $0.067 / $0.134 / $0.240 | Character consistency, max lighting/texture, 4K |
| `gemini-2.5-flash-image` | Nano Banana | 10–15s | $0.039 flat | Budget drafts, cost-constrained workflows |

> **0.5K draft tier** (NB2 only): $0.045/image — fast previews before committing to 2K/4K.
> **Batch discount**: 50% off on all models for batch API calls.

---

## Key Distinction: Object Fidelity vs Character Consistency

This is the most important model selection criteria when using reference images:

| Goal | Model | Why |
|------|-------|-----|
| Reproduce **products, logos, brand assets** precisely | **Nano Banana 2** | Optimized for object fidelity — up to 10 object refs |
| Maintain **people / characters** across a series | **Nano Banana Pro** | Optimized for character consistency — up to 5 character refs |
| Both objects + characters in one workflow | Either — 14 total refs max | Combine object + character refs up to 14 |

> Note: Both models can do both tasks. These are optimizations, not hard limits.

---

## Decision Tree

```
What's your PRIMARY requirement?
│
├─ MOST TASKS (no reference images, general generation)
│  └─ Nano Banana 2 (default — omit model parameter)
│
├─ PRODUCT / BRAND / OBJECT consistency
│  └─ Nano Banana 2 + up to 10 object reference images
│     (shoes, bags, logos, props, furniture, etc.)
│
├─ CHARACTER / PERSON consistency across a series
│  └─ Nano Banana Pro + up to 5 character reference images
│     model="gemini-3-pro-image-preview"
│
├─ REAL-TIME DATA (stats, current events, live info)
│  └─ Nano Banana 2 + use_grounding=True
│     ⚠️  Grounding is NB2-exclusive (Pro does NOT support it)
│     ⚠️  Known regression since March 3 2026 — verify before relying on it
│
├─ DENSE TEXT / INFOGRAPHIC / PRECISE LAYOUT
│  ├─ Short text (labels, captions) → Nano Banana 2
│  └─ Complex layout with many text elements → NB2 + thinking_level="high"
│     Use JSON-structured prompts for best text accuracy (see below)
│
├─ HIGH-RESOLUTION OUTPUT (4K print quality)
│  └─ Either model + resolution="4K"
│     NB2 4K: $0.151 | Pro 4K: $0.240
│
├─ SPEED IS CRITICAL (drafts, rapid iteration)
│  └─ Nano Banana 2 (4–6s avg, 3–5× faster than Pro)
│     Or 0.5K tier: resolution="0.5K" at $0.045
│
└─ COST IS CRITICAL (high volume)
   └─ Nano Banana (gemini-2.5-flash-image) — $0.039 flat
      Or Nano Banana 2 at 0.5K — $0.045 with better quality
```

---

## Nano Banana 2 — Full Capabilities

### Object Fidelity (up to 10 reference images)
Reproduce specific items with precision — products, props, logos, brand assets:
```python
mcp__nanobanana__generate_image(
    prompt="Place THIS SHOE on a wooden floor with morning light. Use image 1 as the exact shoe reference.",
    input_image_path_1="/path/to/shoe.png",
    model="gemini-3.1-flash-image-preview",  # default
)
```
**Prompting tip**: Explicitly label references: "this shoe", "this logo", "the product in image 1" — don't assume the model knows which image is which.

### Thinking Mode (NB2-exclusive)
Controls reasoning depth before generation. Use for complex compositions:

| Level | When | Time impact |
|-------|------|-------------|
| omit (default) | Simple, clear prompts | Baseline |
| `"low"` | Moderate complexity | +1–2s |
| `"high"` | Complex layouts, text-heavy, multi-subject | +5–10s |

```python
mcp__nanobanana__generate_image(
    prompt="Infographic with 5 data columns, specific icon placement, caption text below each",
    thinking_level="high",
)
```

### Image Search Grounding (NB2-exclusive)
Enables Google Image Search retrieval before generation — improves accuracy for real-world subjects.

> ⚠️ **Active regression (March 3, 2026+)**: Grounding returning no data. [Reported issue](https://discuss.ai.google.dev/t/regression-image-search-grounding-returns-no-data-since-3-mar-2026-worked-on-2-mar-2026-gemini-3-1-flash-image-preview/128462). Check before relying on it in production.

```python
mcp__nanobanana__generate_image(
    prompt="Infographic: renewable energy adoption rates by country",
    use_grounding=True,
    # model defaults to NB2 — do NOT use with Pro (not supported)
)
```

### Text in Images — JSON Prompting
For precise text rendering (labels, infographic copy, banners), structured JSON prompts dramatically outperform prose:

```python
mcp__nanobanana__generate_image(
    prompt='''{
  "image_type": "marketing banner",
  "style": "clean, modern, minimal",
  "background": {"type": "gradient", "colors": ["#1a1a2e", "#16213e"]},
  "text_elements": [
    {
      "content": "Save 20% Today",
      "rendering_note": "Large headline, white, centered top third",
      "color": "#ffffff",
      "position": "upper center"
    },
    {
      "content": "Use code SAVE20",
      "rendering_note": "Smaller subtext, yellow, below headline",
      "color": "#ffd700",
      "position": "center"
    }
  ],
  "negative": "no decorative borders, no drop shadows"
}''',
    thinking_level="high",
)
```

**Dollar sign tip**: `$` frequently renders incorrectly — spell out: "20 dollars" or "USD 20" instead of "$20".

### Multilingual Text
Generate text in 8+ languages or translate text within an existing image:
```python
# Generate with non-English text
mcp__nanobanana__generate_image(
    prompt="Marketing poster with headline 'Bonjour le monde' in large French typography",
)

# Translate an existing image's text
mcp__nanobanana__generate_image(
    mode="edit",
    input_image_path_1="/path/to/english_poster.png",
    prompt="Translate all text in this image to Spanish. Keep layout, colors, and imagery identical.",
)
```

---

## Nano Banana Pro — Character Consistency

Pro is the right choice when **people or characters** must look identical across multiple images:

```python
mcp__nanobanana__generate_image(
    prompt="""Maintain this character EXACTLY across scenes.
SCENE: Character walking through a rain-soaked city street at night, neon reflections.
PRESERVE: Face, hair color and style, eye color, facial structure, skin tone.
ALLOW: Pose, expression, clothing appropriate for scene.""",
    input_image_path_1="/path/to/character_reference.png",
    model="gemini-3-pro-image-preview",
)
```

**Best practices for character consistency:**
- Use clear, front-facing, evenly lit reference photos
- Specify exactly what to preserve vs what can change
- Keep one character per image in the reference photos
- If consistency drifts after many iterations, start a new session with the original reference

**Limitations (as of March 2026)**: Character consistency isn't always perfect, especially with extreme pose changes or major lighting differences. Google is actively improving this.

---

## Aspect Ratios

NB2 supports 14 ratios (Pro supports 10 — no extreme formats):

| Platform | Ratio | NB2 | Pro |
|----------|-------|-----|-----|
| Instagram/TikTok story | `9:16` | ✅ | ✅ |
| Instagram portrait | `4:5` | ✅ | ✅ |
| Instagram square | `1:1` | ✅ | ✅ |
| YouTube / desktop | `16:9` | ✅ | ✅ |
| Cinematic ultra-wide | `21:9` | ✅ | ✅ |
| Wide banner | `4:1` | ✅ | ❌ |
| Tall strip | `1:4` | ✅ | ❌ |
| Ultra-wide | `8:1` | ✅ | ❌ |
| Ultra-tall | `1:8` | ✅ | ❌ |
