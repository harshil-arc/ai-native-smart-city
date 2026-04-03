"""
backend/routes/emergency.py
───────────────────────────
Smart Emergency Response System:
  • POST /api/emergency/detect  — analyze image for accidents/fire
  • GET  /api/emergency/services — nearest hospitals/police/fire stations
  • GET  /api/emergency/route    — basic fastest route suggestion
  • GET  /api/emergency/alerts   — current emergency alerts
"""

import random
import time
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse

from backend.core.yolo_engine import detect_image
from backend.core.cities import CITIES, get_coords_for_city

router = APIRouter()

# Emergency service categories
SERVICE_TYPES = {
    "hospital": {
        "emoji": "🏥",
        "color": "#00ff66",
        "weight": 3,  # highest priority
    },
    "police": {
        "emoji": "🚔",
        "color": "#60a5fa",
        "weight": 2,
    },
    "fire_station": {
        "emoji": "🚒",
        "color": "#ef4444",
        "weight": 2,
    },
}


# ── Emergency Service Database ────────────────────────────────────────
# Major emergency services across India (lat/lon for routing)
EMERGENCY_SERVICES = {
    "Andhra Pradesh": {
        "hospitals":   [("Visakhapatnam", 17.6868, 83.2185), ("Vijayawada", 16.5062, 80.6480), ("Tirupati", 13.6278, 79.4235)],
        "police":      [("Visakhapatnam", 17.6868, 83.2185), ("Vijayawada", 16.5062, 80.6480)],
        "fire":        [("Visakhapatnam", 17.6868, 83.2185), ("Vijayawada", 16.5062, 80.6480)],
    },
    "Assam": {
        "hospitals":   [("Guwahati", 26.1445, 91.7362), ("Dibrugarh", 27.4728, 95.0034)],
        "police":      [("Guwahati", 26.1445, 91.7362)],
        "fire":        [("Guwahati", 26.1445, 91.7362)],
    },
    "Bihar": {
        "hospitals":   [("Patna", 25.5941, 85.1376), ("Gaya", 24.7914, 84.9874)],
        "police":      [("Patna", 25.5941, 85.1376)],
        "fire":        [("Patna", 25.5941, 85.1376)],
    },
    "Chandigarh": {
        "hospitals":   [("Chandigarh", 30.7333, 76.7794)],
        "police":      [("Chandigarh", 30.7333, 76.7794)],
        "fire":        [("Chandigarh", 30.7333, 76.7794)],
    },
    "Delhi": {
        "hospitals":   [("Delhi", 28.7041, 77.1025), ("AIIMS Delhi", 28.5669, 77.2101), ("Safdarjung", 28.5656, 77.2103)],
        "police":      [("Delhi", 28.7041, 77.1025), ("Police HQ", 28.6239, 77.2197)],
        "fire":        [("Delhi", 28.7041, 77.1025), ("Karol Bagh Fire", 28.6518, 77.1900)],
    },
    "Gujarat": {
        "hospitals":   [("Ahmedabad", 23.0225, 72.5714), ("Surat", 21.1702, 72.8311)],
        "police":      [("Ahmedabad", 23.0225, 72.5714), ("Surat", 21.1702, 72.8311)],
        "fire":        [("Ahmedabad", 23.0225, 72.5714), ("Surat", 21.1702, 72.8311)],
    },
    "Karnataka": {
        "hospitals":   [("Bengaluru", 12.9716, 77.5946), ("Mysuru", 12.2958, 76.6394)],
        "police":      [("Bengaluru", 12.9716, 77.5946)],
        "fire":        [("Bengaluru", 12.9716, 77.5946)],
    },
    "Kerala": {
        "hospitals":   [("Thiruvananthapuram", 8.5241, 76.9366), ("Kochi", 9.9312, 76.2673)],
        "police":      [("Thiruvananthapuram", 8.5241, 76.9366), ("Kochi", 9.9312, 76.2673)],
        "fire":        [("Thiruvananthapuram", 8.5241, 76.9366), ("Kochi", 9.9312, 76.2673)],
    },
    "Madhya Pradesh": {
        "hospitals":   [("Bhopal", 23.2599, 77.4126), ("Indore", 22.7196, 75.8577)],
        "police":      [("Bhopal", 23.2599, 77.4126), ("Indore", 22.7196, 75.8577)],
        "fire":        [("Bhopal", 23.2599, 77.4126), ("Indore", 22.7196, 75.8577)],
    },
    "Maharashtra": {
        "hospitals":   [("Mumbai", 19.0760, 72.8777), ("Pune", 18.5204, 73.8567), ("Nagpur", 21.1458, 79.0882)],
        "police":      [("Mumbai", 19.0760, 72.8777), ("Pune", 18.5204, 73.8567)],
        "fire":        [("Mumbai", 19.0760, 72.8777), ("Pune", 18.5204, 73.8567)],
    },
    "Punjab": {
        "hospitals":   [("Ludhiana", 30.9010, 75.8573), ("Amritsar", 31.6340, 74.8723)],
        "police":      [("Ludhiana", 30.9010, 75.8573), ("Amritsar", 31.6340, 74.8723)],
        "fire":        [("Ludhiana", 30.9010, 75.8573), ("Amritsar", 31.6340, 74.8723)],
    },
    "Rajasthan": {
        "hospitals":   [("Jaipur", 26.9124, 75.7873), ("Udaipur", 24.5854, 73.7125), ("Jodhpur", 26.2389, 73.0243)],
        "police":      [("Jaipur", 26.9124, 75.7873), ("Udaipur", 24.5854, 73.7125)],
        "fire":        [("Jaipur", 26.9124, 75.7873), ("Udaipur", 24.5854, 73.7125)],
    },
    "Tamil Nadu": {
        "hospitals":   [("Chennai", 13.0827, 80.2707), ("Coimbatore", 11.0168, 76.9558)],
        "police":      [("Chennai", 13.0827, 80.2707), ("Coimbatore", 11.0168, 76.9558)],
        "fire":        [("Chennai", 13.0827, 80.2707), ("Coimbatore", 11.0168, 76.9558)],
    },
    "Telangana": {
        "hospitals":   [("Hyderabad", 17.3850, 78.4867), ("Warangal", 17.9784, 79.5941)],
        "police":      [("Hyderabad", 17.3850, 78.4867)],
        "fire":        [("Hyderabad", 17.3850, 78.4867)],
    },
    "Uttar Pradesh": {
        "hospitals":   [("Lucknow", 26.8467, 80.9462), ("Kanpur", 26.4499, 80.3319), ("Agra", 27.1767, 78.0081)],
        "police":      [("Lucknow", 26.8467, 80.9462), ("Kanpur", 26.4499, 80.3319)],
        "fire":        [("Lucknow", 26.8467, 80.9462), ("Kanpur", 26.4499, 80.3319)],
    },
    "Uttarakhand": {
        "hospitals":   [("Dehradun", 30.3165, 78.0322), ("Haridwar", 29.9457, 78.1642)],
        "police":      [("Dehradun", 30.3165, 78.0322)],
        "fire":        [("Dehradun", 30.3165, 78.0322)],
    },
    "West Bengal": {
        "hospitals":   [("Kolkata", 22.5726, 88.3639), ("Durgapur", 23.5204, 87.3119)],
        "police":      [("Kolkata", 22.5726, 88.3639)],
        "fire":        [("Kolkata", 22.5726, 88.3639)],
    },
}

