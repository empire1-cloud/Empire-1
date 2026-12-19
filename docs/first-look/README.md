# First Look Sites — lead finder and preview builder (version 1)

Evidence state: **BUILT NOT YET LIVE-VERIFIED.** 12 unit tests pass with fixtures. The OpenStreetMap lookup and the website checker have not run against the live internet from the build environment (its network blocks the Overpass API), so run `find` once on your own machine to confirm.

Step 1 of the Solo Business Agent loop: **find** local food spots with no website or a weak one, then **build first**, a free preview site for the best leads.

## What it does not do

It sends no email, text, DM or call, posts nothing, uploads nothing, buys nothing and charges nothing. Previews are local files. Reaching out to any business is a later step that waits for your yes.

## Use it

```bash
cd backend

# 1. Find and score leads (OpenStreetMap + any CSV you add)
python -m app.first_look find --city "San Bernardino" --out out/leads
python -m app.first_look find --csv my-list.csv --no-osm --out out/leads   # your own list only

# 2. Build previews for the top 10 tier-A leads
python -m app.first_look build --leads out/leads/leads.json --top 10 --out out/previews

# 3. Or build one lead with owner-public details (menu, photos, hours)
python -m app.first_look build --leads out/leads/leads.json \
    --slug carnes-y-mariscos-luis --extras extras/luis.json --out out/previews
```

`out/` is git-ignored, so lead lists and previews stay off GitHub.

### Outputs

- `leads.json`, `leads.csv`, `leads.md`: every lead with tier (A/B/C), score, web-presence status and the reasons, plus the source of each fact.
- `previews/<slug>/index.html`: one self-contained page (no external scripts or fonts), plus `lead.json`.

## How leads are found and scored

- **Sources:** OpenStreetMap through the free Overpass API (one request per run, generic client name, data © OpenStreetMap contributors, ODbL), and CSV files you put together. No paid listing API.
- **Website check:** one GET per listed site, 12-second timeout, 512 KB cap. Flags: no site listed, only a third-party page (Facebook, Instagram, Yelp, DoorDash, Toast, directories), site down, parked, no HTTPS, not phone-friendly, old copyright year, no menu, no hours, no tap-to-call.
- **Score (0–100):** web weakness up to 60, focus cuisine (Mexican, mariscos, Latin) 15, phone 8, social accounts 7, address 5, hours 5. Chains score 0. Tier A ≥ 70, B ≥ 45. These weights are a starting guess, not a measured model.
- A missing website in a listing is a lead to confirm, not proof that the business has none.

## Preview rules

- Only facts from the lead record or an extras file you fill in: no invented menu items, prices, reviews, ratings or awards.
- A banner says it's a preview made for the business and not their official site, in English and Spanish.
- `noindex, nofollow, noarchive`, so search engines skip it.
- Photos only when you list them (photos the business posted publicly or sends you).
- English/Spanish toggle, tap-to-call, directions link, hours table with today highlighted, sticky call bar on phones.
- The footer lists where each fact came from and says the page comes down if the owner asks.

### Extras file

```json
{
  "tagline_en": "Carnes and mariscos in San Bernardino",
  "tagline_es": "Carnes y mariscos en San Bernardino",
  "phone": "(909) 555-0100",
  "hours": "Mo-Th 10:00-20:00; Fr-Su 09:00-22:00",
  "menu": [{"section": "Tacos", "items": [{"name": "Asada", "price": "$3", "description": "..."}]}],
  "menu_note": "Prices from the owner's posted menu",
  "photos": [{"url": "https://...", "alt": "Aguachile", "credit": "From the restaurant's Instagram"}],
  "specials": ["Taco Tuesday"],
  "about_en": "...", "about_es": "...",
  "order_url": "https://...",
  "sources": ["Owner's Instagram, read Dec 19 2026"]
}
```

## Tests

```bash
cd backend && python -m pytest tests/test_first_look.py
```

## Next steps (from the Solo Business Agent plan)

1. Run `find` live and tune the score weights against real leads.
2. Pitch drafts in English and Spanish, landing in the morning approval list. No message goes to any business without your yes.
3. Hosting previews on private links (Vercel), once you choose to.
