#!/usr/bin/env python3
"""Test aspect_ratio parameter directly without MCP server."""

import sys
import os

# Add the package to path
sys.path.insert(0, str(os.path.dirname(os.path.abspath(__file__))))

from google import genai
from google.genai import types as gx

# Test the ImageConfig and GenerateContentConfig creation
def test_aspect_ratio():
    print("Testing aspect_ratio parameter construction...")

    # Test 1: Create ImageConfig (using camelCase aspectRatio)
    try:
        image_config = gx.ImageConfig(aspectRatio="16:9")
        print(f"✅ ImageConfig created: {image_config}")
    except Exception as e:
        print(f"❌ ImageConfig failed: {e}")
        import traceback
        traceback.print_exc()
        return

    # Test 2: Try passing image_config to GenerateContentConfig
    try:
        config = gx.GenerateContentConfig(
            responseModalities=["Image"],
            imageConfig=image_config
        )
        print(f"✅ GenerateContentConfig with imageConfig created: {config}")
    except Exception as e:
        print(f"⚠️  GenerateContentConfig with imageConfig failed: {e}")
        # Try alternative approach
        try:
            config = gx.GenerateContentConfig(
                responseModalities=["Image"]
            )
            print(f"✅ GenerateContentConfig without imageConfig created: {config}")
        except Exception as e2:
            print(f"❌ GenerateContentConfig also failed without imageConfig: {e2}")
            return

    # Test 3: Actually call the API
    try:
        client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

        contents = ["Simple test: blue sky with white clouds"]

        print("\n🚀 Calling Gemini API with aspectRatio='16:9'...")
        response = client.models.generate_content(
            model="gemini-2.5-flash-image-preview",
            contents=contents,
            config=config
        )

        print(f"✅ API call succeeded!")
        print(f"Response candidates: {len(response.candidates) if hasattr(response, 'candidates') else 0}")

        if hasattr(response, 'candidates') and response.candidates:
            first_candidate = response.candidates[0]
            if hasattr(first_candidate, 'content') and first_candidate.content:
                parts = first_candidate.content.parts
                print(f"Parts in response: {len(parts)}")
                for i, part in enumerate(parts):
                    if hasattr(part, 'inline_data'):
                        print(f"  Part {i}: inline_data (image) - {len(part.inline_data.data)} bytes")

    except Exception as e:
        print(f"❌ API call failed: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_aspect_ratio()
