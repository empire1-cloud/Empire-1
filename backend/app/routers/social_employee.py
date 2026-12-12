"""HTTP API for the AI Social Media Employee (version 1, drafts-only)."""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from app.social_employee import service
from app.social_employee.llm import router_llm
from app.social_employee.models import AdRequest, BusinessProfileIn, Decision, PlanRequest, VisibilityRequest
from app.social_employee.receipts import verify_chain
from app.social_employee.store import MemoryStore, MongoStore
from core.dependencies import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/social-employee", tags=["AI Social Media Employee"])

_memory_store = MemoryStore()


def get_store():
    try:
        from database import get_database
        return MongoStore(get_database())
    except Exception:  # database not connected: degraded, in-memory only
        logger.warning("social-employee using in-memory store; data will not persist")
        return _memory_store


def get_llm():
    return router_llm


def _owner(user: dict) -> str:
    return str(user["_id"])


async def _call(coro):
    try:
        return await coro
    except service.NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except service.InvalidState as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=f"Draft could not be read: {exc}")
    except Exception as exc:
        status = getattr(exc, "status_code", None)
        if status:
            raise HTTPException(status_code=status, detail=str(exc))
        raise


@router.post("/businesses")
async def create_business(body: BusinessProfileIn, user: dict = Depends(get_current_user), store=Depends(get_store)):
    return await service.create_business(store, _owner(user), body)


@router.get("/businesses")
async def list_businesses(user: dict = Depends(get_current_user), store=Depends(get_store)):
    return await store.list_businesses(_owner(user))


@router.post("/businesses/{business_id}/plan")
async def draft_week(business_id: str, body: PlanRequest, user: dict = Depends(get_current_user),
                     store=Depends(get_store), llm=Depends(get_llm)):
    return await _call(service.draft_week(store, llm, _owner(user), business_id, body))


@router.get("/businesses/{business_id}/posts")
async def list_posts(business_id: str, user: dict = Depends(get_current_user), store=Depends(get_store)):
    return await store.list_posts(_owner(user), business_id)


@router.post("/posts/{post_id}/decision")
async def decide_post(post_id: str, body: Decision, user: dict = Depends(get_current_user), store=Depends(get_store)):
    return await _call(service.decide_post(store, _owner(user), post_id, body))


@router.post("/businesses/{business_id}/ads")
async def draft_ads(business_id: str, body: AdRequest, user: dict = Depends(get_current_user),
                    store=Depends(get_store), llm=Depends(get_llm)):
    return await _call(service.draft_ads(store, llm, _owner(user), business_id, body))


@router.post("/businesses/{business_id}/visibility")
async def check_visibility(business_id: str, body: VisibilityRequest, user: dict = Depends(get_current_user),
                           store=Depends(get_store), llm=Depends(get_llm)):
    return await _call(service.check_visibility(store, llm, _owner(user), business_id, body))


@router.get("/receipts")
async def receipts(business_id: Optional[str] = None, user: dict = Depends(get_current_user), store=Depends(get_store)):
    owner = _owner(user)
    items = await store.list_receipts(owner, business_id)
    full_chain = items if business_id is None else await store.list_receipts(owner)
    return {"receipts": items, "chain_verified": verify_chain(full_chain)}
