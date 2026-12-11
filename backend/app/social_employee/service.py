"""Use cases for the AI Social Media Employee. AI proposes; the owner decides."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Optional

from . import drafting, visibility
from .llm import LLM, parse_json
from .models import (
    AdRequest,
    BusinessProfile,
    BusinessProfileIn,
    Decision,
    DraftStatus,
    PlanRequest,
    PostDraft,
    Receipt,
    VisibilityCheck,
    VisibilityRequest,
)
from .publishers import publish_state
from .receipts import seal
from .store import Store


class NotFound(LookupError):
    pass


class InvalidState(ValueError):
    pass


async def record(store: Store, owner_id: str, business_id: str, action: str, subject_type: str,
                 subject_id: str, actor: str, detail: Optional[dict] = None, attempts: int = 5) -> Receipt:
    """Append a receipt to the owner's chain, retrying if another writer took the head first."""
    for _ in range(attempts):
        prev = await store.last_receipt_hash(owner_id)
        receipt = seal(Receipt(
            owner_id=owner_id, business_id=business_id, action=action, subject_type=subject_type,
            subject_id=subject_id, actor=actor, detail=detail or {}, prev_hash=prev,
        ))
        if await store.append_receipt(receipt):
            return receipt
    raise RuntimeError("could not append receipt after repeated concurrent writes")


async def create_business(store: Store, owner_id: str, data: BusinessProfileIn) -> BusinessProfile:
    biz = BusinessProfile(owner_id=owner_id, **data.model_dump())
    await store.save_business(biz)
    await record(store, owner_id, biz.id, "REGISTERED", "business", biz.id, "owner", {"name": biz.name})
    return biz


async def _business(store: Store, owner_id: str, business_id: str) -> BusinessProfile:
    biz = await store.get_business(owner_id, business_id)
    if not biz:
        raise NotFound("business not found")
    return biz


async def draft_week(store: Store, llm: LLM, owner_id: str, business_id: str, req: PlanRequest) -> dict:
    biz = await _business(store, owner_id, business_id)
    system, user = drafting.plan_prompt(biz, req)
    posts, problems = drafting.parse_posts(parse_json(await llm(system, user, "")), biz)
    for post in posts:
        await store.save_post(post)
        await record(store, owner_id, biz.id, "PROPOSED", "post", post.id, "ai", {"channel": post.channel.value})
    return {"posts": posts, "problems": problems}


async def decide_post(store: Store, owner_id: str, post_id: str, decision: Decision) -> dict:
    post = await store.get_post(owner_id, post_id)
    if not post:
        raise NotFound("post not found")
    if post.status != DraftStatus.DRAFT:
        raise InvalidState(f"post is already {post.status.value}")
    edited = bool(decision.caption and decision.caption.strip() and decision.caption.strip() != post.caption)
    if edited:
        limit = drafting.CAPTION_LIMITS[post.channel]
        if len(decision.caption.strip()) > limit:
            raise InvalidState(f"caption is longer than {limit} characters for {post.channel.value}")
        post.caption = decision.caption.strip()
    post.status = DraftStatus.APPROVED if decision.approve else DraftStatus.SKIPPED
    post.decided_at = datetime.now(timezone.utc).isoformat()
    # Compare-and-set: only one decision can move a post out of DRAFT.
    if not await store.save_post_if_status(post, DraftStatus.DRAFT):
        raise InvalidState("post was already decided")
    await record(store, owner_id, post.business_id, "AUTHORIZED" if decision.approve else "SKIPPED",
                 "post", post.id, "owner", {"edited": edited})
    return {"post": post, "publish_state": publish_state(post.channel) if decision.approve else None}


async def draft_ads(store: Store, llm: LLM, owner_id: str, business_id: str, req: AdRequest) -> dict:
    biz = await _business(store, owner_id, business_id)
    system, user = drafting.ad_prompt(biz, req)
    ads, problems = drafting.parse_ads(parse_json(await llm(system, user, "")), biz, req)
    for ad in ads:
        await store.save_ad(ad)
        await record(store, owner_id, biz.id, "PROPOSED", "ad", ad.id, "ai",
                     {"platform": ad.platform, "suggested_daily_budget_usd": ad.suggested_daily_budget_usd})
    return {"ads": ads, "problems": problems, "note": "Drafts only. The owner launches ads in their own ad account."}


def visibility_engines() -> list[str]:
    configured = [p.strip() for p in os.getenv("SOCIAL_EMPLOYEE_VISIBILITY_MODELS", "").split(",") if p.strip()]
    return configured or [""]  # "" = the router's default route


async def check_visibility(store: Store, llm: LLM, owner_id: str, business_id: str, req: VisibilityRequest) -> VisibilityCheck:
    biz = await _business(store, owner_id, business_id)
    questions = req.questions or visibility.default_questions(biz)
    results = []
    for engine in visibility_engines():
        for question in questions:
            answer = await llm(visibility.ANSWER_SYSTEM, question, engine)
            results.append(visibility.build_result(question, engine or "router-default", biz.name, answer))
    check = VisibilityCheck(
        business_id=biz.id, owner_id=owner_id, results=results,
        mentioned_count=sum(r.mentioned for r in results), question_count=len(results),
        fixes=visibility.suggest_fixes(biz, results),
    )
    await store.save_visibility(check)
    await record(store, owner_id, biz.id, "CHECKED", "visibility", check.id, "ai",
                 {"mentioned": check.mentioned_count, "asked": check.question_count})
    return check
