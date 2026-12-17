import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from os import getenv
from pathlib import Path
from typing import NamedTuple

DEFAULT_DB = Path(__file__).resolve().parents[3] / "cache" / "pipeline.sqlite3"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS pipeline_steps (
    platform    TEXT NOT NULL,
    video_id    TEXT NOT NULL,
    source_lang TEXT NOT NULL,
    target_lang TEXT NOT NULL,
    step        TEXT NOT NULL,
    variant     TEXT NOT NULL,
    payload     TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    PRIMARY KEY (platform, video_id, source_lang, target_lang, step, variant)
)
"""

_KEY_FILTER = "platform=? AND video_id=? AND source_lang=? AND target_lang=?"


class CacheKey(NamedTuple):
    platform: str
    video_id: str
    source_lang: str
    target_lang: str


class StepCache:
    """Output of each successful pipeline step. A missing row means the
    step still has to run."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or getenv("PIPELINE_CACHE_DB") or DEFAULT_DB)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        # One connection per call: requests run on different threads.
        return sqlite3.connect(self.path, timeout=30)

    def get(self, key: CacheKey, step: str, variant: str = "") -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute(
                f"SELECT payload FROM pipeline_steps WHERE {_KEY_FILTER} "
                "AND step=? AND variant=?",
                (*key, step, variant),
            ).fetchone()
        return json.loads(row[0]) if row else None

    def put(
        self, key: CacheKey, step: str, payload: dict, variant: str = ""
    ) -> None:
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO pipeline_steps VALUES (?,?,?,?,?,?,?,?)",
                (
                    *key,
                    step,
                    variant,
                    json.dumps(payload, ensure_ascii=False),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    def clear(self, key: CacheKey) -> int:
        with closing(self._connect()) as db, db:
            return db.execute(
                f"DELETE FROM pipeline_steps WHERE {_KEY_FILTER}", tuple(key)
            ).rowcount
