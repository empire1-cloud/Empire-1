"""Build a free preview site for one lead.

Output is a single self-contained index.html (no build step, no external
scripts or fonts) written to a local folder. Nothing is uploaded.

Rules the builder keeps, matching the Solo Business Agent guardrails:
* Only facts from the lead record or an extras file you fill in. No invented
  menu items, prices, reviews, ratings, awards or "since 19xx" claims.
* A visible banner says the page is a preview made for the business and is
  not their official site, in English and Spanish.
* The page asks search engines not to index it.
* Photos appear only when you list them (use only photos the business posted
  publicly or sends you).
"""

from __future__ import annotations

import html
import json
import re
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .models import Lead

DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
DAY_NAMES = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "es": ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"],
}

THEMES = {
    "mariscos": {"bg": "#f3f8fb", "ink": "#0f2a3a", "accent": "#0b7fab", "accent2": "#f2a541", "hero": "linear-gradient(135deg,#0b7fab,#0f4c6e)"},
    "mexican": {"bg": "#fbf6ef", "ink": "#2a1a10", "accent": "#c4421a", "accent2": "#2f7a4f", "hero": "linear-gradient(135deg,#c4421a,#7a2410)"},
    "default": {"bg": "#f7f5f0", "ink": "#1c1a17", "accent": "#b4532a", "accent2": "#2f7a4f", "hero": "linear-gradient(135deg,#b4532a,#5a2a14)"},
}


def pick_theme(lead: Lead, override: Optional[str] = None) -> Dict[str, str]:
    if override and override in THEMES:
        return THEMES[override]
    text = f"{lead.name} {lead.cuisine or ''}".lower()
    if any(w in text for w in ("mariscos", "seafood", "fish", "ceviche", "aguachile")):
        return THEMES["mariscos"]
    if any(w in text for w in ("mexican", "taco", "taqueria", "birria", "carnes", "latin")):
        return THEMES["mexican"]
    return THEMES["default"]


def parse_hours(spec: Optional[str]) -> Optional[List[Tuple[int, str]]]:
    """Parse simple OSM opening_hours like 'Mo-Fr 10:00-21:00; Sa,Su 09:00-22:00'.

    Returns [(day_index, '10:00-21:00'), ...] for all 7 days, or None when the
    format is not simple enough to read safely (then the raw text is shown).
    """
    if not spec:
        return None
    spec = spec.strip()
    if spec == "24/7":
        return [(i, "24 hours") for i in range(7)]
    table: Dict[int, str] = {}
    for part in [p.strip() for p in spec.split(";") if p.strip()]:
        m = re.fullmatch(r"([A-Za-z,\- ]+?)\s+((?:\d{1,2}:\d{2}-\d{1,2}:\d{2},?\s*)+|off|closed)", part)
        if not m:
            return None
        days_part, times = m.group(1).replace(" ", ""), m.group(2).strip()
        days: List[int] = []
        for chunk in days_part.split(","):
            if "-" in chunk:
                a, b = chunk.split("-", 1)
                if a not in DAYS or b not in DAYS:
                    return None
                i, j = DAYS.index(a), DAYS.index(b)
                days.extend(range(i, j + 1) if i <= j else list(range(i, 7)) + list(range(0, j + 1)))
            elif chunk in DAYS:
                days.append(DAYS.index(chunk))
            else:
                return None
        for d in days:
            table[d] = "closed" if times in ("off", "closed") else times.replace(",", ", ")
    return [(i, table.get(i, "closed")) for i in range(7)]


def _to12(t: str) -> str:
    h, m = (int(x) for x in t.split(":"))
    suffix = "AM" if h % 24 < 12 else "PM"
    h12 = h % 12 or 12
    return f"{h12}:{m:02d} {suffix}" if m else f"{h12} {suffix}"


def _fmt_range(r: str) -> str:
    if r in ("closed", "24 hours"):
        return r
    out = []
    for piece in r.split(", "):
        a, b = piece.split("-")
        out.append(f"{_to12(a)} – {_to12(b)}")
    return ", ".join(out)


def _e(text: Any) -> str:
    return html.escape(str(text), quote=True)


def _bi(en: str, es: str, tag: str = "span", cls: str = "") -> str:
    """Bilingual text: English shown by default, Spanish swapped in by the toggle."""
    c = f' class="{cls}"' if cls else ""
    return (f'<{tag}{c}><span lang="en">{_e(en)}</span>'
            f'<span lang="es" hidden>{_e(es)}</span></{tag}>')


