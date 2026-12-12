"""Image catalog tools: search existing images and fetch one by id for use as an edit input."""

from typing import Annotated, List, Optional

from fastmcp import Context, FastMCP
try:
    from fastmcp.tools import ToolResult
except ImportError:  # older fastmcp releases
    from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent
from pydantic import Field

from ..core.exceptions import ValidationError
from ..services.catalog_client import CatalogError, get_catalog_client, strip_catalog_prefix
from ..services import get_image_database_service
from .tool_helpers import build_asset_tool_result, get_enhanced_service, project_tags


def _local_index():
    """(records, notes) this server holds about catalog images; empty before startup."""
    try:
        db = get_image_database_service()
    except RuntimeError:
        return {}, {}
    return db.catalog_records(), db.catalog_notes()


def _tags_of(catalog_id: str, records, notes) -> List[str]:
    meta, note = records.get(catalog_id, {}), notes.get(catalog_id, {})
    tags = set(meta.get("tags") or []) | set(note.get("tags") or [])
    return sorted(tags)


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
        filename: Annotated[
            Optional[str],
            Field(description="Filename prefix, for example the output_name used to make the images."),
        ] = None,
        created_after: Annotated[
            Optional[str], Field(description="ISO date or time (UTC); newer images only.")
        ] = None,
        tag: Annotated[
            Optional[str],
            Field(description="A tag given to this server, e.g. 'project:joytopia'."),
        ] = None,
        source_tool: Annotated[
            Optional[str], Field(description="Only images made by this tool, e.g. 'edit_image'.")
        ] = None,
        ctx: Context = None,
    ) -> ToolResult:
        """Find images already in the catalog. Use a result's id as catalog_id in edit_image,
        generate_image, or any other image tool."""
        catalog = _catalog_or_raise()
        records, notes = _local_index()
        filtered = filename or created_after or tag or source_tool
        try:
            if filtered:
                if tag or source_tool:
                    # Only this server knows tags and source tools, so start from its index.
                    wanted = [
                        cid
                        for cid in {**records, **notes}
                        if (not tag or tag in _tags_of(cid, records, notes))
                        and (not source_tool or records.get(cid, {}).get("source_tool") == source_tool)
                    ]
                    listed = catalog.find_by_filename(
                        filename or "", created_after or "", limit=10000
                    )
                    results = [r for r in listed if r.get("id") in wanted][:limit]
                else:
                    results = catalog.find_by_filename(
                        filename or "", created_after or "", limit=limit
                    )
                if query and query.strip():
                    needle = query.strip().lower()
                    results = [r for r in results if needle in str(r.get("description", "")).lower()]
                total = len(results)
            elif query and query.strip():
                results = catalog.search(query.strip(), limit=limit)
                total = len(results)
            else:
                listing = catalog.list_assets(limit=limit, offset=offset)
                results = listing.get("results", [])
                total = listing.get("total", len(results))
        except CatalogError as e:
            raise ValidationError(str(e)) from e

        for r in results:
            cid = str(r.get("id"))
            r["tags"] = _tags_of(cid, records, notes)
            r["source_tool"] = records.get(cid, {}).get("source_tool")
            r["subject"] = r.get("subject") or notes.get(cid, {}).get("subject") or records.get(cid, {}).get("subject")

        if not results:
            text = "No images found in the catalog."
        else:
            lines = [f"🔎 {len(results)} catalog image(s)" + (f" of {total}" if total != len(results) else "")]
            for r in results:
                desc = (r.get("description") or "").replace("\n", " ")[:140]
                dims = r.get("dimensions") or ""
                extra = [
                    r.get("created_at"),
                    r.get("source_tool"),
                    f"subject: {r['subject']}" if r.get("subject") else None,
                    ", ".join(r["tags"]),
                ]
                detail = " • ".join(str(x) for x in extra if x)
                lines.append(
                    f"- catalog_id: {r.get('id')} • {r.get('filename')} • {dims}"
                    + (f" • {detail}" if detail else "")
                    + f"\n    {desc}"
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

    @server.tool(
        annotations={
            "title": "Tag a catalog image",
            "readOnlyHint": False,
            "idempotentHint": True,
        }
    )
    def catalog_update(
        catalog_id: Annotated[str, Field(description="Image catalog id.", min_length=4)],
        tags: Annotated[Optional[List[str]], Field(description="Tags to add.")] = None,
        project: Annotated[Optional[str], Field(description="Added as the tag project:<name>.")] = None,
        subject: Annotated[Optional[str], Field(description="Subject, e.g. a character name.")] = None,
    ) -> ToolResult:
        """Add tags to an existing image. They are kept by this server and searched with
        search_catalog(tag=...); the catalog's own record is not changed."""
        added = project_tags(tags, project)
        if not added and not subject:
            raise ValidationError("Give tags, project or subject to add.")
        note = get_image_database_service().annotate_catalog_image(
            strip_catalog_prefix(catalog_id), added, subject
        )
        return ToolResult(
            content=[
                TextContent(
                    type="text",
                    text=f"Tagged {note['catalog_id']}: tags={note['tags']}, "
                    f"subject={note['subject'] or '(none)'}",
                )
            ],
            structured_content=note,
        )
