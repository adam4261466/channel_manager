from __future__ import annotations

from pathlib import Path
from typing import Any

from .db import DEFAULT_DB_PATH, db_session, dumps_json, loads_json, row_to_dict, utc_now
from .models import (
    CONTENT_STATUSES,
    IDEA_STATUSES,
    PLATFORMS,
    QUALITY_CHECKLIST,
    TIKTOK_FIELDS,
    YOUTUBE_FIELDS,
)


def _validate_platform(platform: str | None, allow_none: bool = False) -> str | None:
    if platform is None and allow_none:
        return None
    if platform not in PLATFORMS:
        raise ValueError(f"platform must be one of {PLATFORMS}")
    return platform


def _validate_status(status: str, allowed: tuple[str, ...], label: str) -> str:
    if status not in allowed:
        raise ValueError(f"{label} must be one of {allowed}")
    return status


def _normalize_list(value: Any) -> list[str] | None:
    if value is None:
        return None
    if isinstance(value, str):
        # allow comma or newline separated
        parts = [p.strip() for p in value.replace("\n", ",").split(",")]
        return [p for p in parts if p]
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    raise ValueError("expected list or comma-separated string")


def _bool_to_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return 1 if value else 0
    if isinstance(value, str):
        v = value.strip().lower()
        if v in {"1", "true", "yes", "y", "on"}:
            return 1
        if v in {"0", "false", "no", "n", "off"}:
            return 0
    raise ValueError(f"invalid boolean value: {value!r}")


# -------------------- accounts --------------------

