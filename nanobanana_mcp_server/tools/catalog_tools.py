"""Image catalog tools: search existing images and fetch one by id for use as an edit input."""

from typing import Annotated, Optional

from fastmcp import Context, FastMCP
try:
    from fastmcp.tools import ToolResult
except ImportError:  # older fastmcp releases
    from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent
from pydantic import Field

from ..core.exceptions import ValidationError
from ..services.catalog_client import CatalogError, get_catalog_client, strip_catalog_prefix
from .tool_helpers import build_asset_tool_result, get_enhanced_service


def _catalog_or_raise():
    catalog = get_catalog_client()
    if not catalog.enabled:
        raise ValidationError(
            "The image catalog is not configured on this server (ASSET_CATALOG_URL is not set)."
        )
    return catalog


def register_catalog_tools(server: FastMCP):
    """Register search_catalog and get_catalog_image."""

    @server.tool(
        annotations={
            "title": "Search the image catalog",
            "readOnlyHint": True,
            "openWorldHint": True,
        }
    )
    def search_catalog(
        query: Annotated[
            Optional[str],
            Field(
                description="What to look for (for example 'woman at laptop in a home office'). "
                "Leave empty to list the newest images."
            ),
        ] = None,
        limit: Annotated[int, Field(description="Maximum results (1-50).", ge=1, le=50)] = 10,
        offset: Annotated[
            int, Field(description="Skip this many results (only when listing without a query).", ge=0)
        ] = 0,
        ctx: Context = None,
    ) -> ToolResult:
        """Find images already in the catalog. Use a result's id as catalog_id in edit_image,
        generate_image, or any other image tool."""
        catalog = _catalog_or_raise()
        try:
            if query and query.strip():
                results = catalog.search(query.strip(), limit=limit)
                total = len(results)
            else:
                listing = catalog.list_assets(limit=limit, offset=offset)
                results = listing.get("results", [])
                total = listing.get("total", len(results))
        except CatalogError as e:
            raise ValidationError(str(e)) from e

        if not results:
            text = "No images found in the catalog."
        else:
            lines = [f"🔎 {len(results)} catalog image(s)" + (f" of {total}" if total != len(results) else "")]
            for r in results:
                desc = (r.get("description") or "").replace("\n", " ")[:140]
                dims = r.get("dimensions") or ""
                lines.append(
                    f"- catalog_id: {r.get('id')} • {r.get('filename')} • {dims}\n    {desc}"
                )
            lines.append("\nUse a catalog_id as an input, e.g. edit_image(catalog_id=..., instruction=...).")
            text = "\n".join(lines)
        return ToolResult(
            content=[TextContent(type="text", text=text)],
            structured_content={"count": len(results), "total": total, "results": results},
        )

    @server.tool(
        annotations={
            "title": "Fetch an image from the catalog",
            "readOnlyHint": False,
            "openWorldHint": True,
        }
    )
    def get_catalog_image(
        catalog_id: Annotated[str, Field(description="Image catalog id (from search_catalog).", min_length=4)],
        ctx: Context = None,
    ) -> ToolResult:
        """Pull a catalog image onto this server and show it. Returns an asset_id and thumbnail.

        You do not have to call this before editing: edit_image and the other tools accept catalog_id directly.
        """
        catalog = _catalog_or_raise()
        cid = strip_catalog_prefix(catalog_id)
        try:
            data, mime, filename = catalog.fetch_image(cid)
        except CatalogError as e:
            raise ValidationError(str(e)) from e
        thumbnails, metadata = get_enhanced_service().import_image(
            data, mime, catalog_id=cid, filename=filename
        )
        return build_asset_tool_result(
            title=f"Fetched catalog image {cid}",
            thumbnails=thumbnails,
            metadata=metadata,
            extra_structured={"catalog_id": cid, "source": f"catalog:{cid}"},
        )
