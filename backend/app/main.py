"""
HydraMind - real-time, village-level flood risk mapping.

Architecture (see README.md for the full diagram):

    OpenStreetMap ---> hydrology + infrastructure  --\
    OpenTopography -> terrain (elevation/slope)      --> 150m grid --> Risk Engine --> GeoJSON --> React/Flutter
    RainViewer/Open-Meteo -> live rainfall + soil    --/
    SoilGrids -> soil permeability                  --/

Run with:
    uvicorn app.main:app --reload
"""
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_storage_mode, load_risk_thresholds, settings
from app.db import close_db_pool, init_db_pool
from app.routers import alerts, evacuation, feedback, historical, predict, risk, villages
from app.services.rainfall_provider import get_provider_statuses

logger = logging.getLogger("hydramind.startup")


async def _background_refresh_loop():
    """Periodically refresh the default district prediction cache in the background."""
    while True:
        try:
            await asyncio.sleep(900)
            await predict.predict_flood_risk(district_name="Nilgiris", include_unet=False, satellite_image=None)
        except asyncio.CancelledError:
            break
        except Exception as exc:  # noqa: BLE001
            logger.debug("Background cache refresh skipped: %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    statuses = {
        "xgboost": predict.xgb_predictor.status,
        "lstm": predict.lstm.status,
        "unet": predict.unet.status,
    }
    for name, status in statuses.items():
        if status == "loaded":
            logger.warning("[MODEL STARTUP] %s: LOADED from %s", name.upper(), settings.MODEL_DIR)
        else:
            logger.warning(
                "[MODEL STARTUP] %s: FALLBACK (artifact missing or failed in %s)",
                name.upper(),
                settings.MODEL_DIR,
            )
    if not _has_frontend_bundle():
        logger.warning(
            "[FRONTEND STARTUP] static/ bundle missing at %s; "
            "serving API-only mode (use root Dockerfile for unified build).",
            STATIC_DIR,
        )
    storage_mode = get_storage_mode()
    logger.warning(
        "[STORAGE STARTUP] storage_mode=%s (GRID_CACHE_DIR=%s)",
        storage_mode,
        settings.GRID_CACHE_DIR,
    )
    await init_db_pool()
    refresh_task = None
    if settings.ENABLE_BACKGROUND_REFRESH:
        refresh_task = asyncio.create_task(_background_refresh_loop())
    try:
        yield
    finally:
        if refresh_task is not None:
            refresh_task.cancel()
            try:
                await refresh_task
            except asyncio.CancelledError:
                pass
        await close_db_pool()


app = FastAPI(
    title="HydraMind Flood Risk API",
    description="Real-time, village-level flood risk mapping built on free/open data sources.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.ALLOWED_ORIGINS if o.strip() and o.strip() != "*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key"],
)

MAX_REQUEST_BYTES = 2 * 1024 * 1024  # 2 MB cap


@app.middleware("http")
async def security_and_size_guard(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > MAX_REQUEST_BYTES:
        return JSONResponse(status_code=413, content={"detail": "Request body exceeds 2 MB limit."})

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path.startswith("/api/v1/alerts"):
        response.headers["Cache-Control"] = "no-store"
    return response

app.include_router(risk.router)
app.include_router(alerts.router)
app.include_router(villages.router)
app.include_router(predict.router)
app.include_router(evacuation.router)
app.include_router(feedback.router)
app.include_router(historical.router)


def _has_frontend_bundle() -> bool:
    return os.path.isdir(STATIC_DIR) and os.path.exists(os.path.join(STATIC_DIR, "index.html"))


@app.get("/health")
async def health():
    thresholds, thresholds_status = load_risk_thresholds()
    return {
        "status": "ok",
        "frontend_bundle": _has_frontend_bundle(),
        "storage_mode": get_storage_mode(),
        "feedback_storage": "postgres" if os.getenv("DATABASE_URL", "").strip() else "ephemeral",
        "thresholds_status": thresholds_status,
        "risk_thresholds": thresholds,
        "data_providers": get_provider_statuses(),
    }


# ---- Static Frontend Serving (Single-origin / Render deployment) ----
STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")

if os.path.isdir(STATIC_DIR):
    @app.exception_handler(StarletteHTTPException)
    async def spa_exception_handler(request, exc):
        if exc.status_code == 404 and not request.url.path.startswith("/api"):
            index_path = os.path.join(STATIC_DIR, "index.html")
            if os.path.exists(index_path):
                return FileResponse(index_path)
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
else:
    @app.get("/")
    async def root():
        return {
            "name": "HydraMind Flood Risk API",
            "status": "running",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "docs": "/docs",
            "endpoints": [
                "GET  /api/v1/risk-map/{district_name}",
                "GET  /api/v1/current-conditions/{lat}/{lon}",
                "GET  /api/v1/alerts",
                "POST /api/v1/alerts/send",
                "GET  /api/v1/villages/{district_name}",
                "POST /api/v1/predict",
                "GET  /api/v1/evacuation-route",
                "GET  /api/v1/infrastructure-risk",
            ],
        }
