# HydraMind Security & Threat Model

## 1. Threat Model

| Threat | Impact | Mitigation in HydraMind |
|---|---|---|
| **False-alarm panic / spoofing official warnings** | Unauthorized alerts or misreading prototype outputs as official IMD/NDMA directives | All UIs (`README`, web dashboard, Flutter `citizen_app`) display a `Research Prototype / SAMPLE DATA` disclaimer. `/api/v1/alerts/send` creates `draft` records only; external SMS/WhatsApp dispatch is disabled by default (`ENABLE_ALERT_DISPATCH=false`). |
| **Alert endpoint abuse / spam** | Flooding alert store or exhausting downstream dispatch | `POST /api/v1/alerts/send`, `/approve`, and `/reject` require `X-API-Key` verified via `hmac.compare_digest`, enforce a 5 req/min per-IP sliding-window rate limit, deduplicate identical alerts within 15 minutes, and log every state change to SQLite `alert_audit_log`. |
| **API scraping / DoS via large payloads** | Memory exhaustion on 512 MB Render free-tier | `security_and_size_guard` middleware rejects `Content-Length > 2 MB` (`413`), `/predict` caps `satellite_image` at `1024x1024`, `_PREDICT_CACHE` is bounded (`max_entries=16`), and unsupported districts are rejected with `400`. |
| **Cross-origin abuse & clickjacking** | Unauthorized browser origins or iframe embedding | `CORSMiddleware` restricts origins to explicit `ALLOWED_ORIGINS` (wildcards stripped), methods to `GET, POST, OPTIONS`, and headers to `Content-Type, X-API-Key`. Security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`) are attached to all responses. |

## 2. Dependency Audits

Run locally and in CI:
- Python: `pip-audit` (or `pip list`)
- Frontend: `npm audit --omit=dev`

---

## Round 8 Security & Audit Refresh (`2026-12-19`)
- **Frontend `npm audit`:** `total: 4` (`critical: 1, high: 1, moderate: 2, low: 0`) in build/dev tooling (`vite` / `source-map-js`); zero runtime secrets or third-party auth tokens in client bundle.
- **Rate-Limit & Approval Review:** `/api/v1/alerts/send` enforces `5 req/min` per IP + `15-min` deduplication + `X-API-Key` (`hmac.compare_digest`). Optional 2-person approval (`REQUIRE_TWO_PERSON_APPROVAL=true` or `enforce_two_person=true`) blocks `approver == drafter` with HTTP `400`.
- **Immutable Audit & Dry-Run Templates:** `GET /api/v1/alerts/audit/export` exports CSV; `GET /api/v1/alerts/{id}/preview` returns static EN/TA templates with `dispatch_enabled: false`.
