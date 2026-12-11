"""Run a tool function as a job, and the tools that report on jobs."""

import asyncio
import functools
import inspect
import os
from typing import Annotated, Any, Callable, Dict, List, Optional

from fastmcp import FastMCP

try:
    from fastmcp.tools import ToolResult
except ImportError:  # older fastmcp releases
    from fastmcp.tools.tool import ToolResult
from fastmcp.utilities.types import Image as MCPImage
from mcp.types import TextContent
from pydantic import Field

from ..core.exceptions import ValidationError
from ..services.job_service import Job, JobError, get_job_service

# A proxy in front of the server gives up after 25 s, so answer well before that.
DEFAULT_SYNC_WAIT = 18.0
SLOW_SYNC_WAIT = 1.5

IdempotencyKey = Annotated[
    Optional[str],
    Field(
        description="Repeat-safety key. The same key within 24 hours returns the first result "
        "instead of running (and billing) again.",
        max_length=128,
    ),
]


def sync_wait(slow: bool) -> float:
    limit = float(os.getenv("NANOBANANA_SYNC_WAIT_SECONDS", DEFAULT_SYNC_WAIT))
    return min(limit, SLOW_SYNC_WAIT) if slow else limit


def is_slow(arguments: Dict[str, Any]) -> bool:
    return arguments.get("resolution") in ("4K", "8K") or arguments.get("thinking_level") == "high"


async def _wait(job: Job, seconds: float) -> None:
    if job.future is None or job.future.done() or seconds <= 0:
        return
    # asyncio.wait neither cancels the job on timeout nor raises its error.
    await asyncio.wait([asyncio.wrap_future(job.future)], timeout=seconds)


def _thumbnails(structured: Optional[Dict[str, Any]]) -> List[MCPImage]:
    images = []
    for meta in (structured or {}).get("images", []):
        path = meta.get("thumb_path")
        if path and os.path.exists(path):
            with open(path, "rb") as f:
                images.append(MCPImage(data=f.read(), format="jpeg"))
    return images


def job_response(job: Job, *, reused: bool = False) -> ToolResult:
    """The result of a finished job, or a status report for an unfinished one."""
    if job.status == "failed":
        if job.future is not None and job.future.done() and job.future.exception():
            raise job.future.exception()
        raise ValidationError(f"{job.tool} failed: {job.error}")

    info = {"job_id": job.job_id, "tool": job.tool, "status": job.status, "seconds": job.seconds}
    if job.status != "done":
        text = (
            f"⏳ {job.tool} is {job.status} ({job.seconds}s so far). job_id: {job.job_id}\n"
            f"Call get_job(job_id='{job.job_id}', wait_seconds=15) for the result. "
            "Do not call the tool again."
        )
        return ToolResult(content=[TextContent(type="text", text=text)], structured_content=info)

    note = f"job_id: {job.job_id} • {job.seconds}s"
    if reused:
        note += " • repeat of an earlier identical request, nothing new was generated"
    return ToolResult(
        content=[TextContent(type="text", text=f"{job.text}\n\n{note}")]
        + _thumbnails(job.structured),
        structured_content={**(job.structured or {}), **info, "reused": reused},
    )


def as_job(slow: Callable[[Dict[str, Any]], bool] = is_slow):
    """Decorate a synchronous tool function so it runs as a job and accepts idempotency_key."""

    def decorate(fn: Callable[..., ToolResult]):
        signature = inspect.signature(fn)
        parameters = [p for p in signature.parameters.values() if p.name != "ctx"]
        parameters.append(
            inspect.Parameter(
                "idempotency_key",
                inspect.Parameter.KEYWORD_ONLY,
                default=None,
                annotation=IdempotencyKey,
            )
        )
        parameters = [p.replace(kind=inspect.Parameter.KEYWORD_ONLY) for p in parameters]

        @functools.wraps(fn)
        async def wrapper(**kwargs):
            key = kwargs.pop("idempotency_key", None)
            arguments = {
                name: kwargs.get(name, p.default)
                for name, p in signature.parameters.items()
                if name != "ctx"
            }
            try:
                job, reused = get_job_service().submit(
                    fn.__name__, arguments, lambda: fn(**kwargs), key=key
                )
            except JobError as e:
                raise ValidationError(str(e)) from e
            await _wait(job, sync_wait(slow(arguments)))
            return job_response(job, reused=reused)

        del wrapper.__wrapped__  # so the signature below is the one that gets inspected
        wrapper.__signature__ = signature.replace(parameters=parameters)
        wrapper.__annotations__ = {p.name: p.annotation for p in parameters}
        wrapper.__annotations__["return"] = ToolResult
        return wrapper

    return decorate


def register_job_tools(server: FastMCP):
    @server.tool(annotations={"title": "Check a job and get its result", "readOnlyHint": True})
    async def get_job(
        job_id: Annotated[str, Field(description="job_id returned by an earlier call.")],
        wait_seconds: Annotated[
            int, Field(description="Wait up to this long for it to finish (0-18).", ge=0, le=18)
        ] = 0,
    ) -> ToolResult:
        """Report a job as queued, running, done (with its outputs) or failed."""
        job = get_job_service().get(job_id)
        if job is None:
            raise ValidationError(f"Unknown job_id: {job_id}")
        await _wait(job, wait_seconds)
        return job_response(job)

    @server.tool(annotations={"title": "Time and token use per call", "readOnlyHint": True})
    def show_job_stats(
        limit: Annotated[int, Field(description="How many recent jobs.", ge=1, le=100)] = 20,
    ) -> ToolResult:
        """Recent generating calls with status, duration and model token use."""
        jobs = get_job_service().recent(limit)
        rows = [
            {
                "job_id": j.job_id,
                "tool": j.tool,
                "status": j.status,
                "seconds": j.seconds,
                "usage": j.usage,
            }
            for j in jobs
        ]
        lines = [f"{len(rows)} recent job(s)"] + [
            f"- {r['job_id']} {r['tool']} {r['status']} {r['seconds']}s "
            f"tokens={r['usage'].get('total_tokens', '?')}"
            for r in rows
        ]
        return ToolResult(
            content=[TextContent(type="text", text="\n".join(lines))],
            structured_content={"jobs": rows},
        )
