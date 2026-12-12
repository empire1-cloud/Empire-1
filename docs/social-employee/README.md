# AI Social Media Employee — version 1 (drafts-only)

Evidence state: **BUILT NOT YET LIVE-VERIFIED.** Unit and HTTP tests pass locally; nothing has run against a live database, model provider, or social platform.

## What version 1 does

For a local business owner:

1. **Business profile** — name, category, city, services, hours, website, brand voice, languages, channels.
2. **Weekly content plan** — drafts posts for Facebook, Instagram and Google Business Profile through the Empire-1 Router.
3. **Owner decision** — approve (optionally with an edited caption) or skip each post. Approved posts wait for a connected channel; version 1 publishes nothing.
4. **Ad drafts** — two options for Meta or Google with headline, body, audience, and a daily budget capped at the owner's limit. Version 1 never launches ads or holds ad spend.
5. **AI-search visibility check** — asks model APIs local questions and records whether the business is named, with suggested fixes. Model APIs are not the consumer apps with live search, so this is a signal to track, not a ranking.
6. **Receipts** — every proposal and decision is a SHA-256 hash-chained receipt (`GET /api/social-employee/receipts` reports `chain_verified`).

AI proposes; the owner decides.

## API (all under `/api/social-employee`, bearer auth)

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/businesses` | Register a business |
| GET | `/businesses` | List the owner's businesses |
| POST | `/businesses/{id}/plan` | Draft a week of posts |
| GET | `/businesses/{id}/posts` | List posts |
| POST | `/posts/{id}/decision` | Approve or skip a post |
| POST | `/businesses/{id}/ads` | Draft ad options |
| POST | `/businesses/{id}/visibility` | Run an AI-search visibility check |
| GET | `/receipts` | Receipts and chain check |

## Configuration

| Variable | Use |
| --- | --- |
| `EMPIRE_ROUTER_MODEL` / `EMPIRE_ROUTER_FALLBACKS` | Default model route (existing Empire-1 Router settings) |
| `SOCIAL_EMPLOYEE_MODEL` | Optional `provider/model` for drafting |
| `SOCIAL_EMPLOYEE_VISIBILITY_MODELS` | Optional comma list of `provider/model` refs to ask in visibility checks |

Data lives in MongoDB collections prefixed `social_employee_`. If the database is not connected, an in-memory store is used and data does not persist.

## Not in version 1

Publishing to any platform, launching ads, auto-replies, TikTok, LinkedIn, X, billing. Publishing adapters plug into `backend/app/social_employee/publishers.py` once Meta App Review and Google Business Profile API access are granted.

## Tests

```bash
cd backend && python -m pytest tests/test_social_employee.py tests/test_social_employee_api.py
```
