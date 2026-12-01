# Contributing to HydraMind

## Local Setup

1. Copy `backend/.env.example` to `backend/.env` and set `ALERT_API_KEY` (and optionally `OPENTOPOGRAPHY_API_KEY`).
2. Install backend dependencies in a virtual environment:
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # Windows: .\venv\Scripts\activate
   pip install -r requirements.txt -r requirements-dev.txt
   ```
3. Install frontend dependencies:
   ```bash
   cd frontend
   npm install
   ```
4. Or run both via `make dev` (Linux/macOS) or `.\run_dev.ps1` (Windows).

## Verification Before Opening a PR

- Backend unit tests: `cd backend && pytest -v`
- Frontend production build: `cd frontend && npm run build`
- Reproducible ML evaluation (if modifying features/models): `cd backend && python ../ml_models/evaluate_and_train.py`
- Keep all synthetic/demo datasets explicitly labelled; never commit secrets or `.env` files.
