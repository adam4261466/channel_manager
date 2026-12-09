from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "content_manager.db"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _connect(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def db_session(db_path: Path | str = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    conn = _connect(db_path)
    try:
        init_db(conn)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            platform TEXT NOT NULL CHECK(platform IN ('youtube', 'tiktok')),
            profile_path TEXT,
            handle TEXT,
            timezone TEXT DEFAULT 'UTC',
            niche TEXT,
            audience TEXT,
            goal TEXT,
            notes TEXT,
            created_at TEXT NOT NULL,
            UNIQUE(name, platform)
        );

        CREATE TABLE IF NOT EXISTS ideas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
            platform TEXT CHECK(platform IN ('youtube', 'tiktok') OR platform IS NULL),
            pillar TEXT,
            format TEXT,
            hook TEXT,
            title TEXT,
            angle TEXT,
            source TEXT,
            status TEXT NOT NULL DEFAULT 'new',
            priority INTEGER DEFAULT 3,
            notes TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS content (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
            idea_id INTEGER REFERENCES ideas(id) ON DELETE SET NULL,
            platform TEXT NOT NULL CHECK(platform IN ('youtube', 'tiktok')),
            status TEXT NOT NULL DEFAULT 'draft',
            pillar TEXT,
            format TEXT,

            -- common
            video_path TEXT,
            thumbnail_or_cover_path TEXT,
            scheduled_at TEXT,
            timezone TEXT,
            language TEXT,
            visibility TEXT,
            result_link TEXT,
            error_message TEXT,

            -- youtube
            title TEXT,
            description TEXT,
            tags TEXT, -- JSON list
            playlist TEXT,
            category TEXT,
            made_for_kids INTEGER, -- 0/1/null
            altered_content INTEGER, -- 0/1/null
            subtitles_path TEXT,
            comments_setting TEXT,

            -- tiktok
            caption TEXT,
            hashtags TEXT, -- JSON list
            mentions TEXT, -- JSON list
            allow_comments INTEGER, -- 0/1/null
            allow_duet INTEGER, -- 0/1/null
            allow_stitch INTEGER, -- 0/1/null
            ai_generated_content INTEGER, -- 0/1/null

            -- manager/meta
            owner TEXT,
            notes TEXT,
            hook TEXT,
            publish_checklist TEXT, -- JSON list of {item,done}
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            published_at TEXT
        );

        CREATE TABLE IF NOT EXISTS metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content_id INTEGER NOT NULL REFERENCES content(id) ON DELETE CASCADE,
            captured_at TEXT NOT NULL,
            source TEXT DEFAULT 'manual',
            views INTEGER,
            impressions INTEGER,
            ctr REAL,
            avg_view_duration_sec REAL,
            retention_pct REAL,
            likes INTEGER,
            comments INTEGER,
            shares INTEGER,
            saves INTEGER,
            followers_gained INTEGER,
            watch_time_minutes REAL,
            profile_visits INTEGER,
            link_clicks INTEGER,
            revenue REAL,
            notes TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_content_platform_status ON content(platform, status);
        CREATE INDEX IF NOT EXISTS idx_content_scheduled_at ON content(scheduled_at);
        CREATE INDEX IF NOT EXISTS idx_content_account ON content(account_id);
        CREATE INDEX IF NOT EXISTS idx_ideas_status ON ideas(status);
        CREATE INDEX IF NOT EXISTS idx_metrics_content ON metrics(content_id);
        """
    )


def dumps_json(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False)


def loads_json(value: str | None, default: Any = None) -> Any:
    if value is None or value == "":
        return default
    return json.loads(value)


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)
