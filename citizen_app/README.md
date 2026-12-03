# citizen_app (Flutter Client)

Connects to the HydraMind FastAPI backend (`HYDRAMIND_API_URL`, defaulting to `https://hydramind.onrender.com`):
- Queries `GET /api/v1/current-conditions/{lat}/{lon}` using device GPS (with Nilgiris fallback if GPS is unavailable).
- Displays `OFFLINE / DEMO` when the backend is unreachable rather than fabricating critical alerts.
