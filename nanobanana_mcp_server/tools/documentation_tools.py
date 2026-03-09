"""
Documentation tools for nano banana MCP server.
Exposes usage guide, examples, workflows, and best practices through MCP interface.
"""

from fastmcp import FastMCP, Context
from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent
from typing import Literal, Optional
import logging
from pathlib import Path


def register_documentation_tools(server: FastMCP):
    """Register documentation tools with the FastMCP server."""

    @server.tool(
        annotations={
            "title": "Explain workflow patterns",
            "description": "Get detailed explanation of specific image generation workflows (character consistency, two-step text, grounding, multi-platform)",
            "readOnlyHint": True,
        }
    )
    def explain_workflow(
        workflow: Literal[
            "character_consistency",
            "two_step_text",
            "grounding",
            "multi_platform",
            "edit_vs_regenerate",
            "reference_images",
            "aspect_ratios"
        ],
        ctx: Context = None,
    ) -> ToolResult:
        """
        Get detailed explanation of specific image generation workflows.

        Args:
            workflow: Which workflow to explain
                - character_consistency: Maintain same character across multiple images
                - two_step_text: Generate base → add text overlay
                - grounding: Use Google Search for real-time data infographics
                - multi_platform: Create assets for Instagram, LinkedIn, Facebook, etc.
                - edit_vs_regenerate: When to edit vs regenerate from scratch
                - reference_images: Using input images for consistency
                - aspect_ratios: Choosing the right aspect ratio for your platform
        """
        logger = logging.getLogger(__name__)

        workflows = {
            "character_consistency": """
# Character Consistency Workflow

**Goal:** Maintain 95%+ visual consistency across multiple images with the same character.

## Strategy: Reference Image + Edit Mode

### Step 1: Create Base Character Reference
```python
# Generate high-quality character reference (SAVE THIS!)
CHARACTER_REF_PATH = "./output/character_base.png"

base_character = mcp__nanobanana__generate_image(
    prompt=\"\"\"Professional character portrait for reference:

    PHYSICAL FEATURES:
    - Woman in early 30s
    - Shoulder-length wavy brown hair
    - Green eyes, warm smile
    - Oval face, subtle freckles
    - 5'6" average build

    CLOTHING: Navy blazer, white blouse
    SETTING: Neutral gray background
    LIGHTING: Soft window light from left
    STYLE: Photorealistic, professional

    Square image, centered composition\"\"\",
    aspect_ratio="1:1",
    resolution="2K"
)
```

### Step 2: Create Variations Using Reference
```python
# Office scene
office = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REF_PATH,
    mode="edit",
    prompt=\"\"\"PRESERVE EXACTLY:
    - Facial features (eyes, nose, mouth, face shape)
    - Hair style and color
    - Skin tone and complexion
    - Body proportions

    CHANGE ONLY:
    - Background to modern office with desk and laptop
    - Outfit to burgundy blouse (keep professional)
    - Add coffee mug on desk

    Maintain photorealistic quality, natural lighting\"\"\",
    aspect_ratio="16:9"
)

# Casual weekend scene
weekend = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REF_PATH,  # Use SAME reference!
    mode="edit",
    prompt=\"\"\"PRESERVE EXACTLY:
    - All facial features
    - Hair and eye color
    - Physical appearance

    CHANGE ONLY:
    - Setting to cozy cafe with coffee
    - Outfit to casual weekend wear (jeans, sweater)
    - Relaxed, candid expression

    Natural lighting, warm atmosphere\"\"\",
    aspect_ratio="1:1"
)
```

## Best Practices

✅ **DO:**
- Create ONE detailed base reference and reuse it
- Use "PRESERVE EXACTLY:" to list all unchangeable features
- Always use edit mode with reference image
- Save the base reference for future use
- Use Gemini 3 Pro Image (95%+ consistency)

❌ **DON'T:**
- Regenerate character from text descriptions alone
- Use vague preservation instructions
- Try to describe character in words for each variation
- Use different reference images for same character
- Use Gemini 2.5 Flash for character work (~70% consistency)

## Result
95%+ facial feature consistency across all variations.
""",
            "two_step_text": """
# Two-Step Text Workflow

**Problem:** Models struggle with text rendering in initial generation.
**Solution:** Generate base image first, then add text in edit mode.

## Why Two Steps?

Models are optimized for visual generation, not typography. Separating these concerns:
- ✅ Better text quality and readability
- ✅ Precise control over font, size, placement
- ✅ Easier to iterate on text without regenerating entire image

## Workflow

### Step 1: Generate Base Without Text
```python
# DO NOT mention text in this prompt
base_banner = mcp__nanobanana__generate_image(
    prompt=\"\"\"Professional email marketing banner:

    COMPOSITION: Clean modern design, open space at top center for text
    BACKGROUND: Gradient from deep blue to cyan, subtle geometric patterns
    STYLE: Professional, corporate, energetic
    ELEMENTS: Abstract shapes in corners, plenty of breathing room

    Important: Leave clear space at top for text overlay
    16:9 widescreen landscape format\"\"\",
    aspect_ratio="16:9",
    resolution="2K"
)
```

### Step 2: Add Text Overlay
```python
# Now add text with precise control
final_banner = mcp__nanobanana__generate_image(
    input_image_path_1="./output/base_banner.png",
    mode="edit",
    prompt=\"\"\"Add text to the banner:

    TEXT CONTENT: "SALE 50% OFF"
    FONT: Bold sans-serif (Helvetica/Arial style)
    SIZE: Large, prominent (takes up ~20% of image height)
    POSITION: Centered at top, well-balanced
    COLOR: White with subtle drop shadow for readability

    PRESERVE: Entire background, all existing design elements, colors, composition
    CHANGE ONLY: Add the text overlay as specified

    Ensure text is crisp, readable, professionally rendered\"\"\",
    aspect_ratio="16:9"  # Same as base
)
```

## Common Use Cases

### Marketing Banner
1. Generate: Banner design with text space
2. Edit: Add "LIMITED TIME OFFER"

### Product Labels
1. Generate: Product photography, clean
2. Edit: Add brand name/logo text

### Social Media Graphics
1. Generate: Visual design, leave title area
2. Edit: Add post headline

### Presentation Slides
1. Generate: Background and visuals
2. Edit: Add slide title and bullet points

## Pro Tips

- **Specify text space** in Step 1: "open space at top", "clear area for headline"
- **Be precise in Step 2**: Exact text, font style, size, position, color
- **Use PRESERVE pattern**: State what must NOT change
- **Aspect ratio consistency**: Use same ratio for both steps
- **Test text readability**: Check contrast, size, positioning

## Result
Professional text rendering with full control over typography.
""",
            "grounding": """
# Google Search Grounding for Real-Time Infographics

**Feature:** Use Google Search to retrieve current data before generating infographics.
**Availability:** Gemini 3 Pro Image only

## How It Works

1. You provide prompt requesting current information
2. Model searches Google for real-time data
3. Model incorporates live data into generated infographic
4. Returns both text summary AND visual infographic

## Setup

### Requirements
- **Model:** Must use `gemini-3-pro-image-preview` (Gemini 2.5 Flash doesn't support grounding)
- **Parameter:** Set `use_grounding=True`
- **Output:** Always returns text + image (cannot suppress text)

### Basic Syntax
```python
result = mcp__nanobanana__generate_image(
    prompt="Your data visualization request...",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="16:9"  # Optional
)
```

## Practical Examples

### Weather Forecast Dashboard
```python
weather = mcp__nanobanana__generate_image(
    prompt=\"\"\"Create a clean, modern 5-day weather forecast infographic for San Francisco.

    CONTENT:
    - Daily high/low temperatures
    - Weather conditions with appropriate icons
    - What clothing to wear each day
    - Weekend activity recommendations

    DESIGN:
    - Fresh, minimal design
    - Clear typography, easy to read
    - Use weather-appropriate colors (sunny=warm, rainy=cool)
    - Mobile-friendly layout

    9:16 vertical mobile format\"\"\",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="9:16"
)
```

### Stock Market Dashboard
```python
stocks = mcp__nanobanana__generate_image(
    prompt=\"\"\"Generate professional stock market dashboard:

    STOCKS TO SHOW:
    - Apple (AAPL)
    - Microsoft (MSFT)
    - Google (GOOGL)
    - Amazon (AMZN)
    - Tesla (TSLA)

    FOR EACH:
    - Current price
    - Change percentage (today)
    - 7-day trend arrow (↑↓→)

    DESIGN:
    - Dark theme background (#1a1a1a)
    - Green for positive changes
    - Red for negative changes
    - Professional financial aesthetic
    - Grid layout

    16:9 landscape dashboard format\"\"\",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="16:9",
    resolution="2K"
)
```

### Sports Scores & Schedule
```python
sports = mcp__nanobanana__generate_image(
    prompt=\"\"\"Create sports infographic for this weekend's NFL games:

    CONTENT:
    - Yesterday's final scores (top 5 games)
    - This weekend's upcoming matchups
    - Game times in Pacific Standard Time
    - Include team logos and colors

    DESIGN:
    - Official NFL color scheme
    - Modern sports graphics style
    - Easy to scan layout
    - Bold typography

    Social media post format, Instagram 4:5 portrait\"\"\",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="4:5"
)
```

### Currency Exchange Rates
```python
currency = mcp__nanobanana__generate_image(
    prompt=\"\"\"Currency exchange rate infographic:

    BASE: US Dollar (USD) to:
    - Euro (EUR)
    - British Pound (GBP)
    - Japanese Yen (JPY)
    - Canadian Dollar (CAD)
    - Australian Dollar (AUD)

    SHOW:
    - Current exchange rate
    - Yesterday's rate for comparison
    - Trend indicator (up/down/stable)
    - Currency symbols

    DESIGN:
    - Clean financial design
    - Easy-to-read numbers
    - Professional color scheme
    - Compact layout

    Square format for social media\"\"\",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="1:1"
)
```

### News Headlines Visualization
```python
news = mcp__nanobanana__generate_image(
    prompt=\"\"\"Today's top technology news headlines infographic:

    CONTENT:
    - Top 5 tech news stories from today
    - Brief summary for each (1-2 sentences)
    - Source publication names
    - Publication times

    DESIGN:
    - Newspaper-style layout
    - Clean typography
    - Professional news aesthetic
    - Hierarchy: headline → summary → source
    - Subtle divider lines

    21:9 ultra-wide banner format\"\"\",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="21:9"
)
```

## Best Practices

### Be Specific About Data
✅ "Show top 5 headlines" (specific count)
❌ "Show some news" (vague)

✅ "Next 5 days weather" (specific range)
❌ "Weather forecast" (unclear duration)

### Request Visual Structure
- "Use bar chart format"
- "Timeline layout"
- "Grid dashboard"
- "Card-based design"

### Specify Time Context
- "Current week"
- "Today's data"
- "Next 5 days"
- "Latest prices"

### Define Presentation Style
- "Clean dashboard aesthetic"
- "Newspaper-style layout"
- "Modern minimal design"
- "Professional financial graphics"

## Limitations

⚠️ **Not all queries trigger grounding** - Model decides based on query type
⚠️ **Text output always included** - Cannot suppress text response
⚠️ **Adds 2-3 seconds** - Grounding requires search time
⚠️ **Data accuracy** - Google Search results, verify if critical

## Perfect For

✅ Time-sensitive data visualization
✅ Current events infographics
✅ Market data dashboards
✅ Sports scores and schedules
✅ Weather forecasts
✅ News summaries
✅ Financial charts
✅ Real-time comparisons

## Result
Infographics with accurate, up-to-date information from Google Search.
""",
            "multi_platform": """
# Multi-Platform Asset Creation

**Goal:** Create optimized images for Instagram, LinkedIn, Facebook, email, etc.

## Platform-Specific Aspect Ratios

| Platform | Use Case | Aspect Ratio | Why |
|----------|----------|--------------|-----|
| **Instagram Feed** | Square post | `1:1` | Safe default, works everywhere |
| **Instagram Feed** | Portrait post | `4:5` | More visual space in feed |
| **Instagram Stories** | Full-screen mobile | `9:16` | Vertical mobile format |
| **LinkedIn Post** | Feed landscape | `16:9` | Professional standard |
| **LinkedIn Cover** | Profile banner | `21:9` | Ultra-wide cover format |
| **Facebook Post** | Feed image | `16:9` | Standard landscape |
| **Email Banner** | Header image | `21:9` | Ultra-wide email header |
| **Pinterest** | Standard pin | `2:3` | Classic tall pin |
| **YouTube** | Thumbnail | `16:9` | Video thumbnail standard |
| **Twitter/X** | Feed image | `16:9` or `1:1` | Landscape or square |

## Workflow Strategies

### Strategy 1: Generate Once, Adapt Multiple
Create hero image, then edit for different platforms:

```python
# Step 1: Generate hero image (highest quality)
hero_16x9 = mcp__nanobanana__generate_image(
    prompt="Professional marketing image with clear subject...",
    aspect_ratio="16:9",
    resolution="2K"
)

# Step 2: Adapt to Instagram square
instagram = mcp__nanobanana__generate_image(
    input_image_path_1="./output/hero_16x9.png",
    mode="edit",
    prompt=\"\"\"PRESERVE EXACTLY: subject, all visual elements, colors, branding
    CHANGE ONLY: Reframe for 1:1 square format, center key elements\"\"\",
    aspect_ratio="1:1"
)

# Step 3: Adapt to Instagram Stories
stories = mcp__nanobanana__generate_image(
    input_image_path_1="./output/hero_16x9.png",
    mode="edit",
    prompt=\"\"\"PRESERVE EXACTLY: subject, visual identity
    CHANGE ONLY: Reframe for 9:16 vertical, show full subject in mobile format\"\"\",
    aspect_ratio="9:16"
)
```

### Strategy 2: Platform-First Generation
Generate each format independently for optimal composition:

```python
# LinkedIn landscape
linkedin = mcp__nanobanana__generate_image(
    prompt="Professional business content, 16:9 landscape...",
    aspect_ratio="16:9"
)

# Instagram feed
instagram = mcp__nanobanana__generate_image(
    prompt="Social media post, square composition, centered...",
    aspect_ratio="1:1"
)

# Stories vertical
stories = mcp__nanobanana__generate_image(
    prompt="Mobile-first vertical content, full-screen...",
    aspect_ratio="9:16"
)
```

## Platform-Specific Best Practices

### Instagram Feed (1:1 or 4:5)
- Center key elements for square crop
- Bold, eye-catching colors
- Clear focal point
- Text should be large and readable on mobile
- Use 4:5 for more vertical space

### Instagram Stories (9:16)
- Vertical mobile format
- Consider interactive elements (polls, swipe-ups)
- Text in "safe zones" (away from profile pic and UI)
- Full-screen impact

### LinkedIn (16:9)
- Professional aesthetic
- Corporate color palettes
- Data visualization works well
- Clear headline space
- Avoid overly casual tone

### Facebook (16:9)
- Broader audience appeal
- Eye-catching but not too bold
- Clear messaging
- Works for both personal and business

### Email Banners (21:9)
- Ultra-wide format
- Text on left or right (not center)
- Clear call-to-action space
- Professional but engaging

### Pinterest (2:3)
- Tall format optimized for pins
- Clear headline at top
- Visual hierarchy
- Text overlay works well
- Inspirational or instructional content

## Complete Campaign Example

```python
# Campaign: Product Launch

# 1. LinkedIn announcement (professional)
linkedin_post = mcp__nanobanana__generate_image(
    prompt=\"\"\"Professional product announcement:
    Product photo on clean background, left-aligned
    Open space on right for text overlay
    Corporate colors, professional lighting
    16:9 landscape format\"\"\",
    aspect_ratio="16:9",
    resolution="2K"
)

# 2. Instagram feed (social engagement)
instagram_feed = mcp__nanobanana__generate_image(
    prompt=\"\"\"Eye-catching product showcase:
    Centered product with lifestyle context
    Vibrant colors, mobile-optimized
    Bold visual impact
    1:1 square format\"\"\",
    aspect_ratio="1:1"
)

# 3. Instagram Stories (full-screen mobile)
instagram_stories = mcp__nanobanana__generate_image(
    prompt=\"\"\"Full-screen mobile product story:
    Vertical format, product with hand interaction
    Clear text space at top and bottom
    Swipe-friendly composition
    9:16 vertical format\"\"\",
    aspect_ratio="9:16"
)

# 4. Email header (wide banner)
email_banner = mcp__nanobanana__generate_image(
    prompt=\"\"\"Email marketing banner:
    Product and brand elements, ultra-wide format
    Text space on left, product showcase on right
    Professional but engaging
    21:9 ultra-wide format\"\"\",
    aspect_ratio="21:9",
    resolution="2K"
)

# 5. Pinterest pin (discovery)
pinterest_pin = mcp__nanobanana__generate_image(
    prompt=\"\"\"Pinterest product pin:
    Tall format, product with inspirational context
    Clear headline space at top
    Save-worthy composition
    2:3 portrait format\"\"\",
    aspect_ratio="2:3"
)
```

## Pro Tips

✅ **Consistent branding** - Use same colors, style across all platforms
✅ **Platform context** - Instagram is casual, LinkedIn is professional
✅ **Text placement** - Account for platform UI elements
✅ **Mobile-first** - Most platforms are mobile-heavy
✅ **Test visibility** - Ensure key elements visible at small sizes

## Result
Optimized assets for each platform, maintaining brand consistency while respecting platform norms.
""",
            "edit_vs_regenerate": """
# Edit vs Regenerate: Decision Guide

**Key Principle:** If an image is 70%+ correct, EDIT it. Don't regenerate from scratch.

## Quick Decision Tree

```
Result Quality:
├─ 90%+ correct → EDIT for minor refinements
├─ 70-90% correct → EDIT with focused changes
├─ 40-70% correct → EVALUATE: Can one edit fix it?
│  ├─ Yes → EDIT with clear instructions
│  └─ No → REGENERATE with improved prompt
└─ <40% correct → REGENERATE (fundamental mismatch)
```

## Always Edit (Never Regenerate)

✅ **Adding text/symbols**
```python
# Step 1: Generate base WITHOUT text
base = mcp__nanobanana__generate_image(
    prompt="Banner design, open space for text..."
)

# Step 2: Edit to add text
final = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="Add text 'WELCOME'. PRESERVE: entire background"
)
```

✅ **Character consistency across scenes**
```python
# Edit same character reference for variations
variation = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REF,
    mode="edit",
    prompt="PRESERVE: facial features. CHANGE: outfit to red dress"
)
```

✅ **Lighting/color adjustments**
```python
adjusted = mcp__nanobanana__generate_image(
    input_image_path_1=original,
    mode="edit",
    prompt="Increase brightness 20%, warm color temperature. PRESERVE: composition"
)
```

## Consider Editing First

🤔 **Object placement refinement**
```python
refined = mcp__nanobanana__generate_image(
    input_image_path_1=original,
    mode="edit",
    prompt="Move coffee cup 3 inches left. PRESERVE: everything else"
)
```

🤔 **Background changes (with perfect foreground)**
```python
new_bg = mcp__nanobanana__generate_image(
    input_image_path_1=original,
    mode="edit",
    prompt="PRESERVE: subject, pose, lighting. CHANGE: background to beach scene"
)
```

## Regenerate When

❌ **Fundamental concept mismatch**
- Got cat, wanted dog → Regenerate
- Portrait instead of landscape → Regenerate with aspect ratio in prompt

❌ **Wrong composition/framing**
- Close-up instead of wide-angle → Regenerate

❌ **Multiple major errors (>3 issues)**
- Wrong subject + wrong lighting + wrong composition → Regenerate

❌ **Wrong aspect ratio**
- Include "16:9" or "Square image" in NEW prompt

## Real Examples

### Example 1: 90% Correct - EDIT
**Initial result:**
- ✅ Subject correct
- ✅ Composition good
- ✅ Colors right
- ❌ Lighting too harsh

**Action:**
```python
fixed = mcp__nanobanana__generate_image(
    input_image_path_1=original,
    mode="edit",
    prompt="Soften lighting to natural window light. PRESERVE: subject, composition, colors"
)
```

### Example 2: 75% Correct - EDIT
**Initial result:**
- ✅ Character looks perfect
- ✅ Pose is correct
- ✅ Environment is right
- ❌ Wrong outfit

**Action:**
```python
fixed = mcp__nanobanana__generate_image(
    input_image_path_1=original,
    mode="edit",
    prompt="PRESERVE: facial features, pose, background. CHANGE: outfit to business suit"
)
```

### Example 3: 50% Correct - REGENERATE
**Initial result:**
- ✅ Style is correct
- ❌ Wrong subject type
- ❌ Wrong composition
- ❌ Wrong lighting

**Action:**
```python
# Too many issues - regenerate with better prompt
new_attempt = mcp__nanobanana__generate_image(
    prompt="[Much more detailed and specific prompt]",
    aspect_ratio="16:9"
)
```

### Example 4: 30% Correct - REGENERATE
**Initial result:**
- ❌ Got portrait instead of landscape
- ❌ Subject completely wrong
- ❌ Wrong style

**Action:**
```python
new_attempt = mcp__nanobanana__generate_image(
    prompt="Detailed prompt with 'wide-angle landscape' and '16:9' specified",
    aspect_ratio="16:9"
)
```

## Cost-Benefit Analysis

### Edit Workflow (Efficient)
- Time: 1 generation + 1 edit = 2 API calls
- Cost: $0.268 (if using Gemini 3 Pro 2K)
- Success rate: ~90% for focused changes
- Preserves good elements

### Regenerate Workflow (Risky)
- Time: Multiple attempts = 3-5 API calls average
- Cost: $0.402-$0.670 (more attempts)
- Success rate: ~60% per attempt
- Loses all good elements from previous

## Pro Tips

1. **Use PRESERVE/CHANGE pattern** - Be explicit about what stays/goes
2. **One change at a time** - Don't try to fix 5 things in one edit
3. **Save intermediate versions** - Can rollback if edit makes things worse
4. **Edit the best attempt** - If you have multiple versions, edit the best one
5. **Chain edits** - Base → Edit 1 → Edit 2 for complex refinements

## Result
More efficient workflow, better results, lower cost.
""",
            "reference_images": """
# Using Reference Images for Consistency

**Feature:** Use 1-3 input images to guide generation for character consistency, style matching, or composition fusion.

## Capabilities

- **Gemini 3 Pro Image:** Up to 14 reference images
- **Gemini 2.5 Flash Image:** Up to 4 reference images
- **Use cases:** Character consistency, style transfer, multi-image fusion

## Basic Syntax

```python
result = mcp__nanobanana__generate_image(
    input_image_path_1="./path/to/first_image.png",
    input_image_path_2="./path/to/second_image.png",  # Optional
    input_image_path_3="./path/to/third_image.png",   # Optional
    mode="edit",  # Usually edit mode with references
    prompt="Your instructions referencing the images..."
)
```

## Use Case 1: Single Reference (Character Consistency)

**Best for:** Maintaining same character across multiple scenes

```python
# Save your character reference
CHARACTER_REF = "./references/character_base.png"

# Generate variations
office_scene = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REF,
    mode="edit",
    prompt=\"\"\"PRESERVE EXACTLY: character's facial features from reference image -
    hair style, eye color, facial structure, all physical characteristics.

    NEW SCENE: Modern office setting, sitting at desk with laptop,
    professional navy blazer, confident business pose.

    16:9 landscape composition\"\"\",
    aspect_ratio="16:9"
)

cafe_scene = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REF,  # SAME reference!
    mode="edit",
    prompt=\"\"\"PRESERVE EXACTLY: character's facial features from reference image -
    all physical characteristics must match exactly.

    NEW SCENE: Cozy coffee shop, sitting with latte,
    casual weekend outfit, relaxed candid expression.

    1:1 square composition\"\"\",
    aspect_ratio="1:1"
)
```

## Use Case 2: Dual Reference (Character + Environment)

**Best for:** Placing specific character in specific environment

```python
result = mcp__nanobanana__generate_image(
    input_image_path_1="./character_portrait.png",
    input_image_path_2="./environment_photo.png",
    mode="edit",
    prompt=\"\"\"Composite these two images:

    FROM IMAGE 1: Extract the person and their exact features
    FROM IMAGE 2: Use this beach environment as the setting

    RESULT: Place person from image 1 into beach scene from image 2.
    Blend naturally with consistent lighting, soft edges,
    person should look like they belong in the scene.

    Photorealistic, seamless integration\"\"\",
    aspect_ratio="16:9"
)
```

## Use Case 3: Triple Reference (Character + Style + Environment)

**Best for:** Complex compositions with style guidance

```python
styled_composition = mcp__nanobanana__generate_image(
    input_image_path_1="./character.png",      # Who
    input_image_path_2="./environment.png",    # Where
    input_image_path_3="./style_example.png",  # How (artistic style)
    mode="edit",
    prompt=\"\"\"Create composite using all three reference images:

    IMAGE 1 (Character): Extract person with exact facial features
    IMAGE 2 (Environment): Use this location as setting
    IMAGE 3 (Style): Apply this artistic style/color grading

    Blend all elements cohesively with unified lighting and atmosphere.
    Character from image 1 should be in environment from image 2,
    rendered with artistic style from image 3.

    Seamless, photorealistic integration\"\"\",
    aspect_ratio="3:2"
)
```

## Use Case 4: Files API ID (Pre-Uploaded)

**Best for:** Large files (>20MB) or frequently reused references

```python
# First, upload to Files API (large files, persistent storage)
upload_result = mcp__nanobanana__upload_file(
    path="./large_reference_image.png",
    display_name="Character Reference"
)
# Returns file_id like "files/abc123xyz"

# Then use file_id instead of local path
result = mcp__nanobanana__generate_image(
    file_id="files/abc123xyz",  # Use Files API ID
    mode="edit",
    prompt="Generate variation using this character reference..."
)
```

## Reference Image Best Practices

### DO ✅

**Be explicit about what to preserve:**
```python
prompt = \"\"\"PRESERVE EXACTLY from reference image:
- Facial structure and features
- Hair color and style
- Eye color and shape
- Skin tone
- Body proportions
...
\"\"\"
```

**Use high-quality references:**
- 1024×1024 minimum resolution
- Clear, well-lit images
- Sharp focus on key features
- Neutral poses for character refs

**Save base references:**
```python
# Create dedicated references directory
CHARACTER_REFS = {
    "mycharacter": "./references/character_base.png",
    "brand-mascot": "./references/mascot_base.png"
}
```

### DON'T ❌

**Vague preservation:**
```python
# Bad: "Keep the person from the image"
# Good: "PRESERVE EXACTLY: facial features, hair, eyes from reference"
```

**Low-quality references:**
- Blurry images
- Poor lighting
- Heavily compressed JPEGs
- Too small resolution

**Inconsistent references:**
```python
# Don't use different images of "same" person
# Characters will look different

# DO use ONE base reference for all variations
```

## Advanced: Multi-Character References

```python
# Multiple characters in one scene
group_photo = mcp__nanobanana__generate_image(
    input_image_path_1="./character_a_ref.png",
    input_image_path_2="./character_b_ref.png",
    mode="edit",
    prompt=\"\"\"Create group photo with both characters:

    FROM IMAGE 1: First character with exact facial features
    FROM IMAGE 2: Second character with exact facial features

    SCENE: Professional office, both sitting at conference table,
    collaborative business meeting atmosphere.

    Unified lighting, both characters clearly visible,
    natural interaction, photorealistic.

    16:9 landscape format\"\"\",
    aspect_ratio="16:9"
)
```

## Troubleshooting

### Problem: Character looks different
**Solution:** Be MORE specific about preservation:
```python
prompt=\"\"\"PRESERVE EXACTLY from reference:
- Face shape: oval
- Eyes: green, almond-shaped
- Hair: shoulder-length, wavy, brown with auburn highlights
- Nose: straight, medium size
- Mouth: full lips, warm smile
- Skin: fair with subtle freckles
...
\"\"\"
```

### Problem: Reference ignored
**Solution:** Use edit mode and reference the image directly:
```python
mode="edit"  # Not "generate"
prompt="Using the reference image, PRESERVE facial features..."
```

### Problem: Multiple references conflict
**Solution:** Specify which image provides what:
```python
prompt=\"\"\"FROM IMAGE 1: Character only
FROM IMAGE 2: Environment only
FROM IMAGE 3: Color grading style only
...
\"\"\"
```

## Result
95%+ consistency with Gemini 3 Pro Image when using reference images properly.
""",
            "aspect_ratios": """
# Aspect Ratio Selection Guide

**10 Supported Ratios:** 1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9

## Quick Platform Reference

| Platform | Use Case | Best Ratio | Dimensions |
|----------|----------|------------|------------|
| Instagram Feed | Square post | **1:1** | 1024×1024 |
| Instagram Feed | Portrait post | **4:5** | 896×1152 |
| Instagram Stories | Full-screen | **9:16** | 768×1344 |
| LinkedIn Post | Feed | **16:9** | 1344×768 |
| LinkedIn Cover | Banner | **21:9** | 1536×672 |
| Facebook Post | Feed | **16:9** | 1344×768 |
| Email Header | Banner | **21:9** | 1536×672 |
| Pinterest Pin | Standard | **2:3** | 832×1248 |
| YouTube Thumbnail | Video | **16:9** | 1344×768 |
| Professional Headshot | Portrait | **2:3** | 832×1248 |
| Product Photography | E-commerce | **1:1** | 1024×1024 |

## Usage

```python
result = mcp__nanobanana__generate_image(
    prompt="Your prompt...",
    aspect_ratio="16:9"  # Specify ratio
)
```

## Ratio Categories

### Square (1:1)
- **Best for:** Versatile, works everywhere
- **Use cases:** Instagram feed, profile photos, product shots
- **Dimensions:** 1024×1024

### Landscape Formats

**21:9 (Ultra-Wide)**
- **Best for:** Cinematic, panoramic, banners
- **Use cases:** Email headers, LinkedIn covers, hero banners
- **Dimensions:** 1536×672

**16:9 (Widescreen)**
- **Best for:** Standard video, presentations
- **Use cases:** YouTube, LinkedIn, Facebook posts
- **Dimensions:** 1344×768

**3:2 (DSLR Standard)**
- **Best for:** Professional photography
- **Use cases:** Print, portfolios, editorial
- **Dimensions:** 1248×832

**4:3 (Classic)**
- **Best for:** Classic photography, presentations
- **Use cases:** Older media standards
- **Dimensions:** 1184×864

### Portrait Formats

**9:16 (Mobile Vertical)**
- **Best for:** Mobile-first content
- **Use cases:** Instagram Stories, TikTok, Reels
- **Dimensions:** 768×1344

**2:3 (Classic Portrait)**
- **Best for:** Professional portraits, prints
- **Use cases:** Headshots, magazine covers, Pinterest
- **Dimensions:** 832×1248

**3:4 (Portrait Photo)**
- **Best for:** Portrait photography
- **Use cases:** Print media, classic portraits
- **Dimensions:** 864×1184

### Flexible Formats

**5:4** and **4:5**
- **Best for:** Slightly wide or tall
- **Use cases:** Computer displays, Instagram
- **Dimensions:** 1152×896 (5:4), 896×1152 (4:5)

## Best Practices

### Always Specify Aspect Ratio
```python
# Good - explicit ratio
result = mcp__nanobanana__generate_image(
    prompt="Professional headshot...",
    aspect_ratio="2:3"
)

# Avoid - relying on default
result = mcp__nanobanana__generate_image(
    prompt="Professional headshot..."
)  # Defaults to 1:1, may not be ideal
```

### Include in Prompt
```python
# Even better - hint in prompt too
result = mcp__nanobanana__generate_image(
    prompt="Professional headshot, portrait orientation, vertical composition...",
    aspect_ratio="2:3"
)
```

### Match Platform Requirements
```python
# Creating Instagram Story
story = mcp__nanobanana__generate_image(
    prompt="Mobile-first vertical content, full-screen format...",
    aspect_ratio="9:16"  # Required for Stories
)
```

## Multi-Platform Strategy

### Option 1: Generate Hero, Adapt Others
```python
# Hero at 16:9
hero = mcp__nanobanana__generate_image(
    prompt="Professional image...",
    aspect_ratio="16:9"
)

# Adapt to square
square = mcp__nanobanana__generate_image(
    input_image_path_1=hero,
    mode="edit",
    prompt="PRESERVE: all elements. CHANGE: Reframe for square 1:1 format",
    aspect_ratio="1:1"
)
```

### Option 2: Generate Each Natively
```python
# LinkedIn
linkedin = mcp__nanobanana__generate_image(
    prompt="Professional content, 16:9 landscape composition...",
    aspect_ratio="16:9"
)

# Instagram
instagram = mcp__nanobanana__generate_image(
    prompt="Social content, square centered composition...",
    aspect_ratio="1:1"
)
```

## Common Mistakes

❌ **Wrong ratio for platform:**
```python
# Instagram Story with 1:1 - will be cropped badly
story = mcp__nanobanana__generate_image(
    prompt="Story content...",
    aspect_ratio="1:1"  # WRONG - Stories need 9:16
)
```

✅ **Correct ratio for platform:**
```python
story = mcp__nanobanana__generate_image(
    prompt="Story content, vertical mobile format...",
    aspect_ratio="9:16"  # CORRECT
)
```

❌ **Regenerating for different ratio:**
```python
# Wasteful - generates entire image twice
v1 = mcp__nanobanana__generate_image(prompt="...", aspect_ratio="1:1")
v2 = mcp__nanobanana__generate_image(prompt="...", aspect_ratio="16:9")
```

✅ **Edit to adapt ratio:**
```python
# Efficient - generates once, adapts once
base = mcp__nanobanana__generate_image(prompt="...", aspect_ratio="16:9")
square = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="PRESERVE: all. CHANGE: reframe to square",
    aspect_ratio="1:1"
)
```

## Result
Perfectly sized images for every platform and use case.
"""
        }

        if workflow not in workflows:
            return ToolResult(
                content=[TextContent(type="text", text=f"❌ Workflow '{workflow}' not found")]
            )

        logger.info(f"Explaining workflow: {workflow}")

        return ToolResult(
            content=[TextContent(type="text", text=workflows[workflow])]
        )

    @server.tool(
        annotations={
            "title": "Get usage examples by category",
            "description": "Get real-world, copy-paste ready examples for specific use cases (social media, product photos, corporate, grounding, etc.)",
            "readOnlyHint": True,
        }
    )
    def get_examples(
        category: Literal[
            "social_media",
            "corporate",
            "product_photography",
            "character_consistency",
            "grounding_infographics",
            "high_resolution",
            "quick_reference",
            "specialized_tools"
        ],
        ctx: Context = None,
    ) -> ToolResult:
        """
        Get copy-paste ready code examples for specific use cases.

        Args:
            category: Which category of examples to retrieve
                - social_media: Instagram, LinkedIn, Facebook, Stories
                - corporate: Headshots, email banners, presentations
                - product_photography: E-commerce, catalogs, lifestyle
                - character_consistency: Maintaining same character
                - grounding_infographics: Real-time data visualizations
                - high_resolution: Print materials, 4K output
                - quick_reference: Most common patterns cheat sheet
                - specialized_tools: Icons, patterns, diagrams, restoration, stories
        """
        logger = logging.getLogger(__name__)

        examples = {
            "social_media": """
# Social Media Examples

## Instagram Feed Post (1:1 Square)
```python
instagram_post = mcp__nanobanana__generate_image(
    prompt=\"\"\"Lifestyle product photography for Instagram:

    Premium wireless headphones on marble surface
    Soft natural lighting from window
    Minimalist aesthetic, muted color palette
    Coffee cup and notebook in background (blurred)
    Clean, aspirational lifestyle vibe

    Square composition, centered product
    Instagram-ready, mobile-optimized\"\"\",
    aspect_ratio="1:1",
    resolution="2K"
)
```

## Instagram Story (9:16 Vertical)
```python
instagram_story = mcp__nanobanana__generate_image(
    prompt=\"\"\"Instagram Story vertical format:

    Product announcement with dynamic energy
    Bold colors (coral and teal gradient background)
    Product floating in center
    Clear space at top for text overlay
    Clear space at bottom for swipe-up

    Mobile-first, full-screen impact
    Vertical 9:16 format\"\"\",
    aspect_ratio="9:16"
)
```

## LinkedIn Cover Banner (16:9)
```python
linkedin_cover = mcp__nanobanana__generate_image(
    prompt=\"\"\"Professional LinkedIn cover banner:

    Modern office environment with natural light
    Professional person at desk with laptop
    Clean, organized workspace
    Warm professional atmosphere
    Corporate but approachable

    Leave left side clear for profile photo overlap
    16:9 widescreen landscape format\"\"\",
    aspect_ratio="16:9",
    resolution="2K"
)
```

## Facebook Post (16:9)
```python
facebook_post = mcp__nanobanana__generate_image(
    prompt=\"\"\"Facebook feed post image:

    Community event announcement
    Group of diverse people collaborating
    Warm, inviting atmosphere
    Colorful but not overwhelming
    Family-friendly, broad appeal

    Clear focal point, easy to understand
    16:9 landscape format\"\"\",
    aspect_ratio="16:9"
)
```

## Pinterest Pin (2:3)
```python
pinterest_pin = mcp__nanobanana__generate_image(
    prompt=\"\"\"Pinterest pin optimized image:

    DIY home decor inspiration
    Clear headline space at top (leave empty for text overlay)
    Step-by-step visual in middle
    Finished result at bottom
    Aspirational but achievable

    Tall 2:3 portrait format
    Save-worthy, shareable content\"\"\",
    aspect_ratio="2:3"
)
```
""",
            "corporate": """
# Corporate & Professional Examples

## Executive Headshot (2:3)
```python
headshot = mcp__nanobanana__generate_image(
    prompt=\"\"\"Professional executive headshot:

    SUBJECT: Male executive, mid-40s, confident expression
    CLOTHING: Navy suit, light blue tie, crisp white shirt
    POSE: Facing camera, arms crossed professionally
    BACKGROUND: Neutral gray gradient, office blur
    LIGHTING: Soft window light from 45-degree angle

    LinkedIn-quality, corporate photography
    Sharp focus, professional grade
    2:3 portrait format\"\"\",
    aspect_ratio="2:3",
    resolution="2K"
)
```

## Email Marketing Banner (21:9)
```python
email_banner = mcp__nanobanana__generate_image(
    prompt=\"\"\"Professional email header banner:

    COMPOSITION: Product showcase on right, open space on left for text
    BACKGROUND: Clean white to light gray gradient
    PRODUCT: Laptop with vibrant screen display
    STYLE: Modern, minimal, corporate-friendly
    LIGHTING: Soft studio lighting, no harsh shadows

    Ultra-wide 21:9 format for email
    Professional but engaging\"\"\",
    aspect_ratio="21:9",
    resolution="2K"
)
```

## Presentation Title Slide (16:9)
```python
presentation_title = mcp__nanobanana__generate_image(
    prompt=\"\"\"Professional presentation title slide background:

    STYLE: Corporate, modern, clean
    COLORS: Navy blue and white, subtle teal accents
    ELEMENTS: Abstract geometric shapes, subtle grid lines
    COMPOSITION: Leave center clear for title text
    AESTHETIC: Professional, conference-ready, serious but not boring

    16:9 widescreen presentation format
    High-resolution, projector-ready\"\"\",
    aspect_ratio="16:9",
    resolution="2K"
)
```

## Team Photo Backdrop (16:9)
```python
team_backdrop = mcp__nanobanana__generate_image(
    prompt=\"\"\"Corporate team photo backdrop:

    Modern office environment
    Bright, airy space with natural light
    Minimalist decor, plants, clean lines
    Professional but warm atmosphere
    Company brand colors subtly integrated

    Wide enough for 8-10 people
    16:9 landscape format\"\"\",
    aspect_ratio="16:9",
    resolution="2K"
)
```
""",
            "product_photography": """
# Product Photography Examples

## E-Commerce Product Shot (1:1)
```python
product_shot = mcp__nanobanana__generate_image(
    prompt=\"\"\"E-commerce product photography:

    PRODUCT: Premium leather wallet, brown cognac color
    BACKGROUND: Pure white (#FFFFFF)
    ANGLE: 45-degree hero shot showing texture and details
    LIGHTING: Soft diffused studio lighting, no harsh shadows
    SHADOW: Subtle soft shadow below product

    Commercial product photography
    Ultra high-resolution, 8K quality
    Sharp focus, detailed leather texture visible
    Square 1:1 format for Amazon/Shopify\"\"\",
    aspect_ratio="1:1",
    resolution="2K"
)
```

## Lifestyle Product Context (4:5)
```python
lifestyle_shot = mcp__nanobanana__generate_image(
    prompt=\"\"\"Lifestyle product photography:

    PRODUCT: Smartwatch on wrist
    CONTEXT: Morning coffee routine, person checking watch
    SETTING: Bright kitchen, natural morning light
    MOOD: Aspirational but relatable
    COMPOSITION: Product clearly visible, lifestyle context supporting

    Instagram portrait format
    Product in use, authentic moment
    4:5 tall format\"\"\",
    aspect_ratio="4:5",
    resolution="2K"
)
```

## Product Catalog Grid (1:1)
```python
catalog_grid = mcp__nanobanana__generate_image(
    prompt=\"\"\"Product catalog photography:

    PRODUCT: Skincare serum bottle
    BACKGROUND: Soft gray gradient
    ANGLE: Straight-on front view
    LIGHTING: Even, diffused, no hot spots
    PRESENTATION: Product centered, label clearly visible

    Consistent catalog style
    Professional, clean, repeatable
    1:1 square for grid layouts\"\"\",
    aspect_ratio="1:1"
)
```

## Product Detail Close-Up (3:2)
```python
detail_shot = mcp__nanobanana__generate_image(
    prompt=\"\"\"Product detail macro photography:

    PRODUCT: Watch face extreme close-up
    FOCUS: Crystal clear dial, hands, indices
    LIGHTING: Dramatic side lighting showing depth
    BACKGROUND: Soft blur, dark gradient
    QUALITY: Showcase craftsmanship and materials

    Editorial quality, luxury aesthetic
    Sharp macro detail, professional depth of field
    3:2 professional photography format\"\"\",
    aspect_ratio="3:2",
    resolution="4K"  # High detail
)
```
""",
            "character_consistency": """
# Character Consistency Examples

## Step 1: Create Character Reference
```python
# This is your base - save this file!
CHARACTER_REF_PATH = "./references/sarah_base.png"

base_character = mcp__nanobanana__generate_image(
    prompt=\"\"\"Professional character reference portrait:

    PHYSICAL FEATURES (be extremely specific):
    - Woman, early 30s
    - Shoulder-length wavy brown hair with auburn highlights
    - Green eyes, almond-shaped
    - Warm, genuine smile
    - Oval face with high cheekbones
    - Fair skin with subtle freckles across nose
    - 5'6" average build

    CLOTHING: Navy blazer, white blouse (professional)
    POSE: Facing camera directly, neutral professional stance
    BACKGROUND: Neutral gray, no distractions
    LIGHTING: Soft even lighting, no dramatic shadows
    STYLE: Photorealistic, high detail

    Square 1:1 format for reference
    This will be reused - maximum detail and clarity\"\"\",
    aspect_ratio="1:1",
    resolution="2K",
    model="gemini-3-pro-image-preview"  # Best consistency
)
```

## Step 2: Office Scene Variation
```python
office_scene = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REF_PATH,
    mode="edit",
    prompt=\"\"\"PRESERVE EXACTLY from reference image:
    - ALL facial features (eyes, nose, mouth, face shape)
    - Hair style and color (wavy brown with auburn highlights)
    - Skin tone and freckles
    - Body proportions
    - Overall physical appearance

    CHANGE ONLY:
    - Background to modern corporate office
    - Setting: sitting at desk with laptop and coffee
    - Outfit: burgundy blouse (professional, keeps color tone)
    - Expression: confident and focused
    - Pose: working at computer

    Maintain photorealistic quality
    Natural office lighting
    16:9 landscape format for LinkedIn\"\"\",
    aspect_ratio="16:9",
    model="gemini-3-pro-image-preview"
)
```

## Step 3: Casual Weekend Scene
```python
weekend_scene = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REF_PATH,  # SAME reference!
    mode="edit",
    prompt=\"\"\"PRESERVE EXACTLY from reference image:
    - ALL facial features - must match perfectly
    - Hair style and color
    - Skin tone and freckles
    - Physical appearance

    CHANGE ONLY:
    - Setting to cozy coffee shop
    - Outfit to casual weekend wear (cream sweater, jeans)
    - Holding a latte in ceramic mug
    - Expression: relaxed, candid smile
    - Background: cafe atmosphere, soft bokeh

    Natural lighting, warm atmosphere
    Square 1:1 format for Instagram\"\"\",
    aspect_ratio="1:1",
    model="gemini-3-pro-image-preview"
)
```

## Step 4: Outdoor Activity Scene
```python
outdoor_scene = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REF_PATH,  # SAME reference again!
    mode="edit",
    prompt=\"\"\"PRESERVE EXACTLY from reference image:
    - Facial features - EXACT match required
    - Hair color and style
    - All physical characteristics

    CHANGE ONLY:
    - Setting to mountain hiking trail
    - Outfit to outdoor hiking gear (breathable jacket, backpack)
    - Natural outdoor environment
    - Expression: energized, adventurous
    - Golden hour sunlight

    Outdoor photography style
    9:16 vertical for Stories\"\"\",
    aspect_ratio="9:16",
    model="gemini-3-pro-image-preview"
)
```

## Pro Tips for 95%+ Consistency

1. **Use Gemini 3 Pro Image** - 95%+ consistency vs 70% with 2.5 Flash
2. **One reference, multiple edits** - Don't regenerate character
3. **Be extremely specific** in PRESERVE section
4. **Save the base reference** - Reuse it for all variations
5. **Edit mode always** - Never regenerate from text alone
6. **Include physical details** - Hair, eyes, face shape, skin tone
7. **Test with one variation first** - Verify consistency before batch
""",
            "grounding_infographics": """
# Google Search Grounding Examples

All examples use Gemini 3 Pro Image with `use_grounding=True` for real-time data.

## Weather Forecast (9:16 Mobile)
```python
weather_forecast = mcp__nanobanana__generate_image(
    prompt=\"\"\"5-day weather forecast infographic for Seattle:

    CONTENT (search Google for current data):
    - Next 5 days with dates
    - High/low temperatures for each day
    - Weather conditions (sunny, rainy, cloudy) with icons
    - What to wear recommendations
    - Weekend activity suggestions

    DESIGN:
    - Clean, modern mobile interface
    - Card-based layout, one card per day
    - Weather-appropriate color scheme
    - Large readable text
    - Professional weather app aesthetic

    9:16 vertical mobile format\"\"\",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="9:16"
)
```

## Stock Market Dashboard (16:9)
```python
stock_dashboard = mcp__nanobanana__generate_image(
    prompt=\"\"\"Real-time stock market dashboard:

    STOCKS (get current prices from Google):
    - Apple (AAPL)
    - Microsoft (MSFT)
    - Google (GOOGL)
    - Amazon (AMZN)
    - Tesla (TSLA)
    - NVIDIA (NVDA)

    DISPLAY FOR EACH:
    - Current price
    - Today's change ($  and %)
    - 7-day trend indicator (↑↓)
    - Small sparkline chart

    DESIGN:
    - Dark theme (#1a1a1a background)
    - Green for gains, red for losses
    - Grid layout, 2×3 cards
    - Professional financial interface
    - Bloomberg/Yahoo Finance style

    16:9 landscape dashboard\"\"\",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="16:9",
    resolution="2K"
)
```

## Sports Scores (1:1 Square)
```python
sports_scores = mcp__nanobanana__generate_image(
    prompt=\"\"\"Weekend NFL scores infographic:

    CONTENT (search for current data):
    - Yesterday's game results (top 5 games)
    - Final scores with team logos
    - Highlight any upsets or close games
    - This weekend's upcoming matchups (top 3)
    - Game times in Eastern Time

    DESIGN:
    - Official NFL color scheme
    - Team logos and colors
    - Bold, sports graphic style
    - Easy to scan at a glance
    - ESPN-style sports graphics

    Square 1:1 format for social media\"\"\",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="1:1"
)
```

## Tech News Headlines (21:9 Banner)
```python
tech_news = mcp__nanobanana__generate_image(
    prompt=\"\"\"Today's technology news headlines:

    CONTENT (search for current news):
    - Top 5 tech stories from today
    - Brief summary for each (1-2 sentences)
    - Source publications
    - Publication times (hours ago)

    DESIGN:
    - Modern news interface
    - Clean typography hierarchy
    - Subtle divider lines between stories
    - Tech industry color palette (blues, grays)
    - Professional news layout
    - TechCrunch/Verge aesthetic

    21:9 ultra-wide banner\"\"\",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="21:9"
)
```

## Cryptocurrency Prices (4:5 Portrait)
```python
crypto_dashboard = mcp__nanobanana__generate_image(
    prompt=\"\"\"Real-time cryptocurrency dashboard:

    CRYPTOCURRENCIES (get current prices):
    - Bitcoin (BTC)
    - Ethereum (ETH)
    - Binance Coin (BNB)
    - Cardano (ADA)
    - Solana (SOL)

    DISPLAY FOR EACH:
    - Current price in USD
    - 24-hour change percentage
    - Market cap
    - Trend indicator

    DESIGN:
    - Dark crypto theme
    - Gradient backgrounds (purple to blue)
    - Modern fintech aesthetic
    - Clean data visualization
    - Coinbase/Binance style

    4:5 portrait for Instagram\"\"\",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="4:5"
)
```

## Currency Exchange Rates (1:1)
```python
currency_rates = mcp__nanobanana__generate_image(
    prompt=\"\"\"Current currency exchange rates:

    BASE CURRENCY: US Dollar (USD) converting to:
    - Euro (EUR)
    - British Pound (GBP)
    - Japanese Yen (JPY)
    - Canadian Dollar (CAD)
    - Australian Dollar (AUD)
    - Swiss Franc (CHF)

    DISPLAY:
    - Current exchange rate
    - Yesterday's rate for comparison
    - Trend (up/down/stable)
    - Currency symbols

    DESIGN:
    - Clean financial design
    - Easy-to-read numbers
    - Professional banking aesthetic
    - Subtle currency flag icons
    - Grid layout

    Square 1:1 format\"\"\",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="1:1"
)
```

## Important Notes

⚠️ **All grounding examples require:**
- `use_grounding=True`
- `model="gemini-3-pro-image-preview"` (2.5 Flash doesn't support grounding)
- Returns both text + image (cannot suppress text output)
- Adds ~2-3 seconds to generation time
- Model searches Google before generating
""",
            "high_resolution": """
# High-Resolution & Print Examples

## Magazine Cover (2:3 Portrait, 4K)
```python
magazine_cover = mcp__nanobanana__generate_image(
    prompt=\"\"\"High-quality magazine cover photography:

    SUBJECT: Fashion model, professional pose
    COMPOSITION: Centered portrait, leave top 1/3 for magazine title
    LIGHTING: Studio lighting, dramatic but flattering
    QUALITY: Editorial, print-ready
    STYLE: High-fashion, sophisticated

    Leave clear space at top for magazine logo
    Leave edges clear for bleed
    2:3 portrait format for print
    Maximum quality for professional printing\"\"\",
    aspect_ratio="2:3",
    resolution="4K",  # High-res for print
    model="gemini-3-pro-image-preview"
)
```

## Trade Show Poster (3:2, 4K)
```python
trade_show_poster = mcp__nanobanana__generate_image(
    prompt=\"\"\"Large format trade show poster:

    PRODUCT: Enterprise software visualization
    COMPOSITION: Bold, visible from 20 feet away
    ELEMENTS: Large product screenshot, clear headline space
    COLORS: Brand colors (navy and cyan)
    STYLE: Professional, corporate, impactful

    Design for 36×24 inch print
    High visibility from distance
    Professional trade show aesthetic
    3:2 landscape format, 4K resolution\"\"\",
    aspect_ratio="3:2",
    resolution="4K",
    model="gemini-3-pro-image-preview"
)
```

## Art Print (3:2, 4K)
```python
art_print = mcp__nanobanana__generate_image(
    prompt=\"\"\"Fine art print for gallery:

    SUBJECT: Landscape photography, mountain vista at sunset
    COMPOSITION: Rule of thirds, dramatic sky
    LIGHTING: Golden hour, warm tones
    QUALITY: Museum-grade, maximum detail
    STYLE: Fine art landscape photography

    Print specifications:
    - 24×16 inch final size
    - Maximum resolution and detail
    - Rich color depth
    - Sharp throughout

    3:2 professional photo format
    4K resolution for large print\"\"\",
    aspect_ratio="3:2",
    resolution="4K",
    model="gemini-3-pro-image-preview"
)
```

## Product Catalog Page (4:3, 4K)
```python
catalog_page = mcp__nanobanana__generate_image(
    prompt=\"\"\"High-resolution product catalog photography:

    PRODUCTS: Luxury watch collection (3 watches)
    LAYOUT: Professional catalog layout
    BACKGROUND: White to light gray gradient
    LIGHTING: Even, shows detail and craftsmanship
    QUALITY: Print-ready, commercial grade

    Each watch clearly visible
    Consistent lighting across all products
    Suitable for offset printing
    4:3 format, 4K resolution\"\"\",
    aspect_ratio="4:3",
    resolution="4K",
    model="gemini-3-pro-image-preview"
)
```

## Billboard Design (21:9, 4K)
```python
billboard = mcp__nanobanana__generate_image(
    prompt=\"\"\"Billboard advertisement design:

    SUBJECT: Car advertisement, luxury sedan
    COMPOSITION: Wide landscape, car on scenic road
    VISIBILITY: High contrast, visible from highway
    BRANDING: Leave space for logo and tagline
    QUALITY: Large format print quality

    Design specifications:
    - Visible at 100 feet distance
    - Bold, impactful composition
    - High contrast colors
    - Minimal text (added separately)

    21:9 ultra-wide, 4K resolution\"\"\",
    aspect_ratio="21:9",
    resolution="4K",
    model="gemini-3-pro-image-preview"
)
```

## Print Quality Notes

### When to Use 4K
✅ Large format printing (posters, billboards)
✅ Magazine covers and editorial
✅ Fine art prints
✅ Trade show displays
✅ Product catalogs for print
✅ Any physical print over 11×17 inches

### When 2K is Sufficient
✅ Digital displays
✅ Web and social media
✅ Email marketing
✅ Presentation slides
✅ Small format prints (8×10 inches or less)

### Cost Comparison
- **2K:** $0.134 per image (Gemini 3 Pro)
- **4K:** $0.24 per image (Gemini 3 Pro)

**Recommendation:** Use 4K only for professional print work where quality justifies 79% higher cost.
""",
            "specialized_tools": """
# Specialized Tools Examples

## Generate UI Icon
```python
# Create a 3D robot icon for a mobile app
mcp__nanobanana__generate_icon(
    prompt="friendly robotic helper with big eyes",
    style="3d",
    shape="squircle",
    size="512"
)
```

## Generate Seamless Pattern
```python
# Create a tropical background pattern
mcp__nanobanana__generate_pattern(
    prompt="monsteria leaves and parrots",
    style="watercolor",
    density="medium"
)
```

## Generate Technical Diagram
```python
# Create a system architecture diagram
mcp__nanobanana__generate_diagram(
    prompt="microservices architecture with Kafka and Redis",
    type="architecture",
    theme="professional"
)
```

## Restore Old Photo
```python
# Fix an old family photo
mcp__nanobanana__restore_image(
    image_path="old_family_photo.jpg",
    instruction="remove yellowing and fix the tear in the corner"
)
```

## Generate Visual Story
```python
# Create a 4-panel comic of a cat learning to fly
mcp__nanobanana__generate_story(
    prompt="a clumsy ginger cat trying to fly with cardboard wings",
    steps=4,
    style="pixar"
)
```
""",
            "quick_reference": """
# Quick Reference - Most Common Patterns

## Basic Generation
```python
mcp__nanobanana__generate_image(
    prompt="Your detailed description..."
)
```

## With Aspect Ratio
```python
mcp__nanobanana__generate_image(
    prompt="Professional banner, 16:9 widescreen landscape...",
    aspect_ratio="16:9"
)
```

## Edit Existing Image
```python
mcp__nanobanana__generate_image(
    input_image_path_1="./output/photo.png",
    mode="edit",
    prompt="PRESERVE: everything. CHANGE: background to beach"
)
```

## Character Consistency
```python
# Step 1: Create reference
base = mcp__nanobanana__generate_image(
    prompt="Detailed character description..."
)

# Step 2: Reuse for variations
variation = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="PRESERVE EXACTLY: facial features. CHANGE: outfit"
)
```

## Two-Step Text
```python
# Step 1: Base without text
base = mcp__nanobanana__generate_image(
    prompt="Banner design, space for text at top, 16:9"
)

# Step 2: Add text
final = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="Add text 'WELCOME'. PRESERVE: background"
)
```

## Google Search Grounding
```python
mcp__nanobanana__generate_image(
    prompt="Current weather forecast for next 5 days in Seattle...",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="16:9"
)
```

## High Resolution (4K)
```python
mcp__nanobanana__generate_image(
    prompt="High-quality product photo for print catalog...",
    resolution="4K",
    aspect_ratio="3:2"
)
```

## Platform Quick Guide

| Platform | Aspect Ratio |
|----------|--------------|
| Instagram Feed | `1:1` or `4:5` |
| Instagram Stories | `9:16` |
| LinkedIn Post | `16:9` |
| LinkedIn Cover | `21:9` |
| Email Banner | `21:9` |
| Pinterest Pin | `2:3` |
| YouTube Thumbnail | `16:9` |
| Professional Headshot | `2:3` |
| Product Photo | `1:1` |

## Model Selection

**Use Gemini 3 Pro (default) for:**
- Production/final assets
- Character consistency
- Professional work
- Complex hand gestures

**Use Gemini 2.5 Flash for:**
- Rapid testing
- Simple subjects
- Budget-conscious drafts

```python
# Override to Flash
mcp__nanobanana__generate_image(
    prompt="Quick test layout...",
    model="gemini-2.5-flash-image"
)
```

## Best Practices

1. Always specify aspect ratio
2. Use reference images for characters
3. Two-step workflow for text
4. Detailed prompts = better results
5. Use "PRESERVE EXACTLY:" for edits
6. Include quality keywords
7. Match model to task complexity
8. Break complex into steps

## Common Issues & Fixes

| Issue | Fix |
|-------|-----|
| Wrong aspect ratio | Regenerate with explicit `aspect_ratio` |
| Character looks different | Use reference image + edit mode |
| Text distorted | Two-step workflow (base → text) |
| Hand gesture wrong | Use Gemini 3 Pro + detailed description |
| Not high-res enough | Set `resolution="4K"` |
"""
        }

        if category not in examples:
            return ToolResult(
                content=[TextContent(type="text", text=f"❌ Category '{category}' not found")]
            )

        logger.info(f"Getting examples for category: {category}")

        return ToolResult(
            content=[TextContent(type="text", text=examples[category])]
        )

    @server.tool(
        annotations={
            "title": "Get best practices guide",
            "description": "Get best practices and tips for specific scenarios (prompting, quality, platform optimization, troubleshooting)",
            "readOnlyHint": True,
        }
    )
    def get_best_practices(
        topic: Literal[
            "prompting",
            "quality",
            "platform_optimization",
            "troubleshooting",
            "model_selection",
            "cost_optimization"
        ],
        ctx: Context = None,
    ) -> ToolResult:
        """
        Get best practices and tips for specific scenarios.

        Args:
            topic: Which best practices to retrieve
                - prompting: How to write effective prompts
                - quality: Maximizing output quality
                - platform_optimization: Platform-specific tips
                - troubleshooting: Common problems and solutions
                - model_selection: Choosing between Gemini 3 Pro and 2.5 Flash
                - cost_optimization: Getting best results for budget
        """
        logger = logging.getLogger(__name__)

        practices = {
            "prompting": """
# Prompting Best Practices

## Structure Your Prompts

Use this template for best results:

```
SUBJECT: [What/who is the main focus]

PHYSICAL ATTRIBUTES: [Specific details about appearance]

COMPOSITION: [Framing, positioning, angle]

ENVIRONMENT: [Setting, background, context]

LIGHTING: [Light sources, direction, quality]

STYLE: [Art style, quality level, aesthetic]

CONSTRAINTS: [What to avoid, must-have elements]

FORMAT HINT: [Aspect ratio suggestion]
```

## Example: Detailed Prompt

```python
prompt = \"\"\"Professional corporate headshot:

SUBJECT: Woman executive in early 40s

PHYSICAL ATTRIBUTES:
- Shoulder-length dark brown hair, professional styling
- Confident, warm expression
- Brown eyes, genuine smile
- Professional makeup, natural look

COMPOSITION:
- Upper body shot, centered
- Facing camera at slight angle
- Professional stance, arms crossed
- Rule of thirds positioning

ENVIRONMENT:
- Modern office background, soft bokeh blur
- Subtle office elements (desk, bookshelf) in background
- Neutral color palette

LIGHTING:
- Soft window light from camera left
- 45-degree angle, flattering facial contours
- Subtle fill light from right
- Golden hour color temperature

STYLE:
- Professional corporate photography
- LinkedIn-quality
- Photorealistic, 8K quality
- Sharp focus, detailed textures

CONSTRAINTS:
- No harsh shadows
- No distracting backgrounds
- Professional and approachable
- Avoid overly formal or stiff pose

2:3 portrait format for professional headshots
\"\"\"
```

## Quality Keywords

Include these for high-quality output:
- "photorealistic"
- "8K quality" / "ultra high-resolution"
- "professional photography"
- "sharp focus"
- "detailed textures"
- "studio lighting" / "natural lighting"
- "cinematic"
- "commercial grade"
- "award-winning"

## Be Specific About:

### Colors
❌ "Nice colors"
✅ "Navy blue (#001F3F), cyan (#00D9FF), white"

### Lighting
❌ "Good lighting"
✅ "Soft window light from left at 45-degree angle, subtle fill light from right"

### Composition
❌ "Nice framing"
✅ "Rule of thirds, subject in left third, open negative space on right"

### Style
❌ "Professional"
✅ "Corporate photography style, LinkedIn-quality, business formal aesthetic"

## PRESERVE/CHANGE Pattern (Edits)

For edits, always use this structure:

```python
prompt = \"\"\"PRESERVE EXACTLY:
- Facial features (eyes, nose, mouth, face shape)
- Hair style and color
- Skin tone
- Body proportions
- Lighting quality

CHANGE ONLY:
- Background to modern office
- Outfit to red blouse
- Expression to confident smile

Maintain photorealistic quality and natural appearance
\"\"\"
```

## Aspect Ratio Hints

Include aspect ratio hints in the prompt text:

```python
# For square
prompt = "Product photography, square composition, centered..."

# For landscape
prompt = "Panoramic vista, 16:9 widescreen landscape..."

# For portrait
prompt = "Professional headshot, vertical portrait orientation..."
```

## Common Mistakes

❌ **Vague descriptions:**
"A nice photo of a person"

✅ **Specific descriptions:**
"Professional corporate headshot of woman in mid-30s, navy suit, warm smile, soft studio lighting, 2:3 portrait format"

❌ **Missing constraints:**
"Change the background"

✅ **Clear constraints:**
"PRESERVE: facial features, clothing, pose. CHANGE: background only to beach scene"

❌ **No quality indicators:**
"Photo of product"

✅ **Quality specified:**
"Professional commercial product photography, 8K quality, studio lighting, sharp focus"

## Advanced Techniques

### Negative Prompts
Specify what to avoid:

```python
negative_prompt="blurry, distorted, low quality, watermark, text, logo, bad anatomy, extra limbs"
```

### System Instructions
Set overall tone:

```python
system_instruction="Maintain photorealistic quality with professional corporate aesthetic throughout"
```

### Micro-Constraints
Fine-grained control:

```python
"CONSTRAINTS: Keep exact eye color (hazel), maintain facial expression (slight smile),
 preserve hand position, do not alter jewelry, maintain original image resolution"
```

## Result
Clear, detailed prompts = consistent, high-quality results.
""",
            "quality": """
# Quality Optimization Best Practices

## Model Selection for Quality

### Use Gemini 3 Pro Image for:
✅ Production/final assets
✅ Client deliverables
✅ Professional work
✅ Character consistency (95%+ vs 70%)
✅ Complex hand gestures
✅ When quality matters more than speed

### Use Gemini 2.5 Flash for:
⚡ Rapid testing/iteration
⚡ Draft versions
⚡ Simple subjects
⚡ Budget-conscious projects
⚡ Concept exploration

## Resolution Selection

### 2K (Default) - $0.134 per image
- **Dimensions:** 1024-1584px (varies by aspect ratio)
- **Best for:** Digital displays, web, social media
- **Quality:** Professional, production-ready
- **When to use:** 90% of use cases

### 4K (Optional) - $0.24 per image
- **Dimensions:** 2048-3168px (varies by aspect ratio)
- **Best for:** Print materials, large displays, maximum detail
- **Quality:** Maximum quality, print-ready
- **When to use:** Large format prints, billboards, magazine covers

**Cost comparison:** 4K is 79% more expensive - only use when necessary.

## Quality-Boosting Techniques

### 1. Include Quality Keywords
```python
prompt = \"\"\"Professional product photography:
[your prompt...]

Ultra high-resolution
8K quality
Professional commercial photography
Sharp focus throughout
Detailed textures
Professional studio lighting
Award-winning photography
Photorealistic rendering
\"\"\"
```

### 2. Specify Lighting Precisely
```python
# Instead of "good lighting":
prompt = \"\"\"LIGHTING:
- Key light: soft window light from 45-degree left
- Fill light: subtle bounce from right at 25% intensity
- Rim light: behind subject, creating edge separation
- Color temperature: 5500K (golden hour warmth)
- No harsh shadows or hot spots
\"\"\"
```

### 3. Use Reference Images
```python
# Reference images dramatically improve consistency
result = mcp__nanobanana__generate_image(
    input_image_path_1="./high_quality_reference.png",
    mode="edit",
    prompt="PRESERVE: quality, style, lighting. CHANGE: [specific edit]"
)
```

### 4. Two-Step Workflow for Text
```python
# Step 1: Generate high-quality base
base = mcp__nanobanana__generate_image(
    prompt="[detailed prompt for base image]",
    resolution="2K"
)

# Step 2: Add text in edit mode (better text quality)
final = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="Add text '[TEXT]'. PRESERVE: image quality"
)
```

### 5. Iterative Refinement
```python
# Don't try to get everything perfect in one shot
# Generate base, then refine iteratively

# Iteration 1: Get composition right
base = mcp__nanobanana__generate_image(...)

# Iteration 2: Refine lighting
refined_lighting = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="Adjust lighting to softer, more flattering. PRESERVE: composition"
)

# Iteration 3: Final polish
final = mcp__nanobanana__generate_image(
    input_image_path_1=refined_lighting,
    mode="edit",
    prompt="Enhance color saturation by 10%, increase sharpness. PRESERVE: all else"
)
```

## Quality Checklist

Before finalizing, check:

✅ **Sharpness:** Is the subject in focus?
✅ **Lighting:** Are there harsh shadows or hot spots?
✅ **Colors:** Do colors look natural/accurate?
✅ **Composition:** Is framing optimal?
✅ **Details:** Are textures and details visible?
✅ **Consistency:** Does it match your brand/style?
✅ **Resolution:** Is it suitable for intended use?
✅ **Artifacts:** Any distortions or anomalies?

## Quality Red Flags

Watch for these issues:

⚠️ **Blurry or soft focus** - Regenerate with "sharp focus, detailed" emphasis
⚠️ **Harsh shadows** - Edit with "soften lighting" instruction
⚠️ **Distorted hands/anatomy** - Use Gemini 3 Pro + detailed description
⚠️ **Unnatural colors** - Specify exact hex codes or color descriptions
⚠️ **Low detail** - Try 4K resolution if print quality needed
⚠️ **Text illegible** - Use two-step text workflow

## Advanced Quality Techniques

### Camera Settings Simulation
```python
prompt = \"\"\"Camera settings:
- Lens: 85mm f/1.8 portrait lens
- Aperture: f/2.8 (shallow depth of field)
- ISO: 400 (clean, minimal noise)
- Shutter: 1/200s (frozen motion)
- Bokeh: creamy, smooth background blur
\"\"\"
```

### Professional Lighting Setups
```python
# Three-point lighting
prompt = \"\"\"Professional three-point lighting setup:
- Key: 45° left, 1000W softbox, main subject illumination
- Fill: 45° right, 500W, reduces shadows
- Back: Behind subject, 300W, edge separation from background
All lights diffused, no hard shadows
\"\"\"
```

### Style References
```python
# Reference professional photographers/styles
prompt = \"\"\"Photography style: reminiscent of Annie Leibovitz portraits -
dramatic yet intimate, editorial quality, masterful use of natural light,
rich color palette, magazine cover worthy
\"\"\"
```

## Result
Professional-grade, production-ready images with maximum quality.
""",
            "platform_optimization": """
# Platform Optimization Best Practices

## Instagram

### Feed Posts (1:1 or 4:5)
```python
instagram_feed = mcp__nanobanana__generate_image(
    prompt=\"\"\"Instagram-optimized feed post:

    COMPOSITION: Bold, eye-catching, centered focal point
    COLORS: Vibrant, saturated (Instagram aesthetic)
    SUBJECT: Clear, recognizable even at small thumbnail size
    TEXT: Large, readable on mobile (if any)
    STYLE: Social media friendly, scroll-stopping

    Square 1:1 format (or 4:5 for more vertical space)
    Mobile-optimized, thumb-friendly\"\"\",
    aspect_ratio="1:1"  # or "4:5" for portrait
)
```

**Best practices:**
- ✅ High contrast for visibility in feed
- ✅ Center key elements (safe for profile pic crop)
- ✅ Test at thumbnail size (125×125px)
- ✅ Consistent visual style/filters
- ❌ Avoid tiny text (illegible on mobile)
- ❌ Avoid important content at edges

### Stories (9:16)
```python
instagram_story = mcp__nanobanana__generate_image(
    prompt=\"\"\"Instagram Story full-screen vertical:

    COMPOSITION: Vertical mobile format, full impact
    SAFE ZONES: Leave top 250px for profile pic/timestamp
                Leave bottom 300px for interactive elements
    COLORS: Bold, attention-grabbing
    TEXT AREA: Center band, easily readable
    STYLE: Dynamic, engaging, swipe-worthy

    9:16 vertical mobile format
    Full-screen mobile experience\"\"\",
    aspect_ratio="9:16"
)
```

**Best practices:**
- ✅ Design for vertical mobile viewing
- ✅ Account for UI elements (profile pic, swipe-up)
- ✅ Use center "safe zone" for important content
- ✅ Bold, simple, easy to consume in 15 seconds
- ❌ Don't put text too close to edges
- ❌ Avoid horizontal orientation

## LinkedIn

### Feed Posts (16:9)
```python
linkedin_post = mcp__nanobanana__generate_image(
    prompt=\"\"\"Professional LinkedIn feed post:

    COMPOSITION: Clean, professional, business-appropriate
    COLORS: Corporate palette (blues, grays, subtle accents)
    SUBJECT: Professional context (office, data viz, business scenes)
    STYLE: Polished, credible, authoritative
    TONE: Professional but not stuffy

    16:9 landscape format
    Business professional aesthetic\"\"\",
    aspect_ratio="16:9"
)
```

**Best practices:**
- ✅ Professional aesthetic (avoid overly casual)
- ✅ Clear value proposition/message
- ✅ Data visualization works well
- ✅ High quality, polished appearance
- ❌ Avoid memes or overly playful content
- ❌ Avoid poor quality or amateur-looking images

### Cover Banners (21:9)
```python
linkedin_cover = mcp__nanobanana__generate_image(
    prompt=\"\"\"LinkedIn profile cover banner:

    COMPOSITION: Ultra-wide, leave left clear for profile photo overlap
    BRANDING: Subtle company colors, professional identity
    SUBJECT: Industry-relevant imagery or abstract professional design
    STYLE: Polished, executive, premium
    MESSAGE: Clear professional positioning

    21:9 ultra-wide landscape
    Profile photo overlap on left side\"\"\",
    aspect_ratio="21:9"
)
```

**Best practices:**
- ✅ Leave left side clear (profile pic overlaps)
- ✅ Subtle branding, not overwhelming
- ✅ Professional quality, premium feel
- ✅ Represents your industry/expertise
- ❌ Don't obstruct left 400px (profile photo area)
- ❌ Avoid cluttered or busy designs

## Facebook

### Feed Posts (16:9)
```python
facebook_post = mcp__nanobanana__generate_image(
    prompt=\"\"\"Facebook feed post image:

    COMPOSITION: Broad appeal, clear focal point
    COLORS: Eye-catching but not overwhelming
    SUBJECT: Relatable, shareable content
    STYLE: Approachable, friendly, engaging
    CONTEXT: Works for both personal and business pages

    16:9 landscape format
    Broad demographic appeal\"\"\",
    aspect_ratio="16:9"
)
```

**Best practices:**
- ✅ Broader audience appeal than Instagram
- ✅ Clear, easy-to-understand message
- ✅ Works across age groups
- ✅ Shareable content
- ❌ Avoid niche references
- ❌ Avoid overly professional/corporate tone

## Email Marketing

### Header Banners (21:9)
```python
email_banner = mcp__nanobanana__generate_image(
    prompt=\"\"\"Email marketing header banner:

    COMPOSITION: Left or right aligned content, asymmetrical
    SPACE: Clear area for text overlay/CTA
    COLORS: Brand-aligned, email-safe colors
    STYLE: Professional but engaging
    LOAD TIME: Optimized file size

    21:9 ultra-wide banner
    Email header format\"\"\",
    aspect_ratio="21:9",
    resolution="2K"  # Sufficient for email
)
```

**Best practices:**
- ✅ Asymmetrical layout (text on one side, visual on other)
- ✅ Consider text overlay space
- ✅ Optimized file size (<200KB ideally)
- ✅ Brand-consistent colors
- ❌ Avoid center-heavy composition
- ❌ Avoid very large file sizes

## Pinterest

### Standard Pins (2:3)
```python
pinterest_pin = mcp__nanobanana__generate_image(
    prompt=\"\"\"Pinterest pin optimized:

    COMPOSITION: Tall format, clear headline space at top
    HIERARCHY: Title → Visual → Description/CTA
    COLORS: Eye-catching, pin-stopping
    TEXT: Large, readable even in feed
    STYLE: Inspirational, aspirational, save-worthy

    2:3 tall portrait format
    Pinterest discovery feed optimized\"\"\",
    aspect_ratio="2:3"
)
```

**Best practices:**
- ✅ Tall format maximizes feed visibility
- ✅ Clear headline space at top
- ✅ Aspirational/inspirational content
- ✅ Text overlay works well
- ✅ Vertical visual hierarchy
- ❌ Avoid square or landscape (less visible)
- ❌ Avoid tiny text

## YouTube

### Thumbnails (16:9)
```python
youtube_thumbnail = mcp__nanobanana__generate_image(
    prompt=\"\"\"YouTube video thumbnail:

    COMPOSITION: Bold, high contrast, attention-grabbing
    TEXT: Large, readable at small size
    COLORS: Vibrant, stands out in suggested videos
    SUBJECT: Clear representation of video content
    STYLE: YouTube aesthetic (dynamic, engaging)

    16:9 standard video format
    Click-worthy thumbnail\"\"\",
    aspect_ratio="16:9",
    resolution="2K"  # HD quality for player
)
```

**Best practices:**
- ✅ High contrast, bold colors
- ✅ Large text (readable at 320×180px)
- ✅ Clear focal point/face
- ✅ Stands out in suggested videos sidebar
- ✅ Accurately represents content
- ❌ Avoid clickbait/misleading
- ❌ Avoid small or detailed text

## Cross-Platform Strategy

### Approach 1: Hero + Adapt
```python
# Generate hero at 16:9
hero = mcp__nanobanana__generate_image(
    prompt="Professional image...",
    aspect_ratio="16:9"
)

# Adapt to other platforms
instagram = adapt_to_platform(hero, "1:1")
stories = adapt_to_platform(hero, "9:16")
linkedin = hero  # Already 16:9
```

### Approach 2: Platform-Native
```python
# Generate each format with platform-optimized composition
instagram = generate_for_instagram()
linkedin = generate_for_linkedin()
pinterest = generate_for_pinterest()
```

## Platform-Specific Dimensions

| Platform | Aspect Ratio | Actual Dimensions |
|----------|--------------|-------------------|
| Instagram Feed | 1:1 | 1024×1024 |
| Instagram Feed Portrait | 4:5 | 896×1152 |
| Instagram Stories | 9:16 | 768×1344 |
| LinkedIn Feed | 16:9 | 1344×768 |
| LinkedIn Cover | 21:9 | 1536×672 |
| Facebook Feed | 16:9 | 1344×768 |
| Email Banner | 21:9 | 1536×672 |
| Pinterest Pin | 2:3 | 832×1248 |
| YouTube Thumbnail | 16:9 | 1344×768 |

## Result
Platform-optimized assets that maximize engagement and visibility.
""",
            "troubleshooting": """
# Troubleshooting Guide

## Common Issues & Solutions

### Issue: Wrong Aspect Ratio

**Problem:** Generated image has wrong dimensions for intended platform

**Solutions:**
```python
# Solution 1: Regenerate with explicit aspect_ratio
correct = mcp__nanobanana__generate_image(
    prompt="[same prompt] + 16:9 widescreen landscape format",
    aspect_ratio="16:9"  # EXPLICIT
)

# Solution 2: Include aspect hint in prompt
correct = mcp__nanobanana__generate_image(
    prompt="Professional banner, 16:9 widescreen landscape format...",
    aspect_ratio="16:9"
)

# Solution 3: Adapt existing image
adapted = mcp__nanobanana__generate_image(
    input_image_path_1=wrong_ratio_image,
    mode="edit",
    prompt="PRESERVE: all elements. CHANGE: Reframe for 16:9 landscape",
    aspect_ratio="16:9"
)
```

### Issue: Character Looks Different

**Problem:** Character inconsistency across multiple images

**Solutions:**
```python
# ❌ WRONG: Regenerating from text descriptions
bad_variation = mcp__nanobanana__generate_image(
    prompt="Same person from before, now in office..."  # Will look different!
)

# ✅ CORRECT: Use reference image + edit mode
CHARACTER_REF = "./references/character_base.png"

good_variation = mcp__nanobanana__generate_image(
    input_image_path_1=CHARACTER_REF,
    mode="edit",
    prompt=\"\"\"PRESERVE EXACTLY:
    - ALL facial features from reference image
    - Hair style and color
    - Eyes, nose, mouth, face shape
    - Skin tone and characteristics

    CHANGE ONLY:
    - Setting to modern office
    - Outfit to business suit
    \"\"\",
    model="gemini-3-pro-image-preview"  # 95%+ consistency
)
```

**Prevention:**
1. Create ONE high-quality character reference
2. Save it permanently
3. Always use that reference for variations
4. Use Gemini 3 Pro Image (not 2.5 Flash)
5. Be explicit about what to preserve

### Issue: Text is Distorted/Illegible

**Problem:** Text in image is blurry, distorted, or misspelled

**Solutions:**
```python
# ❌ WRONG: Text in initial generation
bad_text = mcp__nanobanana__generate_image(
    prompt="Banner with 'SALE 50% OFF' text..."  # Text often poor quality
)

# ✅ CORRECT: Two-step workflow
# Step 1: Generate base WITHOUT text
base = mcp__nanobanana__generate_image(
    prompt="Banner design, open space at top for text overlay, 16:9"
)

# Step 2: Add text in edit mode
good_text = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt=\"\"\"Add text 'SALE 50% OFF' to the banner:
    - Font: Bold sans-serif (Helvetica/Arial style)
    - Size: Large, prominent
    - Position: Centered at top
    - Color: White with subtle drop shadow

    PRESERVE: Entire background and all existing design elements
    CHANGE ONLY: Add the text overlay as specified
    \"\"\"
)
```

### Issue: Hand Gestures Wrong

**Problem:** Complex hand poses (Vulcan salute, peace sign, etc.) are anatomically incorrect

**Solutions:**
```python
# ❌ WRONG: Using Gemini 2.5 Flash
bad_hands = mcp__nanobanana__generate_image(
    prompt="Person making Vulcan salute...",
    model="gemini-2.5-flash-image"  # Limited hand accuracy
)

# ✅ CORRECT: Gemini 3 Pro + detailed description
good_hands = mcp__nanobanana__generate_image(
    prompt=\"\"\"Person with right hand raised in Vulcan salute gesture:

    HAND ANATOMY (be EXTREMELY specific):
    - Palm facing forward (toward camera)
    - Index finger and middle finger together, extended straight
    - Ring finger and pinky finger together, extended straight
    - WIDE V-split between middle and ring fingers
    - Thumb extended outward at 90° from palm
    - All fingers straight, not curved
    - Hand at head level

    Reference: Star Trek Vulcan salute 🖖
    Ensure anatomically correct, all 5 fingers clearly visible
    \"\"\",
    model="gemini-3-pro-image-preview"  # REQUIRED for complex hands
)
```

**Key:** Use Gemini 3 Pro + extremely detailed anatomical description

### Issue: Background Too Busy

**Problem:** Background distracts from subject

**Solutions:**
```python
# Solution 1: Add to prompt
clean_bg = mcp__nanobanana__generate_image(
    prompt="[subject]... soft focus background, bokeh effect, minimal distraction, subject emphasis"
)

# Solution 2: Edit existing image
fixed_bg = mcp__nanobanana__generate_image(
    input_image_path_1=busy_background_image,
    mode="edit",
    prompt="Blur background to soft bokeh, increase subject emphasis. PRESERVE: subject sharp and clear"
)
```

### Issue: Colors Don't Match Brand

**Problem:** Generated colors don't match brand guidelines

**Solutions:**
```python
# Solution 1: Use hex codes in prompt
exact_colors = mcp__nanobanana__generate_image(
    prompt=\"\"\"[description]...

    COLOR PALETTE (exact):
    - Primary: Navy blue (#001F3F)
    - Secondary: Cyan (#00D9FF)
    - Accent: Coral (#FF6B6B)
    - Background: White (#FFFFFF)
    \"\"\"
)

# Solution 2: Color correction edit
color_fixed = mcp__nanobanana__generate_image(
    input_image_path_1=wrong_colors,
    mode="edit",
    prompt="Adjust colors to match: navy blue #001F3F, cyan #00D9FF. PRESERVE: composition"
)
```

### Issue: Not High Resolution Enough

**Problem:** Image quality insufficient for print/large format

**Solutions:**
```python
# Solution 1: Use 4K resolution
high_res = mcp__nanobanana__generate_image(
    prompt="[detailed prompt for print quality]...",
    resolution="4K",
    aspect_ratio="3:2"
)

# Solution 2: Regenerate with quality keywords
high_quality = mcp__nanobanana__generate_image(
    prompt=\"\"\"[your prompt]...

    Ultra high-resolution
    8K quality
    Maximum detail
    Print-ready quality
    Sharp focus throughout
    Professional commercial grade
    \"\"\"
)
```

### Issue: Image Too Dark/Light

**Problem:** Exposure or lighting is off

**Solutions:**
```python
# Solution 1: Specific lighting instructions
proper_lighting = mcp__nanobanana__generate_image(
    prompt="[subject]... well-lit, proper exposure, balanced lighting, no harsh shadows"
)

# Solution 2: Edit to adjust
exposure_fixed = mcp__nanobanana__generate_image(
    input_image_path_1=dark_image,
    mode="edit",
    prompt="Increase brightness by 25%, improve exposure, maintain detail in highlights and shadows. PRESERVE: composition"
)
```

### Issue: Wrong Subject/Composition

**Problem:** Got completely wrong subject or framing

**Solution:**
```python
# DON'T edit - REGENERATE with better prompt
correct_attempt = mcp__nanobanana__generate_image(
    prompt=\"\"\"[MUCH MORE DETAILED AND SPECIFIC prompt]

    Be explicit about:
    - Exact subject wanted
    - Specific composition and framing
    - Camera angle and perspective
    - All key elements that must be present

    Include aspect ratio hint in text
    \"\"\"
)
```

**Rule:** If <40% correct, regenerate. If >70% correct, edit.

## Troubleshooting Decision Tree

```
Problem identified
├─ Wrong aspect ratio → Regenerate with explicit aspect_ratio parameter
├─ Character consistency → Use reference image + edit mode + Gemini 3 Pro
├─ Text issues → Two-step workflow (base → add text)
├─ Hand gestures wrong → Gemini 3 Pro + detailed anatomical description
├─ Colors wrong → Use hex codes in prompt or color correction edit
├─ Too dark/light → Edit with brightness/exposure adjustment
├─ Background busy → Edit with background blur/simplification
├─ Low resolution → Use resolution="4K" + quality keywords
├─ Subject wrong (<40% correct) → REGENERATE with better prompt
└─ Minor refinements (>70% correct) → EDIT with PRESERVE/CHANGE pattern
```

## When to Regenerate vs Edit

**Regenerate when:**
- Wrong subject entirely
- Wrong aspect ratio (or include in new prompt)
- Wrong composition/framing
- Multiple major errors (>3 issues)
- Less than 40% correct

**Edit when:**
- 70%+ correct, need targeted changes
- Adding text to existing image
- Character variations with reference
- Lighting/color adjustments
- Background changes only
- Minor refinements

## Getting Help

If stuck:
1. Check USAGE_GUIDE.md for detailed examples
2. Use `explain_workflow` tool for specific workflows
3. Use `get_examples` tool for copy-paste code
4. Search documentation with `search_documentation` tool
5. Review API specification for parameter details

## Result
Systematic troubleshooting leads to quick problem resolution.
""",
            "model_selection": """
# Model Selection Guide

## Quick Decision Matrix

| Criteria | Gemini 2.5 Flash | Gemini 3 Pro |
|----------|------------------|--------------|
| **Price** | $0.039/image | $0.134/2K, $0.24/4K |
| **Speed** | ~3-5 seconds | ~5-8 seconds (2K), ~8-12s (4K) |
| **Character Consistency** | ~70% | **95%+** ⭐ |
| **Hand Gestures** | Limited | **Excellent** ⭐ |
| **Max Reference Images** | 4 | **14** ⭐ |
| **Resolution Options** | 1K only | **1K, 2K, 4K** ⭐ |
| **Google Search Grounding** | ❌ No | **✅ Yes** ⭐ |
| **Production Quality** | Draft/testing | **Production-ready** ⭐ |

## Use Gemini 3 Pro Image (Default) When:

### ✅ ALWAYS Use for:
- **Production/final assets** - Client deliverables, published work
- **Character consistency** - Any multi-image character work
- **Professional/commercial work** - Anything you're charging for
- **Complex hand gestures** - Vulcan salute, thumbs up, peace sign, etc.
- **Google Search grounding** - Real-time data infographics (ONLY model that supports it)
- **High-resolution output** - 4K for print materials (ONLY model that supports 4K)
- **Maximum quality requirements** - When quality matters most

### ✅ Strongly Recommended for:
- Corporate headshots and professional portraits
- E-commerce product photography (consistency)
- Brand identity work
- Marketing campaigns
- Social media content for brands
- Any work with multiple related images
- When >3 reference images needed (supports up to 14)

### Example:
```python
production_work = mcp__nanobanana__generate_image(
    prompt="Professional corporate headshot for executive team page...",
    model="gemini-3-pro-image-preview",  # Or omit (it's the default)
    aspect_ratio="2:3",
    resolution="2K"  # or "4K" for print
)
```

## Use Gemini 2.5 Flash When:

### ⚡ GOOD Use Cases:
- **Rapid testing/iteration** - Trying different prompts quickly
- **Draft versions** - Before final high-quality render
- **Simple subjects** - Product on white background, simple compositions
- **Budget-conscious projects** - Personal projects, experimentation
- **Quick concept exploration** - Brainstorming visual ideas
- **When speed matters more than perfection**

### ⚡ Perfect for:
- Testing prompt variations (10× faster iteration at lower cost)
- Simple product shots (no character consistency needed)
- Basic graphic elements
- Prototyping before final production
- Learning and experimentation

### Example:
```python
# Testing workflow
draft = mcp__nanobanana__generate_image(
    prompt="Test product layout...",
    model="gemini-2.5-flash-image",  # Override default to Flash
    aspect_ratio="1:1"
)

# Review draft, refine prompt, then final with 3 Pro
final = mcp__nanobanana__generate_image(
    prompt="[refined prompt]...",
    model="gemini-3-pro-image-preview",  # Or omit (default)
    aspect_ratio="1:1",
    resolution="2K"
)
```

## Cost-Benefit Analysis

### Scenario 1: Character Consistency Series
**Task:** Generate 5 variations of same character

**Option A: Gemini 2.5 Flash ($0.039 each)**
- Cost: 5 × $0.039 = $0.195
- Problem: ~70% consistency, characters look different
- Reality: Need 2-3 attempts per variation for acceptable match
- Real cost: ~$0.40-$0.60 (multiple retries)
- Time wasted: Significant

**Option B: Gemini 3 Pro ($0.134 each)**
- Cost: 5 × $0.134 = $0.67
- Result: 95%+ consistency, first-try success
- Real cost: $0.67 (no retries)
- Time saved: Significant

**Verdict:** Gemini 3 Pro worth 3.4× cost for character work

### Scenario 2: Simple Product Photos
**Task:** 20 different products on white background

**Option A: Gemini 2.5 Flash ($0.039 each)**
- Cost: 20 × $0.039 = $0.78
- Quality: Acceptable for simple subjects
- Retries: Minimal (simple subject)
- Real cost: ~$0.80-$0.90

**Option B: Gemini 3 Pro ($0.134 each)**
- Cost: 20 × $0.134 = $2.68
- Quality: Excellent
- Benefit over Flash: Marginal for simple subjects

**Verdict:** Gemini 2.5 Flash acceptable here, saves $1.88

### Scenario 3: Draft → Final Workflow
**Task:** Create marketing banner (need to test layouts)

**Optimal approach: Flash for testing, 3 Pro for final**
- Draft attempts (5×): 5 × $0.039 = $0.195 (Flash)
- Final version (1×): 1 × $0.134 = $0.134 (3 Pro)
- Total: $0.329
- Time saved: Fast iteration with Flash
- Quality achieved: Production-ready final with 3 Pro

**Verdict:** Hybrid approach optimal for iterative work

## Model Selection Flowchart

```
Start
  ├─ Is this for production/client delivery?
  │  └─ YES → Use Gemini 3 Pro
  │
  ├─ Does it involve character consistency?
  │  └─ YES → Use Gemini 3 Pro
  │
  ├─ Do you need complex hand gestures?
  │  └─ YES → Use Gemini 3 Pro
  │
  ├─ Do you need Google Search grounding?
  │  └─ YES → Use Gemini 3 Pro (ONLY option)
  │
  ├─ Do you need 4K resolution?
  │  └─ YES → Use Gemini 3 Pro (ONLY option)
  │
  ├─ Is this a quick test/draft?
  │  └─ YES → Use Gemini 2.5 Flash
  │
  ├─ Is this a simple subject (product on white)?
  │  └─ YES → Use Gemini 2.5 Flash
  │
  └─ Default → Use Gemini 3 Pro (better quality)
```

## Real-World Recommendations

### Personal Projects
**Budget-conscious:** Use 2.5 Flash for most things
**Quality-focused:** Use 3 Pro, worth the investment

### Professional Work
**Always use Gemini 3 Pro** - Client expectations demand it

### E-Commerce
**Product shots:** 2.5 Flash acceptable for simple items
**Lifestyle shots:** 3 Pro for character consistency

### Marketing Campaigns
**Always use Gemini 3 Pro** - Brand consistency critical

### Social Media Content
**Brand accounts:** Use 3 Pro (consistency matters)
**Personal accounts:** 2.5 Flash acceptable

### Experimentation/Learning
**Use 2.5 Flash** - Fast, cheap iteration

## Switching Models Mid-Project

**Can I mix models in a project?**
Yes, but carefully:

✅ **Good:** Flash for initial tests → 3 Pro for final
✅ **Good:** Flash for simple products → 3 Pro for lifestyle with models
❌ **Bad:** Mixing models for same character (consistency issues)
❌ **Bad:** Flash for half of character series, 3 Pro for other half

## Default Model Note

**Current default: Gemini 3 Pro Image**
- Version 0.1.5+ defaults to `gemini-3-pro-image-preview`
- You get high quality automatically
- Override to Flash when you want speed/cost savings

```python
# Using default (Gemini 3 Pro)
result = mcp__nanobanana__generate_image(
    prompt="..."  # Uses Gemini 3 Pro automatically
)

# Explicitly using Flash
result = mcp__nanobanana__generate_image(
    prompt="...",
    model="gemini-2.5-flash-image"  # Override to Flash
)
```

## Result
Right model for each task = optimal quality-to-cost ratio.
""",
            "cost_optimization": """
# Cost Optimization Best Practices

## Understanding Costs

### Gemini 2.5 Flash Image
- **Cost:** $0.039 per image
- **Use for:** Testing, drafts, simple subjects
- **Resolution:** 1K only
- **Speed:** ~3-5 seconds

### Gemini 3 Pro Image
- **Cost (2K):** $0.134 per image
- **Cost (4K):** $0.24 per image
- **Use for:** Production, character consistency, complex work
- **Resolutions:** 1K, 2K (default), 4K (optional)
- **Speed:** ~5-8 seconds (2K), ~8-12 seconds (4K)

### Cost Comparison
- **3 Pro vs Flash:** 3.4× more expensive (2K)
- **4K vs 2K:** 1.79× more expensive
- **4K vs Flash:** 6.15× more expensive

## Strategy 1: Draft-Then-Final

**Concept:** Use Flash for iteration, 3 Pro for final

```python
# Iteration phase - test 5 different layouts (Flash)
for i in range(5):
    draft = mcp__nanobanana__generate_image(
        prompt=f"Layout variation {i}...",
        model="gemini-2.5-flash-image"  # Cheap testing
    )
    # Review, pick best

# Final render with best prompt (3 Pro)
final = mcp__nanobanana__generate_image(
    prompt="[winning prompt from iteration]...",
    model="gemini-3-pro-image-preview",  # Quality final
    resolution="2K"
)
```

**Cost savings:**
- Testing: 5 × $0.039 = $0.195 (Flash)
- Final: 1 × $0.134 = $0.134 (3 Pro)
- Total: $0.329

**vs. testing with 3 Pro:**
- Testing: 5 × $0.134 = $0.67
- Final: 1 × $0.134 = $0.134
- Total: $0.804

**Savings: $0.475 (59% cheaper)**

## Strategy 2: Edit Don't Regenerate

**Concept:** If 70%+ correct, edit instead of regenerating

```python
# Initial generation
base = mcp__nanobanana__generate_image(
    prompt="Professional headshot..."
)
# Cost: $0.134

# Image is 80% correct, just needs lighting adjustment
# ❌ EXPENSIVE: Regenerate from scratch
# Cost: $0.134 + $0.134 = $0.268

# ✅ EFFICIENT: Edit what you have
refined = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="Soften lighting. PRESERVE: everything else"
)
# Cost: $0.134 + $0.134 = $0.268

# Same cost, BUT:
# Edit has 90% success rate (saves retries)
# Regenerate has 60% success rate (often needs multiple attempts)
```

**Real-world cost:**
- Edit approach: $0.268 average
- Regenerate approach: $0.402-$0.536 (1.5-2 attempts typical)

**Savings: 33-50%** by editing vs regenerating

## Strategy 3: Resolution Selection

**Concept:** Use 2K unless you truly need 4K

```python
# ❌ WASTEFUL: 4K for web/social media
social_post = mcp__nanobanana__generate_image(
    prompt="Instagram post...",
    resolution="4K"  # $0.24 - unnecessary!
)

# ✅ OPTIMAL: 2K is perfect for digital
social_post = mcp__nanobanana__generate_image(
    prompt="Instagram post...",
    resolution="2K"  # $0.134 - sufficient quality
)
```

**When 2K is sufficient:**
- ✅ All social media
- ✅ Web/digital displays
- ✅ Email marketing
- ✅ Presentations
- ✅ Small prints (<11×17 inches)

**When 4K is justified:**
- ✅ Large format prints (posters, billboards)
- ✅ Magazine covers
- ✅ Trade show displays
- ✅ Print ads >11×17 inches

**Cost savings:** 44% by using 2K vs 4K for digital work

## Strategy 4: Character Reference Reuse

**Concept:** Create ONE high-quality character reference, reuse for all variations

```python
# ❌ EXPENSIVE: Regenerating character from text each time
# Cost: 5 generations × $0.134 = $0.67
# Problem: Characters look different (requires retries)
# Real cost: ~$1.00+ with retries

# ✅ OPTIMAL: One reference + edit mode
# Step 1: Create reference (ONCE)
CHARACTER_REF = mcp__nanobanana__generate_image(
    prompt="Detailed character reference..."
)
# Cost: $0.134

# Step 2: Reuse for 4 variations
for scene in ["office", "cafe", "park", "gym"]:
    variation = mcp__nanobanana__generate_image(
        input_image_path_1=CHARACTER_REF,
        mode="edit",
        prompt=f"PRESERVE: character. CHANGE: {scene} scene"
    )
# Cost: 4 × $0.134 = $0.536

# Total: $0.134 + $0.536 = $0.67
# Success rate: 95%+ consistency (no retries needed)
```

**Savings:** 33% cost + higher success rate

## Strategy 5: Batch Similar Work

**Concept:** Generate similar images in batches to refine your prompts

```python
# ❌ INEFFICIENT: One at a time, figuring out prompt each time
# Cost: 10 × $0.134 + failed attempts = $1.60+

# ✅ EFFICIENT: Batch with refined prompt
# 1. Perfect your prompt with 1-2 test images
test1 = mcp__nanobanana__generate_image(prompt="Product shot template v1...")
test2 = mcp__nanobanana__generate_image(prompt="Product shot template v2...")
# Cost: 2 × $0.134 = $0.268

# 2. Use perfected prompt for all 10 products
for product in products:
    result = mcp__nanobanana__generate_image(
        prompt=f"[proven template] {product}..."
    )
# Cost: 10 × $0.134 = $1.34

# Total: $1.608 (vs $1.60+ with trial-and-error approach)
```

**Benefit:** Consistent quality + fewer failed attempts

## Strategy 6: Two-Step Text (Cost Analysis)

**Concept:** Text quality justifies the two-step cost

```python
# Approach A: One-step with text (often fails)
attempt1 = mcp__nanobanana__generate_image(prompt="Banner with 'SALE' text...")
# Text is blurry, needs regeneration
attempt2 = mcp__nanobanana__generate_image(prompt="[improved] with 'SALE'...")
# Still not perfect
attempt3 = mcp__nanobanana__generate_image(prompt="[more detailed]...")
# Cost: 3 × $0.134 = $0.402 (and maybe still not perfect)

# Approach B: Two-step workflow (reliable)
base = mcp__nanobanana__generate_image(prompt="Banner design, no text...")
final = mcp__nanobanana__generate_image(
    input_image_path_1=base,
    mode="edit",
    prompt="Add text 'SALE'..."
)
# Cost: 2 × $0.134 = $0.268
# Success rate: 90%+
```

**Savings:** 33% cost + higher success rate

## Budget Planning

### Small Budget ($10/month)
- **Images:** ~75 images with Flash OR ~27 images with 3 Pro 2K
- **Strategy:** Use Flash for testing, 3 Pro for finals only
- **Recommended split:** 40 Flash ($1.56) + 20 3 Pro ($2.68) = $4.24/month

### Medium Budget ($50/month)
- **Images:** ~370 images with 3 Pro 2K
- **Strategy:** Use 3 Pro as default, Flash for rapid testing
- **Recommended:** Mix as needed, plenty of room

### High Budget ($200/month)
- **Images:** ~1,490 images with 3 Pro 2K OR ~830 with 3 Pro 4K
- **Strategy:** Always use best quality (3 Pro), 4K when needed
- **Recommended:** 3 Pro 2K default, 4K for print work

## Cost-Saving Checklist

Before each generation, ask:

1. ✅ **Is this production work?**
   - Yes → 3 Pro
   - No → Consider Flash

2. ✅ **Is this a test/draft?**
   - Yes → Flash
   - No → 3 Pro

3. ✅ **Can I edit instead of regenerate?**
   - >70% correct → Edit
   - <40% correct → Regenerate

4. ✅ **Do I need 4K?**
   - Print >11×17 → 4K
   - Digital/web → 2K

5. ✅ **Am I reusing character references?**
   - Character work → Create reference once, reuse
   - One-off → Generate normally

6. ✅ **Have I perfected my prompt?**
   - First attempt → Test with Flash
   - Proven prompt → Use 3 Pro

## Real Project Cost Examples

### Project 1: Personal Instagram Feed (30 images)
- **Approach:** Mix Flash and 3 Pro
- **Breakdown:**
  - 10 tests with Flash: 10 × $0.039 = $0.39
  - 20 finals with 3 Pro: 20 × $0.134 = $2.68
- **Total: $3.07**

### Project 2: E-commerce Product Catalog (50 products)
- **Approach:** Flash for simple, 3 Pro for lifestyle
- **Breakdown:**
  - 30 simple (white background) Flash: 30 × $0.039 = $1.17
  - 20 lifestyle (with models) 3 Pro: 20 × $0.134 = $2.68
- **Total: $3.85**

### Project 3: Marketing Campaign (10 images, character consistency)
- **Approach:** 3 Pro with character reference
- **Breakdown:**
  - 1 character reference: $0.134
  - 9 variations (edit mode): 9 × $0.134 = $1.206
- **Total: $1.34**

### Project 4: Print Magazine Spread (5 images, 4K)
- **Approach:** 3 Pro 4K for print quality
- **Breakdown:**
  - 5 images at 4K: 5 × $0.24 = $1.20
- **Total: $1.20**

## Monthly Cost Tracking

Track your usage:
```python
# Use the show_output_stats tool
stats = mcp__nanobanana__show_output_stats()

# Monitor:
# - Total images generated
# - Model used for each
# - Estimated monthly cost
# - Identify optimization opportunities
```

## Result
Strategic model and resolution selection = 30-60% cost savings with no quality compromise.
"""
        }

        if topic not in practices:
            return ToolResult(
                content=[TextContent(type="text", text=f"❌ Topic '{topic}' not found")]
            )

        logger.info(f"Getting best practices for: {topic}")

        return ToolResult(
            content=[TextContent(type="text", text=practices[topic])]
        )

    @server.tool(
        annotations={
            "title": "Search documentation",
            "description": "Search across all workflows, examples, and best practices for specific topics or keywords",
            "readOnlyHint": True,
        }
    )
    def search_documentation(
        query: str,
        ctx: Context = None,
    ) -> ToolResult:
        """Search across all documentation for specific topics or keywords.

        Args:
            query: Search query (e.g., "character consistency", "Instagram", "text workflow")

        Returns:
            Relevant documentation sections matching the query.
        """
        logger = logging.getLogger(__name__)
        logger.info(f"Searching documentation for: {query}")

        query_lower = query.lower()
        results = []

        # Search workflows
        workflow_matches = {
            "character consistency": "character_consistency",
            "character": "character_consistency",
            "consistency": "character_consistency",
            "same person": "character_consistency",
            "reference image": "reference_images",
            "reference": "reference_images",
            "input image": "reference_images",
            "text": "two_step_text",
            "logo": "two_step_text",
            "adding text": "two_step_text",
            "google search": "grounding",
            "grounding": "grounding",
            "real-time": "grounding",
            "infographic": "grounding",
            "weather": "grounding",
            "social media": "multi_platform",
            "instagram": "multi_platform",
            "linkedin": "multi_platform",
            "facebook": "multi_platform",
            "edit": "edit_vs_regenerate",
            "regenerate": "edit_vs_regenerate",
            "aspect ratio": "aspect_ratios",
            "aspect": "aspect_ratios",
            "16:9": "aspect_ratios",
            "9:16": "aspect_ratios",
            "square": "aspect_ratios",
        }

        for keyword, workflow in workflow_matches.items():
            if keyword in query_lower and workflow not in [r.split(":")[0] for r in results]:
                results.append(f"{workflow}: Use explain_workflow('{workflow}') for details")

        # Search examples
        example_matches = {
            "instagram": "social_media",
            "social": "social_media",
            "headshot": "corporate",
            "corporate": "corporate",
            "business": "corporate",
            "product": "product_photography",
            "e-commerce": "product_photography",
            "character": "character_consistency",
            "grounding": "grounding_infographics",
            "infographic": "grounding_infographics",
            "high res": "high_resolution",
            "4k": "high_resolution",
            "print": "high_resolution",
        }

        for keyword, category in example_matches.items():
            if keyword in query_lower and category not in [r.split(":")[0] for r in results]:
                results.append(f"{category}: Use get_examples('{category}') for code examples")

        # Search best practices
        practice_matches = {
            "prompt": "prompting",
            "quality": "quality",
            "platform": "platform_optimization",
            "troubleshoot": "troubleshooting",
            "problem": "troubleshooting",
            "model": "model_selection",
            "gemini": "model_selection",
            "cost": "cost_optimization",
            "price": "cost_optimization",
            "save": "cost_optimization",
        }

        for keyword, topic in practice_matches.items():
            if keyword in query_lower and topic not in [r.split(":")[0] for r in results]:
                results.append(f"{topic}: Use get_best_practices('{topic}') for guidance")

        if not results:
            return ToolResult(
                content=[TextContent(type="text", text=f"""# No direct matches found for: "{query}"

## Available Documentation

### Workflows (use explain_workflow)
- character_consistency
- two_step_text
- grounding
- multi_platform
- edit_vs_regenerate
- reference_images
- aspect_ratios

### Examples (use get_examples)
- social_media
- corporate
- product_photography
- character_consistency
- grounding_infographics
- high_resolution
- quick_reference

### Best Practices (use get_best_practices)
- prompting
- quality
- platform_optimization
- troubleshooting
- model_selection
- cost_optimization

Try a more specific search term or browse categories above.
""")]
            )

        result_text = f"# Search results for: \"{query}\"\n\n"
        result_text += "## Relevant Documentation\n\n"
        for i, result in enumerate(results, 1):
            result_text += f"{i}. **{result}**\n"

        result_text += "\n---\n\n"
        result_text += "💡 **Tip:** Use the suggested tool calls above to get detailed documentation for each topic."

        return ToolResult(
            content=[TextContent(type="text", text=result_text)]
        )

    @server.tool(
        annotations={
            "title": "Explain Google Search grounding",
            "description": "Detailed explanation of how to use Google Search grounding for real-time data in image generation",
            "readOnlyHint": True,
        }
    )
    def explain_grounding(
        ctx: Context = None,
    ) -> ToolResult:
        """Get comprehensive guide on using Google Search grounding for real-time data visualization.

        Returns:
            Detailed documentation on grounding feature with examples.
        """
        logger = logging.getLogger(__name__)
        logger.info("Explaining Google Search grounding feature")

        documentation = """# Google Search Grounding for Image Generation

## Overview

Google Search grounding enables your images to incorporate **real-time data** from Google Search before generation. This feature allows you to create data-driven visualizations, infographics, and charts with current information.

**🚀 Key Benefit:** Access live data (weather, stocks, sports, news, events) without manual data gathering.

---

## Prerequisites

**Model Requirement:** ONLY Gemini 3 Pro Image supports grounding
- ✅ `model="gemini-3-pro-image-preview"` (required)
- ❌ `model="gemini-2.5-flash-image"` (not supported)

**Parameter:** Set `use_grounding=True` to enable

---

## How It Works

```
1. You provide prompt with data request
   ↓
2. Model searches Google for current information
   ↓
3. Model synthesizes data into image prompt
   ↓
4. Image generated with real-time data visualized
```

**⚠️ Important:** Grounding ALWAYS returns both text and image. Image-only mode is not supported with grounding.

---

## Syntax

```python
mcp__nanobanana__generate_image(
    prompt="Your prompt requesting real-time data...",
    use_grounding=True,  # Enable grounding
    model="gemini-3-pro-image-preview",  # Required - only Gemini 3 Pro supports this
    aspect_ratio="16:9"  # Optional - any supported ratio
)
```

---

## Use Cases & Examples

### 1. Weather Visualization

**Scenario:** Create a 5-day weather forecast visualization

```python
mcp__nanobanana__generate_image(
    prompt='''Visualize the current 5-day weather forecast for Seattle as a clean,
             modern weather infographic. Show each day with:
             - Day of week
             - High/low temperatures
             - Weather icon (sun, clouds, rain)
             - Brief conditions

             Add a visual clothing recommendation for each day.
             Use a clean, professional design with blue gradient background.''',
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="16:9"
)
```

**What model searches for:** "Seattle weather forecast 5 days"

**What you get:**
- Current actual temperatures
- Real weather conditions
- Accurate forecast data
- Professional visualization

---

### 2. Stock Market Infographic

**Scenario:** Visualize current stock performance

```python
mcp__nanobanana__generate_image(
    prompt='''Create a stock market performance infographic showing today's performance
             for major tech stocks (AAPL, GOOGL, MSFT, AMZN, TSLA).

             For each stock show:
             - Current price
             - Daily change ($ and %)
             - Visual indicator (up arrow green, down arrow red)

             Modern, professional finance infographic style with dark background.''',
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="16:9"
)
```

**What model searches for:** "AAPL GOOGL MSFT AMZN TSLA stock prices today"

---

### 3. Sports Scores & Schedule

**Scenario:** Create a sports results visualization

```python
mcp__nanobanana__generate_image(
    prompt='''Visualize this week's NBA games for the Lakers.
             Show:
             - Past games this week (scores, win/loss)
             - Upcoming games (opponent, date, time)
             - Team standings in Western Conference

             Sports graphics style with Lakers purple and gold colors.''',
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="16:9"
)
```

**What model searches for:** "Lakers schedule this week NBA"

---

### 4. Current Events Timeline

**Scenario:** Visualize recent news events

```python
mcp__nanobanana__generate_image(
    prompt='''Create a timeline infographic of major AI announcements this month.
             Show chronologically:
             - Company/organization
             - Announcement title
             - Brief description
             - Date

             Modern tech infographic style with gradient background.''',
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="21:9"
)
```

**What model searches for:** "AI announcements this month 2025"

---

### 5. Exchange Rates Visualization

**Scenario:** Current currency exchange rates

```python
mcp__nanobanana__generate_image(
    prompt='''Visualize current exchange rates for USD against major currencies
             (EUR, GBP, JPY, CNY, INR, AUD).

             Show:
             - Currency flag icon
             - Currency code
             - Exchange rate
             - 24h change percentage

             Clean financial infographic with world map background.''',
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="16:9"
)
```

**What model searches for:** "USD exchange rates today"

---

### 6. Astronomy Data Visualization

**Scenario:** Current moon phase and astronomy data

```python
mcp__nanobanana__generate_image(
    prompt='''Create an astronomy infographic showing:
             - Today's moon phase (visual diagram)
             - Sunrise and sunset times for New York
             - Visible planets this week
             - Next full moon date

             Beautiful space-themed design with stars and dark blue gradient.''',
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="1:1"
)
```

**What model searches for:** "moon phase today sunset sunrise New York astronomy"

---

## Best Practices

### ✅ DO:

1. **Be specific about data needed**
   ```python
   # Good
   prompt="Show today's temperature high/low for Miami, Chicago, and Seattle"

   # Vague
   prompt="Show weather"
   ```

2. **Specify visualization style**
   - "modern infographic"
   - "professional dashboard"
   - "clean chart"
   - "sports graphics style"

3. **Include data presentation format**
   - "Show as bar chart"
   - "Display in table format"
   - "Use timeline layout"
   - "Present as comparison grid"

4. **Use appropriate aspect ratios**
   - `16:9` - Standard infographics, dashboards
   - `21:9` - Wide timelines, multi-metric displays
   - `9:16` - Mobile-first infographics
   - `1:1` - Social media infographics

5. **Combine with visual design elements**
   ```python
   prompt='''Get current Bitcoin price and 7-day trend.
            Visualize as modern crypto dashboard with:
            - Large price display
            - 7-day line chart
            - Percentage change indicator
            - Dark theme with orange accent colors'''
   ```

### ❌ DON'T:

1. **Don't use with Gemini 2.5 Flash**
   ```python
   # Will fail
   use_grounding=True,
   model="gemini-2.5-flash-image"  # ❌ Not supported
   ```

2. **Don't expect image-only output**
   - Grounding always returns text + image
   - Model provides data summary in text

3. **Don't request data beyond Google Search scope**
   ```python
   # Won't work well
   prompt="Show my personal bank account balance"  # Private data not in Google
   prompt="Visualize classified government data"    # Restricted data
   ```

4. **Don't be vague about data source**
   ```python
   # Too vague
   prompt="Show some sports scores"

   # Better
   prompt="Show today's NBA scores for Eastern Conference teams"
   ```

---

## Troubleshooting

### Problem: "Grounding not working"

**Check:**
1. ✅ Using `model="gemini-3-pro-image-preview"`?
2. ✅ Set `use_grounding=True`?
3. ✅ Prompt includes data request?

### Problem: "Got text but no image"

**Unlikely** - grounding always generates image. Check:
- Prompt clarity
- Data availability
- Model response format

### Problem: "Data seems outdated"

**Possible causes:**
- Data not publicly available yet
- Search results cached
- Query too vague for current data

**Solution:** Be more specific with timeframe:
```python
# Vague
prompt="Show stock prices"

# Specific
prompt="Show current stock prices as of today"
```

### Problem: "Image doesn't include all requested data"

**Solution:** Simplify request or break into multiple images:
```python
# Too much data
prompt="Show weather, stocks, sports, and news all together"

# Better - focused
prompt="Show today's top 5 tech stock performances with prices and % changes"
```

---

## Cost Considerations

**Grounding uses Gemini 3 Pro Image:**
- Cost: $0.134 per 2K image (default)
- Cost: $0.24 per 4K image (optional)

**No additional cost for grounding** - search is included in model price.

**Cost-effective use:**
```python
# Efficient - one comprehensive infographic
prompt="Create dashboard showing today's weather, stocks (AAPL, GOOGL), and NBA scores"

# Less efficient - multiple separate requests
# Request 1: weather
# Request 2: stocks
# Request 3: NBA scores
```

---

## Platform-Specific Examples

### LinkedIn Post (16:9)

```python
mcp__nanobanana__generate_image(
    prompt='''Professional infographic for LinkedIn showing "This Week in Tech":
             - Top 3 tech news headlines this week
             - Major product launches
             - Brief descriptions

             Corporate professional style with blue gradient.''',
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="16:9"
)
```

### Instagram Story (9:16)

```python
mcp__nanobanana__generate_image(
    prompt='''Vertical Instagram Story showing today's crypto prices:
             - Bitcoin, Ethereum, Solana
             - Current prices
             - 24h change percentages
             - Visual up/down indicators

             Modern vibrant design for social media.''',
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="9:16"
)
```

### Facebook Post (1:1)

```python
mcp__nanobanana__generate_image(
    prompt='''Square infographic showing this weekend's weather forecast:
             - Saturday and Sunday
             - High/low temps
             - Weather icons
             - Weekend activity suggestions

             Bright, friendly social media style.''',
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="1:1"
)
```

---

## Advanced Techniques

### 1. Multi-Metric Dashboard

```python
mcp__nanobanana__generate_image(
    prompt='''Comprehensive business dashboard showing:
             TOP: Current time and date
             LEFT: Weather for New York (temp, conditions)
             CENTER: Stock ticker (DOW, S&P 500, NASDAQ - today's changes)
             RIGHT: Today's top business news headline

             Professional corporate dashboard aesthetic, clean layout.''',
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="21:9"
)
```

### 2. Comparative Visualization

```python
mcp__nanobanana__generate_image(
    prompt='''Side-by-side comparison infographic:
             LEFT: Bitcoin price today vs. 1 month ago
             RIGHT: Ethereum price today vs. 1 month ago

             Show percentage changes and visual trend arrows.
             Modern crypto aesthetic with gradient background.''',
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="16:9"
)
```

### 3. Time-Series Visualization

```python
mcp__nanobanana__generate_image(
    prompt='''Timeline showing Apple stock (AAPL) performance this week:
             - Monday through Friday
             - Daily closing prices
             - Line chart visualization
             - Percentage change from week start

             Professional financial chart style.''',
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="16:9"
)
```

---

## Quick Reference

| Data Type | Example Prompt Snippet | Search Query |
|-----------|----------------------|--------------|
| **Weather** | "5-day forecast for Seattle" | "Seattle weather forecast" |
| **Stocks** | "Current AAPL stock price" | "AAPL stock price" |
| **Sports** | "Today's NBA scores" | "NBA scores today" |
| **News** | "Top tech news this week" | "tech news this week" |
| **Crypto** | "Bitcoin price and trend" | "Bitcoin price" |
| **Exchange** | "USD to EUR rate today" | "USD EUR exchange rate" |
| **Events** | "Upcoming SpaceX launches" | "SpaceX launch schedule" |
| **Astronomy** | "Tonight's moon phase" | "moon phase today" |

---

## Summary

**Google Search grounding = Real-time data + Beautiful visualization**

**Key Points:**
1. ✅ Requires Gemini 3 Pro Image model
2. ✅ Set `use_grounding=True`
3. ✅ Returns both text and image
4. ✅ Perfect for infographics, dashboards, data visualization
5. ✅ No additional cost beyond normal image generation
6. ✅ Works with all aspect ratios

**Best Use Cases:**
- Weather forecasts
- Stock market data
- Sports scores and schedules
- Current events timelines
- Currency exchange rates
- Any data-driven infographic

**Get Started:**
```python
mcp__nanobanana__generate_image(
    prompt="Your data visualization request...",
    use_grounding=True,
    model="gemini-3-pro-image-preview",
    aspect_ratio="16:9"
)
```

For more examples, use: `get_examples("grounding_infographics")`
"""

        return ToolResult(
            content=[TextContent(type="text", text=documentation)]
        )