def _tel(phone: str) -> str:
    digits = re.sub(r"[^\d+]", "", phone)
    if digits and not digits.startswith("+") and len(digits) == 10:
        digits = "+1" + digits
    return digits


def _safe_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    url = url.strip()
    if re.match(r"^[a-z][a-z0-9+.\-]*:", url, re.I) and not re.match(r"^https?://", url, re.I):
        return None  # javascript:, data:, mailto: and other schemes are not allowed
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    return url if re.match(r"^https?://[^\s\"'<>]+$", url) else None


def load_extras(path: Optional[str]) -> Dict[str, Any]:
    if not path:
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def render_preview(lead: Lead, extras: Optional[Dict[str, Any]] = None,
                   brand: str = "First Look Sites", contact: Optional[str] = None,
                   theme: Optional[str] = None) -> str:
    ex = extras or {}
    t = pick_theme(lead, theme or ex.get("theme"))
    name = ex.get("display_name") or lead.name
    city = lead.city or ""
    region = " ".join(p for p in [lead.state, lead.postcode] if p)
    full_address = ", ".join(p for p in [lead.address, city, region] if p)
    maps_url = ("https://www.google.com/maps/search/?api=1&query="
                + urllib.parse.quote(f"{name} {full_address}")) if lead.address else None
    phone = ex.get("phone") or lead.phone
    hours_spec = ex.get("hours") or lead.hours
    hours_rows = parse_hours(hours_spec)
    order_url = _safe_url(ex.get("order_url"))
    sources = [lead.source] + [s for s in ex.get("sources", []) if s]

    # ---- hero actions
    actions = []
    if phone:
        actions.append(f'<a class="btn" href="tel:{_e(_tel(phone))}">{_bi("Call to order", "Llama para ordenar")}</a>')
    if maps_url:
        actions.append(f'<a class="btn ghost" href="{_e(maps_url)}" rel="noopener" target="_blank">{_bi("Directions", "Cómo llegar")}</a>')
    if order_url:
        actions.append(f'<a class="btn ghost" href="{_e(order_url)}" rel="noopener" target="_blank">{_bi("Order online", "Ordena en línea")}</a>')

    tagline_en = ex.get("tagline_en") or ex.get("tagline") or (f"{lead.cuisine.replace(';', ', ').replace('_', ' ').title()} in {city}" if lead.cuisine and city else (f"Local food in {city}" if city else "Local food"))
    tagline_es = ex.get("tagline_es") or tagline_en

    # ---- menu (only what was provided)
    menu_html = ""
    menu = ex.get("menu") or []
    if menu:
        sections = []
        for sec in menu:
            items = []
            for it in sec.get("items", []):
                price = f'<span class="price">{_e(it["price"])}</span>' if it.get("price") else ""
                desc = f'<p class="desc">{_e(it["description"])}</p>' if it.get("description") else ""
                items.append(f'<li><div class="item"><span>{_e(it["name"])}</span>{price}</div>{desc}</li>')
            sections.append(f'<div class="menu-sec"><h3>{_e(sec.get("section", ""))}</h3><ul>{"".join(items)}</ul></div>')
        note = ex.get("menu_note")
        note_html = f'<p class="muted">{_e(note)}</p>' if note else ""
        menu_html = f'<section id="menu"><h2>{_bi("Menu", "Menú")}</h2>{note_html}<div class="menu">{"".join(sections)}</div></section>'
    else:
        call = f' <a href="tel:{_e(_tel(phone))}">{_e(phone)}</a>' if phone else ""
        menu_html = (f'<section id="menu"><h2>{_bi("Menu", "Menú")}</h2>'
                     f'<p class="placeholder">{_bi("Full menu goes here once the owner shares it.", "Aquí va el menú completo cuando el dueño lo comparta.")}{call}</p></section>')

    # ---- photos (only listed ones)
    photos = ex.get("photos") or []
    photos_html = ""
    if photos:
        figs = []
        for p in photos:
            src = _safe_url(p.get("url"))
            if not src:
                continue
            cap = f'<figcaption>{_e(p["credit"])}</figcaption>' if p.get("credit") else ""
            figs.append(f'<figure><img src="{_e(src)}" alt="{_e(p.get("alt", name))}" loading="lazy">{cap}</figure>')
        if figs:
            photos_html = f'<section id="photos"><h2>{_bi("Photos", "Fotos")}</h2><div class="gallery">{"".join(figs)}</div></section>'

    # ---- hours
    if hours_rows:
        rows = "".join(
            f'<tr data-day="{i}"><th>{_bi(DAY_NAMES["en"][i], DAY_NAMES["es"][i])}</th>'
            f'<td>{_bi(_fmt_range(r) if r != "closed" else "Closed", _fmt_range(r) if r != "closed" else "Cerrado")}</td></tr>'
            for i, r in hours_rows)
        hours_html = f'<table class="hours">{rows}</table>'
    elif hours_spec:
        hours_html = f'<p>{_e(hours_spec)}</p>'
    else:
        hours_html = f'<p class="placeholder">{_bi("Hours go here once the owner confirms them.", "Aquí va el horario cuando el dueño lo confirme.")}</p>'

    # ---- about / specials (owner-supplied only)
    about_html = ""
    if ex.get("about_en") or ex.get("about"):
        about_html = f'<section id="about"><h2>{_bi("About us", "Nosotros")}</h2>{_bi(ex.get("about_en") or ex["about"], ex.get("about_es") or ex.get("about_en") or ex["about"], "p")}</section>'
    specials_html = ""
    if ex.get("specials"):
        lis = "".join(f"<li>{_e(s)}</li>" for s in ex["specials"])
        specials_html = f'<section id="specials"><h2>{_bi("Specials", "Especiales")}</h2><ul class="specials">{lis}</ul></section>'

    socials_links = []
    for key, label in (("instagram", "Instagram"), ("facebook", "Facebook"), ("tiktok", "TikTok")):
        url = _safe_url((ex.get("socials") or {}).get(key) or lead.socials.get(key))
        if url:
            socials_links.append(f'<a href="{_e(url)}" rel="noopener" target="_blank">{label}</a>')

    contact_html = f' {_bi("Questions:", "Preguntas:")} {_e(contact)}' if contact else ""
    find_html = []
    if full_address:
        find_html.append(f'<p class="addr">{_e(full_address)}</p>')
    if phone:
        find_html.append(f'<p><a href="tel:{_e(_tel(phone))}">{_e(phone)}</a></p>')
    if maps_url:
        find_html.append(f'<p><a href="{_e(maps_url)}" rel="noopener" target="_blank">{_bi("Open in Maps", "Abrir en Mapas")}</a></p>')
    if socials_links:
        find_html.append(f'<p class="socials">{" · ".join(socials_links)}</p>')

    css = f"""
:root{{--bg:{t['bg']};--ink:{t['ink']};--accent:{t['accent']};--accent2:{t['accent2']};--card:#fff;--muted:#6b665e;--line:rgba(0,0,0,.08)}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}}
a{{color:var(--accent)}}.wrap{{max-width:880px;margin:0 auto;padding:0 18px}}
.preview-bar{{background:#1c1a17;color:#fff;font-size:13px;padding:8px 0}}.preview-bar .wrap{{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap}}
.lang{{background:transparent;border:1px solid rgba(255,255,255,.5);color:#fff;border-radius:999px;padding:4px 12px;font-size:13px;cursor:pointer}}
header.hero{{background:{t['hero']};color:#fff;padding:56px 0 44px}}header h1{{font-size:40px;line-height:1.1;margin:0 0 8px}}header p{{font-size:19px;margin:0 0 22px;opacity:.95}}
.btn{{display:inline-block;background:#fff;color:var(--ink);padding:12px 18px;border-radius:12px;font-weight:700;text-decoration:none;margin:0 8px 8px 0}}.btn.ghost{{background:transparent;color:#fff;border:2px solid rgba(255,255,255,.8)}}
section{{padding:28px 0;border-bottom:1px solid var(--line)}}h2{{font-size:24px;margin:0 0 14px}}
.menu{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}}.menu-sec{{background:var(--card);border-radius:14px;padding:14px 16px;border:1px solid var(--line)}}
.menu-sec h3{{margin:0 0 8px;color:var(--accent)}}.menu-sec ul{{list-style:none;margin:0;padding:0}}.menu-sec li{{padding:6px 0;border-top:1px dashed var(--line)}}.menu-sec li:first-child{{border-top:0}}
.item{{display:flex;justify-content:space-between;gap:10px;font-weight:600}}.price{{color:var(--accent2);white-space:nowrap}}.desc{{margin:2px 0 0;color:var(--muted);font-size:14px}}
.placeholder{{background:var(--card);border:2px dashed var(--line);border-radius:12px;padding:14px;color:var(--muted)}}.muted{{color:var(--muted)}}
.hours{{border-collapse:collapse;width:100%;max-width:420px;background:var(--card);border-radius:12px;overflow:hidden}}.hours th,.hours td{{text-align:left;padding:8px 12px;border-top:1px solid var(--line)}}.hours tr.today{{background:color-mix(in srgb,var(--accent) 12%,#fff);font-weight:700}}
.gallery{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px}}.gallery img{{width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:12px}}figure{{margin:0}}figcaption{{font-size:12px;color:var(--muted)}}
.specials li{{margin:4px 0}}.find{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:18px}}.addr{{font-weight:600}}
footer{{padding:24px 0 48px;color:var(--muted);font-size:13px}}
.callbar{{position:sticky;bottom:0;background:var(--accent);text-align:center;padding:12px}}.callbar a{{color:#fff;font-weight:700;text-decoration:none;font-size:17px}}
@media (min-width:760px){{.callbar{{display:none}}}}
"""
    js = """
(function(){var k='flLang',b=document.getElementById('lang');function set(l){document.documentElement.lang=l;
document.querySelectorAll('[lang=en],[lang=es]').forEach(function(n){if(n===document.documentElement)return;n.hidden=n.getAttribute('lang')!==l;});
b.textContent=l==='en'?'Español':'English';try{localStorage.setItem(k,l)}catch(e){}}
b.addEventListener('click',function(){set(document.documentElement.lang==='en'?'es':'en')});
var s='en';try{s=localStorage.getItem(k)||((navigator.language||'').slice(0,2)==='es'?'es':'en')}catch(e){}set(s);
var d=(new Date().getDay()+6)%7,r=document.querySelector('tr[data-day="'+d+'"]');if(r)r.className='today';})();
"""
    callbar = f'<div class="callbar"><a href="tel:{_e(_tel(phone))}">{_bi("Call", "Llamar")} {_e(phone)}</a></div>' if phone else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow, noarchive">
