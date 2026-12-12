"""Storage for the AI Social Media Employee.

MemoryStore works with no database (tests, degraded mode). MongoStore uses the
backend's existing Motor connection. Both keep data scoped to its owner.
"""

from __future__ import annotations

from typing import Optional, Protocol

from .models import AdDraft, BusinessProfile, DraftStatus, PostDraft, Receipt, VisibilityCheck
from .receipts import GENESIS, order_chain


class Store(Protocol):
    async def save_business(self, business: BusinessProfile) -> None: ...
    async def get_business(self, owner_id: str, business_id: str) -> Optional[BusinessProfile]: ...
    async def list_businesses(self, owner_id: str) -> list[BusinessProfile]: ...
    async def save_post(self, post: PostDraft) -> None: ...
    async def get_post(self, owner_id: str, post_id: str) -> Optional[PostDraft]: ...
    async def save_post_if_status(self, post: PostDraft, expected: DraftStatus) -> bool: ...
    async def list_posts(self, owner_id: str, business_id: str) -> list[PostDraft]: ...
    async def save_ad(self, ad: AdDraft) -> None: ...
    async def list_ads(self, owner_id: str, business_id: str) -> list[AdDraft]: ...
    async def save_visibility(self, check: VisibilityCheck) -> None: ...
    async def list_visibility(self, owner_id: str, business_id: str) -> list[VisibilityCheck]: ...
    async def last_receipt_hash(self, owner_id: str) -> str: ...
    async def append_receipt(self, receipt: Receipt) -> bool: ...
    async def list_receipts(self, owner_id: str, business_id: Optional[str] = None) -> list[Receipt]: ...


class MemoryStore:
    def __init__(self) -> None:
        self.businesses: dict[str, BusinessProfile] = {}
        self.posts: dict[str, PostDraft] = {}
        self.ads: dict[str, AdDraft] = {}
        self.checks: dict[str, VisibilityCheck] = {}
        self.receipts: list[Receipt] = []

    async def save_business(self, business):
        self.businesses[business.id] = business

    async def get_business(self, owner_id, business_id):
        biz = self.businesses.get(business_id)
        return biz if biz and biz.owner_id == owner_id else None

    async def list_businesses(self, owner_id):
        return [b for b in self.businesses.values() if b.owner_id == owner_id]

    async def save_post(self, post):
        self.posts[post.id] = post

    async def get_post(self, owner_id, post_id):
        post = self.posts.get(post_id)
        return post.model_copy() if post and post.owner_id == owner_id else None

    async def save_post_if_status(self, post, expected):
        current = self.posts.get(post.id)
        if not current or current.owner_id != post.owner_id or current.status != expected:
            return False
        self.posts[post.id] = post
        return True

    async def list_posts(self, owner_id, business_id):
        return [p for p in self.posts.values() if p.owner_id == owner_id and p.business_id == business_id]

    async def save_ad(self, ad):
        self.ads[ad.id] = ad

    async def list_ads(self, owner_id, business_id):
        return [a for a in self.ads.values() if a.owner_id == owner_id and a.business_id == business_id]

    async def save_visibility(self, check):
        self.checks[check.id] = check

    async def list_visibility(self, owner_id, business_id):
        return [c for c in self.checks.values() if c.owner_id == owner_id and c.business_id == business_id]

    async def last_receipt_hash(self, owner_id):
        mine = order_chain([r for r in self.receipts if r.owner_id == owner_id])
        return mine[-1].hash if mine else GENESIS

    async def append_receipt(self, receipt):
        # No await between check and append, so this is atomic on one event loop.
        if any(r.owner_id == receipt.owner_id and r.prev_hash == receipt.prev_hash for r in self.receipts):
            return False
        self.receipts.append(receipt)
        return True

    async def list_receipts(self, owner_id, business_id=None):
        chain = order_chain([r for r in self.receipts if r.owner_id == owner_id])
        return [r for r in chain if business_id is None or r.business_id == business_id]


_RECEIPT_INDEX_READY = False


