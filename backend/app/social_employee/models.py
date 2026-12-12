"""Data models for the AI Social Media Employee."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class Channel(str, Enum):
    FACEBOOK = "facebook"
    INSTAGRAM = "instagram"
    GOOGLE_BUSINESS = "google_business"


class DraftStatus(str, Enum):
    DRAFT = "draft"          # written by the AI, waiting for the owner
    APPROVED = "approved"    # owner approved; waits for a connected publisher
    SKIPPED = "skipped"      # owner said no
    PUBLISHED = "published"  # a publisher confirmed it went out


class BusinessProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=80, description="e.g. taqueria, salon, auto shop")
    city: str = Field(min_length=1, max_length=80)
    services: list[str] = Field(default_factory=list, max_length=30)
    hours: Optional[str] = Field(default=None, max_length=300)
    website: Optional[str] = Field(default=None, max_length=300)
    brand_voice: Optional[str] = Field(default=None, max_length=500, description="How the owner wants to sound")
    languages: list[str] = Field(default_factory=lambda: ["en"], max_length=3)
    channels: list[Channel] = Field(default_factory=lambda: [Channel.FACEBOOK, Channel.INSTAGRAM, Channel.GOOGLE_BUSINESS])


class BusinessProfile(BusinessProfileIn):
    id: str = Field(default_factory=lambda: _id("biz"))
    owner_id: str
    created_at: str = Field(default_factory=_now)


class PostDraft(BaseModel):
    id: str = Field(default_factory=lambda: _id("post"))
    business_id: str
    owner_id: str
    channel: Channel
    scheduled_for: Optional[str] = None
    caption: str
    image_idea: Optional[str] = None
    language: str = "en"
    status: DraftStatus = DraftStatus.DRAFT
    created_at: str = Field(default_factory=_now)
    decided_at: Optional[str] = None


class AdDraft(BaseModel):
    """An ad plan for the owner to launch. Version 1 never launches ads."""

    id: str = Field(default_factory=lambda: _id("ad"))
    business_id: str
    owner_id: str
    platform: str  # "meta" or "google"
    goal: str
    headline: str
    body: str
    audience: str
    suggested_daily_budget_usd: float = Field(ge=0)
    status: DraftStatus = DraftStatus.DRAFT
    created_at: str = Field(default_factory=_now)


class VisibilityResult(BaseModel):
    question: str
    engine: str
    mentioned: bool
    answer_excerpt: str


class VisibilityCheck(BaseModel):
    id: str = Field(default_factory=lambda: _id("vis"))
    business_id: str
    owner_id: str
    results: list[VisibilityResult]
    mentioned_count: int
    question_count: int
    fixes: list[str]
    created_at: str = Field(default_factory=_now)


class Receipt(BaseModel):
    """One entry in the hash-chained action log."""

    id: str = Field(default_factory=lambda: _id("rcpt"))
    owner_id: str
    business_id: str
    action: str           # PROPOSED, AUTHORIZED, SKIPPED, CHECKED ...
    subject_type: str     # post, ad, visibility, business
    subject_id: str
    actor: str            # "ai" or "owner"
    detail: dict = Field(default_factory=dict)
    prev_hash: str
    hash: str = ""
    created_at: str = Field(default_factory=_now)


class PlanRequest(BaseModel):
    week_of: Optional[str] = Field(default=None, description="ISO date of the week to plan")
    posts_per_channel: int = Field(default=3, ge=1, le=7)
    notes: Optional[str] = Field(default=None, max_length=500, description="Specials, events, news this week")


class AdRequest(BaseModel):
    platform: str = Field(default="meta", pattern="^(meta|google)$")
    goal: str = Field(default="more customers through the door", max_length=200)
    max_daily_budget_usd: float = Field(default=10, ge=1, le=500)


class VisibilityRequest(BaseModel):
    questions: Optional[list[str]] = Field(default=None, max_length=20)


class Decision(BaseModel):
    approve: bool
    caption: Optional[str] = Field(default=None, max_length=2200, description="Owner's edited caption, if changed")
