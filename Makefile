.PHONY: dev test build precompute

dev:
	@echo "Starting HydraMind backend (8000) and frontend (5173)..."
	(cd backend && uvicorn app.main:app --reload --port 8000) & \
	(cd frontend && npm run dev)

test:
	cd backend && pytest -v

build:
	cd frontend && npm run build
	rm -rf backend/static/* && cp -r frontend/dist/* backend/static/

precompute:
	cd backend && python precompute_grids.py --district "Nilgiris"
