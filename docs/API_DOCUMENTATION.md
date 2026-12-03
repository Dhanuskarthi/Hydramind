# HydraMind — API Documentation (`API_DOCUMENTATION.md`)

Base URL: `http://localhost:8000` (Swagger UI at `/docs`).

| Method | Path | Purpose | Auth / Notes |
|---|---|---|---|
| `GET` | `/health` | Service health check | Public |
| `GET` | `/api/v1/model-status` | Returns `{xgboost, lstm, unet}` (`loaded` \| `fallback`) | Public |
| `GET` | `/api/v1/risk-map/{district}` | Rule-based weighted risk GeoJSON + `data_quality` | Bounded TTL-LRU cache + disk grid cache |
| `POST` | `/api/v1/predict?district_name={d}` | Full pipeline (LSTM + XGBoost + optional U-Net) | Validates `satellite_image <= 1024x1024`; includes `data_quality` |
| `POST` | `/api/v1/predict/custom` | Custom scenario inference (`CustomScenarioRequest`) | Returns `source`, `model_sources`, and `indicative_estimate_note` |
| `GET` | `/api/v1/current-conditions/{lat}/{lon}` | Live Open-Meteo weather + SoilGrids snapshot | Includes `data_quality` and `is_fallback` |
| `GET` | `/api/v1/infrastructure-risk?lat=&lon=` | Hospital/shelter counts near point | Public |
| `GET` | `/api/v1/evacuation-route?village={v}` | Nearest demo shelter distance | Explicitly tagged `is_demo: true`, `route_safety_status: UNVERIFIED_STRAIGHT_LINE_DEMO` |
| `GET` | `/api/v1/villages/{district}` | Demo village list (`is_demo: true`) | Returns `data_available: false` for unknown districts |
| `GET` | `/api/v1/alerts` | List drafted alerts in memory | Empty `[]` initially |
| `POST` | `/api/v1/alerts/send` | Draft an alert (`AlertDraftRequest`) | Requires `X-API-Key` (`ALERT_API_KEY`); rate-limited 5 req/min |
| `GET` | `/api/v1/historical-satellites` | Historical Indian flood reference list | Tagged `polygons_type: illustrative` |
| `GET` | `/api/v1/historical-satellites/{id}` | Event metadata + illustrative GeoJSON polygons | 2009 Nilgiris cites Cartosat-1 / IRS-P6 |