def add_account(
    name: str,
    platform: str,
    profile_path: str | None = None,
    *,
    handle: str | None = None,
    timezone: str = "UTC",
    niche: str | None = None,
    audience: str | None = None,
    goal: str | None = None,
    notes: str | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    _validate_platform(platform)
    now = utc_now()
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO accounts (name, platform, profile_path, handle, timezone, niche, audience, goal, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (name.strip(), platform, profile_path, handle, timezone, niche, audience, goal, notes, now),
        )
        row = conn.execute("SELECT * FROM accounts WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_dict(row)  # type: ignore[return-value]


def list_accounts(
    *,
    platform: str | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    _validate_platform(platform, allow_none=True)
    q = "SELECT * FROM accounts"
    args: list[Any] = []
    if platform:
        q += " WHERE platform = ?"
        args.append(platform)
    q += " ORDER BY platform, name"
    with db_session(db_path) as conn:
        rows = conn.execute(q, args).fetchall()
    return [row_to_dict(r) for r in rows]  # type: ignore[misc]


def get_account(account_id: int, db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
    return row_to_dict(row)


# -------------------- ideas --------------------

def add_idea(
    *,
    title: str,
    account_id: int | None = None,
    platform: str | None = None,
    pillar: str | None = None,
    format: str | None = None,
    hook: str | None = None,
    angle: str | None = None,
    source: str | None = None,
    status: str = "new",
    priority: int = 3,
    notes: str | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    _validate_platform(platform, allow_none=True)
    _validate_status(status, IDEA_STATUSES, "idea status")
    now = utc_now()
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO ideas (account_id, platform, pillar, format, hook, title, angle, source, status, priority, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (account_id, platform, pillar, format, hook, title.strip(), angle, source, status, priority, notes, now, now),
        )
        row = conn.execute("SELECT * FROM ideas WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_dict(row)  # type: ignore[return-value]


def list_ideas(
    *,
    account_id: int | None = None,
    platform: str | None = None,
    status: str | None = None,
    pillar: str | None = None,
    limit: int = 200,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    _validate_platform(platform, allow_none=True)
    if status:
        _validate_status(status, IDEA_STATUSES, "idea status")
    q = "SELECT * FROM ideas WHERE 1=1"
    args: list[Any] = []
    if account_id is not None:
        q += " AND account_id = ?"
        args.append(account_id)
    if platform:
        q += " AND platform = ?"
        args.append(platform)
    if status:
        q += " AND status = ?"
        args.append(status)
    if pillar:
        q += " AND pillar = ?"
        args.append(pillar)
    q += " ORDER BY priority ASC, updated_at DESC LIMIT ?"
    args.append(limit)
    with db_session(db_path) as conn:
        rows = conn.execute(q, args).fetchall()
    return [row_to_dict(r) for r in rows]  # type: ignore[misc]


def update_idea(idea_id: int, db_path: Path | str = DEFAULT_DB_PATH, **fields: Any) -> dict[str, Any]:
    if not fields:
        return get_idea(idea_id, db_path)  # type: ignore[return-value]
    if "platform" in fields:
        _validate_platform(fields["platform"], allow_none=True)
    if "status" in fields:
        _validate_status(fields["status"], IDEA_STATUSES, "idea status")
    allowed = {"account_id", "platform", "pillar", "format", "hook", "title", "angle", "source", "status", "priority", "notes"}
    bad = set(fields) - allowed
    if bad:
        raise ValueError(f"unknown idea fields: {sorted(bad)}")
    sets = ", ".join([f"{k} = ?" for k in fields])
    args = list(fields.values()) + [utc_now(), idea_id]
    with db_session(db_path) as conn:
        conn.execute(f"UPDATE ideas SET {sets}, updated_at = ? WHERE id = ?", args)
        row = conn.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
    if row is None:
        raise KeyError(f"idea not found: {idea_id}")
    return row_to_dict(row)  # type: ignore[return-value]


def get_idea(idea_id: int, db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
    return row_to_dict(row)


# -------------------- content --------------------

def _default_checklist(platform: str) -> list[dict[str, Any]]:
    return [{"item": item, "done": False} for item in QUALITY_CHECKLIST.get(platform, [])]


def _normalize_content_fields(platform: str, data: dict[str, Any]) -> dict[str, Any]:
    out = dict(data)
    if "tags" in out:
        out["tags"] = dumps_json(_normalize_list(out["tags"]))
    if "hashtags" in out:
        out["hashtags"] = dumps_json(_normalize_list(out["hashtags"]))
    if "mentions" in out:
        out["mentions"] = dumps_json(_normalize_list(out["mentions"]))
    for b in ("made_for_kids", "altered_content", "allow_comments", "allow_duet", "allow_stitch", "ai_generated_content"):
        if b in out:
            out[b] = _bool_to_int(out[b])
    # map common thumbnail/cover
    if "cover_path" in out:
        out["thumbnail_or_cover_path"] = out.pop("cover_path")
    if "thumbnail_path" in out:
        out["thumbnail_or_cover_path"] = out.pop("thumbnail_path")
    # convenience: allow 'tags' as string for tiktok -> hashtags
    if platform == "tiktok" and "tags" in out and "hashtags" not in out:
        out["hashtags"] = out.pop("tags")
    # keep only known columns
    allowed = {
        "account_id", "idea_id", "platform", "status", "pillar", "format", "video_path",
        "thumbnail_or_cover_path", "scheduled_at", "timezone", "language", "visibility",
        "result_link", "error_message", "title", "description", "tags", "playlist", "category",
        "made_for_kids", "altered_content", "subtitles_path", "comments_setting", "caption",
        "hashtags", "mentions", "allow_comments", "allow_duet", "allow_stitch", "ai_generated_content",
        "owner", "notes", "hook", "publish_checklist", "published_at",
    }
    bad = set(out) - allowed
    if bad:
        raise ValueError(f"unknown content fields for {platform}: {sorted(bad)}")
    return out
def add_content(
    *,
    platform: str,
    account_id: int | None = None,
    idea_id: int | None = None,
    status: str = "draft",
    db_path: Path | str = DEFAULT_DB_PATH,
    **fields: Any,
) -> dict[str, Any]:
    _validate_platform(platform)
    _validate_status(status, CONTENT_STATUSES, "content status")
    data = _normalize_content_fields(platform, {"platform": platform, "account_id": account_id, "idea_id": idea_id, "status": status, **fields})
    if "publish_checklist" not in data:
        data["publish_checklist"] = dumps_json(_default_checklist(platform))
    elif not isinstance(data["publish_checklist"], str):
        data["publish_checklist"] = dumps_json(data["publish_checklist"])
    now = utc_now()
    cols = list(data.keys())
    placeholders = ", ".join(["?"] * len(cols))
    sql = f"INSERT INTO content ({', '.join(cols)}, created_at, updated_at) VALUES ({placeholders}, ?, ?)"
    args = [data[c] for c in cols] + [now, now]
    with db_session(db_path) as conn:
        cur = conn.execute(sql, args)
        # if linked to an idea, mark idea as planned
        if idea_id is not None:
            conn.execute("UPDATE ideas SET status = CASE WHEN status='new' THEN 'planned' ELSE status END, updated_at=? WHERE id=?", (now, idea_id))
        row = conn.execute("SELECT * FROM content WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _hydrate_content(row_to_dict(row))  # type: ignore[arg-type]


def update_content(content_id: int, db_path: Path | str = DEFAULT_DB_PATH, **fields: Any) -> dict[str, Any]:
    existing = get_content(content_id, db_path=db_path)
    if existing is None:
        raise KeyError(f"content not found: {content_id}")
    platform = fields.get("platform", existing["platform"])
    _validate_platform(platform)
    if "status" in fields:
        _validate_status(fields["status"], CONTENT_STATUSES, "content status")
    data = _normalize_content_fields(platform, fields)
    if not data:
        return existing
    if "publish_checklist" in data and not isinstance(data["publish_checklist"], str):
        data["publish_checklist"] = dumps_json(data["publish_checklist"])
    # auto timestamp on publish
    if data.get("status") == "published" and not data.get("published_at") and not existing.get("published_at"):
        data["published_at"] = utc_now()
    sets = ", ".join([f"{k} = ?" for k in data])
    args = list(data.values()) + [utc_now(), content_id]
    with db_session(db_path) as conn:
        conn.execute(f"UPDATE content SET {sets}, updated_at = ? WHERE id = ?", args)
        row = conn.execute("SELECT * FROM content WHERE id = ?", (content_id,)).fetchone()
    return _hydrate_content(row_to_dict(row))  # type: ignore[arg-type]


def set_status(
    content_id: int,
    status: str,
    *,
    result_link: str | None = None,
    error_message: str | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    fields: dict[str, Any] = {"status": status}
    if result_link is not None:
        fields["result_link"] = result_link
    if error_message is not None:
        fields["error_message"] = error_message
    if status == "published":
        fields["published_at"] = utc_now()
        fields["error_message"] = None
    if status == "failed" and error_message is None:
        fields["error_message"] = fields.get("error_message") or "Unknown failure"
    return update_content(content_id, db_path=db_path, **fields)


def get_content(content_id: int, db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM content WHERE id = ?", (content_id,)).fetchone()
    return _hydrate_content(row_to_dict(row)) if row else None


def list_content(
    *,
    account_id: int | None = None,
    platform: str | None = None,
    status: str | None = None,
    pillar: str | None = None,
    scheduled_from: str | None = None,
    scheduled_to: str | None = None,
    limit: int = 500,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    _validate_platform(platform, allow_none=True)
    if status:
        _validate_status(status, CONTENT_STATUSES, "content status")
    q = "SELECT * FROM content WHERE 1=1"
    args: list[Any] = []
    if account_id is not None:
        q += " AND account_id = ?"
        args.append(account_id)
    if platform:
        q += " AND platform = ?"
        args.append(platform)
    if status:
        q += " AND status = ?"
        args.append(status)
    if pillar:
        q += " AND pillar = ?"
        args.append(pillar)
    if scheduled_from:
        q += " AND scheduled_at >= ?"
        args.append(scheduled_from)
    if scheduled_to:
        q += " AND scheduled_at <= ?"
        args.append(scheduled_to)
    q += " ORDER BY COALESCE(scheduled_at, updated_at) DESC, id DESC LIMIT ?"
    args.append(limit)
    with db_session(db_path) as conn:
        rows = conn.execute(q, args).fetchall()
    return [_hydrate_content(row_to_dict(r)) for r in rows]  # type: ignore[misc]


def _hydrate_content(item: dict[str, Any] | None) -> dict[str, Any] | None:
    if item is None:
        return None
    for key in ("tags", "hashtags", "mentions", "publish_checklist"):
        if key in item:
            item[key] = loads_json(item.get(key))
    for key in ("made_for_kids", "altered_content", "allow_comments", "allow_duet", "allow_stitch", "ai_generated_content"):
        if key in item and item[key] is not None:
            item[key] = bool(item[key])
    return item


# -------------------- metrics --------------------

def add_metric(
    content_id: int,
    *,
    captured_at: str | None = None,
    source: str = "manual",
    db_path: Path | str = DEFAULT_DB_PATH,
    **metrics: Any,
) -> dict[str, Any]:
    allowed = {
        "views", "impressions", "ctr", "avg_view_duration_sec", "retention_pct", "likes", "comments",
        "shares", "saves", "followers_gained", "watch_time_minutes", "profile_visits", "link_clicks", "revenue", "notes",
    }
    bad = set(metrics) - allowed
    if bad:
        raise ValueError(f"unknown metric fields: {sorted(bad)}")
    captured_at = captured_at or utc_now()
    cols = ["content_id", "captured_at", "source"] + list(metrics.keys())
    vals = [content_id, captured_at, source] + list(metrics.values())
    placeholders = ", ".join(["?"] * len(cols))
    with db_session(db_path) as conn:
        # ensure content exists
        exists = conn.execute("SELECT 1 FROM content WHERE id = ?", (content_id,)).fetchone()
        if not exists:
            raise KeyError(f"content not found: {content_id}")
        cur = conn.execute(f"INSERT INTO metrics ({', '.join(cols)}) VALUES ({placeholders})", vals)
        row = conn.execute("SELECT * FROM metrics WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_dict(row)  # type: ignore[return-value]


def list_metrics(content_id: int, *, db_path: Path | str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM metrics WHERE content_id = ? ORDER BY captured_at DESC, id DESC",
            (content_id,),
        ).fetchall()
    return [row_to_dict(r) for r in rows]  # type: ignore[misc]


def get_latest_metrics(content_id: int, *, db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM metrics WHERE content_id = ? ORDER BY captured_at DESC, id DESC LIMIT 1",
            (content_id,),
        ).fetchone()
    return row_to_dict(row)
