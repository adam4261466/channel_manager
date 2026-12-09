"""Content manager for YouTube and TikTok channels.

Importable API lives in :mod:`channels_manager.manager`.
CLI entry point: ``python -m channels_manager ...``
"""

from .manager import (
    add_account,
    list_accounts,
    add_idea,
    list_ideas,
    update_idea,
    add_content,
    update_content,
    list_content,
    get_content,
    set_status,
    add_metric,
    list_metrics,
)
from .reports import weekly_report, monthly_report, content_mix_report

__all__ = [
    "add_account",
    "list_accounts",
    "add_idea",
    "list_ideas",
    "update_idea",
    "add_content",
    "update_content",
    "list_content",
    "get_content",
    "set_status",
    "add_metric",
    "list_metrics",
    "weekly_report",
    "monthly_report",
    "content_mix_report",
]
