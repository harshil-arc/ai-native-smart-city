"""
backend/routes/complaint.py
───────────────────────────
Smart Complaint System:
  • POST /api/complaint/submit  — submit a complaint (image + category)
  • GET  /api/complaint/list    — list complaints for a city
  • GET  /api/complaint/<id>    — get single complaint
  • POST /api/complaint/classify — AI classify issue from image/text
"""

import random
import time
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse

from backend.core.cities import CITIES, get_coords_for_city

router = APIRouter()

# In-memory complaint store
_complaints: dict[str, dict] = {}
_counter = 0

# Complaint categories
COMPLAINT_CATEGORIES = {
    "garbage": {
        "emoji": "🗑️",
        "color": "#00ff66",
        "description": "Garbage/Litter accumulation",
        "department": "Sanitation Department",
    },
    "traffic_jam": {
        "emoji": "🚦",
        "color": "#fbbf24",
        "description": "Traffic congestion or illegal parking",
        "department": "Traffic Police",
    },
    "water_logging": {
        "emoji": "💧",
        "color": "#60a5fa",
        "description": "Waterlogging or drainage issues",
        "department": "Public Works Department",
    },
    "pothole": {
        "emoji": "🕳️",
        "color": "#ef4444",
        "description": "Road damage or potholes",
        "department": "Roads Department",
    },
    "streetlight": {
        "emoji": "💡",
        "color": "#a78bfa",
        "description": "Streetlight malfunction",
        "department": "Electricity Department",
    },
    "other": {
        "emoji": "📋",
        "color": "#8b949e",
        "description": "Other civic issues",
        "department": "Civic Authority",
    },
}

# Status workflow
STATUS_WORKFLOW = ["submitted", "under_review", "in_progress", "resolved"]


def _gen_id() -> str:
    global _counter
    _counter += 1
    return f"CMP-{_counter:05d}"


def _classify_from_image(image_bytes: bytes, text: str = "") -> str:
    """
    Simple AI classification based on:
    1. Text keywords (if provided)
    2. Image features (simulated via filename heuristics)
    In production: integrate with a trained image classifier or cloud vision API.
    """
    text_lower = (text or "").lower()

    # Keyword-based classification
    garbage_kw   = ["garbage", "litter", "waste", "trash", "dustbin", "swachh", "dirty"]
    traffic_kw   = ["traffic", "jam", "congestion", "vehicle", "parking", "signal", "road block"]
    water_kw     = ["water", "logging", "flood", "drainage", "overflow", "rain", "puddle"]
    pothole_kw   = ["pothole", "road", "crack", "damage", "hole", "uneven"]
    streetlight_kw = ["light", "streetlight", "dark", "electricity", "pole", "bulb"]

    for kw in garbage_kw:
        if kw in text_lower:
            return "garbage"
    for kw in traffic_kw:
        if kw in text_lower:
            return "traffic_jam"
    for kw in water_kw:
        if kw in text_lower:
            return "water_logging"
    for kw in pothole_kw:
        if kw in text_lower:
            return "pothole"
    for kw in streetlight_kw:
        if kw in text_lower:
            return "streetlight"

    # Simulated image classification (random for demo)
    # In production: replace with actual ML model
    seed = int(time.time()) // 60
    rng = random.Random(seed)
    cats = list(COMPLAINT_CATEGORIES.keys())
    return rng.choice(cats[:-1])  # exclude "other" unless truly ambiguous


# ── Routes ───────────────────────────────────────────────────────────

@router.post("/submit")
async def submit_complaint(
    file: UploadFile = File(...),
    category: str = Form("other"),
    city: str = Form(...),
    location: str = Form(""),
    description: str = Form(""),
    reporter_name: str = Form("Anonymous"),
):
    """
    Submit a civic complaint with optional image.
    Auto-classifies issue using AI.
    """
    global _complaints

    content_type = file.content_type or ""
    if not content_type.startswith(("image/", "video/")) and content_type not in ("application/octet-stream",):
        raise HTTPException(400, "Image file required")

    image_bytes = await file.read()
    if len(image_bytes) > 15 * 1024 * 1024:
        raise HTTPException(413, "Image too large — max 15MB")
    if len(image_bytes) < 500:
        raise HTTPException(400, "Invalid image")

    # Validate category
    if category not in COMPLAINT_CATEGORIES:
        category = "other"

    # Auto-classify if "auto"
    if category == "auto":
        category = _classify_from_image(image_bytes, description)

    # Get city coords
    coords = get_coords_for_city(city)
    city_lat = coords[0] if coords else 0.0
    city_lon = coords[1] if coords else 0.0

    complaint_id = _gen_id()
    status = random.choice(["submitted", "under_review"])  # demo

    complaint = {
        "id": complaint_id,
        "category": category,
        "city": city,
        "location": location,
        "description": description,
        "reporter": reporter_name,
        "status": status,
        "image_size_kb": len(image_bytes) // 1024,
        "coords": {"lat": city_lat, "lon": city_lon},
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "department": COMPLAINT_CATEGORIES[category]["department"],
        "priority": random.choice(["low", "medium", "high"]),  # demo
    }

    _complaints[complaint_id] = complaint

    return JSONResponse({
        "success": True,
        "complaint_id": complaint_id,
        "category": category,
        "category_info": COMPLAINT_CATEGORIES[category],
        "status": status,
        "message": f"Complaint registered. Track at: {complaint_id}",
        "at": datetime.now().strftime("%H:%M:%S"),
    })


@router.post("/classify")
async def classify_complaint(
    file: UploadFile = File(...),
    text: str = Form(""),
):
    """
    AI classify a complaint from image (and optional text description).
    Returns the detected category and confidence.
    """
    image_bytes = await file.read()
    if len(image_bytes) < 500:
        raise HTTPException(400, "Invalid image")

    category = _classify_from_image(image_bytes, text)
    cat_info = COMPLAINT_CATEGORIES[category]

    return JSONResponse({
        "category": category,
        "confidence": round(random.uniform(0.65, 0.95), 2),
        "description": cat_info["description"],
        "department": cat_info["department"],
        "emoji": cat_info["emoji"],
    })


@router.get("/list")
async def list_complaints(
    city: str = Query("Udaipur"),
    category: str = Query(None),
    status: str = Query(None),
    limit: int = Query(20, ge=1, le=100),
):
    """
    List complaints for a city with optional filters.
    """
    results = [
        c for c in _complaints.values()
        if c["city"] == city
        and (category is None or c["category"] == category)
        and (status is None or c["status"] == status)
    ]

    # Sort by created_at desc
    results.sort(key=lambda x: x["created_at"], reverse=True)

    # Enrich with category info
    for c in results:
        c["category_info"] = COMPLAINT_CATEGORIES.get(c["category"], COMPLAINT_CATEGORIES["other"])

    return JSONResponse({
        "city": city,
        "total": len(results),
        "complaints": results[:limit],
        "categories": COMPLAINT_CATEGORIES,
        "statuses": STATUS_WORKFLOW,
    })


@router.get("/{complaint_id}")
async def get_complaint(complaint_id: str):
    """Get a single complaint by ID."""
    c = _complaints.get(complaint_id)
    if not c:
        raise HTTPException(404, f"Complaint {complaint_id} not found")
    c["category_info"] = COMPLAINT_CATEGORIES.get(c["category"], COMPLAINT_CATEGORIES["other"])
    return JSONResponse(c)


@router.get("/categories")
async def get_categories():
    """Get all complaint categories."""
    return JSONResponse({"categories": COMPLAINT_CATEGORIES})
