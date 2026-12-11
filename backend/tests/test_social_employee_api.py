"""HTTP tests for the AI Social Media Employee router, with auth and model stubbed."""

import json
import sys
import types

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture()
def client(monkeypatch):
    # Stub the auth dependency module so the router can be imported without the full auth stack.
    stub = types.ModuleType("core.dependencies")

    async def get_current_user():
        return {"_id": "owner-1"}

    stub.get_current_user = get_current_user
    monkeypatch.setitem(sys.modules, "core.dependencies", stub)
    sys.modules.pop("app.routers.social_employee", None)
    from app.routers import social_employee as module
    from app.social_employee.store import MemoryStore

    store = MemoryStore()

    async def llm(system, user, model_ref):
        if "posts" in user:
            return json.dumps({"posts": [{"channel": "instagram", "day": "Mon", "caption": "Fresh birria today."}]})
        return json.dumps({"ads": [{"headline": "Birria", "body": "Come by.", "suggested_daily_budget_usd": 5}]})

    app = fastapi.FastAPI()
    app.include_router(module.router, prefix="/api")
    app.dependency_overrides[module.get_store] = lambda: store
    app.dependency_overrides[module.get_llm] = lambda: llm
    return TestClient(app)


def test_end_to_end_drafts_only(client):
    biz = client.post("/api/social-employee/businesses", json={
        "name": "Tacos El Sol", "category": "taqueria", "city": "San Bernardino"}).json()
    plan = client.post(f"/api/social-employee/businesses/{biz['id']}/plan", json={}).json()
    post_id = plan["posts"][0]["id"]
    decided = client.post(f"/api/social-employee/posts/{post_id}/decision", json={"approve": True}).json()
    assert decided["post"]["status"] == "approved"
    assert decided["publish_state"] == "waiting_for_channel_connection"
    again = client.post(f"/api/social-employee/posts/{post_id}/decision", json={"approve": True})
    assert again.status_code == 409
    ads = client.post(f"/api/social-employee/businesses/{biz['id']}/ads", json={"max_daily_budget_usd": 10}).json()
    assert ads["ads"][0]["status"] == "draft"
    receipts = client.get("/api/social-employee/receipts").json()
    assert receipts["chain_verified"] is True
    assert [r["action"] for r in receipts["receipts"]] == ["REGISTERED", "PROPOSED", "AUTHORIZED", "PROPOSED"]


def test_unknown_business_is_404(client):
    assert client.post("/api/social-employee/businesses/biz_missing/plan", json={}).status_code == 404
