"""Tests for the First Look Sites lead finder and preview builder. No network."""

import csv
import json
from pathlib import Path

from app.first_look import cli
from app.first_look.models import Lead, WebsiteCheck, slugify
from app.first_look.preview import parse_hours, render_preview, build_preview
from app.first_look.scoring import rank, score_lead
from app.first_look.site_check import check_website, is_third_party
from app.first_look.sources import (build_overpass_query, dedupe, fetch_osm_leads,
                                    load_csv_leads, parse_overpass)

FIX = Path(__file__).parent / "fixtures" / "first_look" / "overpass_sample.json"


def _osm():
    return parse_overpass(json.loads(FIX.read_text()), default_city="San Bernardino")


def test_slugify_handles_spanish_names():
    assert slugify("Mariscos El Peñón #2") == "mariscos-el-penon-2"


def test_overpass_query_targets_city_food_places():
    q = build_overpass_query("San Bernardino")
    assert '"San Bernardino"' in q and "restaurant|fast_food|cafe" in q
    assert '"name"="BadCity"' in build_overpass_query('Bad"City')  # quotes stripped


def test_parse_overpass_skips_unnamed_and_keeps_sources():
    leads = _osm()
    assert [l.name for l in leads] == ["Mariscos Ejemplo", "Taco Bell", "Taqueria Facebook Only", "Modern Cafe"]
    first = leads[0]
    assert first.address == "100 E Example St Ste B"
    assert first.source == "OpenStreetMap" and first.source_id == "node/1"
    assert leads[1].lat == 34.11  # way uses its center
    assert leads[2].socials["instagram"].endswith("taqueriafb")


def test_fetch_osm_leads_sends_one_request():
    calls = []

    def fake_fetch(url, body):
        calls.append((url, body))
        return FIX.read_bytes()

    leads = fetch_osm_leads("San Bernardino", fetch=fake_fetch)
    assert len(calls) == 1 and b"San+Bernardino" in calls[0][1]
    assert len(leads) == 4


def test_third_party_detection():
    assert is_third_party("https://www.facebook.com/x")
    assert is_third_party("m.yelp.com/biz/x")
    assert not is_third_party("https://luis-mariscos.com")


def test_site_check_statuses():
    assert check_website(None).status == "none"
    assert check_website("https://www.facebook.com/x").status == "third_party_only"
    down = check_website("https://dead.example", fetch=lambda u: (0, u, ""))
    assert down.status == "unreachable" and down.weakness == 90

    old = '<html><body>Welcome <p>&copy; 2016 Old Place</p></body></html>'
    weak = check_website("http://old.example", fetch=lambda u: (200, u, old), this_year=2026)
    assert weak.status == "weak"
    assert any("HTTPS" in r for r in weak.reasons)
    assert any("2016" in r for r in weak.reasons)

    good = ('<html><head><meta name="viewport" content="width=device-width"></head>'
            '<body>Menu Hours <a href="tel:+19095550100">call</a> &copy; 2026</body></html>')
    ok = check_website("https://good.example", fetch=lambda u: (200, u, good), this_year=2026)
    assert ok.status == "ok" and ok.weakness < 30

    redirect = check_website("https://x.example", fetch=lambda u: (200, "https://www.instagram.com/x", ""))
    assert redirect.status == "third_party_only"


def test_scoring_ranks_no_site_mexican_first_and_zeroes_chains():
    leads = _osm()
    leads[0].website_check = check_website(None)
    leads[1].website_check = check_website(leads[1].website, fetch=lambda u: (200, u, ""))
    leads[2].website_check = check_website(leads[2].website)
    leads[3].website_check = WebsiteCheck(status="ok", weakness=10)
    ranked = rank(leads)
    assert ranked[0].name == "Mariscos Ejemplo" and ranked[0].tier == "A"
    chain = next(l for l in ranked if l.name == "Taco Bell")
    assert chain.score == 0 and "Chain" in chain.score_reasons[0]
    assert ranked[-1].name == "Taco Bell"


def test_csv_and_dedupe(tmp_path):
    p = tmp_path / "list.csv"
    p.write_text("name,address,phone,instagram\nMariscos Ejemplo,100 E Example St,,https://instagram.com/me\nNo Phone Tacos,1 A St,,\n")
    rows = load_csv_leads(str(p))
    assert rows[0].source == "CSV: list.csv" and rows[0].socials
    merged = dedupe(_osm() + rows)
    ejemplo = next(l for l in merged if l.name == "Mariscos Ejemplo")
    assert ejemplo.socials.get("instagram") and any("CSV" in n for n in ejemplo.notes)
    assert len(merged) == 5


def test_parse_hours():
    rows = parse_hours("Mo-Th 10:00-20:00; Fr-Su 09:00-22:00")
    assert rows[0] == (0, "10:00-20:00") and rows[6] == (6, "09:00-22:00")
    assert parse_hours("Tu-Su 08:00-15:00")[0] == (0, "closed")
    assert parse_hours("24/7")[3] == (3, "24 hours")
    assert parse_hours("call ahead, varies") is None


