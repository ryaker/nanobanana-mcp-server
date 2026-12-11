> **Out of date.** This is a historical document. The server now uses a single model, Nano Banana 3, through the Interactions API. See README.md.

# Nano Banana - Practical Examples

Real-world, copy-paste ready examples for common use cases.

---

## Social Media Content

### Instagram Feed Post (1:1)

```python
# Generate professional product photo for Instagram
result = mcp__nanobanana__generate_image(
    prompt="""Professional product photography for Instagram:

    PRODUCT: Modern wireless earbuds in matte black
    COMPOSITION: Product centered, slight 3/4 angle
    BACKGROUND: Pure white (#FFFFFF), clean minimalist
    LIGHTING: Soft studio lighting revealing texture
    STYLE: High-end e-commerce aesthetic
    FORMAT: Square image for Instagram feed
    QUALITY: Professional product photography, 8K detail
    """,
    aspect_ratio="1:1",
    resolution="2K"
)
```

### Instagram Story (9:16) with Text

```python
# Step 1: Generate vertical background
base = mcp__nanobanana__generate_image(
    prompt="""Instagram Story design:

    COMPOSITION: Vertical mobile-first layout, 9:16 format
    SUBJECT: Young professional woman with laptop at trendy cafe
    POSITIONING: Subject in lower 60%, top 40% open for text
    ENVIRONMENT: Modern coffee shop, warm lighting, plants
    STYLE: Lifestyle photography, mobile vertical composition
    MOOD: Warm, inviting, aspirational
    """,
    aspect_ratio="9:16"
)

# Step 2: Add Story text overlay
final = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="""Add Instagram Story text at top:

    "WORK FROM ANYWHERE" (white, bold, large)
    "Join the remote work revolution" (white, smaller)

    Text positioned in top 40% clear space
    Use modern sans-serif font

    PRESERVE: woman, cafe, entire bottom composition
    """,
    aspect_ratio="9:16"
)
```

### LinkedIn Cover (16:9)

```python
mcp__nanobanana__generate_image(
    prompt="""Professional LinkedIn cover banner:

    COMPOSITION: 16:9 widescreen landscape
    SUBJECT: Professional woman in business attire
    POSITIONING: Subject on RIGHT 35%, LEFT 65% open for profile photo overlap
    ENVIRONMENT: Modern office, large windows, cityscape visible
    LIGHTING: Soft natural light from windows, professional
    OUTFIT: Navy blazer, white blouse, pearl earrings
    EXPRESSION: Confident, approachable, professional

    STYLE: Corporate professional photography
    QUALITY: Photorealistic, high-end business portrait
    NOTE: Leave space on left for LinkedIn profile photo overlap
    """,
    aspect_ratio="16:9",
    resolution="2K"
)
```

---

## Corporate & Professional

### Executive Headshot

```python
mcp__nanobanana__generate_image(
    prompt="""Professional LinkedIn headshot:

    SUBJECT:
    - Male executive, mid-40s
    - Short salt-and-pepper hair, professional grooming
    - Navy suit, light blue shirt, subtle patterned tie
    - Thin dark-frame glasses
    - Confident, approachable smile

    COMPOSITION:
    - Head and shoulders portrait
    - Subject centered, slight 3/4 turn to left
    - Professional corporate framing
    - 2:3 portrait aspect ratio

    LIGHTING:
    - Soft studio lighting from 45-degree angle left
    - Fill light from right at 30% intensity
    - Rim light from behind for separation
    - Professional three-point lighting setup

    BACKGROUND:
    - Neutral gray with subtle gradient
    - Professional, distraction-free
    - Slight office blur in background

    QUALITY:
    - Photorealistic rendering
    - Sharp focus on eyes
    - Professional corporate photography
    - LinkedIn profile standard
    """,
    aspect_ratio="2:3",
    resolution="2K",
    model="gemini-3-pro-image"
)
```

### Email Marketing Banner

```python
# Step 1: Generate base banner
base = mcp__nanobanana__generate_image(
    prompt="""Email marketing header banner:

    COMPOSITION:
    - Ultra-wide 21:9 format for email header
    - Subject positioned RIGHT 30%
    - LEFT 70% open for text overlay
    - Professional business aesthetic

    SUBJECT:
    - Friendly professional woman, early 30s
    - Business casual: blazer over casual top
    - Warm, approachable expression
    - Positioned right, facing slightly left

    ENVIRONMENT:
    - Modern co-working space
    - Natural light from large windows
    - Plants, warm wood furniture
    - Soft, inviting atmosphere

    STYLE:
    - Professional but approachable
    - Warm color palette (earth tones)
    - Soft focus background
    - Modern lifestyle photography
    """,
    aspect_ratio="21:9",
    resolution="2K"
)

# Step 2: Add marketing text
final = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="""Add marketing text on left side (70% space):

    HEADLINE: "Transform Your Business" (dark navy #1A2332, bold, large)
    SUBHEAD: "Join 10,000+ companies using our platform" (medium gray, regular)
    CTA BUTTON: "GET STARTED FREE" (blue background #0066CC, white text, rounded)

    Text layout:
    - Upper-left quadrant
    - Good vertical spacing between elements
    - Modern sans-serif font
    - Professional business typography

    PRESERVE: woman, office, all right-side composition
    """,
    aspect_ratio="21:9"
)
```

