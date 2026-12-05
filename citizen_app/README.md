# citizen_app (Flutter Client)

Connects to the HydraMind FastAPI backend (`HYDRAMIND_API_URL`, defaulting to `https://hydramind.onrender.com`):
- Queries `GET /api/v1/current-conditions/{lat}/{lon}` using device GPS (with Nilgiris fallback if GPS is unavailable).
- Fetches `GET /api/v1/risk-map/Nilgiris` and `GET /api/v1/villages/Nilgiris` to render a Village Risk summary panel.
- Always displays a `DEMO / SAMPLE DATA — Research prototype, not an official warning system` banner, and falls back to `OFFLINE / DEMO` when unreachable.