# Default fallback for states not in the map
DEFAULT_SERVICES = {
    "hospitals":  [("Capital City", 20.0, 78.0)],
    "police":     [("Capital City", 20.0, 78.0)],
    "fire":       [("Capital City", 20.0, 78.0)],
}


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance in km between two lat/lon points."""
    import math
    R = 6371  # Earth radius in km
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _estimate_response_time(distance_km: float, service_type: str) -> int:
    """Estimate emergency response time in minutes."""
    # Urban: ~3 min per km, Rural: ~5 min per km
    speed = 20  # km/h average for emergency vehicles
    travel_min = (distance_km / speed) * 60
    dispatch_overhead = 3
    return max(3, int(travel_min + dispatch_overhead))


# ── Routes ───────────────────────────────────────────────────────────

@router.post("/detect")
async def detect_emergency(
    file: UploadFile = File(...),
    city: Optional[str] = Form(None),
):
    """
    Analyze image for emergency situations:
    - High vehicle density → potential accident
    - Fire/smoke patterns (via simulation + weather conditions)
    Returns emergency type, severity, and recommended services.
    """
    content_type = file.content_type or ""
    if not content_type.startswith(("image/", "video/")) and content_type not in ("application/octet-stream",):
        raise HTTPException(400, "Image file required")

    image_bytes = await file.read()
    if len(image_bytes) > 50 * 1024 * 1024:
        raise HTTPException(413, "File too large — max 50MB")

    if len(image_bytes) < 1000:
        raise HTTPException(400, "Invalid image")

    # Run YOLO detection
    result = await detect_image(image_bytes, conf_thr=0.30, imgsz=800)

    # Analyze for emergencies
    counts = result.get("counts", {})
    total = result.get("total", 0)
    score = result.get("score", 0)

    emergency_type = None
    severity = "LOW"
    recommendations = []

    # Accident detection
    heavy = counts.get("bus", 0) + counts.get("truck", 0)
    if total >= 15 and heavy >= 2:
        emergency_type = "TRAFFIC_ACCIDENT"
        severity = "HIGH"
        recommendations = [
            "🚑 Call ambulance immediately",
            "🚔 Notify traffic police for crowd control",
            "🚒 Fire dept on standby if fuel spill",
            "📍 Mark location for emergency vehicles",
        ]
    elif result.get("accident_alert"):
        emergency_type = "POTENTIAL_ACCIDENT"
        severity = "MEDIUM"

    # Fire detection (heuristic based on simulation)
    if result.get("fire_alert"):
        emergency_type = "FIRE_DETECTED"
        severity = "CRITICAL"
        recommendations = [
            "🚒 Call fire department immediately",
            "🏃 Evacuate area within 500m radius",
            "📢 Activate fire alarm systems",
        ]

    # High congestion without accident → traffic jam emergency
    if not emergency_type and score >= 30:
        emergency_type = "TRAFFIC_JAM"
        severity = "MEDIUM"
        recommendations = ["🚦 Consider alternate route", "⏱️ Expected clearance: 15-30 min"]

    return JSONResponse({
        "emergency_type": emergency_type,
        "severity": severity,
        "detection": {
            "total_vehicles": total,
            "score": score,
            "counts": counts,
            "source": result.get("source", "unknown"),
        },
        "recommendations": recommendations,
        "city": city or "Unknown",
        "at": datetime.now().strftime("%H:%M:%S"),
    })


@router.get("/services")
async def get_emergency_services(
    city: str = Query("Udaipur"),
    lat: float = Query(None),
    lon: float = Query(None),
    type: str = Query("all"),  # hospital, police, fire, all
):
    """
    Find nearest emergency services (hospital/police/fire station).
    Uses city coords from database OR provided lat/lon.
    """
    # Get city location
    if lat is not None and lon is not None:
        user_lat, user_lon = lat, lon
        city_name = city
    else:
        coords = get_coords_for_city(city)
        if coords:
            user_lat, user_lon = coords
            city_name = city
        else:
            return JSONResponse({
                "city": city,
                "error": "City not found",
                "services": [],
            })

    # Get state
    city_info = CITIES.get(city, {})
    state = city_info.get("state", "")

    # Get services for state
    state_services = EMERGENCY_SERVICES.get(state, DEFAULT_SERVICES)

    results = []

    def get_services(service_key: str, emoji: str, color: str):
        items = []
        for name, lat_s, lon_s in state_services.get(service_key, []):
            dist = _haversine(user_lat, user_lon, lat_s, lon_s)
            eta = _estimate_response_time(dist, service_key)
            items.append({
                "name": name,
                "type": service_key,
                "emoji": emoji,
                "distance_km": round(dist, 1),
                "eta_minutes": eta,
                "lat": lat_s,
                "lon": lon_s,
                "phone": _get_emergency_phone(service_key),
            })
        return sorted(items, key=lambda x: x["distance_km"])

    if type in ("hospital", "all"):
        results.extend(get_services("hospitals", "🏥", "#00ff66"))
    if type in ("police", "all"):
        results.extend(get_services("police", "🚔", "#60a5fa"))
    if type in ("fire", "all"):
        results.extend(get_services("fire", "🚒", "#ef4444"))

    return JSONResponse({
        "city": city_name,
        "user_lat": round(user_lat, 4),
        "user_lon": round(user_lon, 4),
        "services": sorted(results, key=lambda x: x["distance_km"])[:10],
        "at": datetime.now().strftime("%H:%M:%S"),
    })


def _get_emergency_phone(service_type: str) -> str:
    phones = {
        "hospitals": "108",
        "police": "100",
        "fire": "101",
    }
    return phones.get(service_type, "112")


@router.get("/route")
async def get_emergency_route(
    city: str = Query("Udaipur"),
    dest_type: str = Query("hospital"),  # hospital, police, fire
):
    """
    Get the fastest route to nearest emergency service.
    Returns distance, ETA, and basic route suggestion.
    """
    coords = get_coords_for_city(city)
    if not coords:
        return JSONResponse({"error": f"City '{city}' not found"}, status_code=404)

    lat, lon = coords
    state = CITIES.get(city, {}).get("state", "")
    services = EMERGENCY_SERVICES.get(state, DEFAULT_SERVICES)

    service_key = {"hospital": "hospitals", "police": "police", "fire": "fire"}.get(dest_type, "hospitals")
    dests = services.get(service_key, DEFAULT_SERVICES["hospitals"])

    if not dests:
        return JSONResponse({"error": "No services found"}, status_code=404)

    # Find nearest
    nearest = min(dests, key=lambda d: _haversine(lat, lon, d[1], d[2]))

    name, dest_lat, dest_lon = nearest
    dist = _haversine(lat, lon, dest_lat, dest_lon)
    eta = _estimate_response_time(dist, service_key)

    # Route suggestion (basic cardinal direction)
    dlat = dest_lat - lat
    dlon = dest_lon - lon
    if abs(dlat) > abs(dlon):
        direction = "North" if dlat > 0 else "South"
    else:
        direction = "East" if dlon > 0 else "West"

    return JSONResponse({
        "from": {"city": city, "lat": round(lat, 4), "lon": round(lon, 4)},
        "to": {"name": name, "lat": dest_lat, "lon": dest_lon, "type": dest_type},
        "distance_km": round(dist, 1),
        "eta_minutes": eta,
        "direction": direction,
        "route_summary": f"Head {direction} on main arterial road for ~{max(1, int(dist * 2))} min, then follow emergency service signs",
        "at": datetime.now().strftime("%H:%M:%S"),
    })


@router.get("/alerts")
async def get_emergency_alerts(city: str = Query("Udaipur")):
    """
    Get active emergency alerts for a city.
    Based on current traffic + weather conditions.
    """
    from backend.core.weather_engine import fetch_weather

    weather = await fetch_weather(city)
    wcode = weather.get("weather_code", 0)
    temp = weather.get("temperature", 25)
    aqi = weather.get("aqi", 50)
    rain = weather.get("rain_mm", 0)

    alerts = []

    # Heat emergency
    if temp >= 45:
        alerts.append({
            "type": "HEATWAVE",
            "severity": "HIGH",
            "title": "Extreme Heat Warning",
            "body": f"Temperature {temp}°C — stay hydrated, avoid travel",
            "action": "Seek shelter, drink water",
        })

    # Rain/flood
    if rain > 20:
        alerts.append({
            "type": "HEAVY_RAIN",
            "severity": "MEDIUM",
            "title": "Heavy Rain Alert",
            "body": f"{rain}mm rainfall — risk of waterlogging",
            "action": "Avoid low-lying areas",
        })

    # AQI
    if aqi > 200:
        alerts.append({
            "type": "AIR_QUALITY",
            "severity": "HIGH",
            "title": "Hazardous Air Quality",
            "body": f"AQI {aqi} — stay indoors, wear mask",
            "action": "Stay indoors",
        })

    # Thunderstorm
    if wcode in (95, 96, 99):
        alerts.append({
            "type": "THUNDERSTORM",
            "severity": "MEDIUM",
            "title": "Thunderstorm Warning",
            "body": "Seek shelter immediately — do not stand in open areas",
            "action": "Stay indoors",
        })

    return JSONResponse({
        "city": city,
        "alerts": alerts,
        "at": datetime.now().strftime("%H:%M:%S"),
    })
