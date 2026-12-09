from __future__ import annotations

PLATFORMS = ("youtube", "tiktok")

CONTENT_STATUSES = ("idea", "script", "recorded", "edited", "review", "draft", "scheduled", "published", "failed", "archived")
IDEA_STATUSES = ("new", "planned", "used", "dropped")

YOUTUBE_VISIBILITY = ("public", "unlisted", "private", "scheduled")
TIKTOK_VISIBILITY = ("public", "friends", "private", "scheduled")

YOUTUBE_CATEGORIES = (
    "Film & Animation",
    "Autos & Vehicles",
    "Music",
    "Pets & Animals",
    "Sports",
    "Travel & Events",
    "Gaming",
    "People & Blogs",
    "Comedy",
    "Entertainment",
    "News & Politics",
    "Howto & Style",
    "Education",
    "Science & Technology",
    "Nonprofits & Activism",
)

COMMENT_SETTINGS = ("on", "off", "hold_for_review", "subscribers_only")

# Recommended content mix from the pro playbook.
DEFAULT_PILLAR_MIX = {
    "proven": 0.70,
    "variation": 0.20,
    "experiment": 0.10,
}

YOUTUBE_FIELDS = [
    "title",
    "description",
    "tags",  # list[str]
    "thumbnail_path",
    "playlist",
    "visibility",
    "scheduled_at",
    "timezone",
    "made_for_kids",
    "altered_content",
    "subtitles_path",  # optional
    "category",
    "language",
    "comments_setting",
]

TIKTOK_FIELDS = [
    "caption",
    "hashtags",  # list[str]
    "mentions",  # list[str]
    "cover_path",
    "visibility",
    "scheduled_at",
    "timezone",
    "allow_comments",
    "allow_duet",
    "allow_stitch",
    "ai_generated_content",
]

# Posting-time guidance (user should confirm with platform analytics).
POSTING_GUIDANCE = {
    "youtube": {
        "rule": "Publish 1-2 hours before peak audience activity (YouTube Studio > Audience).",
        "test_slots_weeks": 3,
        "retest": "quarterly",
        "notes": [
            "Check Audience tab for 'When your viewers are on YouTube'.",
            "Stay consistent so algorithm and audience learn your schedule.",
            "Long-form builds subscribers/watch time; Shorts bring reach.",
        ],
    },
    "tiktok": {
        "rule": "Publish 1-2 hours before peak activity (TikTok Analytics > Followers > Activity).",
        "test_slots_weeks": 3,
        "retest": "quarterly",
        "notes": [
            "Post 1-3 times/day while growing.",
            "Check follower activity hours in Analytics.",
            "Stay consistent; posts can keep getting views long after publish.",
        ],
    },
}

QUALITY_CHECKLIST = {
    "youtube": [
        "Hook is clear in first 15 seconds",
        "Title has keyword and clear promise (2-3 options tested)",
        "Thumbnail readable at small size (2-3 options tested)",
        "Description has keywords in first sentence + links/CTA",
        "Tags/keywords set",
        "Category, language, audience (made for kids) set",
        "Altered content declared if applicable",
        "End screen / cards / playlist added where relevant",
        "Visibility/schedule time confirmed (1-2h before peak)",
        "Comments setting reviewed",
    ],
    "tiktok": [
        "Hook lands in first 1 second",
        "Caption includes keywords + 3-5 hashtags",
        "Cover is clear and readable",
        "Sound/format fits niche (if trending)",
        "Visibility and schedule time confirmed (1-2h before peak)",
        "Allow comments/duet/stitch set intentionally",
        "AI-generated content label set if applicable",
        "CTA included (comment/follow/watch next)",
    ],
}
