"""Look at a lead's website and say how weak it is.

One GET per site, with a short timeout and a size cap. Nothing is submitted,
no forms are filled and no accounts are touched. The result is a signal for
a human to confirm, not a verdict: a missing website in a listing does not
prove the business has none.
"""

from __future__ import annotations

import datetime as dt
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable, Optional, Tuple

from .models import WebsiteCheck
from .sources import USER_AGENT

# Pages that are not a site the owner controls.
THIRD_PARTY_HOSTS = (
    "facebook.com", "fb.com", "instagram.com", "tiktok.com", "x.com", "twitter.com",
    "yelp.com", "doordash.com", "ubereats.com", "grubhub.com", "postmates.com",
    "seamless.com", "trycaviar.com", "toasttab.com", "order.online", "clover.com",
    "square.site", "linktr.ee", "linkin.bio", "beacons.ai", "allmenus.com",
    "menupages.com", "zmenu.com", "restaurantji.com", "mapquest.com",
    "google.com", "business.site", "g.page", "tripadvisor.com", "wanderlog.com",
    "restaurants-us.com", "wheree.com", "profile.place",
)
PARKED_MARKERS = (
    "domain is for sale", "buy this domain", "this domain may be for sale",
    "parked free", "domain parking", "godaddy.com/forsale", "sedoparking",
    "account suspended", "site not found", "coming soon",
)
MAX_BYTES = 512 * 1024

# (status, final_url, html) ; status is the HTTP code, or 0 when unreachable
Fetch = Callable[[str], Tuple[int, str, str]]


def _default_fetch(url: str) -> Tuple[int, str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:  # nosec - user-listed URL
            body = resp.read(MAX_BYTES).decode("utf-8", "replace")
            return resp.status, resp.geturl(), body
    except urllib.error.HTTPError as err:
        return err.code, url, ""
    except Exception:  # DNS failure, timeout, TLS error
        return 0, url, ""


def host_of(url: str) -> str:
    if "://" not in url:
        url = "http://" + url
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def is_third_party(url: str) -> bool:
    host = host_of(url)
    return any(host == h or host.endswith("." + h) for h in THIRD_PARTY_HOSTS)


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def check_website(url: Optional[str], fetch: Fetch = _default_fetch,
                  this_year: Optional[int] = None) -> WebsiteCheck:
    this_year = this_year or dt.date.today().year
    if not url:
        return WebsiteCheck(status="none", weakness=100, checked_at=_now(),
                            reasons=["No website listed in the source. Confirm by searching before pitching."])
    if is_third_party(url):
        return WebsiteCheck(status="third_party_only", url=url, weakness=85, checked_at=_now(),
                            reasons=[f"Only a third-party page ({host_of(url)}), not a site the owner controls."])

    target = url if "://" in url else "https://" + url
    code, final_url, html = fetch(target)
    if code == 0 and target.startswith("https://") and "://" not in url:
        code, final_url, html = fetch("http://" + url)
    if code == 0 or code >= 400:
        return WebsiteCheck(status="unreachable", url=url, weakness=90, checked_at=_now(),
                            reasons=[f"Site did not load (HTTP {code or 'no response'})."])

    reasons = []
    weakness = 0
    low = html.lower()
    if is_third_party(final_url):
        return WebsiteCheck(status="third_party_only", url=url, weakness=80, checked_at=_now(),
                            reasons=[f"Redirects to a third-party page ({host_of(final_url)})."])
    if any(m in low for m in PARKED_MARKERS):
        weakness += 60
        reasons.append("Looks parked, suspended or 'coming soon'.")
    if not final_url.startswith("https://"):
        weakness += 20
        reasons.append("No HTTPS, so browsers mark it 'Not secure'.")
    if 'name="viewport"' not in low and "name='viewport'" not in low:
        weakness += 20
        reasons.append("Not set up for phones (no mobile viewport).")
    years = [int(y) for y in re.findall(r"(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?(\d{4})", low)]
    if years and max(years) <= this_year - 3:
        weakness += 15
        reasons.append(f"Copyright year {max(years)} suggests it hasn't been updated in a while.")
    if "menu" not in low:
        weakness += 10
        reasons.append("No menu found on the home page.")
    if not re.search(r"\b(hours|horario|open|abierto)\b", low):
        weakness += 10
        reasons.append("No opening hours found on the home page.")
    if "tel:" not in low:
        weakness += 5
        reasons.append("No tap-to-call phone link.")
    weakness = min(weakness, 75)  # a real, loading site never scores as weak as no site
    status = "weak" if weakness >= 30 else "ok"
    return WebsiteCheck(status=status, url=url, weakness=weakness, reasons=reasons, checked_at=_now())
