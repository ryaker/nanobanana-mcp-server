> **Out of date.** This is a historical document. The server now uses a single model, Nano Banana 3, through the Interactions API. See README.md.

# Nano Banana MCP Server - Complete Usage Guide

**Version:** 0.1.4
**Last Updated:** November 2025

## 📚 Table of Contents

1. [Quick Start](#quick-start)
2. [Model Selection: Gemini 3 Pro vs 2.5 Flash](#model-selection)
3. [Aspect Ratio Guide](#aspect-ratio-guide)
4. [Resolution Options](#resolution-options)
5. [Character Consistency Workflows](#character-consistency-workflows)
6. [Two-Step Workflow: Base + Text Overlay](#two-step-workflow)
7. [Complex Prompts & Hand Gestures](#complex-prompts)
8. [Google Search Grounding](#google-search-grounding)
9. [Common Use Cases](#common-use-cases)
10. [Best Practices & Tips](#best-practices)
11. [Troubleshooting](#troubleshooting)

---

## Quick Start

### Basic Image Generation

```python
# Simple generation with default settings (Gemini 3 Pro, 2K resolution, 1:1 aspect ratio)
mcp__nanobanana__generate_image(
    prompt="Professional headshot of a woman in business attire, modern office background, photorealistic"
)
```

### Generation with All Options

```python
# Full control over all parameters
mcp__nanobanana__generate_image(
    prompt="Corporate executive in navy suit, soft studio lighting, 8K quality",
    aspect_ratio="16:9",           # Landscape format
    resolution="4K",                # Maximum quality
    model="gemini-3-pro-image",  # High quality model (default)
    n=2,                           # Generate 2 variations
    negative_prompt="blurry, distorted, low quality",
    system_instruction="Maintain photorealistic quality throughout"
)
```

### Editing Existing Images

```python
# Edit using local file path
mcp__nanobanana__generate_image(
    input_image_path_1="./output/my_photo.png",
    mode="edit",
    prompt="Change background to mountain vista, preserve everything else exactly"
)

# Edit using Files API ID
mcp__nanobanana__generate_image(
    file_id="files/abc123",
    mode="edit",
    prompt="Apply vintage film filter, soften colors"
)
```

---

## Model Selection

### Gemini 3 Pro Image (Default)

**Model ID:** `gemini-3-pro-image`

**When to Use:**
- Production-quality images
- Character consistency across multiple generations
- Complex hand gestures or poses
- Maximum detail and realism
- Professional/commercial work

**Capabilities:**
- **95%+ character consistency** across edits
- Up to **14 reference images** for multi-image fusion
- **2K and 4K resolution** support
- **Google Search grounding** for real-time data
- Complex anatomical accuracy (hands, faces)

**Pricing:**
- 2K resolution: **$0.134 per image**
- 4K resolution: **$0.24 per image**

**Example:**
```python
mcp__nanobanana__generate_image(
    prompt="Professional portrait with complex hand gesture (thumbs up), photorealistic",
    model="gemini-3-pro-image",
    resolution="2K"
)
```

### Gemini 2.5 Flash Image

**Model ID:** `gemini-2.5-flash-image`

**When to Use:**
- Rapid iteration and testing
- Draft versions before final generation
- Simple subjects without complex details
- Budget-conscious projects
- Quick explorations

**Capabilities:**
- Fast generation (lower latency)
- Up to **4 reference images**
- **1K resolution** only
- Good for simple compositions

**Pricing:**
- **$0.039 per image** (budget-friendly)

**Example:**
```python
mcp__nanobanana__generate_image(
    prompt="Simple product photo on white background",
    model="gemini-2.5-flash-image"  # Explicitly override default
)
```

### Model Comparison Table

| Feature | Gemini 3 Pro Image | Gemini 2.5 Flash Image |
|---------|-------------------|----------------------|
| **Quality** | Highest (production) | Good (draft/testing) |
| **Character Consistency** | 95%+ | ~70% |
| **Max Reference Images** | 14 | 4 |
| **Resolution Options** | 1K, 2K, 4K | 1K only |
| **Complex Gestures** | ✅ Excellent | ⚠️ Limited |
| **Google Grounding** | ✅ Yes | ❌ No |
| **Cost per Image (2K)** | $0.134 | $0.039 |
| **Best For** | Production, final assets | Iteration, drafts |

---

## Aspect Ratio Guide

### Supported Aspect Ratios

All aspect ratios work with both Gemini 3 Pro and 2.5 Flash Image models.

#### Landscape Formats

| Ratio | Dimensions | Use Cases | Prompt Hint |
|-------|-----------|-----------|-------------|
| **21:9** | 1536×672 | Ultra-wide cinematic, hero banners, email headers | "Ultra-wide cinematic composition..." |
| **16:9** | 1344×768 | Video, presentations, Facebook/LinkedIn posts | "16:9 widescreen format..." |
| **4:3** | 1184×864 | Classic photography, legacy presentations | "Classic 4:3 format..." |
| **3:2** | 1248×832 | DSLR standard, professional photography | "Professional DSLR composition..." |

#### Square Format

| Ratio | Dimensions | Use Cases | Prompt Hint |
|-------|-----------|-----------|-------------|
| **1:1** | 1024×1024 | Instagram, profile photos, avatars | "Square image, centered composition..." |

#### Portrait Formats

| Ratio | Dimensions | Use Cases | Prompt Hint |
|-------|-----------|-----------|-------------|
| **9:16** | 768×1344 | TikTok, Instagram Stories, vertical video | "Vertical mobile composition..." |
| **3:4** | 864×1184 | Classic portrait, print media | "Portrait format..." |
| **2:3** | 832×1248 | Professional headshots, magazine covers | "Professional portrait composition..." |

#### Flexible Formats

| Ratio | Dimensions | Use Cases |
|-------|-----------|-----------|
| **5:4** | 1152×896 | Slightly wide, flexible layouts |
| **4:5** | 896×1152 | Slightly tall, Instagram posts |

### Platform-Specific Recommendations

#### Social Media

```python
# Instagram Feed Post
mcp__nanobanana__generate_image(
    prompt="Product photography on clean white background, Square image for Instagram",
    aspect_ratio="1:1"
)

# Instagram Stories
mcp__nanobanana__generate_image(
    prompt="Vertical mobile content, full-screen composition for Stories",
    aspect_ratio="9:16"
)

# LinkedIn Cover
mcp__nanobanana__generate_image(
    prompt="Professional banner, person positioned on right third, 16:9 widescreen",
    aspect_ratio="16:9"
)

# Facebook Cover
mcp__nanobanana__generate_image(
    prompt="Wide banner format for Facebook, subject positioned right for profile photo overlap",
    aspect_ratio="16:9"
)

# Pinterest Pin
mcp__nanobanana__generate_image(
    prompt="Tall pin format, prominent text at top, product showcase below",
    aspect_ratio="2:3"
)
```

#### Professional Content

```python
# Corporate Headshot
mcp__nanobanana__generate_image(
    prompt="Professional LinkedIn headshot, executive in business attire",
    aspect_ratio="2:3"  # Professional portrait standard
)

# Email Banner
mcp__nanobanana__generate_image(
    prompt="Ultra-wide email header banner, ultra-wide cinematic format",
    aspect_ratio="21:9"
)

# Presentation Slide
mcp__nanobanana__generate_image(
    prompt="Widescreen presentation graphic, 16:9 format",
    aspect_ratio="16:9"
)
```

### Aspect Ratio Conversion Workflow

**Converting existing assets for different platforms:**

```python
# Step 1: Generate square Instagram post
result1 = mcp__nanobanana__generate_image(
    prompt="Professional portrait, Square image centered composition",
    aspect_ratio="1:1"
)

# Step 2: Convert to 9:16 for Stories
result2 = mcp__nanobanana__generate_image(
    input_image_path_1="./output/square_post.png",
    mode="edit",
    aspect_ratio="9:16",
    prompt="PRESERVE EXACTLY: subject's facial features, all visual elements.
            CHANGE ONLY: Reframe for 9:16 vertical format, extend composition
            to show full body or add vertical space naturally"
)
```

**Important Notes:**
- Always specify aspect ratio BEFORE generating (don't regenerate to change ratio)
- Include aspect ratio hint in prompt for better composition
- Portrait crops from landscape may feel cramped - generate natively when possible
- Use edit mode to extend compositions vertically/horizontally

---

## Resolution Options

### 2K Resolution (Default)

**Dimensions:** Varies by aspect ratio (e.g., 1024×1024 for 1:1, 1344×768 for 16:9)

**When to Use:**
- Standard web and social media use
- Most professional applications
- Balances quality and cost
- Faster generation times

**Cost:** Included in base pricing ($0.134 for Gemini 3 Pro)

```python
# 2K is default - no need to specify
mcp__nanobanana__generate_image(
    prompt="Professional headshot",
    aspect_ratio="1:1"
)

# Or explicitly set
mcp__nanobanana__generate_image(
    prompt="Product photography",
    resolution="2K"
)
```

### 4K Resolution (Optional)

**Dimensions:** 4× the pixels of 2K (e.g., 2048×2048 for 1:1)

**When to Use:**
- Print media and large format displays
- Maximum detail for close inspection
- Professional photography portfolios
- Commercial advertising campaigns
- When quality is paramount over cost

**Cost:** **$0.24 per image** (Gemini 3 Pro only)

**Trade-offs:**
- Higher cost (1.8× base price)
- Longer generation time (~30-40% slower)
- Larger file sizes

```python
mcp__nanobanana__generate_image(
    prompt="Ultra high-quality product photography for print catalog",
    resolution="4K",
    model="gemini-3-pro-image"  # Required for 4K
)
```

### Resolution Decision Guide

| Use Case | Recommended Resolution | Reason |
|----------|----------------------|---------|
| Social media posts | 2K | Platforms compress anyway |
| Website hero images | 2K | Sufficient for screens |
| Email campaigns | 2K | Email clients resize |
| Print materials | 4K | Need maximum detail |
| Large displays/billboards | 4K | Close inspection possible |
| Rapid iteration/testing | 2K | Faster turnaround |
| Final production asset | 4K | Maximum quality |

---

## Character Consistency Workflows

### Using Reference Images for Consistency

**The Problem:** Text-only prompts create different-looking characters each time.

**The Solution:** Use a reference image to maintain exact character features across all generations.

### Method 1: Single Reference Image

```python
# Generate base character portrait
base_result = mcp__nanobanana__generate_image(
    prompt="Professional portrait, woman in early 30s, shoulder-length wavy brown hair,
            green eyes, warm smile, wearing navy blazer, office background,
            photorealistic, Square image"
)

# Variation 1: Different outfit, same character
variation1 = mcp__nanobanana__generate_image(
    input_image_path_1="./output/base_character.png",
    mode="edit",
    prompt="PRESERVE EXACTLY: facial features, hair style and color, eye color,
            facial structure, all physical characteristics.
            CHANGE ONLY: Now wearing casual red dress, evening makeup,
            restaurant background with soft ambient lighting"
)

# Variation 2: Different setting, same character
variation2 = mcp__nanobanana__generate_image(
    input_image_path_1="./output/base_character.png",  # Use ORIGINAL reference
    mode="edit",
    prompt="PRESERVE EXACTLY: all facial features, hair, eyes, facial structure.
            CHANGE ONLY: Outdoor hiking trail background, athletic wear,
            natural daylight, relaxed expression"
)
```

### Method 2: Bundled Reference Assets

If you have a character reference stored in a known location:

```python
# Example: Character consistency with a reference image
CHARACTER_REFERENCE = "./references/my-character.png"

# Always use the same reference for consistent character generations
result = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REFERENCE,
    mode="edit",  # Even for "new" scenes, use edit mode with reference
    prompt="PRESERVE EXACTLY: Character's facial features from reference -
            specific hair style, expression, eye color, face shape.
            NEW SCENE: Professional office setting, navy business suit,
            confident pose, 16:9 landscape composition"
)
```

### Character Consistency Best Practices

**DO:**
✅ Use exact same reference image for all variations
✅ Start prompts with "PRESERVE EXACTLY: [specific features]"
✅ List immutable characteristics explicitly
✅ Use edit mode even for "new" compositions with reference
✅ Save your character reference in a consistent location

**DON'T:**
❌ Rely on text-only descriptions for character consistency
❌ Use different reference images for the same character
❌ Forget to specify what must NOT change
❌ Use generate mode when you have a character reference

### Multi-Character Consistency

```python
# Character A reference
CHARACTER_A = "./references/character_a.png"

# Character B reference
CHARACTER_B = "./references/character_b.png"

# Generate scene with both characters
result = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_A,
    input_image_path_2=CHARACTER_B,
    prompt="PRESERVE EXACTLY: Character A's appearance from image 1,
            Character B's appearance from image 2.
            COMPOSITE: Place both characters in modern coffee shop,
            Character A on left, Character B on right, engaged in conversation,
            natural lighting, photorealistic, 16:9 composition"
)
```

---

## Two-Step Workflow

### Why Two Steps?

AI models struggle with text rendering in initial generation. The **two-step workflow** produces superior results:

1. **Step 1:** Generate clean base image (no text in prompt)
2. **Step 2:** Add text overlay using edit mode

### Example: Social Media Banner with Text

```python
# ❌ WRONG APPROACH - Single step with text
bad_result = mcp__nanobanana__generate_image(
    prompt="Professional banner with text 'WELCOME TO OUR STORE' in bold letters"
)
# Result: Text is often distorted, misspelled, or poorly positioned

# ✅ CORRECT APPROACH - Two-step workflow

# Step 1: Generate base image (NO text mention)
base = mcp__nanobanana__generate_image(
    prompt="Professional retail storefront banner, modern clean design,
            vibrant colors, geometric shapes, open space at top center for text,
            16:9 landscape format, high quality commercial photography",
    aspect_ratio="16:9"
)

# Step 2: Add text overlay
final = mcp__nanobanana__generate_image(
    input_image_path_1="./output/banner_base.png",
    mode="edit",
    prompt="Add bold text 'WELCOME TO OUR STORE' in white sans-serif font,
            centered at top, large prominent size, professional typography.
            PRESERVE: entire background, colors, design, everything except where text appears"
)
```

### Marketing Asset with Multiple Text Elements

```python
# Step 1: Generate scene
base = mcp__nanobanana__generate_image(
    prompt="Professional woman at desk with laptop, modern office,
            warm lighting, coffee cup visible, plants in background,
            LEFT 60% open for text, subject positioned RIGHT 40%,
            21:9 ultra-wide landscape format",
    aspect_ratio="21:9"
)

# Step 2: Add primary text
with_headline = mcp__nanobanana__generate_image(
    input_image_path_1="./output/base_scene.png",
    mode="edit",
    prompt="Add headline text on left side:
            Line 1: 'Money fear keeping you stuck?' (cyan #00D9FF, bold, large)
            Line 2: 'We get it, constant money fear is exhausting.' (white, medium)
            PRESERVE: woman, desk, office, all right-side composition"
)

# Step 3: Add secondary text/logo
final = mcp__nanobanana__generate_image(
    input_image_path_1="./output/with_headline.png",
    mode="edit",
    prompt="Add 'MyMoneyCoach.ai' at bottom left in cyan #00D9FF, larger font.
            PRESERVE: everything else exactly including all existing text"
)
```

### Product Photography with Branding

```python
# Step 1: Generate product only
product = mcp__nanobanana__generate_image(
    prompt="Premium wireless headphones, matte black finish,
            floating on pure white background, soft shadows,
            studio lighting, professional product photography, 8K quality",
    aspect_ratio="1:1"
)

# Step 2: Add brand logo/text
branded = mcp__nanobanana__generate_image(
    input_image_path_1="./output/headphones_clean.png",
    mode="edit",
    prompt="Add 'SoundWave' logo in modern sans-serif font on headphone earpiece,
            subtle silver/chrome finish on logo text.
            PRESERVE: headphones exact position, lighting, background, all product details"
)
```

### Two-Step Workflow Tips

1. **Generate clean first** - Focus on visual composition without text
2. **Leave space for text** - Mention "open space" in composition prompt
3. **One text element per edit** - Multiple text additions work better as separate steps
4. **Preserve everything** - Explicitly state what must not change
5. **Use hex colors** - Specify exact colors for text (e.g., cyan #00D9FF)

---

## Complex Prompts

### Detailed Prompt Structure

High-quality results require detailed, well-structured prompts:

```python
mcp__nanobanana__generate_image(
    prompt="""
    SUBJECT: Professional headshot of female executive in her 40s

    PHYSICAL ATTRIBUTES:
    - Shoulder-length brown hair with subtle highlights, professionally styled
    - Green eyes with warm expression
    - Fair complexion with natural makeup
    - Confident, approachable smile

    CLOTHING:
    - Navy blazer over cream silk blouse
    - Simple gold necklace and small stud earrings
    - Professional, polished appearance

    COMPOSITION:
    - Head and shoulders portrait
    - Subject centered, facing slightly left (5-degree angle)
    - Professional corporate photography framing
    - 2:3 portrait aspect ratio

    ENVIRONMENT:
    - Neutral gray background with subtle gradient
    - Modern office visible in soft bokeh behind subject
    - Large window light visible but out of focus

    LIGHTING:
    - Soft natural window light from camera left at 45-degree angle
    - Fill light from right at 25% intensity
    - Rim light behind subject for separation
    - Professional portrait lighting setup

    CAMERA & STYLE:
    - Shallow depth of field (f/2.8)
    - 85mm portrait lens perspective
    - Professional corporate headshot style
    - Sharp focus on eyes
    - Photorealistic rendering
    - High resolution, 8K quality

    CONSTRAINTS:
    - No visible logos or text
    - Maintain professional business aesthetic
    - Avoid overly dramatic lighting
    - Natural, authentic expression
    """,
    aspect_ratio="2:3",
    resolution="2K"
)
```

### Complex Hand Gestures & Poses

**Example: Vulcan Salute (🖖)**

```python
mcp__nanobanana__generate_image(
    prompt="""
    CRITICAL - VULCAN SALUTE HAND GESTURE:
    - Right hand raised to shoulder/chest height
    - Palm facing forward toward viewer
    - Fingers split into distinctive Vulcan salute:
      * Index and middle fingers together
      * Ring and pinky fingers together
      * Wide V-split between middle and ring fingers
      * Thumb extended outward
    - "Live long and prosper" gesture
    - Hand and fingers clearly visible and anatomically correct

    SUBJECT: Person in Star Trek Starfleet uniform
    - Yellow command division uniform
    - Starfleet insignia badge on chest
    - Professional officer portrait

    ENVIRONMENT:
    - Enterprise bridge or starship interior background
    - Futuristic control panels with soft blue lighting
    - Sci-fi professional photography

    STYLE:
    - Photorealistic rendering
    - High quality, detailed
    - Professional sci-fi portrait
    - Square composition
    """,
    model="gemini-3-pro-image",  # Required for complex gestures
    aspect_ratio="1:1"
)
```

**Other Complex Gestures:**

```python
# Thumbs up gesture
prompt="""
Hand gesture:
- Right thumb extended upward
- Other fingers curled into palm
- Hand at chest height
- Clear, anatomically correct thumbs-up position
[rest of prompt...]
"""

# Peace sign / V for victory
prompt="""
Hand gesture:
- Index and middle fingers extended in V shape
- Ring and pinky fingers curled into palm
- Thumb holding down curled fingers
- Palm facing outward toward viewer
- Clear V gesture visible
[rest of prompt...]
"""

# OK sign
prompt="""
Hand gesture:
- Thumb and index finger forming circle
- Other three fingers extended straight up
- Hand at chest height
- Clear OK gesture visible
[rest of prompt...]
"""
```

### Architectural Precision

```python
mcp__nanobanana__generate_image(
    prompt="""
    Architectural visualization of modern minimalist house:

    STRUCTURE:
    - Two-story contemporary design
    - Flat roof with slight overhang
    - Floor-to-ceiling windows on first floor
    - Wood accent wall on second floor
    - Concrete and glass primary materials

    SPECIFIC DETAILS:
    - Main entrance: 8-foot tall pivot door, dark wood finish
    - Windows: Black aluminum frames, triple-pane glass
    - Exterior lighting: Recessed LED strips under roof overhang
    - Landscaping: Native drought-resistant plants, minimalist rock garden

    CAMERA ANGLE:
    - 3/4 view from slightly elevated position
    - Shows both front facade and left side
    - Golden hour lighting (sunset)
    - Professional architectural photography style

    ENVIRONMENT:
    - Clear blue sky with wispy clouds
    - Mature trees in background
    - Manicured lawn in foreground
    - Driveway visible with modern car

    QUALITY:
    - Photorealistic rendering
    - Sharp architectural details
    - Professional real estate photography style
    - 16:9 landscape format
    """,
    aspect_ratio="16:9",
    resolution="4K"  # High detail for architecture
)
```

---

## Google Search Grounding

### What is Grounding?

Google Search grounding enables the model to retrieve real-time information from Google Search before generating an image, allowing visualization of current data.

**Requirements:**
- Only available with **Gemini 3 Pro Image** model
- Returns both text and image output
- Automatically enables text output mode

### When to Use Grounding

✅ **Perfect for:**
- Current weather forecasts
- Stock market charts with live prices
- Sports scores and schedules
- Recent news events
- Current exchange rates
- Today's astronomy data (moon phase, etc.)
- Any time-sensitive information

❌ **Not suitable for:**
- Static content that doesn't change
- Historical information
- Creative compositions without real-time data needs

### Weather Visualization Example

```python
mcp__nanobanana__generate_image(
    prompt="""Visualize the current weather forecast for the next 5 days in San Francisco
              as a clean, modern weather chart.

              Include:
              - Daily high/low temperatures
              - Weather icons (sun, clouds, rain, etc.)
              - Precipitation probability
              - Visual representation of what to wear each day

              Design:
              - Clean infographic style
              - Easy to read at a glance
              - Modern color scheme
              - 16:9 landscape format suitable for social media
              """,
    use_grounding=True,  # Enable real-time Google Search data
    model="gemini-3-pro-image",  # Required
    aspect_ratio="16:9"
)
```

### Stock Market Chart

```python
mcp__nanobanana__generate_image(
    prompt="""Create a professional stock market visualization showing:
              - Current S&P 500 index value
              - 30-day price movement chart
              - Today's top gainers and losers (top 5 each)
              - Market sentiment indicator

              Style:
              - Financial news channel aesthetic
              - Professional trading floor graphics
              - Dark theme with green/red indicators
              - Ultra-wide 21:9 format for dashboard display
              """,
    use_grounding=True,
    model="gemini-3-pro-image",
    aspect_ratio="21:9"
)
```

### Sports Schedule

```python
mcp__nanobanana__generate_image(
    prompt="""Visualize upcoming NBA games this week as a sports schedule graphic:
              - Team logos and names
              - Game dates and times
              - TV broadcast channels
              - Current team standings

              Design:
              - ESPN-style sports graphics
              - Team colors incorporated
              - Mobile-friendly vertical format
              - Easy to read schedule format
              """,
    use_grounding=True,
    model="gemini-3-pro-image",
    aspect_ratio="9:16"  # Mobile format
)
```

### News Event Visualization

```python
mcp__nanobanana__generate_image(
    prompt="""Create an infographic about the latest SpaceX launch:
              - Launch date, time, and location
              - Mission details and objectives
              - Key milestones achieved
              - Next planned launch

              Style:
              - Modern space agency aesthetic
              - NASA/SpaceX inspired design
              - Clean infographic layout
              - Square format for Instagram
              """,
    use_grounding=True,
    model="gemini-3-pro-image",
    aspect_ratio="1:1"
)
```

### Grounding Best Practices

1. **Be specific about data needs** - Clearly state what current information you want
2. **Expect text + image output** - Grounding always returns both
3. **Use for time-sensitive info only** - Don't use for static content
4. **Include formatting instructions** - Specify how to visualize the data
5. **Choose appropriate aspect ratio** - Match the use case (social media, dashboard, mobile)

---

## Common Use Cases

### Corporate Headshots

```python
mcp__nanobanana__generate_image(
    prompt="""Professional LinkedIn headshot:

              SUBJECT:
              - Male executive in mid-40s
              - Short salt-and-pepper hair, professional grooming
              - Navy suit, light blue dress shirt, subtle patterned tie
              - Glasses with thin dark frames
              - Confident, approachable expression

              COMPOSITION:
              - Head and shoulders portrait
              - Subject centered, slight 3/4 turn to left
              - Professional corporate photography framing

              LIGHTING:
              - Soft studio lighting from 45-degree angle
              - Fill light to soften shadows
              - Clean, professional look

              BACKGROUND:
              - Neutral gray background with subtle gradient
              - Professional, distraction-free

              QUALITY:
              - Photorealistic
              - Sharp focus on eyes
              - Professional corporate photography style
              - 2:3 portrait aspect ratio for LinkedIn
              """,
    aspect_ratio="2:3",
    resolution="2K",
    model="gemini-3-pro-image"
)
```

### E-Commerce Product Photography

```python
# Step 1: Generate clean product shot
product = mcp__nanobanana__generate_image(
    prompt="""Professional e-commerce product photography:

              PRODUCT:
              - Modern wireless earbuds
              - Matte black finish with metallic accents
              - Charging case visible next to earbuds

              COMPOSITION:
              - Product floating with soft shadow below
              - Slight 3/4 angle showing depth
              - All details clearly visible

              BACKGROUND:
              - Pure white background (#FFFFFF)
              - No distractions
              - Clean e-commerce style

              LIGHTING:
              - Soft studio lighting revealing texture
              - Subtle highlights on metallic parts
              - Professional product photography

              QUALITY:
              - 8K resolution details
              - Sharp focus throughout
              - Commercial product photography standard
              - Square format for marketplace listings
              """,
    aspect_ratio="1:1",
    resolution="4K"  # Maximum detail for product
)

# Step 2: Add lifestyle context (optional)
lifestyle = mcp__nanobanana__generate_image(
    input_image_path_1="./output/product_clean.png",
    mode="edit",
    prompt="""PRESERVE: product exact appearance, all product details.
              CHANGE ONLY: Replace white background with lifestyle scene -
              modern desk with laptop, coffee cup, notebook,
              soft natural window light, professional workspace aesthetic"""
)
```

### Social Media Content

```python
# Instagram carousel series (same style, different colors)
colors = ["red", "blue", "green", "yellow"]

for color in colors:
    mcp__nanobanana__generate_image(
        prompt=f"""Minimalist product showcase in {color}:

                  - Single product centered (modern smartwatch)
                  - Solid {color} background
                  - Clean, simple composition
                  - Professional product styling
                  - High contrast for social media
                  - Square Instagram format

                  Style: Modern, minimalist, bold colors
                  """,
        aspect_ratio="1:1",
        model="gemini-3-pro-image"
    )
```

### Email Marketing Banners

```python
# Step 1: Generate base banner
base = mcp__nanobanana__generate_image(
    prompt="""Email marketing banner design:

              COMPOSITION:
              - Ultra-wide 21:9 format for email header
              - Subject/person positioned on RIGHT 30%
              - LEFT 70% open for text overlay
              - Professional business aesthetic

              SUBJECT:
              - Friendly professional woman, early 30s
              - Business casual attire (blazer, no tie)
              - Warm, approachable expression
              - Positioned right, facing slightly left

              ENVIRONMENT:
              - Modern office/co-working space
              - Natural light from windows
              - Plants and warm wood furniture visible
              - Soft, inviting atmosphere

              STYLE:
              - Professional but approachable
              - Warm color palette
              - Soft focus background
              - Modern lifestyle photography
              """,
    aspect_ratio="21:9",
    resolution="2K"
)

# Step 2: Add text overlay
final = mcp__nanobanana__generate_image(
    input_image_path_1="./output/email_base.png",
    mode="edit",
    prompt="""Add marketing text on left side (70% of space):

              Headline: "Transform Your Business" (dark navy, bold, large)
              Subhead: "Join 10,000+ companies using our platform" (gray, medium)
              CTA: "GET STARTED FREE" button (blue background, white text)

              Text positioning: Upper-left quadrant, good spacing
              Font: Modern sans-serif

              PRESERVE: woman, office background, all right-side composition"""
)
```

### Print Materials (High Resolution)

```python
mcp__nanobanana__generate_image(
    prompt="""Professional trade show poster design:

              SUBJECT:
              - Cutting-edge technology product (sleek tablet)
              - Dramatic lighting highlighting innovation
              - Professional product photography

              COMPOSITION:
              - Portrait 3:4 format for vertical poster
              - Product dominant in frame
              - Space at top for logo, bottom for details
              - Bold, eye-catching composition

              STYLE:
              - High-end technology aesthetic
              - Dramatic lighting with colored gels (blue/purple)
              - Futuristic, premium feel
              - Trade show exhibition quality

              QUALITY:
              - Maximum 4K resolution for 24"x36" print
              - Ultra-sharp details
              - Print-ready commercial quality
              """,
    aspect_ratio="3:4",
    resolution="4K",  # Essential for large print
    model="gemini-3-pro-image"
)
```

---

## Best Practices

### 1. Start with Clear Intent

**Before generating, define:**
- What's the final use case?
- What platform/medium?
- What aspect ratio is needed?
- Do you need character consistency?
- Is text required? (If yes, use two-step workflow)

### 2. Use Detailed Prompts

```python
# ❌ Vague
prompt="Nice photo of a person"

# ✅ Detailed
prompt="""Professional portrait:
          - Woman in her 30s, shoulder-length brown hair
          - Navy blazer, white blouse
          - Modern office background, soft focus
          - Natural window light from left
          - Confident, warm expression
          - Photorealistic style
          - 2:3 portrait format"""
```

### 3. Explicitly State Preservation

When editing, always use "PRESERVE EXACTLY:" format:

```python
prompt="""PRESERVE EXACTLY: facial features, hair, eyes, all physical characteristics
          CHANGE ONLY: background to mountain landscape, hiking attire"""
```

### 4. Use Reference Images for Consistency

```python
# DON'T rely on text-only for recurring characters
bad = mcp__nanobanana__generate_image(
    prompt="Sarah with brown hair and glasses in office"  # Different every time
)

# DO use reference images
good = mcp__nanobanana__generate_image(
    input_image_path_1="./references/sarah_base.png",
    mode="edit",
    prompt="PRESERVE: Sarah's appearance. NEW: office setting"
)
```

### 5. Break Complex Tasks into Steps

```python
# DON'T try to do everything at once
bad = mcp__nanobanana__generate_image(
    prompt="Person in office with text 'Welcome' and logo and specific hand gesture"
)

# DO break into focused steps
step1 = mcp__nanobanana__generate_image(
    prompt="Person in office, hand gesture visible, no text"
)

step2 = mcp__nanobanana__generate_image(
    input_image_path_1=step1,
    mode="edit",
    prompt="Add 'Welcome' text at top. PRESERVE: everything else"
)

step3 = mcp__nanobanana__generate_image(
    input_image_path_1=step2,
    mode="edit",
    prompt="Add company logo bottom right. PRESERVE: person and text"
)
```

### 6. Specify Lighting Clearly

Good lighting descriptions improve realism:

```python
prompt="""...
          LIGHTING:
          - Key light: from camera left at 45-degree angle, soft diffused
          - Fill light: from right at 25% intensity
          - Rim light: behind subject for separation from background
          - Color temperature: 5500K (daylight balanced)
          - Soft shadows, no harsh contrasts
          ..."""
```

### 7. Match Model to Task

```python
# Use Gemini 3 Pro for:
mcp__nanobanana__generate_image(
    prompt="Professional headshot with complex hand gesture",
    model="gemini-3-pro-image"  # Complex anatomy
)

# Use Gemini 2.5 Flash for:
mcp__nanobanana__generate_image(
    prompt="Simple product on white background for quick test",
    model="gemini-2.5-flash-image"  # Fast iteration
)
```

### 8. Include Quality Keywords

Add these to prompts for better results:
- "photorealistic"
- "8K quality" / "high resolution"
- "professional photography"
- "sharp focus"
- "detailed textures"
- "commercial grade"
- "studio lighting"

### 9. Use Negative Prompts

```python
mcp__nanobanana__generate_image(
    prompt="Professional portrait...",
    negative_prompt="blurry, distorted, low quality, watermark, text,
                    cartoon, anime, illustration, painting, drawing,
                    oversaturated, unrealistic, deformed hands"
)
```

### 10. Check Intermediate Results

For multi-step workflows, verify each step before proceeding:

```python
base = mcp__nanobanana__generate_image(prompt="Step 1 base...")
# CHECK: Is base composition correct? Are proportions right?

if base_is_good:
    final = mcp__nanobanana__generate_image(
        input_image_path_1=base,
        mode="edit",
        prompt="Step 2 refinement..."
    )
else:
    # Regenerate base with improved prompt
```

---

## Troubleshooting

### Issue: Generated wrong aspect ratio

**Symptom:** Got portrait when you wanted landscape (or vice versa)

**Solution:**
- Always specify `aspect_ratio` parameter explicitly
- Include aspect ratio hint in prompt text ("16:9 landscape format")
- Don't try to morph existing images - regenerate with correct ratio

```python
# Correct approach
mcp__nanobanana__generate_image(
    prompt="Professional banner, 16:9 widescreen landscape format",
    aspect_ratio="16:9"  # Explicit parameter
)
```

### Issue: Character looks different each time

**Symptom:** Regenerating produces different-looking person

**Solution:**
- Use reference image workflow
- Save base character and reuse for all variations
- Use edit mode with "PRESERVE EXACTLY:" directives

```python
# Generate base once
base = mcp__nanobanana__generate_image(
    prompt="Detailed character description..."
)

# All variations use same base
variation = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="PRESERVE: character features. CHANGE: setting only"
)
```

### Issue: Text in image is wrong/distorted

**Symptom:** Generated text is misspelled, distorted, or poorly positioned

**Solution:**
- ALWAYS use two-step workflow for text
- Step 1: Generate without text
- Step 2: Add text via edit mode

```python
# Step 1: No text in prompt
base = mcp__nanobanana__generate_image(
    prompt="Banner design, open space for text at top"
)

# Step 2: Add text
with_text = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="Add text 'SALE' in bold. PRESERVE: background"
)
```

### Issue: Hand gestures look wrong

**Symptom:** Hands are distorted, fingers incorrect

**Solution:**
- Use Gemini 3 Pro Image (not 2.5 Flash)
- Provide extremely detailed hand gesture description
- Break down finger positions explicitly

```python
mcp__nanobanana__generate_image(
    prompt="""Hand gesture description:
              - Right hand raised to chest height
              - Thumb and index finger forming circle (OK sign)
              - Three other fingers extended straight
              - Palm facing forward toward viewer
              - All fingers anatomically correct and clearly visible
              - Hand well-lit and in focus
              ...""",
    model="gemini-3-pro-image"  # Critical for hand accuracy
)
```

### Issue: Background too busy/distracting

**Symptom:** Background competes with subject for attention

**Solution:**
- Specify "soft focus background" or "bokeh"
- Use "shallow depth of field" terminology
- Request "subject in sharp focus, background blurred"

```python
prompt="""Portrait with:
          - Subject in sharp focus
          - Background with soft bokeh effect
          - Shallow depth of field (f/2.8)
          - Background slightly out of focus
          - Subject clearly separated from environment"""
```

### Issue: Lighting looks flat

**Symptom:** Image lacks depth, looks two-dimensional

**Solution:**
- Specify detailed lighting setup
- Include key light, fill light, and rim light
- Mention light direction and quality

```python
prompt="""...
          LIGHTING SETUP:
          - Key light from left at 45 degrees (soft diffused)
          - Fill light from right at lower intensity
          - Rim light from behind for separation
          - Creates depth and dimension
          - Professional three-point lighting"""
```

### Issue: Colors don't match brand

**Symptom:** Generated colors differ from brand guidelines

**Solution:**
- Use hex color codes in prompts
- Be explicit about color requirements
- Use edit mode to adjust colors if needed

```python
prompt="""Brand colors:
          - Primary: cyan (#00D9FF)
          - Secondary: dark navy (#1A2332)
          - Accent: white (#FFFFFF)
          Use exact hex colors for brand consistency"""
```

### Issue: Resolution not high enough

**Symptom:** Image pixelated when used at full size

**Solution:**
- Specify resolution parameter explicitly
- Use 4K for print or large displays
- Gemini 3 Pro required for 4K

```python
mcp__nanobanana__generate_image(
    prompt="High-quality product shot for print catalog",
    resolution="4K",  # Maximum detail
    model="gemini-3-pro-image"
)
```

### Issue: Generated image doesn't match description

**Symptom:** Output significantly differs from prompt

**Solution:**
- Make prompt more detailed and specific
- Use structured format (SUBJECT, COMPOSITION, LIGHTING, etc.)
- Add negative prompts to exclude unwanted elements
- Try multiple generations (n=2 or n=3)

```python
mcp__nanobanana__generate_image(
    prompt="""[Very detailed structured prompt...]""",
    negative_prompt="cartoon, illustration, anime, low quality",
    n=3  # Generate 3 variations to choose from
)
```

### Issue: Edit mode changed too much

**Symptom:** Edit changed things that should have been preserved

**Solution:**
- Be MORE explicit about what to preserve
- List specific features that must NOT change
- Use "PRESERVE EXACTLY:" with detailed list

```python
prompt="""PRESERVE EXACTLY:
          - Facial features (eyes, nose, mouth, face shape)
          - Hair style and color
          - Body proportions and pose
          - All jewelry and accessories
          - Exact position and framing

          CHANGE ONLY:
          - Background from office to park
          - Lighting from indoor to natural outdoor"""
```

---

## Summary: Quick Decision Tree

```
Need to generate image?
├─ Character/person involved?
│  ├─ First time? → Generate with detailed description, save as reference
│  └─ Recurring character? → Use reference image + edit mode
│
├─ Text in image?
│  ├─ Yes → Two-step: base image → add text
│  └─ No → Single-step generation
│
├─ What model?
│  ├─ Complex gestures/hands? → Gemini 3 Pro
│  ├─ Maximum quality needed? → Gemini 3 Pro
│  ├─ Quick testing/iteration? → Gemini 2.5 Flash
│  └─ Production work? → Gemini 3 Pro (default)
│
├─ What resolution?
│  ├─ Print/large format? → 4K
│  ├─ Web/social media? → 2K (default)
│  └─ Rapid testing? → 2K
│
├─ What aspect ratio?
│  ├─ Instagram feed → 1:1
│  ├─ Instagram Stories → 9:16
│  ├─ LinkedIn/Facebook → 16:9
│  ├─ Email banner → 21:9
│  ├─ Professional portrait → 2:3
│  └─ Video/presentation → 16:9
│
└─ Need current data?
   ├─ Yes → use_grounding=True (Gemini 3 Pro only)
   └─ No → Regular generation
```

---

**Version:** 0.1.4
**Last Updated:** November 2025
**Model Versions:** Gemini 3 Pro Image, Gemini 2.5 Flash Image

For more information, see:
- [API Specification](API_SPECIFICATION.md)
- [Workflows](workflows.md)
- [Project Overview](PROJECT_OVERVIEW.md)
