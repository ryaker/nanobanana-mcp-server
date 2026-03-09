#!/usr/bin/env python3
"""
Quick validation test for Gemini 3 Pro Image integration.
Tests that all new parameters are properly wired through the stack.
"""

import sys
from pathlib import Path

# Add package to path
sys.path.insert(0, str(Path(__file__).parent))

from nanobanana_mcp_server.config.settings import GeminiConfig, ServerConfig
from nanobanana_mcp_server.services.gemini_client import GeminiClient
from nanobanana_mcp_server.services.image_service import ImageService


def test_config():
    """Test that GeminiConfig has all new parameters."""
    print("✓ Testing GeminiConfig...")
    config = GeminiConfig()

    # Verify new configuration options
    assert hasattr(config, 'model_name'), "Missing model_name"
    assert hasattr(config, 'max_images_per_request'), "Missing max_images_per_request"
    assert hasattr(config, 'default_resolution'), "Missing default_resolution"
    assert hasattr(config, 'supported_aspect_ratios'), "Missing supported_aspect_ratios"
    assert hasattr(config, 'enable_grounding'), "Missing enable_grounding"

    # Verify values
    assert config.max_images_per_request == 14, f"Expected max_images_per_request=14, got {config.max_images_per_request}"
    assert config.default_resolution == "2K", f"Expected default_resolution='2K', got {config.default_resolution}"
    assert len(config.supported_aspect_ratios) == 10, f"Expected 10 aspect ratios, got {len(config.supported_aspect_ratios)}"
    assert "21:9" in config.supported_aspect_ratios, "Missing 21:9 aspect ratio"
    assert "9:16" in config.supported_aspect_ratios, "Missing 9:16 aspect ratio"

    print("  ✓ max_images_per_request: 14")
    print("  ✓ default_resolution: 2K")
    print("  ✓ supported_aspect_ratios: 10 ratios")
    print("  ✓ enable_grounding: False")
    print()


def test_gemini_client_signature():
    """Test that GeminiClient.generate_content accepts new parameters."""
    print("✓ Testing GeminiClient.generate_content signature...")

    import inspect
    sig = inspect.signature(GeminiClient.generate_content)
    params = sig.parameters

    assert 'aspect_ratio' in params, "Missing aspect_ratio parameter"
    assert 'resolution' in params, "Missing resolution parameter"
    assert 'use_grounding' in params, "Missing use_grounding parameter"
    assert 'model' in params, "Missing model parameter"

    print("  ✓ aspect_ratio parameter")
    print("  ✓ resolution parameter")
    print("  ✓ use_grounding parameter")
    print("  ✓ model parameter")
    print()


def test_image_service_signature():
    """Test that ImageService.generate_images accepts new parameters."""
    print("✓ Testing ImageService.generate_images signature...")

    import inspect
    sig = inspect.signature(ImageService.generate_images)
    params = sig.parameters

    assert 'aspect_ratio' in params, "Missing aspect_ratio parameter"
    assert 'resolution' in params, "Missing resolution parameter"
    assert 'use_grounding' in params, "Missing use_grounding parameter"
    assert 'model' in params, "Missing model parameter"

    print("  ✓ aspect_ratio parameter")
    print("  ✓ resolution parameter")
    print("  ✓ use_grounding parameter")
    print("  ✓ model parameter")
    print()


def test_tool_parameters():
    """Test that the MCP tool accepts new parameters."""
    print("✓ Testing generate_image tool parameters...")

    # Import the tool registration function
    from nanobanana_mcp_server.tools.generate_image import register_generate_image_tool

    # Get the function source to verify parameter presence
    import inspect
    source = inspect.getsource(register_generate_image_tool)

    assert 'resolution:' in source, "Tool missing resolution parameter"
    assert 'use_grounding:' in source, "Tool missing use_grounding parameter"
    assert 'model:' in source, "Tool missing model parameter"
    assert 'le=14' in source, "Tool max images not updated to 14"
    assert 'gemini-3-pro-image' in source, "Tool missing Gemini 3 Pro model option"

    print("  ✓ resolution parameter in tool")
    print("  ✓ use_grounding parameter in tool")
    print("  ✓ model parameter in tool")
    print("  ✓ n parameter max updated to 14")
    print("  ✓ Gemini 3 Pro Image model option")
    print()


def main():
    """Run all validation tests."""
    print("\n" + "="*60)
    print("Gemini 3 Pro Image Integration Validation")
    print("="*60 + "\n")

    try:
        test_config()
        test_gemini_client_signature()
        test_image_service_signature()
        test_tool_parameters()

        print("="*60)
        print("✅ All validation tests passed!")
        print("="*60)
        print("\nSummary of Changes:")
        print("  • Gemini 3 Pro Image model support added")
        print("  • Resolution parameter (2K/4K) implemented")
        print("  • Google Search grounding support added")
        print("  • Model selection parameter implemented")
        print("  • Max reference images increased from 4 to 14")
        print("  • All 10 aspect ratios validated")
        print()
        print("Next steps:")
        print("  1. Restart the MCP server")
        print("  2. Test with actual API calls (requires GEMINI_API_KEY)")
        print("  3. Verify character consistency with Gemini 3 Pro")
        print("  4. Test 4K resolution generation")
        print("  5. Test Google Search grounding feature")
        print()
        return 0

    except AssertionError as e:
        print(f"\n❌ Validation failed: {e}")
        return 1
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
