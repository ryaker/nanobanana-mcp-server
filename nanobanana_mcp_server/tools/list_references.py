"""List available reference images for character consistency."""

from typing import Annotated
from pydantic import Field
from fastmcp import FastMCP
try:
    from fastmcp.tools import ToolResult
except ImportError:  # older fastmcp releases
    from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent
from ..config.references import list_references, DEFAULT_REFERENCES_PATH
import logging


def register_list_references_tool(server: FastMCP):
    """Register the list_references tool with the FastMCP server."""

    @server.tool(
        annotations={
            "title": "List available reference images for character consistency",
            "readOnlyHint": True,
        }
    )
    def list_reference_images() -> ToolResult:
        """
        List all available named references for use with generate_image.

        Returns the reference registry showing:
        - Reference name (use in reference_name parameter)
        - Local file path
        - Whether the file exists
        - File size

        Example usage after listing:
            generate_image(
                reference_name="mycharacter",
                prompt="Character in a coffee shop..."
            )
        """
        logger = logging.getLogger(__name__)

        try:
            refs = list_references()

            if not refs:
                summary = (
                    "No references configured.\n\n"
                    f"Add references to: `{DEFAULT_REFERENCES_PATH}`\n\n"
                    "Example format:\n"
                    "```yaml\n"
                    "mycharacter: /path/to/character-reference.png\n"
                    "brand-mascot: /path/to/mascot.png\n"
                    "```"
                )
                return ToolResult(
                    content=[TextContent(type="text", text=summary)],
                    structured_content={"references": {}, "config_path": DEFAULT_REFERENCES_PATH}
                )

            # Build summary
            lines = ["# Available Reference Images\n"]
            lines.append(f"Config: `{DEFAULT_REFERENCES_PATH}`\n")

            valid_count = 0
            for name, info in refs.items():
                status = "✅" if info["exists"] else "❌ NOT FOUND"
                size = f"{info['size_mb']}MB" if info["size_mb"] else "N/A"
                lines.append(f"- **{name}**: {status}")
                lines.append(f"  - Path: `{info['path']}`")
                if info["exists"]:
                    lines.append(f"  - Size: {size}")
                    valid_count += 1
                lines.append("")

            lines.append(f"\n**{valid_count}/{len(refs)}** references available.\n")
            lines.append("## Usage\n")
            lines.append("```python")
            lines.append("generate_image(")
            lines.append('    reference_name="mycharacter",')
            lines.append('    prompt="Character in a coffee shop..."')
            lines.append(")")
            lines.append("```")

            summary = "\n".join(lines)

            logger.info(f"Listed {len(refs)} references ({valid_count} valid)")

            return ToolResult(
                content=[TextContent(type="text", text=summary)],
                structured_content={
                    "references": refs,
                    "config_path": DEFAULT_REFERENCES_PATH,
                    "total": len(refs),
                    "valid": valid_count
                }
            )

        except Exception as e:
            logger.error(f"Failed to list references: {e}")
            raise
