"""Tests for the AI Social Media Employee (v1, drafts-only)."""

import asyncio
import json

import pytest

from app.social_employee import service
from app.social_employee.models import (
    AdRequest, BusinessProfileIn, Channel, Decision, DraftStatus, PlanRequest, VisibilityRequest,
)
from app.social_employee.llm import parse_json
from app.social_employee.receipts import verify_chain
from app.social_employee.store import MemoryStore
from app.social_employee.visibility import is_mentioned

OWNER = "owner-1"


def run(coro):
    return asyncio.run(coro)


def fake_llm(payload):
    calls = []

    async def llm(system, user, model_ref):
        calls.append((system, user, model_ref))
        return payload if isinstance(payload, str) else json.dumps(payload)

    llm.calls = calls
    return llm


def make_business(store, **overrides):
    data = dict(name="Tacos El Sol", category="taqueria", city="San Bernardino",
                services=["birria tacos", "catering"], channels=[Channel.INSTAGRAM, Channel.GOOGLE_BUSINESS])
    data.update(overrides)
    return run(service.create_business(store, OWNER, BusinessProfileIn(**data)))


def test_parse_json_handles_fences_and_prose():
    assert parse_json('Sure!\n```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(ValueError):
        parse_json("no json here")


def test_draft_week_keeps_only_valid_posts_and_logs_receipts():
    store = MemoryStore()
    biz = make_business(store)
    llm = fake_llm({"posts": [
        {"channel": "instagram", "day": "Mon", "caption": "Birria Monday is here.", "language": "en"},
        {"channel": "facebook", "day": "Tue", "caption": "Not enabled channel"},
        {"channel": "tiktok", "caption": "Unknown"},
        {"channel": "google_business", "caption": ""},
        {"channel": "google_business", "caption": "x" * 1501},
    ]})
    out = run(service.draft_week(store, llm, OWNER, biz.id, PlanRequest()))
    assert [p.channel for p in out["posts"]] == [Channel.INSTAGRAM]
    assert len(out["problems"]) == 4
    assert "Never invent prices" in llm.calls[0][0]
    actions = [r.action for r in run(store.list_receipts(OWNER))]
    assert actions == ["REGISTERED", "PROPOSED"]


def test_approval_flow_and_no_double_decision():
    store = MemoryStore()
    biz = make_business(store)
    llm = fake_llm({"posts": [{"channel": "instagram", "caption": "Hello"}]})
    post = run(service.draft_week(store, llm, OWNER, biz.id, PlanRequest()))["posts"][0]
    out = run(service.decide_post(store, OWNER, post.id, Decision(approve=True, caption="Hello, San Bernardino")))
    assert out["post"].status == DraftStatus.APPROVED
    assert out["post"].caption == "Hello, San Bernardino"
    assert out["publish_state"] == "waiting_for_channel_connection"
    with pytest.raises(service.InvalidState):
        run(service.decide_post(store, OWNER, post.id, Decision(approve=False)))
    receipts = run(store.list_receipts(OWNER))
    assert receipts[-1].action == "AUTHORIZED" and receipts[-1].detail == {"edited": True}
    assert verify_chain(receipts)


def test_other_owner_cannot_see_or_decide():
    store = MemoryStore()
    biz = make_business(store)
    post = run(service.draft_week(store, fake_llm({"posts": [{"channel": "instagram", "caption": "Hi"}]}),
                                  OWNER, biz.id, PlanRequest()))["posts"][0]
    with pytest.raises(service.NotFound):
        run(service.decide_post(store, "someone-else", post.id, Decision(approve=True)))
    with pytest.raises(service.NotFound):
        run(service.draft_week(store, fake_llm({"posts": []}), "someone-else", biz.id, PlanRequest()))


def test_ad_budget_never_exceeds_owner_limit():
    store = MemoryStore()
    biz = make_business(store)
    llm = fake_llm({"ads": [
        {"headline": "Birria near you", "body": "Fresh daily.", "audience": "5 miles", "suggested_daily_budget_usd": 80},
        {"headline": "Catering", "body": "Parties.", "suggested_daily_budget_usd": 7},
    ]})
    out = run(service.draft_ads(store, llm, OWNER, biz.id, AdRequest(max_daily_budget_usd=10)))
    assert [a.suggested_daily_budget_usd for a in out["ads"]] == [10, 7]
    assert all(a.status == DraftStatus.DRAFT for a in out["ads"])


def test_visibility_counts_mentions_and_suggests_fixes():
    store = MemoryStore()
    biz = make_business(store, website=None)
    llm = fake_llm("Try Tacos El Sol on Baseline, or La Fiesta.")
    check = run(service.check_visibility(store, llm, OWNER, biz.id, VisibilityRequest(questions=["Best tacos?"])))
    assert check.mentioned_count == 1 and check.question_count == 1
    assert any("website" in f for f in check.fixes)


def test_is_mentioned_ignores_case_and_accents():
    assert is_mentioned("Café Luna", "you could try cafe luna downtown")
    assert not is_mentioned("Luna", "Lunar Grill is good")


def test_tampered_receipt_breaks_chain():
    store = MemoryStore()
    make_business(store)
    make_business(store, name="Second")
    receipts = run(store.list_receipts(OWNER))
    assert verify_chain(receipts)
    receipts[0].detail = {"name": "changed"}
    assert not verify_chain(receipts)


def test_is_mentioned_keeps_non_latin_names():
    assert is_mentioned("東京ラーメン", "Try 東京ラーメン near the station.")
    assert not is_mentioned("東京ラーメン", "Try 大阪ラーメン instead.")
    assert not is_mentioned("Café 東京", "Café is open late")


def test_concurrent_decisions_only_one_wins():
    store = MemoryStore()
    biz = make_business(store)
    post = run(service.draft_week(store, fake_llm({"posts": [{"channel": "instagram", "caption": "Hi"}]}),
                                  OWNER, biz.id, PlanRequest()))["posts"][0]

    async def both():
        return await asyncio.gather(
            service.decide_post(store, OWNER, post.id, Decision(approve=True)),
            service.decide_post(store, OWNER, post.id, Decision(approve=False)),
            return_exceptions=True,
        )

    outcomes = run(both())
    assert sum(isinstance(o, service.InvalidState) for o in outcomes) == 1
    decided = [r.action for r in run(store.list_receipts(OWNER)) if r.action in ("AUTHORIZED", "SKIPPED")]
    assert len(decided) == 1


def test_concurrent_receipts_keep_one_chain():
    store = MemoryStore()

    class SlowHead(MemoryStore):
        async def last_receipt_hash(self, owner_id):
            head = await MemoryStore.last_receipt_hash(self, owner_id)
            await asyncio.sleep(0)  # let the other writer read the same head
            return head

    store = SlowHead()

    async def many():
        await asyncio.gather(*[
            service.record(store, OWNER, "biz", "PROPOSED", "post", f"p{i}", "ai") for i in range(5)
        ])

    run(many())
    receipts = run(store.list_receipts(OWNER))
    assert len(receipts) == 5
    assert verify_chain(receipts)


def test_mongo_head_lookup_does_not_depend_on_history_size():
    """MongoStore finds the chain head among the newest receipts, with no history cap."""
    from app.social_employee.receipts import GENESIS as G
    from app.social_employee.store import MongoStore

    class Cursor:
        def __init__(self, docs):
            self.docs = docs

        def sort(self, key, direction):
            self.docs = sorted(self.docs, key=lambda d: d.get(key, ""), reverse=direction < 0)
            return self

        def limit(self, n):
            self.docs = self.docs[:n]
            return self

        def __aiter__(self):
            self._it = iter(self.docs)
            return self

        async def __anext__(self):
            try:
                return next(self._it)
            except StopIteration:
                raise StopAsyncIteration

    class Collection:
        def __init__(self, docs):
            self.docs = docs

        def find(self, query, projection=None):
            return Cursor([d for d in self.docs if all(d.get(k) == v for k, v in query.items())])

        async def find_one(self, query, projection=None):
            return next((d for d in self.docs if all(d.get(k) == v for k, v in query.items())), None)

    docs, prev = [], G
    for i in range(6000):
        h = f"h{i:05d}"
        docs.append({"owner_id": OWNER, "hash": h, "prev_hash": prev, "created_at": f"2026-12-11T00:00:{i:05d}"})
        prev = h
    store = MongoStore({"social_employee_receipts": Collection(docs)})
    assert run(store.last_receipt_hash(OWNER)) == "h05999"
    assert run(MongoStore({"social_employee_receipts": Collection([])}).last_receipt_hash(OWNER)) == G
