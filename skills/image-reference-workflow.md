---
name: image-reference-workflow
description: "Upload user photos or URL-based images as references for Nano Banana generation. Triggers: 'use this photo', 'use this image', 'here's my picture', 'reference image', image URL provided."
---
# Image Reference Upload Workflow

Handle user-provided images (photos, URLs) as references for AI image generation.

## When to Use This Skill

✅ **USE when:**
- User provides a new photo from their device
- User shares an external image URL as a style or subject reference
- User says "use this photo", "use my picture", "reference this image"

❌ **DO NOT USE when:**
- Editing a previously generated image → use `image-generation-workflow.md` (already on server)
- Named reference configured in `REFERENCE_REGISTRY` → use `reference_name` param directly
- Pure text-to-image → use `image-generation-workflow.md`

---

## Architecture Overview

When Nano Banana runs on a remote server (via Cloudflare tunnel), you can't pass local
file paths directly. Images must be uploaded to the server first.

```
Your machine                    Nano Banana Server
─────────────                   ──────────────────
/path/to/photo.jpg
        │
        │  curl POST /ul
        ▼
[upload endpoint]     ──────►  ~/nanobanana-images/uploads/upload_xxx.jpg
                                          │
                                          │  generate_image(input_image_path_1=...)
                                          ▼
                               ~/nanobanana-images/gen_YYYYMMDD_xxx.png
                                          │
                               (returned as thumbnail + asset_id)
```

---

## Step 1: Upload the Image

If your Nano Banana server has an upload endpoint configured (see `docs/CLOUDFLARE_TUNNEL.md`
for setting up an asset catalog with upload support):

```bash
curl -s -X POST "https://YOUR_SERVER_URL/ul?token=YOUR_UPLOAD_TOKEN" \
  -F "file=@/path/to/your/image.jpg"
```

**Response:**
```json
{
  "file_path": "/home/youruser/nanobanana-images/uploads/upload_abc123.jpg",
  "filename": "upload_abc123.jpg",
  "url": "https://YOUR_SERVER_URL/dl/abc123?token=YOUR_DOWNLOAD_TOKEN"
}
```

Record the `file_path` — you'll use it in the next step.

### If running locally (no remote server)

If Nano Banana runs on the same machine as Claude Code, no upload needed — use the path directly:

```python
mcp__nanobanana__generate_image(
    input_image_path_1="/absolute/path/to/your/image.jpg",
    prompt="...",
)
```

---

## Step 2: Generate with Reference

```python
mcp__nanobanana__generate_image(
    input_image_path_1="/home/youruser/nanobanana-images/uploads/upload_abc123.jpg",
    prompt="PRESERVE EXACTLY: [features to keep from the reference]. NEW: [what to add or change].",
    model="gemini-3.1-flash-image-preview",  # or gemini-3-pro-image-preview for max consistency
    aspect_ratio="1:1",
)
```

---

## Prompt Strategies for Reference Images

### Style Transfer
Take the style/mood of the reference but apply it to different content:
```
"Apply the color palette and lighting style from the reference image to this scene:
[describe new scene]. Do not replicate the subject or composition."
```

### Subject Preservation
Keep the person/object, change the setting:
```
"PRESERVE EXACTLY: the person's face, hair, and clothing.
NEW: Place them in a professional office setting with city views behind them.
AVOID: Changing facial features, skin tone, or hair color."
```

### Background Replacement
```
"Keep the subject from the reference image exactly as-is.
Replace the background with: [new background description].
Match lighting direction and intensity to feel natural."
```

### Artistic Transformation
```
"Transform the reference photo into [Pixar 3D animation / watercolor painting /
oil painting / comic book illustration] style.
Preserve: facial features, hair, overall pose.
Style the clothing and background to match the art style."
```

---

## Using Multiple References

Up to 14 reference images can be provided:

```python
mcp__nanobanana__generate_image(
    input_image_path_1="/path/to/person.jpg",
    input_image_path_2="/path/to/location.jpg",
    input_image_path_3="/path/to/style_reference.jpg",
    prompt="Place the person from image 1 at the location from image 2,
            rendered in the artistic style of image 3.",
    model="gemini-3-pro-image-preview",  # Pro for best multi-reference results
)
```

---

## Downloading the Result

After generation, the response includes the output file path and a thumbnail.

To download the full-resolution result from a remote server:

```bash
# Direct file download (if asset catalog is set up)
curl "https://YOUR_SERVER_URL/dl/{asset_id}?token=YOUR_DOWNLOAD_TOKEN" -o result.png

# Or use SCP if on same network
scp youruser@your-server.local:~/nanobanana-images/gen_xxx.png ./result.png
```

---

## Named References (REFERENCE_REGISTRY)

For frequently used reference images (logos, characters, brand assets), configure them
as named references in your `.env`:

```bash
REFERENCE_REGISTRY={"mycharacter": "/home/youruser/references/character.png", "mylogo": "/home/youruser/references/logo.png"}
```

Then use by name without uploading each time:

```python
mcp__nanobanana__generate_image(
    reference_name="mycharacter",
    prompt="PRESERVE EXACTLY: character's features. NEW: ...",
)
```

This is the recommended approach for any reference you use repeatedly.
