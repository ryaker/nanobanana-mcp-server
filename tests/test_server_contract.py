"""Contract tests: the MCP surface this server advertises."""

import os

import pytest
from fastmcp import Client

from nanobanana_mcp_server.config.constants import MODEL_NANO_BANANA_3, SERVER_VERSION

EXPECTED_TOOLS = {
    "start_here",
    "generate_image",
    "edit_image",
    "decompose_layers",
    "generate_svg",
    "segment_object",
    "upscale_image",
    "dense_perception",
    "search_catalog",
    "get_catalog_image",
    "list_reference_images",
    "show_output_stats",
    "maintenance",
    "get_job",
    "show_job_stats",
    "make_mask",
    "preview_image",
    "catalog_update",
}


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    os.environ.setdefault("GEMINI_API_KEY", "test-key")
    os.environ["IMAGE_OUTPUT_DIR"] = str(tmp_path_factory.mktemp("contract-out"))
    from nanobanana_mcp_server.server import create_app

    return create_app()


def test_single_model_constant():
    assert MODEL_NANO_BANANA_3 == "gemini-nano-banana-3"


async def test_identity_and_protocol(server):
    async with Client(server) as client:
        assert client.protocol_version >= "2025-11-25"
        assert client.server_info.version == SERVER_VERSION  # ours, not FastMCP's


async def test_tool_surface(server):
    async with Client(server) as client:
        names = {t.name for t in await client.list_tools()}
    assert names == EXPECTED_TOOLS


async def test_no_tool_lets_the_caller_pick_a_model(server):
    async with Client(server) as client:
        tools = await client.list_tools()
    for tool in tools:
        assert "model" not in tool.inputSchema.get("properties", {}), tool.name


async def test_writing_tools_are_not_marked_read_only(server):
    """readOnlyHint lets clients auto-approve; tools that write files or call an API must not claim it."""
    writers = {
        "generate_image",
        "edit_image",
        "decompose_layers",
        "generate_svg",
        "segment_object",
        "upscale_image",
        "dense_perception",
        "get_catalog_image",
        "maintenance",
        "make_mask",
        "catalog_update",
    }
    async with Client(server) as client:
        tools = {t.name: t for t in await client.list_tools()}
    for name in writers:
        ann = tools[name].annotations
        assert ann is not None and ann.readOnlyHint is False, name
    assert tools["maintenance"].annotations.destructiveHint is True
    assert tools["search_catalog"].annotations.readOnlyHint is True


async def test_every_image_tool_accepts_catalog_ids(server):
    async with Client(server) as client:
        tools = {t.name: t for t in await client.list_tools()}
    for name in (
        "generate_image",
        "edit_image",
        "decompose_layers",
        "generate_svg",
        "segment_object",
        "upscale_image",
        "dense_perception",
    ):
        assert "catalog_id" in tools[name].inputSchema["properties"], name
    assert "mask_catalog_id" in tools["edit_image"].inputSchema["properties"]


async def test_generate_image_parameters_match_nb3(server):
    async with Client(server) as client:
        tool = next(t for t in await client.list_tools() if t.name == "generate_image")
    props = tool.inputSchema["properties"]
    assert "8K" in str(props["resolution"]) and "0.5K" not in str(props["resolution"])
    assert "medium" in str(props["thinking_level"]) and "low" not in str(props["thinking_level"])
    assert "transparent" in str(props["background"])
