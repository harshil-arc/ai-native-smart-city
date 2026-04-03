"""
╔══════════════════════════════════════════════════════════════════╗
║   SmartCity AI  —  FastAPI Backend                               ║
║   Run:  uvicorn backend.main:app --reload --port 5000            ║
╚══════════════════════════════════════════════════════════════════╝
"""

import os
from contextlib import asynccontextmanager

# Load environment configuration (loads .env if present)
from backend.core.config import settings

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.requests import Request
from starlette.responses import Response

from backend.routes import traffic, weather, waste, predict, alerts
from backend.routes import emergency, complaint, disaster


# ── Lifespan: warm up YOLO + ML on startup ──────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    from backend.core.yolo_engine import warm_up
    from backend.core.ml_engine import warm_up as ml_warm
    await warm_up()
    ml_warm()
    yield


app = FastAPI(
    title="SmartCity AI",
    version="6.0",
    description="AI-powered traffic · weather · waste · emergency · disaster intelligence",
    lifespan=lifespan,
)

# ── CORS ─────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ──────────────────────────────────────────────────────────
app.include_router(traffic.router,    prefix="/api/traffic",    tags=["Traffic"])
app.include_router(weather.router,   prefix="/api/weather",   tags=["Weather"])
app.include_router(waste.router,      prefix="/api/waste",      tags=["Waste"])
app.include_router(predict.router,    prefix="/api/predict",   tags=["ML Predict"])
app.include_router(alerts.router,     prefix="/api/alerts",     tags=["Alerts"])
app.include_router(emergency.router, prefix="/api/emergency", tags=["Emergency"])
app.include_router(complaint.router,  prefix="/api/complaint",  tags=["Complaints"])
app.include_router(disaster.router,   prefix="/api/disaster",   tags=["Disaster"])

# ── Serve compiled frontend ───────────────────────────────────────────
FRONTEND = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.isdir(os.path.join(FRONTEND, "static")):
    app.mount("/static", StaticFiles(directory=os.path.join(FRONTEND, "static")), name="static")


@app.get("/", include_in_schema=False)
async def serve_index():
    return FileResponse(os.path.join(FRONTEND, "templates", "index.html"))


@app.get("/health")
async def health():
    return {"status": "ok", "version": "6.0"}


# ── Global file size limit override (Starlette) ─────────────────────
# This is handled at route level in traffic.py
