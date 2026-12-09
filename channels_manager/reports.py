from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .db import DEFAULT_DB_PATH, db_session, loads_json, row_to_dict
from .models import DEFAULT_PILLAR_MIX, POSTING_GUIDANCE


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    # accept Z
    v = value.replace("Z", "+00:00")
    dt = datetime.fromisoformat(v)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _period_bounds(days: int, end: datetime | None = None) -> tuple[datetime, datetime]:
    end_dt = end or datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=days)
    return start_dt, end_dt


def _fetch_content_with_latest_metric(
    *,
    db_path: Path | str = DEFAULT_DB_PATH,
    platform: str | None = None,
    account_id: int | None = None,
    days: int = 7,
) -> list[dict[str, Any]]:
    start, end = _period_bounds(days)
    q = """
        SELECT c.*, m.views, m.impressions, m.ctr, m.avg_view_duration_sec, m.retention_pct,
               m.likes, m.comments, m.shares, m.saves, m.followers_gained, m.watch_time_minutes,
               m.profile_visits, m.link_clicks, m.revenue, m.captured_at AS metrics_captured_at
        FROM content c
        LEFT JOIN metrics m ON m.id = (
            SELECT id FROM metrics WHERE content_id = c.id ORDER BY captured_at DESC, id DESC LIMIT 1
        )
        WHERE c.status = 'published'
          AND c.published_at IS NOT NULL
          AND c.published_at >= ?
          AND c.published_at <= ?
    """
    args: list[Any] = [start.isoformat(), end.isoformat()]
    if platform:
        q += " AND c.platform = ?"
        args.append(platform)
    if account_id is not None:
        q += " AND c.account_id = ?"
        args.append(account_id)
    q += " ORDER BY c.published_at DESC"
    with db_session(db_path) as conn:
        rows = conn.execute(q, args).fetchall()
    items = [row_to_dict(r) for r in rows]
    for it in items:
        it["tags"] = loads_json(it.get("tags"))
        it["hashtags"] = loads_json(it.get("hashtags"))
        it["mentions"] = loads_json(it.get("mentions"))
    return items  # type: ignore[return-value]


def _score(item: dict[str, Any]) -> float:
    # Simple composite score for ranking (not a platform truth). Shares/saves weighted higher.
    views = float(item.get("views") or 0)
    likes = float(item.get("likes") or 0)
    comments = float(item.get("comments") or 0)
    shares = float(item.get("shares") or 0)
    saves = float(item.get("saves") or 0)
    followers = float(item.get("followers_gained") or 0)
    ctr = float(item.get("ctr") or 0)
    retention = float(item.get("retention_pct") or 0)
    return views * 0.01 + likes + comments * 2 + shares * 3 + saves * 3 + followers * 5 + ctr * 10 + retention * 2


def _summarize(items: list[dict[str, Any]]) -> dict[str, Any]:
    def avg(key: str) -> float | None:
        vals = [float(i[key]) for i in items if i.get(key) is not None]
        return round(sum(vals) / len(vals), 3) if vals else None

    totals = {}
    for k in ("views", "impressions", "likes", "comments", "shares", "saves", "followers_gained", "profile_visits", "link_clicks"):
        vals = [int(i[k]) for i in items if i.get(k) is not None]
        totals[k] = sum(vals) if vals else 0
    return {
        "posts": len(items),
        "totals": totals,
        "avg_ctr": avg("ctr"),
        "avg_retention_pct": avg("retention_pct"),
        "avg_view_duration_sec": avg("avg_view_duration_sec"),
    }


def _pick_top_bottom(items: list[dict[str, Any]], n: int = 3) -> dict[str, list[dict[str, Any]]]:
    ranked = sorted(items, key=_score, reverse=True)
    top = ranked[:n]
    bottom = list(reversed(ranked[-n:])) if len(ranked) > n else []
    def slim(x: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": x["id"],
            "platform": x["platform"],
            "title_or_caption": x.get("title") or x.get("caption"),
            "pillar": x.get("pillar"),
            "published_at": x.get("published_at"),
            "views": x.get("views"),
            "ctr": x.get("ctr"),
            "retention_pct": x.get("retention_pct"),
            "likes": x.get("likes"),
            "comments": x.get("comments"),
            "shares": x.get("shares"),
            "saves": x.get("saves"),
            "followers_gained": x.get("followers_gained"),
            "result_link": x.get("result_link"),
            "score": round(_score(x), 2),
        }
    return {"top": [slim(x) for x in top], "bottom": [slim(x) for x in bottom]}