---

## Character Consistency Workflow

### Creating a Character Series

```python
# Create character reference
CHARACTER_REF_PATH = "./references/my_character.png"

# Step 1: Generate base character (SAVE THIS!)
base_character = mcp__nanobanana__generate_image(
    prompt="""Professional character portrait for reference:

    PHYSICAL FEATURES:
    - Woman in early 30s
    - Shoulder-length wavy brown hair
    - Green eyes, warm smile
    - Fair complexion, natural makeup
    - Oval face shape

    CLOTHING:
    - Navy blazer
    - White blouse
    - Simple gold earrings

    COMPOSITION:
    - Head and shoulders portrait
    - Centered, facing camera
    - Neutral office background
    - Professional lighting

    STYLE:
    - Photorealistic
    - Professional corporate style
    - High quality, sharp focus
    - Square format for reference
    """,
    aspect_ratio="1:1",
    resolution="2K"
)

# Save output path as CHARACTER_REF_PATH for reuse

# Step 2: Office scene variation
office_version = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REF_PATH,
    mode="edit",
    prompt="""PRESERVE EXACTLY:
    - Facial features (eyes, nose, mouth, face shape)
    - Hair style and color
    - Physical appearance
    - All identifying characteristics

    CHANGE ONLY:
    - Background to modern office with desk and laptop
    - Outfit to burgundy blouse (professional)
    - Composition to show more of workspace
    - Lighting to natural office environment

    Maintain same person, different setting
    """,
    aspect_ratio="16:9"
)

# Step 3: Casual setting variation
casual_version = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REF_PATH,  # Always use original reference
    mode="edit",
    prompt="""PRESERVE EXACTLY:
    - All facial features from reference
    - Hair, eyes, face shape
    - Physical characteristics
    - Person's identity

    CHANGE ONLY:
    - Background to cozy cafe with coffee cup
    - Outfit to casual weekend wear (jeans, sweater)
    - Expression to relaxed, content
    - Lighting to warm cafe atmosphere

    Same character, relaxed weekend setting
    """,
    aspect_ratio="1:1"
)

# Step 4: Outdoor variation
outdoor_version = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REF_PATH,  # Always use original reference
    mode="edit",
    prompt="""PRESERVE EXACTLY:
    - Facial features (face, eyes, hair, everything)
    - Person's identity and appearance
    - All physical characteristics

    CHANGE ONLY:
    - Background to outdoor hiking trail, mountains
    - Outfit to athletic hiking gear, backpack
    - Lighting to natural daylight
    - Expression to adventurous, happy

    Same person, outdoor adventure setting
    """,
    aspect_ratio="3:2"
)
```

---

## Product Photography

### E-Commerce Product Shot

```python
# Step 1: Clean product only
product_base = mcp__nanobanana__generate_image(
    prompt="""Professional e-commerce product photography:

    PRODUCT:
    - Premium wireless headphones
    - Matte black finish with rose gold accents
    - Modern over-ear design
    - High-end aesthetic

    COMPOSITION:
    - Product centered, slight 3/4 angle showing depth
    - Floating with soft shadow below
    - All important features visible
    - Professional product framing

    BACKGROUND:
    - Pure white (#FFFFFF)
    - No distractions
    - Clean e-commerce standard

    LIGHTING:
    - Soft diffused studio lighting
    - Reveals texture and material quality
    - Subtle highlights on metallic parts
    - Professional product photography

    QUALITY:
    - 8K detail level
    - Sharp focus throughout
    - Commercial photography standard
    - Square format for marketplace
    """,
    aspect_ratio="1:1",
    resolution="4K"  # High detail for products
)

# Step 2: Add brand logo
branded_product = mcp__nanobanana__generate_image(
    input_image_path_1=product_base,
    mode="edit",
    prompt="""Add brand logo to headphones:

    LOGO: "SoundWave" text on outer earpiece
    STYLE: Modern sans-serif font
    FINISH: Rose gold matching accent color
    POSITION: Visible on side of right earpiece
    SIZE: Subtle but readable

    PRESERVE: headphones exact position, lighting, shadows,
              background, all product details
    """,
    aspect_ratio="1:1"
)

# Step 3: Lifestyle context (optional)
lifestyle_product = mcp__nanobanana__generate_image(
    input_image_path_1=branded_product,
    mode="edit",
    prompt="""PRESERVE: product exact appearance, all product details,
              logo, headphones features

    CHANGE ONLY:
    - Replace white background with lifestyle setting
    - Modern desk with laptop and notebook
    - Warm natural window light
    - Professional workspace aesthetic
    - Headphones remain the focus
    """,
    aspect_ratio="16:9"
)
```

