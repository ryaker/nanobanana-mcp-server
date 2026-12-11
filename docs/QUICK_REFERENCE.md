> **Out of date.** This is a historical document. The server now uses a single model, Nano Banana 3, through the Interactions API. See README.md.

# Nano Banana - Quick Reference Card

**Model:** Gemini 3 Pro Image (default) | Gemini 2.5 Flash Image
**Default Resolution:** 2K (4K optional)
**Supported Aspect Ratios:** 10 ratios (1:1, 16:9, 21:9, 9:16, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4)

---

## 🎯 Most Common Patterns

### Basic Generation
```python
mcp__nanobanana__generate_image(
    prompt="Professional headshot, business attire, photorealistic"
)
```

### With Aspect Ratio
```python
mcp__nanobanana__generate_image(
    prompt="Professional banner, 16:9 widescreen landscape format",
    aspect_ratio="16:9"
)
```

### High Resolution (4K)
```python
mcp__nanobanana__generate_image(
    prompt="Ultra high-quality product photography for print",
    resolution="4K"
)
```

### Edit Existing Image
```python
mcp__nanobanana__generate_image(
    input_image_path_1="./output/photo.png",
    mode="edit",
    prompt="PRESERVE: everything. CHANGE: background to beach scene"
)
```

### Character Consistency
```python
# Step 1: Create base character
base = mcp__nanobanana__generate_image(
    prompt="Detailed character description with specific features..."
)

# Step 2: Reuse for variations
variation = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="PRESERVE EXACTLY: facial features, hair, eyes. CHANGE: outfit to red dress"
)
```

### Two-Step Text Workflow
```python
# Step 1: Base without text
base = mcp__nanobanana__generate_image(
    prompt="Banner design, open space at top for text, 16:9"
)

# Step 2: Add text
final = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="Add text 'WELCOME' in bold white font at top. PRESERVE: entire background"
)
```

### Google Search Grounding
```python
mcp__nanobanana__generate_image(
    prompt="Visualize current weather forecast for next 5 days in San Francisco",
    use_grounding=True,
    aspect_ratio="16:9"
)
```

---

## 📐 Platform Quick Guide

| Platform | Aspect Ratio | Example |
|----------|-------------|---------|
| Instagram Feed | `"1:1"` | Square posts |
| Instagram Stories | `"9:16"` | Vertical mobile |
| LinkedIn/Facebook Post | `"16:9"` | Landscape |
| LinkedIn Cover | `"16:9"` or `"21:9"` | Wide banner |
| Professional Headshot | `"2:3"` | Portrait |
| Email Banner | `"21:9"` | Ultra-wide |
| Pinterest Pin | `"2:3"` | Tall pin |
| Video Thumbnail | `"16:9"` | Standard video |
| Product Photo | `"1:1"` | Versatile square |

---

## 🎨 Model Selection

**Use Gemini 3 Pro (default) when:**
- Production/final assets
- Character consistency needed
- Complex hand gestures
- Professional/commercial work
- Maximum quality required

**Use Gemini 2.5 Flash when:**
- Rapid testing/iteration
- Simple subjects
- Budget-conscious
- Draft versions

```python
# Override default to use Flash
mcp__nanobanana__generate_image(
    prompt="Quick test of product layout",
    model="gemini-2.5-flash-image"
)
```

---

## 💡 Key Best Practices

1. **Always specify aspect ratio** - Don't rely on defaults
2. **Use reference images for recurring characters** - Not text descriptions
3. **Two-step workflow for text** - Generate base → add text
4. **Detailed prompts = better results** - Be specific about everything
5. **Use "PRESERVE EXACTLY:" for edits** - State what must NOT change
6. **Include quality keywords** - "photorealistic", "8K quality", "professional"
7. **Match model to task** - Gemini 3 Pro for complex, Flash for simple
8. **Break complex into steps** - Don't try to do everything at once

---

## 🚨 Common Issues & Quick Fixes

| Issue | Quick Fix |
|-------|-----------|
| Wrong aspect ratio | Regenerate with `aspect_ratio` parameter |
| Character looks different | Use reference image + edit mode |
| Text is distorted | Use two-step workflow (base → text) |
| Hand gesture wrong | Use Gemini 3 Pro + detailed description |
| Background too busy | Add "soft focus background, bokeh" to prompt |
| Colors don't match | Use hex codes (e.g., cyan #00D9FF) |
| Not high-res enough | Set `resolution="4K"` |

---

## 📝 Prompt Template

```
SUBJECT: [What/who is the main subject]

PHYSICAL ATTRIBUTES: [Specific details about appearance]

COMPOSITION: [Framing, positioning, angle]

ENVIRONMENT: [Setting, background, context]

LIGHTING: [Light sources, direction, quality]

STYLE: [Art style, quality level, aesthetic]

CONSTRAINTS: [What to avoid, must-have elements]

FORMAT: [Aspect ratio hint in text]
```

---

## 🔗 Full Documentation

- **[Complete Usage Guide](USAGE_GUIDE.md)** - Comprehensive guide with detailed examples
- **[API Specification](API_SPECIFICATION.md)** - All parameters and options
- **[Workflows](workflows.md)** - Technical workflow diagrams

**Version:** 0.1.4 | **Last Updated:** November 2025
