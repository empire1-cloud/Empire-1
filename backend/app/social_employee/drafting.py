"""Prompt building and parsing for post and ad drafts."""

from __future__ import annotations

from .models import AdDraft, AdRequest, BusinessProfile, Channel, PlanRequest, PostDraft

CAPTION_LIMITS = {
    Channel.INSTAGRAM: 2200,
    Channel.FACEBOOK: 5000,
    Channel.GOOGLE_BUSINESS: 1500,
}

HONESTY_RULES = (
    "Use only facts given in the business profile and the owner's notes. "
    "Never invent prices, discounts, awards, reviews, statistics, or customer quotes. "
    "If a detail is missing, write around it instead of guessing."
)


def describe_business(biz: BusinessProfile) -> str:
    lines = [
        f"Name: {biz.name}",
        f"Category: {biz.category}",
        f"City: {biz.city}",
        f"Services: {', '.join(biz.services) or 'not given'}",
        f"Hours: {biz.hours or 'not given'}",
        f"Website: {biz.website or 'not given'}",
        f"Brand voice: {biz.brand_voice or 'friendly, local, plain words'}",
        f"Languages: {', '.join(biz.languages)}",
    ]
    return "\n".join(lines)


def plan_prompt(biz: BusinessProfile, req: PlanRequest) -> tuple[str, str]:
    channels = ", ".join(c.value for c in biz.channels)
    system = (
        "You are the social media employee for a small local business. "
        "You write posts the owner will review before anything is published. "
        + HONESTY_RULES
        + " Reply with JSON only."
    )
    user = (
        f"{describe_business(biz)}\n\n"
        f"Week of: {req.week_of or 'next week'}\n"
        f"Owner's notes for this week: {req.notes or 'none'}\n\n"
        f"Write {req.posts_per_channel} posts for each channel: {channels}. "
        "Spread them across the week. If more than one language is listed, write each post in the language "
        "that best fits it, and label it.\n"
        'Return: {"posts": [{"channel": "facebook|instagram|google_business", "day": "Mon..Sun", '
        '"caption": "...", "image_idea": "one sentence describing a photo the owner can take", "language": "en|es"}]}'
    )
    return system, user


def parse_posts(data: dict, biz: BusinessProfile) -> tuple[list[PostDraft], list[str]]:
    """Turn model JSON into drafts. Returns (drafts, problems) and never fills in gaps itself."""
    drafts: list[PostDraft] = []
    problems: list[str] = []
    allowed = set(biz.channels)
    for i, item in enumerate(data.get("posts") or []):
        try:
            channel = Channel(str(item.get("channel", "")).strip())
        except ValueError:
            problems.append(f"post {i + 1}: unknown channel {item.get('channel')!r}, skipped")
            continue
        if channel not in allowed:
            problems.append(f"post {i + 1}: channel {channel.value} is not turned on for this business, skipped")
            continue
        caption = str(item.get("caption") or "").strip()
        if not caption:
            problems.append(f"post {i + 1}: empty caption, skipped")
            continue
        if len(caption) > CAPTION_LIMITS[channel]:
            problems.append(f"post {i + 1}: caption longer than {CAPTION_LIMITS[channel]} characters for {channel.value}, skipped")
            continue
        drafts.append(
            PostDraft(
                business_id=biz.id,
                owner_id=biz.owner_id,
                channel=channel,
                scheduled_for=str(item.get("day") or "") or None,
                caption=caption,
                image_idea=(str(item.get("image_idea")).strip() or None) if item.get("image_idea") else None,
                language=str(item.get("language") or "en")[:5],
            )
        )
    return drafts, problems


def ad_prompt(biz: BusinessProfile, req: AdRequest) -> tuple[str, str]:
    system = (
        "You plan small local ad campaigns. The owner launches the ad themselves; you only draft. "
        + HONESTY_RULES
        + " Reply with JSON only."
    )
    user = (
        f"{describe_business(biz)}\n\n"
        f"Platform: {'Meta (Facebook and Instagram)' if req.platform == 'meta' else 'Google Ads search'}\n"
        f"Goal: {req.goal}\n"
        f"Highest daily budget the owner allows: ${req.max_daily_budget_usd:.2f}\n\n"
        "Write 2 ad options. Keep the suggested daily budget at or under the owner's limit.\n"
        'Return: {"ads": [{"headline": "...", "body": "...", "audience": "who and where, in plain words", '
        '"suggested_daily_budget_usd": 0}]}'
    )
    return system, user


def parse_ads(data: dict, biz: BusinessProfile, req: AdRequest) -> tuple[list[AdDraft], list[str]]:
    ads: list[AdDraft] = []
    problems: list[str] = []
    for i, item in enumerate(data.get("ads") or []):
        headline = str(item.get("headline") or "").strip()
        body = str(item.get("body") or "").strip()
        if not headline or not body:
            problems.append(f"ad {i + 1}: missing headline or body, skipped")
            continue
        try:
            budget = float(item.get("suggested_daily_budget_usd") or 0)
        except (TypeError, ValueError):
            budget = 0.0
        if budget <= 0 or budget > req.max_daily_budget_usd:
            problems.append(f"ad {i + 1}: budget capped at the owner's limit of ${req.max_daily_budget_usd:.2f}")
            budget = req.max_daily_budget_usd
        ads.append(
            AdDraft(
                business_id=biz.id,
                owner_id=biz.owner_id,
                platform=req.platform,
                goal=req.goal,
                headline=headline[:150],
                body=body[:1000],
                audience=str(item.get("audience") or "").strip()[:400] or "not given",
                suggested_daily_budget_usd=round(budget, 2),
            )
        )
    return ads, problems