---

## Complex Compositions

### Multi-Image Fusion

```python
# Combine character, background, and style
composite = mcp__nanobanana__generate_image(
    input_image_path_1="./photos/person.jpg",           # Character source
    input_image_path_2="./backgrounds/sunset_beach.jpg", # Environment
    input_image_path_3="./styles/watercolor_art.jpg",    # Artistic style
    prompt="""Composite these three images:

    FROM IMAGE 1 (person.jpg):
    - Extract the person
    - Preserve facial features and physical appearance
    - Maintain person's clothing

    FROM IMAGE 2 (sunset_beach.jpg):
    - Use as the environment/background
    - Sunset beach setting with warm orange sky
    - Ocean waves visible

    FROM IMAGE 3 (watercolor_art.jpg):
    - Apply this artistic watercolor style
    - Soft edges, painterly effect
    - Maintain style consistency throughout

    COMPOSITION:
    - Person in foreground, naturally placed on beach
    - Sunset background, warm lighting
    - Unified watercolor artistic style
    - Blend all elements naturally
    - Professional artistic composition
    """,
    aspect_ratio="3:2",
    model="gemini-3-pro-image"  # Needed for multi-image
)
```

### Complex Hand Gesture (Thumbs Up)

```python
mcp__nanobanana__generate_image(
    prompt="""Portrait with thumbs-up gesture:

    HAND GESTURE (CRITICAL):
    - Right hand raised to chest/shoulder height
    - Thumb extended straight upward
    - Index, middle, ring, pinky fingers curled into palm
    - Fist closed with thumb up
    - Hand clearly visible and anatomically correct
    - Classic thumbs-up approval gesture
    - Hand in focus, well-lit

    SUBJECT:
    - Professional person in business attire
    - Friendly, approachable expression
    - Smiling while giving thumbs up
    - Modern office background

    COMPOSITION:
    - Upper body portrait showing hand gesture
    - Hand positioned prominently in frame
    - Professional business portrait style
    - Square format

    LIGHTING:
    - Soft professional lighting
    - Hand and face evenly lit
    - No harsh shadows

    QUALITY:
    - Photorealistic
    - Sharp focus on hand and face
    - Professional photography
    """,
    aspect_ratio="1:1",
    model="gemini-3-pro-image"  # Essential for hand accuracy
)
```

---

## Real-Time Data with Grounding

### Weather Forecast Visualization

```python
mcp__nanobanana__generate_image(
    prompt="""Create current 5-day weather forecast for Seattle:

    CONTENT (retrieve current real-time data):
    - Today through next 4 days
    - Daily high/low temperatures
    - Weather conditions (sunny, cloudy, rain, etc.)
    - Precipitation probability percentage

    DESIGN:
    - Clean modern infographic layout
    - Weather icons for each day
    - Easy to read at a glance
    - Color-coded by weather (blue=rain, yellow=sun, gray=clouds)

    LAYOUT:
    - Horizontal timeline, left to right
    - Each day as a card/section
    - Clear day labels (Mon, Tue, Wed, etc.)
    - Temperature prominently displayed

    STYLE:
    - Modern weather app aesthetic
    - Clean, minimalist design
    - Professional info visualization
    - Landscape 16:9 for social sharing
    """,
    use_grounding=True,  # Enable real-time Google Search data
    model="gemini-3-pro-image",  # Required for grounding
    aspect_ratio="16:9"
)
```

### Stock Market Dashboard

```python
mcp__nanobanana__generate_image(
    prompt="""Visualize current stock market data:

    REAL-TIME DATA (retrieve current):
    - S&P 500 current value and today's change
    - Dow Jones current value and change
    - NASDAQ current value and change
    - Top 3 gaining stocks today
    - Top 3 losing stocks today

    DESIGN:
    - Financial dashboard aesthetic
    - Green for positive, red for negative
    - Professional trading interface style
    - Clear numerical displays

    LAYOUT:
    - Major indices at top (large)
    - Gainers and losers in columns below
    - Stock tickers with company names
    - Percentage changes clearly shown

    STYLE:
    - Dark theme with colored indicators
    - Professional financial news channel look
    - Ultra-wide 21:9 for dashboard display
    - Clean, data-focused design
    """,
    use_grounding=True,
    model="gemini-3-pro-image",
    aspect_ratio="21:9"
)
```

