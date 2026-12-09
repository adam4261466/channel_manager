from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from . import manager, reports
from .db import DEFAULT_DB_PATH
from .models import CONTENT_STATUSES, IDEA_STATUSES, PLATFORMS, POSTING_GUIDANCE, QUALITY_CHECKLIST


def _p(args: Any) -> None:
    print(json.dumps(args, ensure_ascii=False, indent=2, default=str))


def _add_common_db(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="Path to SQLite DB (default: data/content_manager.db)")


def cmd_account_add(args: argparse.Namespace) -> None:
    item = manager.add_account(
        name=args.name,
        platform=args.platform,
        profile_path=args.profile_path,
        handle=args.handle,
        timezone=args.timezone,
        niche=args.niche,
        audience=args.audience,
        goal=args.goal,
        notes=args.notes,
        db_path=args.db,
    )
    _p(item)


def cmd_account_list(args: argparse.Namespace) -> None:
    _p(manager.list_accounts(platform=args.platform, db_path=args.db))


def cmd_idea_add(args: argparse.Namespace) -> None:
    item = manager.add_idea(
        title=args.title,
        account_id=args.account_id,
        platform=args.platform,
        pillar=args.pillar,
        format=args.format,
        hook=args.hook,
        angle=args.angle,
        source=args.source,
        status=args.status,
        priority=args.priority,
        notes=args.notes,
        db_path=args.db,
    )
    _p(item)


def cmd_idea_list(args: argparse.Namespace) -> None:
    _p(
        manager.list_ideas(
            account_id=args.account_id,
            platform=args.platform,
            status=args.status,
            pillar=args.pillar,
            limit=args.limit,
            db_path=args.db,
        )
    )


def cmd_idea_update(args: argparse.Namespace) -> None:
    fields = {k: v for k, v in vars(args).items() if k in {"account_id","platform","pillar","format","hook","title","angle","source","status","priority","notes"} and v is not None}
    _p(manager.update_idea(args.id, db_path=args.db, **fields))


def cmd_content_add(args: argparse.Namespace) -> None:
    fields: dict[str, Any] = {}
    # common
    for k in ("video_path","scheduled_at","timezone","language","visibility","owner","notes","hook","pillar","format","result_link","error_message"):
        v = getattr(args, k, None)
        if v is not None:
            fields[k] = v
    # youtube
    for k in ("title","description","tags","thumbnail_path","playlist","category","made_for_kids","altered_content","subtitles_path","comments_setting"):
        v = getattr(args, k, None)
        if v is not None:
            fields[k] = v
    # tiktok
    for k in ("caption","hashtags","mentions","cover_path","allow_comments","allow_duet","allow_stitch","ai_generated_content"):
        v = getattr(args, k, None)
        if v is not None:
            fields[k] = v
    item = manager.add_content(
        platform=args.platform,
        account_id=args.account_id,
        idea_id=args.idea_id,
        status=args.status,
        db_path=args.db,
        **fields,
    )
    _p(item)


def cmd_content_update(args: argparse.Namespace) -> None:
    skip = {"cmd", "db", "id"}
    fields = {k: v for k, v in vars(args).items() if k not in skip and v is not None}
    _p(manager.update_content(args.id, db_path=args.db, **fields))


def cmd_content_list(args: argparse.Namespace) -> None:
    _p(
        manager.list_content(
            account_id=args.account_id,
            platform=args.platform,
            status=args.status,
            pillar=args.pillar,
            scheduled_from=args.scheduled_from,
            scheduled_to=args.scheduled_to,
            limit=args.limit,
            db_path=args.db,
        )
    )


def cmd_content_show(args: argparse.Namespace) -> None:
    item = manager.get_content(args.id, db_path=args.db)
    if item is None:
        print(json.dumps({"error": "not_found", "id": args.id}))
        sys.exit(1)
    _p(item)


def cmd_content_set_status(args: argparse.Namespace) -> None:
    _p(manager.set_status(args.id, args.status, result_link=args.result_link, error_message=args.error_message, db_path=args.db))


def cmd_metric_add(args: argparse.Namespace) -> None:
    fields = {
        k: v for k, v in vars(args).items()
        if k not in {"cmd", "func", "db", "content_id", "captured_at", "source"} and v is not None
    }
    _p(manager.add_metric(args.content_id, captured_at=args.captured_at, source=args.source, db_path=args.db, **fields))


def cmd_metric_list(args: argparse.Namespace) -> None:
    _p(manager.list_metrics(args.content_id, db_path=args.db))


def cmd_report_weekly(args: argparse.Namespace) -> None:
    _p(reports.weekly_report(db_path=args.db, platform=args.platform, account_id=args.account_id))


def cmd_report_monthly(args: argparse.Namespace) -> None:
    _p(reports.monthly_report(db_path=args.db, platform=args.platform, account_id=args.account_id))


