"""Background jobs for tools that call the image model.

A proxy in front of this server may give up on a request after a fixed time and send it again.
Running every generating call as a job makes that harmless:

- the call answers within the sync window, with the result or with a job_id for get_job
- an identical call that arrives while the first is running joins it instead of paying twice
- an idempotency_key returns the original result for 24 hours, across server restarts
"""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass, field
import hashlib
import json
import logging
import os
import sqlite3
import threading
import time
from typing import Any, Callable, Dict, List, Optional
import uuid

KEY_TTL_SECONDS = 24 * 3600
# Without a key, only a very recent identical call counts as a repeat (a proxy retry),
# so that asking for the same prompt again later still makes a new image.
REPEAT_WINDOW_SECONDS = 60

_context = threading.local()
logger = logging.getLogger(__name__)


class JobError(Exception):
    """A job request that cannot be honored."""


@dataclass
class Job:
    job_id: str
    tool: str
    status: str  # queued | running | done | failed
    created: float
    key: Optional[str] = None
    fingerprint: str = ""
    started: Optional[float] = None
    finished: Optional[float] = None
    error: Optional[str] = None
    text: Optional[str] = None
    structured: Optional[Dict[str, Any]] = None
    usage: Dict[str, int] = field(default_factory=dict)
    # Only held in memory, for the process that ran the job.
    future: Optional[Future] = None
    result: Any = None

    @property
    def seconds(self) -> float:
        end = self.finished or time.time()
        return round(end - (self.started or self.created), 1)


def current_tool() -> Optional[str]:
    """Name of the tool whose job is running on this thread."""
    return getattr(_context, "tool", None)


def record_usage(usage: Dict[str, int]) -> None:
    """Add model token usage to the job running on this thread, if any."""
    totals = getattr(_context, "usage", None)
    if totals is not None:
        for name, value in usage.items():
            totals[name] = totals.get(name, 0) + value


def fingerprint_of(tool: str, arguments: Dict[str, Any]) -> str:
    canonical = json.dumps(
        {k: v for k, v in arguments.items() if v is not None}, sort_keys=True, default=str
    )
    return hashlib.sha256(f"{tool}\n{canonical}".encode()).hexdigest()


class JobService:
    def __init__(self, db_path: str, max_workers: int = 4):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        self._lock = threading.Lock()
        self._live: Dict[str, Job] = {}
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="nb-job")
        with self._db() as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY, tool TEXT, status TEXT, created REAL,
                    key TEXT, fingerprint TEXT, started REAL, finished REAL,
                    error TEXT, text TEXT, structured TEXT, usage TEXT
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_jobs_key ON jobs(tool, key)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_jobs_fp ON jobs(fingerprint)")
            # Anything still open belonged to a process that is gone.
            db.execute(
                "UPDATE jobs SET status='failed', finished=?, error=? "
                "WHERE status IN ('queued','running')",
                (
                    time.time(),
                    "The server restarted while this job was running. Check search_catalog for "
                    "its output before running it again.",
                ),
            )

    def _db(self):
        return closing(sqlite3.connect(self.db_path, timeout=10))

    def _save(self, job: Job) -> None:
        with self._db() as db, db:
            db.execute(
                "INSERT OR REPLACE INTO jobs VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    job.job_id,
                    job.tool,
                    job.status,
                    job.created,
                    job.key,
                    job.fingerprint,
                    job.started,
                    job.finished,
                    job.error,
                    job.text,
                    json.dumps(job.structured, default=str) if job.structured is not None else None,
                    json.dumps(job.usage),
                ),
            )

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Job:
        data = dict(row)
        data["structured"] = json.loads(data["structured"]) if data["structured"] else None
        data["usage"] = json.loads(data["usage"]) if data["usage"] else {}
        return Job(**data)

    def _select(self, where: str, params: tuple, limit: int = 1) -> List[Job]:
        with self._db() as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                f"SELECT * FROM jobs WHERE {where} ORDER BY created DESC LIMIT ?", (*params, limit)
            ).fetchall()
        return [self._live.get(row["job_id"]) or self._from_row(row) for row in rows]

    def get(self, job_id: str) -> Optional[Job]:
        if job_id in self._live:
            return self._live[job_id]
        found = self._select("job_id=?", (job_id,))
        return found[0] if found else None

    def recent(self, limit: int = 20) -> List[Job]:
        return self._select("1=1", (), limit)

    def _existing(self, tool: str, key: Optional[str], fingerprint: str) -> Optional[Job]:
        now = time.time()
        if key:
            for job in self._select(
                "tool=? AND key=? AND created>?", (tool, key, now - KEY_TTL_SECONDS)
            ):
                if job.fingerprint != fingerprint:
                    raise JobError(
                        f"idempotency_key '{key}' was already used for {tool} with different "
                        "arguments. Use a new key for a new request."
                    )
                return None if job.status == "failed" else job
            return None
        for job in self._select("fingerprint=?", (fingerprint,)):
            if job.status in ("queued", "running"):
                return job
            if job.status == "done" and now - (job.finished or 0) < REPEAT_WINDOW_SECONDS:
                return job
        return None

    def submit(
        self,
        tool: str,
        arguments: Dict[str, Any],
        run: Callable[[], Any],
        *,
        key: Optional[str] = None,
    ) -> tuple[Job, bool]:
        """Start a job, or return the matching one. The bool is True when it already existed."""
        fingerprint = fingerprint_of(tool, arguments)
        with self._lock:
            existing = self._existing(tool, key, fingerprint)
            if existing:
                return existing, True
            job = Job(
                job_id=f"job_{uuid.uuid4().hex[:12]}",
                tool=tool,
                status="queued",
                created=time.time(),
                key=key,
                fingerprint=fingerprint,
            )
            self._live[job.job_id] = job
            self._save(job)
            job.future = self._pool.submit(self._run, job, run)
        return job, False

    def _run(self, job: Job, run: Callable[[], Any]) -> Any:
        job.status, job.started = "running", time.time()
        _context.tool, _context.usage = job.tool, {}
        try:
            self._save(job)
            result = run()
            job.result = result
            job.text = "\n".join(
                block.text for block in result.content if getattr(block, "type", None) == "text"
            )
            job.structured = result.structured_content
            job.status = "done"
            return result
        except BaseException as e:
            job.status, job.error = "failed", f"{type(e).__name__}: {e}"
            logger.error(f"{job.tool} {job.job_id} failed: {job.error}")
            raise
        finally:
            job.usage = _context.usage
            job.finished = time.time()
            _context.tool, _context.usage = None, None
            self._save(job)
            self._prune()

    def _prune(self, keep: int = 50) -> None:
        """Drop old in-memory results; they stay readable from the database."""
        with self._lock:
            finished = [j for j in self._live.values() if j.finished]
            for job in sorted(finished, key=lambda j: j.finished)[:-keep]:
                self._live.pop(job.job_id, None)


_service: Optional[JobService] = None
_service_lock = threading.Lock()


def get_job_service() -> JobService:
    global _service
    with _service_lock:
        out_dir = os.path.expanduser(os.getenv("IMAGE_OUTPUT_DIR") or "output")
        path = os.path.join(out_dir, "jobs.db")
        if _service is None or _service.db_path != path:
            _service = JobService(path)
        return _service
