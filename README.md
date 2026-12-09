# Channels Manager

Local, importable **content-manager layer** for YouTube and TikTok (v1).  
It does **not** post or schedule to the platforms — it manages the workflow around posting:

- account/channel registry (multi-account, separate profiles ready)
- idea bank
- content calendar / production pipeline
- per-platform metadata fields (YouTube + TikTok)
- status tracking (`draft` / `scheduled` / `published` / `failed` / etc.)
- manual metrics snapshots
- weekly/monthly reports and content-mix (70/20/10) report
- posting-quality checklists and posting-time guidance

Data is stored locally in SQLite: `data/content_manager.db`.

## Requirements

- Python 3.10+ (stdlib only, no dependencies)

## Install (editable, optional)

```powershell
cd C:\Users\kabli\Desktop\workkkk\channels_manager
python -m pip install -e .
```

Or run without installing:

```powershell
python -m channels_manager --help
```

## Quick start (CLI)

Add accounts (one per platform/profile; config is ready for more):

```powershell
python -m channels_manager account-add --name "Main YT" --platform youtube --profile-path ".\profiles\youtube-main" --timezone "Europe/Paris" --niche "education" --goal "+10k subs in 90 days"
python -m channels_manager account-add --name "Main TT" --platform tiktok  --profile-path ".\profiles\tiktok-main"  --timezone "Europe/Paris" --niche "education"
python -m channels_manager account-list
```

Idea bank (keep 30+ ready):

```powershell
python -m channels_manager idea-add --title "3 mistakes beginners make" --platform youtube --pillar proven --format longform --hook "Stop doing this..." --priority 1
python -m channels_manager idea-list --status new
```

Add a YouTube content item (calendar entry):

```powershell
python -m channels_manager content-add --platform youtube --account-id 1 --status draft --pillar proven --format longform ^
  --video-path "D:\videos\video1.mp4" --title "3 mistakes beginners make" ^
  --description "Full description..." --tags "education,howto,tips" ^
  --thumbnail-path "D:\videos\thumb1.png" --playlist "Beginner series" ^
  --visibility scheduled --scheduled-at "2026-12-10T18:00:00" --timezone "Europe/Paris" ^
  --category "Education" --language "en" --made-for-kids false --altered-content false --comments-setting on
```

Add a TikTok content item:

```powershell
python -m channels_manager content-add --platform tiktok --account-id 2 --status draft --pillar experiment --format short ^
  --video-path "D:\videos\clip1.mp4" --caption "Stop doing this mistake..." ^
  --hashtags "#tips,#learn,#howto" --mentions "@someone" --cover-path "D:\videos\cover1.jpg" ^
  --visibility scheduled --scheduled-at "2026-12-10T18:00:00" --timezone "Europe/Paris" ^
  --allow-comments true --allow-duet true --allow-stitch true --ai-generated-content false
```

List / update / track status:

```powershell
python -m channels_manager content-list --status scheduled
python -m channels_manager content-show 1
python -m channels_manager content-status 1 scheduled
python -m channels_manager content-status 1 published --result-link "https://youtube.com/watch?v=..."
python -m channels_manager content-status 1 failed --error-message "upload error"
```

Record metrics (manual snapshot from Studio/Analytics) and report:

```powershell
python -m channels_manager metric-add 1 --views 1200 --impressions 10000 --ctr 4.8 --retention-pct 42 --likes 80 --comments 12 --shares 9 --saves 0 --followers-gained 30
python -m channels_manager report-weekly --platform youtube
python -m channels_manager report-monthly --platform youtube
python -m channels_manager report-mix --platform youtube --days 30
```

Checklists & posting-time guidance (based on the pro playbook you provided):

```powershell
python -m channels_manager checklist youtube
python -m channels_manager checklist tiktok
python -m channels_manager guidance --platform youtube
```

## Python API (importable)

```python
from channels_manager import (
    add_account, list_accounts,
    add_idea, list_ideas,
    add_content, list_content, set_status,
    add_metric, weekly_report, content_mix_report,
)

add_account(name="Main YT", platform="youtube", profile_path=r".\profiles\youtube-main", timezone="Europe/Paris")
add_content(platform="youtube", account_id=1, title="My video", video_path=r"D:\v.mp4", status="draft", pillar="proven")
print(weekly_report(platform="youtube"))
```

All functions accept an optional `db_path=` if you want a different SQLite file.

## Data model (v1)

- **accounts**: name, platform, profile_path, handle, timezone, niche, audience, goal, notes
- **ideas**: title/hook/angle, pillar, format, status, priority, source
- **content** (calendar item): platform, status, video_path, schedule, timezone, result/error, pillar/format/owner/hook, checklist, plus platform fields:
  - YouTube: title, description, tags, thumbnail, playlist, visibility, scheduled_at, timezone, made_for_kids, altered_content, subtitles_path, category, language, comments_setting
  - TikTok: caption, hashtags, mentions, cover, visibility, scheduled_at, timezone, allow_comments, allow_duet, allow_stitch, ai_generated_content
- **metrics**: per-content snapshots (views, impressions, CTR, retention, likes, comments, shares, saves, followers_gained, watch_time, etc.)

## Notes / scope

- No posting/scheduling automation in v1 (by request). The DB fields are ready so a poster can pick up `draft/scheduled` rows later.
- Metrics are **manual snapshots** (enter numbers from YouTube Studio / TikTok Analytics). API-based pulls can be added later.
- Chrome/profile launch + Playwright CDP posting can be layered on top using the same `accounts.profile_path` and content rows.

## Suggested workflow (from the pro playbook)

- Keep a 30+ idea bank; batch-produce 2–4 weeks ahead.
- Tag each item with `pillar` = `proven` / `variation` / `experiment` and aim for ~70/20/10.
- Use `checklist` before moving an item to `scheduled`.
- Publish 1–2h before peak audience time (confirm in platform analytics); stay consistent.
- After publishing, add metric snapshots and run `report-weekly` / `report-monthly`; change one thing at a time.
