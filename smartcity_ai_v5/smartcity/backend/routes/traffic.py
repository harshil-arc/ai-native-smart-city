"""
backend/routes/traffic.py
──────────────────────────
POST /api/traffic/detect   — upload image/frame → YOLO detection (50MB limit)
GET  /api/traffic          — current congestion (city-based simulation)
GET  /api/traffic/history  — last N congestion records
"""

import io
import random
import time
import asyncio
from collections import deque
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse

from backend.core.yolo_engine import detect_image
from backend.core.cities import CITIES

router = APIRouter()

# In-memory ring buffer for trend data (per city)
_history: dict[str, deque] = {}
MAX_HISTORY = 60

# Max upload size: 50MB
MAX_FILE_SIZE = 50 * 1024 * 1024


@router.post("/detect")
async def detect_traffic(
    file: UploadFile = File(...),
    conf: float = Form(0.35),
    city: Optional[str] = Form(None),
    imgsz: int = Form(800),
):
    """
    Upload an image or video frame for YOLO detection.
    Supports JPEG, PNG, WebP images and video frames.
    Returns detection counts, annotated image (base64), density, suggestions.
    """
    # Validate file type
    content_type = file.content_type or ""
    if not (
        content_type.startswith("image/") or
        content_type.startswith("video/") or
        content_type in ("application/octet-stream", "image/jpeg", "image/png", "image/webp")
    ):
        raise HTTPException(400, f"Unsupported file type: {content_type}")

    # Read file
    image_bytes = await file.read()

    # Size validation
    if len(image_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            413,
            f"File too large ({len(image_bytes) // (1024*1024)}MB). Max 50MB."
        )

    if len(image_bytes) < 1000:
        raise HTTPException(400, "File too small — not a valid image")

    # Run detection
    result = await detect_image(
        image_bytes,
        conf_thr=max(0.1, min(0.9, conf)),
        imgsz=min(max(320, imgsz), 1280),  # clamp to valid range
    )

    # Append to history
    if city:
        buf = _history.setdefault(city, deque(maxlen=MAX_HISTORY))
        buf.append({
            "score": result["score"],
            "density": result["density"],
            "total": result["total"],
            "at": result["at"]
        })

    return JSONResponse(result)


@router.get("")
async def get_traffic(city: str = Query("Udaipur")):
    """
    Returns simulated/live congestion state for a city.
    Used by the dashboard tile when no image is uploaded.
    """
    info = CITIES.get(city, {})
    seed = int(time.time()) // 60
    rng = random.Random(seed + hash(city) % 9999)

    h = datetime.now().hour
    rush = (7 <= h <= 9) or (17 <= h <= 20)

    if rush:
        score = rng.uniform(22, 45)
    else:
        score = rng.uniform(5, 30)

    density = "HIGH" if score >= 25 else "MEDIUM" if score >= 12 else "Low"
    pct = min(100, int(score / 45 * 100))

    return {
        "city":           city,
        "state":          info.get("state", ""),
        "congestion_pct": density,
        "score":          round(score, 1),
        "density_pct":    pct,
        "is_rush_hour":   rush,
        "at":             datetime.now().strftime("%H:%M:%S"),
    }


@router.get("/history")
async def traffic_history(city: str = Query("Udaipur"), n: int = Query(30)):
    buf = _history.get(city, deque())
    return {"city": city, "history": list(buf)[-n:]}


@router.get("/supported-classes")
async def supported_classes():
    """Return list of detectable vehicle classes."""
    from backend.core.yolo_engine import YOLO_CLS
    return {"classes": YOLO_CLS, "description": "Vehicle classes detectable by YOLO model"}