def test_preview_has_guardrails_and_no_invented_content():
    lead = _osm()[0]
    page = render_preview(lead, brand="First Look Sites")
    assert '<meta name="robots" content="noindex, nofollow, noarchive">' in page
    assert "Not the official website" in page and "No es el sitio oficial" in page
    assert 'href="tel:+19095550100"' in page
    assert "Full menu goes here once the owner shares it." in page  # no made-up menu
    for banned in ("★", "stars", "reviews", "rating", "Best in", "since 19", "award"):
        assert banned not in page.lower()
    assert "10 AM – 8 PM" in page
    assert "Facts on this page come from" in page and "OpenStreetMap" in page


def test_preview_escapes_and_uses_extras(tmp_path):
    lead = Lead(name='Tacos <script>alert(1)</script>', source="CSV: test", city="San Bernardino")
    extras = {"menu": [{"section": "Tacos", "items": [{"name": "Asada", "price": "$3"}]}],
              "photos": [{"url": "javascript:alert(1)"}, {"url": "https://img.example/a.jpg", "alt": "taco"}],
              "sources": ["Owner's Instagram"]}
    page = render_preview(lead, extras)
    assert "<script>alert(1)</script>" not in page
    assert "Asada" in page and "$3" in page
    assert "javascript:" not in page and "https://img.example/a.jpg" in page
    path = build_preview(lead, str(tmp_path), extras)
    assert path.exists() and (path.parent / "lead.json").exists()


def test_cli_find_and_build_offline(tmp_path, capsys):
    p = tmp_path / "list.csv"
    p.write_text("name,address,city,phone,cuisine\nMariscos Uno,1 A St,San Bernardino,9095550101,seafood\n"
                 "Cafe Dos,2 B St,San Bernardino,,coffee\n")
    out = tmp_path / "leads"
    assert cli.main(["find", "--no-osm", "--csv", str(p), "--skip-site-check", "--out", str(out)]) == 0
    data = json.loads((out / "leads.json").read_text())
    assert data[0]["name"] == "Mariscos Uno" and data[0]["tier"] == "A"
    assert list(csv.reader(open(out / "leads.csv")))[0][0] == "tier"
    prev = tmp_path / "previews"
    assert cli.main(["build", "--leads", str(out / "leads.json"), "--out", str(prev)]) == 0
    assert (prev / "mariscos-uno" / "index.html").exists()
    assert not (prev / "cafe-dos").exists()


def test_osm_failure_keeps_existing_outputs(tmp_path, monkeypatch):
    out = tmp_path / "leads"
    out.mkdir()
    (out / "leads.json").write_text('[{"name": "Keep Me", "source": "x"}]')

    def boom(*a, **k):
        raise OSError("blocked")

    monkeypatch.setattr(cli, "fetch_osm_leads", boom)
    assert cli.main(["find", "--skip-site-check", "--out", str(out)]) == 1
    assert "Keep Me" in (out / "leads.json").read_text()


def test_state_comes_from_lead_not_hardcoded():
    az = Lead(name="Tacos AZ", source="CSV: t", address="1 A St", city="Phoenix", state="AZ", postcode="85001")
    page = render_preview(az)
    assert "Phoenix, AZ 85001" in page and ", CA" not in page
    osm = parse_overpass(json.loads(FIX.read_text()), default_city="San Bernardino", default_state="CA")
    assert osm[0].state == "CA"


def test_same_name_leads_get_separate_preview_folders(tmp_path):
    from app.first_look.models import assign_unique_slugs
    a = Lead(name="Mariscos Uno", source="CSV", address="1 A St")
    b = Lead(name="Mariscos Uno", source="CSV", address="9 B Ave")
    c = Lead(name="Solo Spot", source="CSV")
    assign_unique_slugs([a, b, c])
    assert a.slug != b.slug and c.slug == "solo-spot"
    pa, pb = build_preview(a, str(tmp_path)), build_preview(b, str(tmp_path))
    assert pa != pb and pa.exists() and pb.exists()
    again = Lead.from_dict(b.to_dict())
    assert again.slug == b.slug


def test_recorded_slug_survives_filtering(tmp_path):
    from app.first_look.models import assign_unique_slugs
    a = Lead(name="Mariscos Uno", source="CSV", address="1 A St")
    b = Lead(name="Mariscos Uno", source="CSV", address="9 B Ave")
    assign_unique_slugs([a, b])
    kept = Lead.from_dict(b.to_dict())  # only this one survives a tier filter
    assign_unique_slugs([kept])
    assert kept.slug == b.slug != "mariscos-uno"
    leads_file = tmp_path / "leads.json"
    leads_file.write_text(json.dumps([b.to_dict()]))
    assert cli.main(["build", "--leads", str(leads_file), "--slug", b.slug, "--out", str(tmp_path / "p")]) == 0
