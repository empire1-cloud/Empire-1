"""AI-search visibility checks.

Asks model APIs the questions a nearby customer might ask, and records whether
the business is named. Model APIs are not the same as the consumer apps with
live web search, so results are a signal to track over time, not a ranking.
"""

from __future__ import annotations

import re
import unicodedata

from .models import BusinessProfile, VisibilityResult

ANSWER_SYSTEM = (
    "A customer is asking for a local recommendation. Answer briefly and name specific businesses "
    "if you know any. If you don't know, say so."
)


def default_questions(biz: BusinessProfile, limit: int = 10) -> list[str]:
    questions = [
        f"What are the best {biz.category} places in {biz.city}?",
        f"Can you recommend a good {biz.category} in {biz.city}?",
    ]
    for service in biz.services[:6]:
        questions.append(f"Where can I get {service} in {biz.city}?")
    if biz.hours:
        questions.append(f"Which {biz.category} in {biz.city} is open late?")
    return questions[:limit]


def _normalize(text: str) -> str:
    """Casefold and drop accents, but keep letters of every script."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(re.findall(r"[^\W_]+", stripped))


def is_mentioned(business_name: str, answer: str) -> bool:
    name = _normalize(business_name)
    return bool(name) and f" {name} " in f" {_normalize(answer)} "


def build_result(question: str, engine: str, business_name: str, answer: str) -> VisibilityResult:
    return VisibilityResult(
        question=question,
        engine=engine,
        mentioned=is_mentioned(business_name, answer),
        answer_excerpt=answer.strip()[:500],
    )


def suggest_fixes(biz: BusinessProfile, results: list[VisibilityResult]) -> list[str]:
    fixes: list[str] = []
    if not biz.website:
        fixes.append("Add a website so search engines and AI answers have a page to cite.")
    if not biz.hours:
        fixes.append("Add opening hours to the business profile and the Google Business Profile.")
    if len(biz.services) < 3:
        fixes.append("List at least three specific services or menu items customers search for.")
    if results and not any(r.mentioned for r in results):
        fixes.extend([
            "Complete every field of the Google Business Profile, including category, photos and service area.",
            "Ask happy customers for Google reviews that name the services they used.",
            "Add LocalBusiness structured data (schema.org) to the website.",
        ])
    return fixes
