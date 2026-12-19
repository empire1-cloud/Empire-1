"""Score leads by fit for a free preview site.

Higher score = better lead. The weights are a starting guess to tune once
real replies come in, not a measured model.
"""

from __future__ import annotations

from typing import Iterable, List

from .models import Lead

# Big chains have corporate sites; skip them.
CHAIN_NAMES = (
    "mcdonald", "taco bell", "del taco", "jack in the box", "burger king", "wendy",
    "carl's jr", "subway", "starbucks", "chipotle", "el pollo loco", "panda express",
    "domino", "pizza hut", "little caesars", "kfc", "popeyes", "in-n-out", "arby",
    "dunkin", "denny", "ihop", "chick-fil-a", "wingstop", "baskin", "jamba",
    "rubio", "sonic", "raising cane", "five guys", "el torito", "applebee", "olive garden",
)
FOCUS_CUISINES = ("mexican", "seafood", "mariscos", "taco", "taqueria", "birria",
                  "salvadoran", "pupusa", "latin", "carnes")


def is_chain(lead: Lead) -> bool:
    if lead.brand:
        return True
    name = lead.name.lower()
    return any(c in name for c in CHAIN_NAMES)


def score_lead(lead: Lead) -> Lead:
    reasons: List[str] = []
    score = 0
    check = lead.website_check
    if check is not None:
        score += round(check.weakness * 0.6)  # up to 60 points
        reasons.append(f"Web presence: {check.status} (+{round(check.weakness * 0.6)})")
    text = " ".join(filter(None, [lead.cuisine, lead.name])).lower()
    if any(c in text for c in FOCUS_CUISINES):
        score += 15
        reasons.append("Focus cuisine: Mexican, mariscos or Latin (+15)")
    if lead.phone:
        score += 8
        reasons.append("Phone listed, so the owner is reachable (+8)")
    if lead.address:
        score += 5
        reasons.append("Street address listed (+5)")
    if lead.socials:
        score += 7
        reasons.append("Active on social media but sends people nowhere they own (+7)")
    if lead.hours:
        score += 5
        reasons.append("Hours known, so the preview can show them (+5)")
    if is_chain(lead):
        score = 0
        reasons = ["Chain or franchise: has a corporate site, skip."]
    lead.score = min(score, 100)
    lead.tier = "A" if lead.score >= 70 else "B" if lead.score >= 45 else "C"
    lead.score_reasons = reasons
    return lead


def rank(leads: Iterable[Lead]) -> List[Lead]:
    scored = [score_lead(l) for l in leads]
    return sorted(scored, key=lambda l: (-l.score, l.name.lower()))