class MongoStore:
    """Motor-backed store. Collections are prefixed social_employee_."""

    def __init__(self, db) -> None:
        self.db = db

    def _c(self, name: str):
        return self.db[f"social_employee_{name}"]

    async def _upsert(self, name: str, model) -> None:
        await self._c(name).replace_one({"id": model.id}, model.model_dump(mode="json"), upsert=True)

    async def save_business(self, business):
        await self._upsert("businesses", business)

    async def get_business(self, owner_id, business_id):
        doc = await self._c("businesses").find_one({"id": business_id, "owner_id": owner_id}, {"_id": 0})
        return BusinessProfile(**doc) if doc else None

    async def list_businesses(self, owner_id):
        docs = await self._c("businesses").find({"owner_id": owner_id}, {"_id": 0}).to_list(500)
        return [BusinessProfile(**d) for d in docs]

    async def save_post(self, post):
        await self._upsert("posts", post)

    async def get_post(self, owner_id, post_id):
        doc = await self._c("posts").find_one({"id": post_id, "owner_id": owner_id}, {"_id": 0})
        return PostDraft(**doc) if doc else None

    async def save_post_if_status(self, post, expected):
        result = await self._c("posts").replace_one(
            {"id": post.id, "owner_id": post.owner_id, "status": expected.value},
            post.model_dump(mode="json"),
        )
        return result.modified_count == 1

    async def list_posts(self, owner_id, business_id):
        docs = await self._c("posts").find({"owner_id": owner_id, "business_id": business_id}, {"_id": 0}).sort("created_at", 1).to_list(1000)
        return [PostDraft(**d) for d in docs]

    async def save_ad(self, ad):
        await self._upsert("ads", ad)

    async def list_ads(self, owner_id, business_id):
        docs = await self._c("ads").find({"owner_id": owner_id, "business_id": business_id}, {"_id": 0}).to_list(500)
        return [AdDraft(**d) for d in docs]

    async def save_visibility(self, check):
        await self._upsert("visibility", check)

    async def list_visibility(self, owner_id, business_id):
        docs = await self._c("visibility").find({"owner_id": owner_id, "business_id": business_id}, {"_id": 0}).to_list(500)
        return [VisibilityCheck(**d) for d in docs]

    async def _ensure_receipt_index(self):
        global _RECEIPT_INDEX_READY
        if not _RECEIPT_INDEX_READY:
            # One receipt per (owner, prev_hash): a second writer racing on the same head fails.
            await self._c("receipts").create_index([("owner_id", 1), ("prev_hash", 1)], unique=True)
            _RECEIPT_INDEX_READY = True

    async def last_receipt_hash(self, owner_id):
        # The head is the receipt nothing links to yet. The unique (owner_id, prev_hash)
        # index keeps the chain linear, so check the newest receipts first instead of
        # loading the whole history.
        receipts = self._c("receipts")
        cursor = receipts.find({"owner_id": owner_id}, {"_id": 0, "hash": 1}).sort("created_at", -1).limit(50)
        async for doc in cursor:
            if not await receipts.find_one({"owner_id": owner_id, "prev_hash": doc["hash"]}, {"_id": 1}):
                return doc["hash"]
        if await receipts.find_one({"owner_id": owner_id}, {"_id": 1}) is None:
            return GENESIS
        # Fallback for heavy clock skew: walk the full chain.
        chain = await self.list_receipts(owner_id)
        return chain[-1].hash

    async def append_receipt(self, receipt):
        from pymongo.errors import DuplicateKeyError

        await self._ensure_receipt_index()
        try:
            await self._c("receipts").insert_one(receipt.model_dump(mode="json"))
        except DuplicateKeyError:
            return False
        return True

    async def list_receipts(self, owner_id, business_id=None):
        docs = await self._c("receipts").find({"owner_id": owner_id}, {"_id": 0}).to_list(length=None)
        chain = order_chain([Receipt(**d) for d in docs])
        return [r for r in chain if business_id is None or r.business_id == business_id]