---

## Print & High-Resolution

### Trade Show Poster

```python
mcp__nanobanana__generate_image(
    prompt="""Professional trade show poster:

    PRODUCT:
    - Cutting-edge tablet device
    - Sleek metallic design
    - Futuristic technology aesthetic

    COMPOSITION:
    - Portrait 3:4 format for vertical poster
    - Product dominant in center
    - Space at top for company logo
    - Space at bottom for details/CTA
    - Bold, eye-catching layout

    LIGHTING:
    - Dramatic lighting with blue/purple colored gels
    - Product illuminated from multiple angles
    - Highlights showing premium build quality
    - Futuristic, high-tech atmosphere

    BACKGROUND:
    - Dark gradient (black to dark blue)
    - Subtle geometric patterns
    - Technology/innovation theme
    - Premium, high-end feel

    STYLE:
    - Trade show exhibition quality
    - High-end technology marketing
    - Professional commercial photography
    - Eye-catching and bold

    QUALITY:
    - Maximum 4K resolution for large print
    - Ultra-sharp details for 24"x36" poster
    - Print-ready commercial grade
    """,
    aspect_ratio="3:4",
    resolution="4K",  # Critical for large format print
    model="gemini-3-pro-image"
)
```

---

## Batch Operations

### Social Media Campaign (Multiple Platforms)

```python
# Define base character/scene
BASE_SCENE_PROMPT = """Professional woman at desk with laptop:
    - Modern workspace, natural lighting
    - Professional but approachable
    - Warm, inviting atmosphere
    - High quality photorealistic"""

# Generate for each platform
platforms = {
    "instagram_feed": "1:1",
    "instagram_story": "9:16",
    "facebook_post": "16:9",
    "linkedin_cover": "16:9",
    "pinterest_pin": "2:3",
    "twitter_card": "16:9"
}

results = {}

for platform_name, aspect_ratio in platforms.items():
    # Adjust composition hint based on aspect ratio
    if "16:9" in aspect_ratio or "21:9" in aspect_ratio:
        composition = "Landscape composition, subject on right, space left for text"
    elif "9:16" in aspect_ratio or "2:3" in aspect_ratio:
        composition = "Vertical composition, subject in lower portion, space at top"
    else:
        composition = "Square composition, subject centered"

    result = mcp__nanobanana__generate_image(
        prompt=f"""{BASE_SCENE_PROMPT}

        COMPOSITION: {composition}
        FORMAT: {aspect_ratio} aspect ratio for {platform_name}
        """,
        aspect_ratio=aspect_ratio,
        resolution="2K"
    )

    results[platform_name] = result
    print(f"Generated: {platform_name} ({aspect_ratio})")
```

---

## Troubleshooting Examples

### Fixing Wrong Aspect Ratio

```python
# DON'T try to morph/edit aspect ratio
wrong = mcp__nanobanana__generate_image(
    input_image_path_1="./portrait.png",  # 2:3 portrait
    mode="edit",
    aspect_ratio="16:9",  # This won't reshape properly
    prompt="Convert to landscape"
)

# DO regenerate with correct ratio from start
correct = mcp__nanobanana__generate_image(
    prompt="""[Your full detailed prompt]
    16:9 widescreen landscape format
    """,
    aspect_ratio="16:9"  # Generate natively
)
```

### Fixing Inconsistent Character

```python
# DON'T rely on text description alone
bad_approach = """
Generate Sarah with brown hair and glasses at office  # Different every time
"""

# DO use reference image workflow
SARAH_REF = "./references/sarah_base.png"

# First generation - create reference
sarah_base = mcp__nanobanana__generate_image(
    prompt="""Detailed character: Sarah
    - Shoulder-length brown hair
    - Round glasses
    - Warm smile
    - Business attire
    [etc - very detailed]"""
)
# Save this as SARAH_REF!

# All future generations use reference
sarah_office = mcp__nanobanana__generate_image(
    input_image_path_1=SARAH_REF,
    mode="edit",
    prompt="PRESERVE: Sarah's appearance. NEW: office setting"
)
```

---

**Need more help?** See the [Complete Usage Guide](USAGE_GUIDE.md) for detailed explanations.

**Version:** 0.1.4 | **Last Updated:** November 2025