<title>{_e(name)} · Preview</title>
<style>{css}</style>
</head>
<body>
<div class="preview-bar" role="note"><div class="wrap">
<span>{_bi(f"Preview made for {name} by {brand}. Not the official website.", f"Vista previa hecha para {name} por {brand}. No es el sitio oficial.")}</span>
<button class="lang" id="lang" type="button">Español</button>
</div></div>
<header class="hero"><div class="wrap">
<h1>{_e(name)}</h1>
{_bi(tagline_en, tagline_es, "p")}
<div>{"".join(actions)}</div>
</div></header>
<main class="wrap">
{specials_html}
{menu_html}
{photos_html}
<section id="hours"><h2>{_bi("Hours", "Horario")}</h2>{hours_html}</section>
{about_html}
<section id="find"><h2>{_bi("Find us", "Encuéntranos")}</h2><div class="find">{"".join(find_html) or _bi("Address goes here once confirmed.", "Aquí va la dirección cuando se confirme.", "p", "placeholder")}</div></section>
</main>
<footer><div class="wrap">
<p>{_bi(f"This is a free preview {brand} built for {name}. It is hidden from search engines, and we take it down if the owner asks.", f"Esta es una vista previa gratis que {brand} hizo para {name}. Está oculta de los buscadores y la quitamos si el dueño lo pide.")}{contact_html}</p>
<p>{_bi("Facts on this page come from: ", "Los datos de esta página vienen de: ")}{_e("; ".join(dict.fromkeys(sources)))}.</p>
</div></footer>
{callbar}
<script>{js}</script>
</body>
</html>
"""


def build_preview(lead: Lead, out_dir: str, extras: Optional[Dict[str, Any]] = None,
                  brand: str = "First Look Sites", contact: Optional[str] = None,
                  theme: Optional[str] = None) -> Path:
    folder = Path(out_dir) / lead.slug
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "index.html"
    path.write_text(render_preview(lead, extras, brand, contact, theme), encoding="utf-8")
    (folder / "lead.json").write_text(json.dumps(lead.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return path