def weekly_report(
    *,
    db_path: Path | str = DEFAULT_DB_PATH,
    platform: str | None = None,
    account_id: int | None = None,
) -> dict[str, Any]:
    items = _fetch_content_with_latest_metric(db_path=db_path, platform=platform, account_id=account_id, days=7)
    report = {
        "period": "last_7_days",
        "platform": platform or "all",
        "account_id": account_id,
        "summary": _summarize(items),
        "ranking": _pick_top_bottom(items, n=3),
        "posting_guidance": POSTING_GUIDANCE.get(platform) if platform in POSTING_GUIDANCE else POSTING_GUIDANCE,
        "next_actions": [
            "Repeat patterns from top 3 (topic, hook, format, length, time).",
            "Diagnose bottom 3: hook/CTR/retention/topic/timing - change one thing at a time.",
            "Plan next week's calendar and keep 2-4 weeks batched.",
            "Reply to comments/DMs within 1-2 hours of posting.",
        ],
        "note": "Ranking uses a simple composite score; always interpret with platform context (CTR/retention for YouTube, watch time/rewatches/shares for TikTok).",
    }
    return report


def monthly_report(
    *,
    db_path: Path | str = DEFAULT_DB_PATH,
    platform: str | None = None,
    account_id: int | None = None,
) -> dict[str, Any]:
    items = _fetch_content_with_latest_metric(db_path=db_path, platform=platform, account_id=account_id, days=30)
    by_pillar = Counter((i.get("pillar") or "uncategorized") for i in items)
    by_format = Counter((i.get("format") or "unknown") for i in items)
    report = {
        "period": "last_30_days",
        "platform": platform or "all",
        "account_id": account_id,
        "summary": _summarize(items),
        "ranking": _pick_top_bottom(items, n=5),
        "by_pillar": dict(by_pillar),
        "by_format": dict(by_format),
        "recommendations": [
            "Do more of what grew; stop or rework what didn't (data decides).",
            "Re-check audience active hours and retest posting slots quarterly.",
            "Review competitors' best formats/hooks and update swipe file.",
            "Keep content mix near 70% proven / 20% variation / 10% experiment.",
        ],
        "posting_guidance": POSTING_GUIDANCE.get(platform) if platform in POSTING_GUIDANCE else POSTING_GUIDANCE,
    }
    return report


def content_mix_report(
    *,
    db_path: Path | str = DEFAULT_DB_PATH,
    platform: str | None = None,
    account_id: int | None = None,
    days: int = 30,
) -> dict[str, Any]:
    # Uses scheduled/published/draft content in window as the plan mix (not only published).
    # Window includes recent past and upcoming items so the calendar mix is visible.
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days)
    end = now + timedelta(days=days)
    q = """
        SELECT pillar, status, platform FROM content
        WHERE COALESCE(scheduled_at, created_at) >= ? AND COALESCE(scheduled_at, created_at) <= ?
    """
    args: list[Any] = [start.isoformat(), end.isoformat()]
    if platform:
        q += " AND platform = ?"
        args.append(platform)
    if account_id is not None:
        q += " AND account_id = ?"
        args.append(account_id)
    with db_session(db_path) as conn:
        rows = conn.execute(q, args).fetchall()
    items = [row_to_dict(r) for r in rows]
    total = len(items) or 1
    counts = Counter((i.get("pillar") or "uncategorized") for i in items)
    actual = {k: round(v / total, 3) for k, v in counts.items()}
    return {
        "period_days": days,
        "total_items": len(items),
        "actual_mix": actual,
        "target_mix": DEFAULT_PILLAR_MIX,
        "by_status": dict(Counter(i.get("status") or "unknown" for i in items)),
        "note": "Aim for ~70% proven, 20% variation, 10% experiment. Tag content with pillar=proven|variation|experiment (or your own pillars) to track.",
    }