def cmd_report_mix(args: argparse.Namespace) -> None:
    _p(reports.content_mix_report(db_path=args.db, platform=args.platform, account_id=args.account_id, days=args.days))


def cmd_checklist(args: argparse.Namespace) -> None:
    _p({"platform": args.platform, "checklist": QUALITY_CHECKLIST[args.platform]})


def cmd_guidance(args: argparse.Namespace) -> None:
    if args.platform:
        _p({"platform": args.platform, "guidance": POSTING_GUIDANCE[args.platform]})
    else:
        _p(POSTING_GUIDANCE)


def cmd_serve(args: argparse.Namespace) -> None:
    from .web import serve

    serve(host=args.host, port=args.port, db_path=args.db)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="channels-manager", description="Local content manager for YouTube/TikTok (calendar, idea bank, reports).")
    _add_common_db(p)
    sub = p.add_subparsers(dest="cmd", required=True)

    # accounts
    a = sub.add_parser("account-add", help="Add an account/channel")
    a.add_argument("--name", required=True)
    a.add_argument("--platform", required=True, choices=PLATFORMS)
    a.add_argument("--profile-path", dest="profile_path")
    a.add_argument("--handle")
    a.add_argument("--timezone", default="UTC")
    a.add_argument("--niche")
    a.add_argument("--audience")
    a.add_argument("--goal")
    a.add_argument("--notes")
    a.set_defaults(func=cmd_account_add)

    a = sub.add_parser("account-list", help="List accounts")
    a.add_argument("--platform", choices=PLATFORMS)
    a.set_defaults(func=cmd_account_list)

    # ideas
    i = sub.add_parser("idea-add", help="Add an idea to the idea bank")
    i.add_argument("--title", required=True)
    i.add_argument("--account-id", type=int)
    i.add_argument("--platform", choices=PLATFORMS)
    i.add_argument("--pillar")
    i.add_argument("--format")
    i.add_argument("--hook")
    i.add_argument("--angle")
    i.add_argument("--source")
    i.add_argument("--status", default="new", choices=IDEA_STATUSES)
    i.add_argument("--priority", type=int, default=3)
    i.add_argument("--notes")
    i.set_defaults(func=cmd_idea_add)

    i = sub.add_parser("idea-list", help="List ideas")
    i.add_argument("--account-id", type=int)
    i.add_argument("--platform", choices=PLATFORMS)
    i.add_argument("--status", choices=IDEA_STATUSES)
    i.add_argument("--pillar")
    i.add_argument("--limit", type=int, default=200)
    i.set_defaults(func=cmd_idea_list)

    i = sub.add_parser("idea-update", help="Update an idea")
    i.add_argument("id", type=int)
    i.add_argument("--account-id", type=int)
    i.add_argument("--platform", choices=PLATFORMS)
    i.add_argument("--pillar")
    i.add_argument("--format")
    i.add_argument("--hook")
    i.add_argument("--title")
    i.add_argument("--angle")
    i.add_argument("--source")
    i.add_argument("--status", choices=IDEA_STATUSES)
    i.add_argument("--priority", type=int)
    i.add_argument("--notes")
    i.set_defaults(func=cmd_idea_update)

    # content
    c = sub.add_parser("content-add", help="Add a content item (calendar entry)")
    c.add_argument("--platform", required=True, choices=PLATFORMS)
    c.add_argument("--account-id", type=int)
    c.add_argument("--idea-id", type=int)
    c.add_argument("--status", default="draft", choices=CONTENT_STATUSES)
    c.add_argument("--pillar")
    c.add_argument("--format")
    c.add_argument("--video-path")
    c.add_argument("--scheduled-at", help="ISO datetime, e.g. 2026-12-10T18:00:00")
    c.add_argument("--timezone", help="e.g. Europe/Paris")
    c.add_argument("--language")
    c.add_argument("--visibility")
    c.add_argument("--owner")
    c.add_argument("--notes")
    c.add_argument("--hook")
    c.add_argument("--result-link")
    c.add_argument("--error-message")
    # youtube
    c.add_argument("--title")
    c.add_argument("--description")
    c.add_argument("--tags", help="Comma-separated tags")
    c.add_argument("--thumbnail-path")
    c.add_argument("--playlist")
    c.add_argument("--category")
    c.add_argument("--made-for-kids", help="true/false")
    c.add_argument("--altered-content", help="true/false")
    c.add_argument("--subtitles-path")
    c.add_argument("--comments-setting")
    # tiktok
    c.add_argument("--caption")
    c.add_argument("--hashtags", help="Comma-separated hashtags")
    c.add_argument("--mentions", help="Comma-separated mentions")
    c.add_argument("--cover-path")
    c.add_argument("--allow-comments", help="true/false")
    c.add_argument("--allow-duet", help="true/false")
    c.add_argument("--allow-stitch", help="true/false")
    c.add_argument("--ai-generated-content", help="true/false")
    c.set_defaults(func=cmd_content_add)

    c = sub.add_parser("content-update", help="Update a content item")
    c.add_argument("id", type=int)
    c.add_argument("--status", choices=CONTENT_STATUSES)
    c.add_argument("--pillar")
    c.add_argument("--format")
    c.add_argument("--video-path")
    c.add_argument("--scheduled-at")
    c.add_argument("--timezone")
    c.add_argument("--language")
    c.add_argument("--visibility")
    c.add_argument("--owner")
    c.add_argument("--notes")
    c.add_argument("--hook")
    c.add_argument("--result-link")
    c.add_argument("--error-message")
    c.add_argument("--title")
    c.add_argument("--description")
    c.add_argument("--tags")
    c.add_argument("--thumbnail-path")
    c.add_argument("--playlist")
    c.add_argument("--category")
    c.add_argument("--made-for-kids")
    c.add_argument("--altered-content")
    c.add_argument("--subtitles-path")
    c.add_argument("--comments-setting")
    c.add_argument("--caption")
    c.add_argument("--hashtags")
    c.add_argument("--mentions")
    c.add_argument("--cover-path")
    c.add_argument("--allow-comments")
    c.add_argument("--allow-duet")
    c.add_argument("--allow-stitch")
    c.add_argument("--ai-generated-content")
    c.set_defaults(func=cmd_content_update)

    c = sub.add_parser("content-list", help="List content items")
    c.add_argument("--account-id", type=int)
    c.add_argument("--platform", choices=PLATFORMS)
    c.add_argument("--status", choices=CONTENT_STATUSES)
    c.add_argument("--pillar")
    c.add_argument("--scheduled-from")
    c.add_argument("--scheduled-to")
    c.add_argument("--limit", type=int, default=500)
    c.set_defaults(func=cmd_content_list)

    c = sub.add_parser("content-show", help="Show one content item")
    c.add_argument("id", type=int)
    c.set_defaults(func=cmd_content_show)

    c = sub.add_parser("content-status", help="Set content status (draft/scheduled/published/failed etc)")
    c.add_argument("id", type=int)
    c.add_argument("status", choices=CONTENT_STATUSES)
    c.add_argument("--result-link")
    c.add_argument("--error-message")
    c.set_defaults(func=cmd_content_set_status)

    # metrics
    m = sub.add_parser("metric-add", help="Add a metrics snapshot to a content item")
    m.add_argument("content_id", type=int)
    m.add_argument("--captured-at")
    m.add_argument("--source", default="manual")
    m.add_argument("--views", type=int)
    m.add_argument("--impressions", type=int)
    m.add_argument("--ctr", type=float)
    m.add_argument("--avg-view-duration-sec", type=float)
    m.add_argument("--retention-pct", type=float)
    m.add_argument("--likes", type=int)
    m.add_argument("--comments", type=int)
    m.add_argument("--shares", type=int)
    m.add_argument("--saves", type=int)
    m.add_argument("--followers-gained", type=int)
    m.add_argument("--watch-time-minutes", type=float)
    m.add_argument("--profile-visits", type=int)
    m.add_argument("--link-clicks", type=int)
    m.add_argument("--revenue", type=float)
    m.add_argument("--notes")
    m.set_defaults(func=cmd_metric_add)

    m = sub.add_parser("metric-list", help="List metric snapshots for a content item")
    m.add_argument("content_id", type=int)
    m.set_defaults(func=cmd_metric_list)

    # reports / guidance
    r = sub.add_parser("report-weekly", help="Weekly performance report")
    r.add_argument("--platform", choices=PLATFORMS)
    r.add_argument("--account-id", type=int)
    r.set_defaults(func=cmd_report_weekly)

    r = sub.add_parser("report-monthly", help="Monthly performance report")
    r.add_argument("--platform", choices=PLATFORMS)
    r.add_argument("--account-id", type=int)
    r.set_defaults(func=cmd_report_monthly)

    r = sub.add_parser("report-mix", help="Content mix report (proven/variation/experiment)")
    r.add_argument("--platform", choices=PLATFORMS)
    r.add_argument("--account-id", type=int)
    r.add_argument("--days", type=int, default=30)
    r.set_defaults(func=cmd_report_mix)

    r = sub.add_parser("checklist", help="Show posting quality checklist for a platform")
    r.add_argument("platform", choices=PLATFORMS)
    r.set_defaults(func=cmd_checklist)

    r = sub.add_parser("guidance", help="Show posting-time guidance")
    r.add_argument("--platform", choices=PLATFORMS)
    r.set_defaults(func=cmd_guidance)

    s = sub.add_parser("serve", help="Run local web UI")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8765)
    s.set_defaults(func=cmd_serve)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
