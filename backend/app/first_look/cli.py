"""Command line for the lead finder and preview builder.

  python -m app.first_look find  --city "San Bernardino" --out out/leads
  python -m app.first_look find  --csv my-list.csv --no-osm --out out/leads
  python -m app.first_look build --leads out/leads/leads.json --top 10 --out out/previews
  python -m app.first_look build --leads out/leads/leads.json --slug carnes-y-mariscos-luis \
        --extras extras/luis.json --out out/previews

Nothing here sends a message, posts, uploads or charges anything.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import List

from .models import Lead, assign_unique_slugs
from .preview import build_preview, load_extras
from .scoring import rank
from .site_check import check_website
from .sources import dedupe, fetch_osm_leads, load_csv_leads


def _write_outputs(leads: List[Lead], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "leads.json").write_text(json.dumps([l.to_dict() for l in leads], indent=2, ensure_ascii=False), encoding="utf-8")
    with open(out / "leads.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["tier", "score", "name", "address", "city", "phone", "web_status", "website", "why", "source"])
        for l in leads:
            chk = l.website_check
            w.writerow([l.tier, l.score, l.name, l.address or "", l.city or "", l.phone or "",
                        chk.status if chk else "", l.website or "",
                        " | ".join((chk.reasons if chk else []) + l.notes), l.source])
    lines = ["# Leads", "", "Evidence: a missing website in a listing is a lead to confirm, not proof.", "",
             "| Tier | Score | Business | Web presence | Why |", "|---|---|---|---|---|"]
    for l in leads:
        chk = l.website_check
        why = "; ".join(chk.reasons) if chk else ""
        lines.append(f"| {l.tier} | {l.score} | {l.name} | {chk.status if chk else ''} | {why} |")
    (out / "leads.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def cmd_find(args: argparse.Namespace) -> int:
    leads: List[Lead] = []
    osm_failed = False
    if not args.no_osm:
        try:
            leads += fetch_osm_leads(args.city, args.state)
            print(f"OpenStreetMap: {len(leads)} named food places in {args.city}")
        except Exception as err:  # network blocked, Overpass busy, etc.
            osm_failed = True
            print(f"OpenStreetMap lookup failed: {err}", file=sys.stderr)
    for path in args.csv or []:
        rows = load_csv_leads(path)
        print(f"{path}: {len(rows)} rows")
        leads += rows
    leads = dedupe(leads)
    if not leads:
        print("No leads found, so existing outputs were left unchanged.", file=sys.stderr)
        return 1 if osm_failed or args.no_osm else 0
    for i, lead in enumerate(leads):
        if args.skip_site_check:
            from .models import WebsiteCheck
            lead.website_check = (WebsiteCheck(status="none", weakness=100,
                                               reasons=["No website listed in the source. Confirm by searching before pitching."])
                                  if not lead.website else WebsiteCheck(status="not_checked", url=lead.website, weakness=0))
        else:
            if lead.website and i:
                time.sleep(args.delay)
            lead.website_check = check_website(lead.website)
    leads = rank(leads)
    assign_unique_slugs(leads)
    if args.min_tier:
        allowed = {"A": "A", "B": "AB", "C": "ABC"}[args.min_tier]
        leads = [l for l in leads if l.tier in allowed]
    _write_outputs(leads, Path(args.out))
    counts = {t: sum(1 for l in leads if l.tier == t) for t in "ABC"}
    print(f"Wrote {len(leads)} leads to {args.out} (A: {counts['A']}, B: {counts['B']}, C: {counts['C']})")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    data = json.loads(Path(args.leads).read_text(encoding="utf-8"))
    leads = [Lead.from_dict(d) for d in data]
    assign_unique_slugs(leads)
    if args.slug:
        chosen = [l for l in leads if l.slug == args.slug]
        if not chosen:
            print(f"No lead with slug {args.slug}", file=sys.stderr)
            return 1
    else:
        chosen = [l for l in leads if l.tier == "A"][: args.top]
    extras = load_extras(args.extras)
    for lead in chosen:
        path = build_preview(lead, args.out, extras if args.slug else None,
                             brand=args.brand, contact=args.contact)
        print(f"Preview: {path}")
    return 0


def main(argv: List[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="first_look", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("find", help="find and score leads")
    f.add_argument("--city", default="San Bernardino")
    f.add_argument("--state", default="California")
    f.add_argument("--csv", action="append", help="extra leads from a CSV (repeatable)")
    f.add_argument("--no-osm", action="store_true", help="skip OpenStreetMap")
    f.add_argument("--skip-site-check", action="store_true", help="do not load websites")
    f.add_argument("--delay", type=float, default=1.0, help="seconds between website checks")
    f.add_argument("--min-tier", choices=["A", "B", "C"], default="C")
    f.add_argument("--out", default="out/leads")
    f.set_defaults(func=cmd_find)
    b = sub.add_parser("build", help="build preview sites")
    b.add_argument("--leads", required=True)
    b.add_argument("--slug", help="build one lead by slug")
    b.add_argument("--top", type=int, default=10, help="build the top N tier-A leads")
    b.add_argument("--extras", help="JSON with owner-public menu, photos, hours (with --slug)")
    b.add_argument("--brand", default="First Look Sites")
    b.add_argument("--contact", help="your contact line shown in the footer (optional)")
    b.add_argument("--out", default="out/previews")
    b.set_defaults(func=cmd_build)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
