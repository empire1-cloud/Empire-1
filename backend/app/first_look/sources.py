"""Where leads come from.

* OpenStreetMap through the public Overpass API: free, no key, public data
  under the ODbL licence (credit "© OpenStreetMap contributors").
* A CSV file you put together yourself, for places OSM is missing.

No paid listing API is used, so finding leads costs nothing.
"""

from __future__ import annotations

import csv
import json
import urllib.parse
import urllib.request
from typing import Callable, Dict, Iterable, List, Optional

from .models import Lead

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
# Generic client name on purpose: no personal details go to outside services.
USER_AGENT = "first-look-lead-finder/0.1 (+preview-site prototype)"
FOOD_AMENITIES = ("restaurant", "fast_food", "cafe", "food_court", "ice_cream")

Fetcher = Callable[[str, bytes], bytes]


def build_overpass_query(city: str, state: str = "California",
                         amenities: Iterable[str] = FOOD_AMENITIES,
                         timeout: int = 90) -> str:
    """Overpass QL for food places inside a city's admin boundary."""
    amen = "|".join(amenities)
    safe_city = city.replace('"', "")
    safe_state = state.replace('"', "")
    return (
        f"[out:json][timeout:{timeout}];"
        f'area["name"="{safe_state}"]["admin_level"="4"]->.st;'
        f'area["name"="{safe_city}"]["boundary"="administrative"](area.st)->.a;'
        f'(nwr["amenity"~"^({amen})$"](area.a););'
        "out tags center;"
    )


def _default_fetch(url: str, body: bytes) -> bytes:
    req = urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:  # nosec - fixed host
        return resp.read()


def _join_address(tags: Dict[str, str]) -> Optional[str]:
    street = " ".join(p for p in (tags.get("addr:housenumber"), tags.get("addr:street")) if p)
    unit = tags.get("addr:unit")
    if unit and street:
        street = f"{street} {unit if unit.lower().startswith(('ste', 'suite', '#', 'unit')) else 'Ste ' + unit}"
    return street or tags.get("addr:full")


STATE_CODES = {"California": "CA", "Arizona": "AZ", "Nevada": "NV", "Oregon": "OR", "Texas": "TX"}


def parse_overpass(payload: Dict, default_city: Optional[str] = None,
                   default_state: Optional[str] = None) -> List[Lead]:
    """Turn an Overpass JSON response into leads. Unnamed places are skipped."""
    leads: List[Lead] = []
    for el in payload.get("elements", []):
        tags = el.get("tags") or {}
        name = tags.get("name")
        if not name:
            continue
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        socials = {}
        for key in ("facebook", "instagram", "tiktok"):
            val = tags.get(f"contact:{key}") or tags.get(key)
            if val:
                socials[key] = val
        leads.append(Lead(
            name=name,
            source="OpenStreetMap",
            source_id=f"{el.get('type')}/{el.get('id')}",
            category=tags.get("amenity"),
            cuisine=tags.get("cuisine"),
            address=_join_address(tags),
            city=tags.get("addr:city") or default_city,
            state=tags.get("addr:state") or default_state,
            postcode=tags.get("addr:postcode"),
            phone=tags.get("phone") or tags.get("contact:phone"),
            website=tags.get("website") or tags.get("contact:website") or tags.get("url"),
            hours=tags.get("opening_hours"),
            lat=lat,
            lon=lon,
            socials=socials,
            brand=tags.get("brand") or tags.get("brand:wikidata"),
        ))
    return leads


def fetch_osm_leads(city: str, state: str = "California",
                    fetch: Fetcher = _default_fetch) -> List[Lead]:
    """Query Overpass once for a city. One request; be kind to the free service."""
    query = build_overpass_query(city, state)
    body = urllib.parse.urlencode({"data": query}).encode()
    raw = fetch(OVERPASS_URL, body)
    return parse_overpass(json.loads(raw), default_city=city,
                          default_state=STATE_CODES.get(state, state))


CSV_FIELDS = ("name", "address", "city", "state", "postcode", "phone", "website", "cuisine",
              "category", "hours", "facebook", "instagram", "tiktok", "notes", "source")


def load_csv_leads(path: str) -> List[Lead]:
    """Read leads you listed yourself. Only `name` is required."""
    leads: List[Lead] = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            if not row.get("name"):
                continue
            socials = {k: row[k] for k in ("facebook", "instagram", "tiktok") if row.get(k)}
            lead = Lead(
                name=row["name"],
                source=row.get("source") or f"CSV: {path.rsplit('/', 1)[-1]}",
                address=row.get("address") or None,
                city=row.get("city") or None,
                state=row.get("state") or None,
                postcode=row.get("postcode") or None,
                phone=row.get("phone") or None,
                website=row.get("website") or None,
                cuisine=row.get("cuisine") or None,
                category=row.get("category") or "restaurant",
                hours=row.get("hours") or None,
                socials=socials,
            )
            if row.get("notes"):
                lead.notes.append(row["notes"])
            leads.append(lead)
    return leads


def dedupe(leads: Iterable[Lead]) -> List[Lead]:
    """Merge leads that share a name and street number; first source wins, gaps filled."""
    out: Dict[str, Lead] = {}
    for lead in leads:
        num = (lead.address or "").split(" ")[0]
        key = f"{lead.slug}|{num}"
        if key not in out:
            out[key] = lead
            continue
        kept = out[key]
        for attr in ("address", "city", "state", "postcode", "phone", "website", "hours", "cuisine"):
            if not getattr(kept, attr) and getattr(lead, attr):
                setattr(kept, attr, getattr(lead, attr))
        for k, v in lead.socials.items():
            kept.socials.setdefault(k, v)
        kept.notes.append(f"Also listed in {lead.source}")
    return list(out.values())
