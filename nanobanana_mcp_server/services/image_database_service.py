"""
Image Database Service for tracking generated images, SVGs, and multi-turn interactions.
"""

from datetime import datetime, timedelta
import json
import logging
import os
import sqlite3
from typing import Any, Dict, List, NamedTuple, Optional
import uuid


class ImageRecord(NamedTuple):
    """Represents a stored image record from the database."""

    id: int
    path: str
    thumb_path: str
    mime_type: str
    width: int
    height: int
    size_bytes: int
    file_id: Optional[str]
    file_uri: Optional[str]
    expires_at: Optional[datetime]
    parent_file_id: Optional[str]
    metadata: Dict[str, Any]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    asset_id: Optional[str] = None
    interaction_id: Optional[str] = None


class ImageDatabaseService:
    """Database service for tracking image metadata, asset IDs, and Files API integration."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or os.path.join("output", "images.db")
        self.logger = logging.getLogger(__name__)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Initialize database schema and run lightweight migrations."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS images (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    asset_id TEXT,
                    path TEXT NOT NULL,
                    thumb_path TEXT NOT NULL,
                    mime_type TEXT NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    file_id TEXT,
                    file_uri TEXT,
                    expires_at TIMESTAMP,
                    parent_file_id TEXT,
                    interaction_id TEXT,
                    metadata TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Safe schema migration for existing DBs
            cols = {
                row[1] for row in conn.execute("PRAGMA table_info(images)").fetchall()
            }
            if "asset_id" not in cols:
                conn.execute("ALTER TABLE images ADD COLUMN asset_id TEXT")
            if "interaction_id" not in cols:
                conn.execute("ALTER TABLE images ADD COLUMN interaction_id TEXT")

            conn.execute("CREATE INDEX IF NOT EXISTS idx_asset_id ON images(asset_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_file_id ON images(file_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_parent_file_id ON images(parent_file_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_expires_at ON images(expires_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_path ON images(path)")
            conn.commit()
            self.logger.info(f"Database initialized at {self.db_path}")

    @staticmethod
    def generate_asset_id() -> str:
        """Generate a short stable asset ID for remote download and referencing."""
        return f"img_{uuid.uuid4().hex[:12]}"

    def upsert_image(
        self,
        path: str,
        thumb_path: str,
        mime_type: str,
        width: int,
        height: int,
        size_bytes: int,
        file_id: Optional[str] = None,
        file_uri: Optional[str] = None,
        expires_at: Optional[datetime] = None,
        parent_file_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        asset_id: Optional[str] = None,
        interaction_id: Optional[str] = None,
    ) -> int:
        """Insert or update an image/SVG record and return its row ID."""
        metadata_json = json.dumps(metadata or {})
        now = datetime.now()

        if file_id and expires_at is None:
            expires_at = now + timedelta(hours=48)

        with sqlite3.connect(self.db_path) as conn:
            existing = conn.execute(
                "SELECT id, asset_id FROM images WHERE path = ?", (path,)
            ).fetchone()

            if existing:
                resolved_asset_id = asset_id or existing[1] or self.generate_asset_id()
                conn.execute(
                    """
                    UPDATE images
                    SET asset_id = ?, thumb_path = ?, mime_type = ?, width = ?, height = ?,
                        size_bytes = ?, file_id = ?, file_uri = ?, expires_at = ?,
                        parent_file_id = ?, interaction_id = ?, metadata = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        resolved_asset_id,
                        thumb_path,
                        mime_type,
                        width,
                        height,
                        size_bytes,
                        file_id,
                        file_uri,
                        expires_at,
                        parent_file_id,
                        interaction_id,
                        metadata_json,
                        now,
                        existing[0],
                    ),
                )
                record_id = existing[0]
            else:
                resolved_asset_id = asset_id or self.generate_asset_id()
                cursor = conn.execute(
                    """
                    INSERT INTO images
                    (asset_id, path, thumb_path, mime_type, width, height, size_bytes,
                     file_id, file_uri, expires_at, parent_file_id, interaction_id,
                     metadata, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        resolved_asset_id,
                        path,
                        thumb_path,
                        mime_type,
                        width,
                        height,
                        size_bytes,
                        file_id,
                        file_uri,
                        expires_at,
                        parent_file_id,
                        interaction_id,
                        metadata_json,
                        now,
                        now,
                    ),
                )
                record_id = cursor.lastrowid

            conn.commit()
            return record_id

    def get_by_asset_id(self, asset_id: str) -> Optional[ImageRecord]:
        """Get image record by public asset_id."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM images WHERE asset_id = ?", (asset_id,)
            ).fetchone()
            return self._row_to_record(row) if row else None

    def get_by_interaction_id(self, interaction_id: str) -> Optional[ImageRecord]:
        """The first raster output of an interaction."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM images WHERE interaction_id = ? AND width > 0 ORDER BY id LIMIT 1",
                (interaction_id,),
            ).fetchone()
            return self._row_to_record(row) if row else None

    def set_metadata(self, asset_id: str, **values: Any) -> None:
        """Merge values into one record's metadata."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE images SET metadata = json_patch(COALESCE(metadata, '{}'), ?) "
                "WHERE asset_id = ?",
                (json.dumps(values), asset_id),
            )

    def catalog_records(self) -> Dict[str, Dict[str, Any]]:
        """Metadata of locally known catalog images, keyed by catalog id."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT metadata FROM images WHERE json_extract(metadata, '$.catalog_id') IS NOT NULL "
                "ORDER BY id"
            ).fetchall()
        records: Dict[str, Dict[str, Any]] = {}
        for (raw,) in rows:
            meta = json.loads(raw)
            # The generating record comes first; later imports of the same id do not replace it.
            records.setdefault(meta["catalog_id"], meta)
        return records

    def annotate_catalog_image(
        self, catalog_id: str, tags: List[str], subject: Optional[str]
    ) -> Dict[str, Any]:
        """Add tags or a subject to a catalog image, in this server's index."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS catalog_notes "
                "(catalog_id TEXT PRIMARY KEY, tags TEXT, subject TEXT)"
            )
            row = conn.execute(
                "SELECT tags, subject FROM catalog_notes WHERE catalog_id = ?", (catalog_id,)
            ).fetchone()
            merged = sorted(set(json.loads(row[0]) if row else []) | set(tags))
            subject = subject or (row[1] if row else None)
            conn.execute(
                "INSERT OR REPLACE INTO catalog_notes VALUES (?, ?, ?)",
                (catalog_id, json.dumps(merged), subject),
            )
        return {"catalog_id": catalog_id, "tags": merged, "subject": subject}

    def catalog_notes(self) -> Dict[str, Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            if not conn.execute(
                "SELECT 1 FROM sqlite_master WHERE name = 'catalog_notes'"
            ).fetchone():
                return {}
            rows = conn.execute("SELECT catalog_id, tags, subject FROM catalog_notes").fetchall()
        return {cid: {"tags": json.loads(tags), "subject": subject} for cid, tags, subject in rows}

    def get_by_file_id(self, file_id: str) -> Optional[ImageRecord]:
        """Get image record by Files API file_id."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM images WHERE file_id = ?", (file_id,)
            ).fetchone()
            return self._row_to_record(row) if row else None

    def get_by_path(self, path: str) -> Optional[ImageRecord]:
        """Get image record by local file path."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM images WHERE path = ?", (path,)).fetchone()
            return self._row_to_record(row) if row else None

    def get_by_id(self, record_id: int) -> Optional[ImageRecord]:
        """Get image record by database ID."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM images WHERE id = ?", (record_id,)).fetchone()
            return self._row_to_record(row) if row else None

    def list_expired_files(self, buffer_minutes: int = 30) -> List[ImageRecord]:
        cutoff_time = datetime.now() + timedelta(minutes=buffer_minutes)
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT * FROM images
                WHERE file_id IS NOT NULL
                  AND expires_at IS NOT NULL
                  AND expires_at <= ?
                ORDER BY expires_at ASC
                """,
                (cutoff_time,),
            ).fetchall()
            return [self._row_to_record(row) for row in rows]

    def update_files_api_info(
        self, record_id: int, file_id: str, file_uri: str, expires_at: Optional[datetime] = None
    ) -> bool:
        if expires_at is None:
            expires_at = datetime.now() + timedelta(hours=48)

        with sqlite3.connect(self.db_path) as conn:
            result = conn.execute(
                """
                UPDATE images
                SET file_id = ?, file_uri = ?, expires_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (file_id, file_uri, expires_at, datetime.now(), record_id),
            )
            conn.commit()
            return result.rowcount > 0

    def clear_files_api_info(self, record_id: int) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            result = conn.execute(
                """
                UPDATE images
                SET file_id = NULL, file_uri = NULL, expires_at = NULL, updated_at = ?
                WHERE id = ?
                """,
                (datetime.now(), record_id),
            )
            conn.commit()
            return result.rowcount > 0

    def get_usage_stats(self) -> Dict[str, Any]:
        with sqlite3.connect(self.db_path) as conn:
            stats_row = conn.execute("""
                SELECT
                    COUNT(*) as total_images,
                    SUM(size_bytes) as total_size_bytes,
                    COUNT(CASE WHEN file_id IS NOT NULL THEN 1 END) as uploaded_to_files_api,
                    COUNT(CASE WHEN parent_file_id IS NOT NULL THEN 1 END) as edited_images
                FROM images
            """).fetchone()

            now = datetime.now()
            expiration_row = conn.execute(
                """
                SELECT
                    COUNT(CASE WHEN expires_at IS NOT NULL AND expires_at <= ? THEN 1 END) as expired,
                    COUNT(CASE WHEN expires_at IS NOT NULL AND expires_at > ? THEN 1 END) as active
                FROM images
                """,
                (now, now),
            ).fetchone()

            return {
                "total_images": stats_row[0],
                "total_size_bytes": stats_row[1] or 0,
                "total_size_mb": round((stats_row[1] or 0) / (1024 * 1024), 2),
                "uploaded_to_files_api": stats_row[2],
                "edited_images": stats_row[3],
                "files_api_expired": expiration_row[0],
                "files_api_active": expiration_row[1],
            }

    def cleanup_missing_files(self) -> int:
        removed_count = 0
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            all_records = conn.execute("SELECT * FROM images").fetchall()

            for row in all_records:
                record = self._row_to_record(row)
                main_exists = os.path.exists(record.path)
                thumb_exists = (not record.thumb_path) or os.path.exists(record.thumb_path)
                if not main_exists or not thumb_exists:
                    conn.execute("DELETE FROM images WHERE id = ?", (record.id,))
                    removed_count += 1

            conn.commit()
        return removed_count

    def _row_to_record(self, row: sqlite3.Row) -> ImageRecord:
        metadata = json.loads(row["metadata"]) if row["metadata"] else {}
        created_at = datetime.fromisoformat(row["created_at"]) if row["created_at"] else None
        updated_at = datetime.fromisoformat(row["updated_at"]) if row["updated_at"] else None
        expires_at = datetime.fromisoformat(row["expires_at"]) if row["expires_at"] else None
        keys = row.keys()
        return ImageRecord(
            id=row["id"],
            path=row["path"],
            thumb_path=row["thumb_path"],
            mime_type=row["mime_type"],
            width=row["width"],
            height=row["height"],
            size_bytes=row["size_bytes"],
            file_id=row["file_id"],
            file_uri=row["file_uri"],
            expires_at=expires_at,
            parent_file_id=row["parent_file_id"],
            metadata=metadata,
            created_at=created_at,
            updated_at=updated_at,
            asset_id=row["asset_id"] if "asset_id" in keys else None,
            interaction_id=row["interaction_id"] if "interaction_id" in keys else None,
        )
