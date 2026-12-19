"""Data model for leads. Every fact keeps the name of the source it came from."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


def slugify(text: str) -> str:
    """ASCII slug that keeps accented Spanish names readable (Peña -> pena)."""
    norm = unicodedata.normalize("NFKD", text or "")
    ascii_text = norm.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    return slug or "business"


@dataclass
class WebsiteCheck:
    """Result of looking at a lead's web presence."""

    status: str  # none | third_party_only | unreachable | weak | ok | not_checked
    url: Optional[str] = None
    weakness: int = 0  # 0 (fine) .. 100 (no site at all)
    reasons: List[str] = field(default_factory=list)
    checked_at: Optional[str] = None


@dataclass
class Lead:
    name: str
    source: str  # e.g. "OpenStreetMap", "CSV: my-list.csv"
    source_id: Optional[str] = None
    category: Optional[str] = None  # restaurant | fast_food | cafe | ...
    cuisine: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None  # shown as written, e.g. "CA"
    postcode: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    hours: Optional[str] = None  # OSM opening_hours syntax or free text
    lat: Optional[float] = None
    lon: Optional[float] = None
    socials: Dict[str, str] = field(default_factory=dict)
    brand: Optional[str] = None  # chains carry a brand tag in OSM
    website_check: Optional[WebsiteCheck] = None
    score: int = 0
    tier: str = "C"
    score_reasons: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    key: Optional[str] = None  # unique folder name when two leads share a name

    @property
    def slug(self) -> str:
        return self.key or slugify(self.name)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["slug"] = self.slug
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Lead":
        data = dict(data)
        slug = data.pop("slug", None)
        if slug and not data.get("key") and slug != slugify(data.get("name", "")):
            data["key"] = slug
        check = data.pop("website_check", None)
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        lead = cls(**{k: v for k, v in data.items() if k in known})
        if isinstance(check, dict):
            lead.website_check = WebsiteCheck(**check)
        return lead


def assign_unique_slugs(leads: List["Lead"]) -> None:
    """Give leads that share a name distinct folder names, so no preview overwrites another.

    A key already recorded (for example in leads.json) is kept, so a slug that
    `find` printed still works in `build` even after filtering.
    """
    counts: Dict[str, int] = {}
    for lead in leads:
        counts[lead.slug] = counts.get(lead.slug, 0) + 1
    used = {lead.slug for lead in leads if counts[lead.slug] == 1}
    seen: set = set()
    for lead in leads:
        current = lead.slug
        if counts[current] == 1:
            continue
        if current not in seen and lead.key:
            seen.add(current)
            used.add(current)
            continue
        extra = lead.address or lead.source_id or ""
        cand = slugify(f"{lead.name} {extra}") if extra else slugify(lead.name)
        unique, n = cand, 2
        while unique in used:
            unique = f"{cand}-{n}"
            n += 1
        lead.key = unique
        used.add(unique)
