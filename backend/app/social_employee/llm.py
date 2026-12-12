"""Model access through the Empire-1 Router (no vendor SDK dependency)."""

from __future__ import annotations

import json
import os
import re
from typing import Awaitable, Callable

LLM = Callable[[str, str, str], Awaitable[str]]  # (system, user, model_ref) -> text


async def router_llm(system: str, user: str, model_ref: str = "") -> str:
    from app.services.empire_router_service import request_chat, resolve_route

    route = resolve_route(model_ref or os.getenv("SOCIAL_EMPLOYEE_MODEL", ""))
    response = await request_chat(
        {
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.7,
            "max_tokens": 2500,
        },
        route,
    )
    try:
        return response["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("Model response had no message content") from exc


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def parse_json(text: str) -> dict:
    """Parse a JSON object from model text, tolerating code fences and lead-in prose."""
    cleaned = _FENCE.sub("", text.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("Model did not return a JSON object")
    return json.loads(cleaned[start : end + 1])
