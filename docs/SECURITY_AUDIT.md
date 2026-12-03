# HydraMind — Security Audit (`SECURITY_AUDIT.md`)

**Audit Date**: 2026-12-03

## Confirmed Findings & Remediation

| ID | File / Component | Vulnerability / Risk | Severity | Remediation Implemented |
|---|---|---|---|---|
| SEC-01 | `backend/app/routers/alerts.py` | Unauthenticated `POST /api/v1/alerts/send` accepted arbitrary dicts with no rate limit. | High | Added `AlertDraftRequest` Pydantic validation, `X-API-Key` header check via `hmac.compare_digest`, and 5 req/min IP rate limit (`429`). |
| SEC-02 | `docker-compose.yml` | Hardcoded `POSTGRES_PASSWORD: hydramind` in plaintext. | Medium | Replaced with `${POSTGRES_PASSWORD:-change_me_in_production}` environment variable substitution. |
| SEC-03 | `backend/app/routers/predict.py` | Unbounded `satellite_image` nested list could trigger memory exhaustion (DoS) on 512 MB Render tier. | Medium | Added dimension cap (`<= 1024 x 1024`, returning HTTP `413` if exceeded) and bounded LRU cache (`max_entries=16`). |
| SEC-04 | `backend/app/config.py` | Default `ALLOWED_ORIGINS` omitted Vite port `5173`. | Low | Updated default to `http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173`. |
| SEC-05 | `frontend/.env.production` | Environment file tracked in Git (`VITE_API_URL` only, no secret). | Low | Verified no API secrets are committed in `.env.production` or `backend/.env` (which is gitignored). |

## Remaining Security Recommendations
- Replace `X-API-Key` with JWT / OAuth2 + RBAC backed by the new `users` and `audit_logs` tables in `database/schema.sql`.
- Add `pip-audit` and `npm audit` steps to `.github/workflows/ci.yml`.
