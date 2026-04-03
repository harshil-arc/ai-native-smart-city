"""
backend/routes/disaster.py
───────────────────────────
Disaster Management System:
  • GET  /api/disaster/risk        — get current disaster risk assessment
  • GET  /api/disaster/alerts      — active disaster alerts
  • GET  /api/disaster/safety      — safety tips for active risks
  • GET  /api/disaster/zones       — vulnerable zone mapping
"""

import random
import math
import asyncio
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from backend.core.weather_engine import fetch_weather
from backend.core.cities import CITIES, get_coords_for_city

router = APIRouter()

# Disaster types
DISASTER_TYPES = {
    "flood": {
        "emoji": "🌊",
        "color": "#60a5fa",
        "severity_scale": ["Low", "Moderate", "High", "Severe", "Extreme"],
        "triggers": ["heavy_rain", "cyclone", "dam_release"],
    },
    "heatwave": {
        "emoji": "🔥",
        "color": "#ef4444",
        "severity_scale": ["Normal", "Alert", "Warning", "Emergency", "Extreme Emergency"],
        "triggers": ["high_temp", "low_humidity", "urban_heat_island"],
    },
    "heavy_rain": {
        "emoji": "🌧️",
        "color": "#3b82f6",
        "severity_scale": ["Light", "Moderate", "Heavy", "Very Heavy", "Extreme"],
        "triggers": ["monsoon", "depression", "cyclone"],
    },
    "thunderstorm": {
        "emoji": "⛈️",
        "color": "#a78bfa",
        "severity_scale": ["Normal", "Watch", "Warning", "Severe", "Extreme"],
        "triggers": ["thunder", "lightning", "hail"],
    },
    "air_quality": {
        "emoji": "🌫️",
        "color": "#6b7280",
        "severity_scale": ["Good", "Moderate", "Unhealthy", "Very Unhealthy", "Hazardous"],
        "triggers": ["high_aqi", "dust", "smog", "industrial_pollution"],
    },
}


def _calculate_flood_risk(rain_mm: float, temp: float, humidity: float) -> tuple[int, str]:
    """Calculate flood risk 0-4."""
    score = 0
    if rain_mm > 50:  score += 2
    elif rain_mm > 25: score += 1
    if humidity > 90:  score += 1
    if temp < 15:      score += 1  # cold = slower evaporation
    return min(4, score), DISASTER_TYPES["flood"]["severity_scale"][min(4, score)]


def _calculate_heatwave_risk(temp: float, humidity: float, uv: float) -> tuple[int, str]:
    """Calculate heatwave risk 0-4."""
    score = 0
    if temp >= 45: score += 2
    elif temp >= 40: score += 1
    elif temp >= 35: score += 0
    else: return 0, "Normal"

    if humidity > 70: score += 1
    if uv >= 10:      score += 1
    return min(4, score), DISASTER_TYPES["heatwave"]["severity_scale"][min(4, score)]


def _calculate_rain_risk(rain_mm: float, pressure: float) -> tuple[int, str]:
    """Calculate heavy rain risk 0-4."""
    score = 0
    if rain_mm > 100: score += 3
    elif rain_mm > 50: score += 2
    elif rain_mm > 20: score += 1
    if pressure < 1000: score += 1  # low pressure = likely more rain
    return min(4, score), DISASTER_TYPES["heavy_rain"]["severity_scale"][min(4, score)]


def _calculate_storm_risk(weather_code: int, wind_speed: float) -> tuple[int, str]:
    """Calculate thunderstorm risk 0-4."""
    score = 0
    if weather_code in (95, 96, 99): score += 3
    elif weather_code in (80, 81, 82): score += 2
    elif weather_code in (61, 63, 65): score += 1

    if wind_speed > 60:  score += 2
    elif wind_speed > 40: score += 1

    return min(4, score), DISASTER_TYPES["thunderstorm"]["severity_scale"][min(4, score)]


def _calculate_aqi_risk(aqi: int) -> tuple[int, str]:
    """Calculate air quality risk 0-4."""
    score = 0
    if aqi > 300: score = 4
    elif aqi > 200: score = 3
    elif aqi > 150: score = 2
    elif aqi > 100: score = 1
    else: score = 0
    return score, DISASTER_TYPES["air_quality"]["severity_scale"][score]


SAFETY_TIPS = {
    "flood": [
        "🌊 Move to higher ground immediately",
        "🚫 Do not walk or drive through floodwater",
        "📻 Stay tuned to emergency broadcasts",
        "🆘 Call emergency services if trapped",
        "🔌 Avoid electrical equipment near water",
    ],
    "heatwave": [
        "💧 Drink plenty of water — at least 2L per hour",
        "🏠 Stay indoors during peak hours (12-4 PM)",
        "🧊 Use wet towels or take cool showers",
        "👕 Wear light, loose-fitting clothing",
        "🚫 Avoid alcohol and caffeine — they dehydrate",
        "🏥 Watch for heatstroke symptoms (confusion, nausea)",
    ],
    "heavy_rain": [
        "🌧️ Stay indoors — avoid unnecessary travel",
        "🚗 If driving, pull over and wait out the storm",
        "⚡ Avoid touching metal objects during lightning",
        "🌊 Do not cross flooded roads — turn around",
        "🏠 Secure loose outdoor items",
    ],
    "thunderstorm": [
        "⛈️ Seek shelter immediately — avoid open areas",
        "🌳 Do not shelter under trees",
        "⚡ Stay away from windows and doors",
        "📻 Unplug sensitive electronics",
        "🚫 Do not use corded phones during lightning",
    ],
    "air_quality": [
        "🌫️ Wear N95 mask outdoors",
        "🏠 Keep windows closed — use air purifier if available",
        "🚫 Avoid outdoor exercise",
        "💧 Stay hydrated to flush toxins",
        "🌿 Monitor AQI and limit outdoor exposure",
    ],
}


# ── Routes ───────────────────────────────────────────────────────────

@router.get("/risk")
async def get_disaster_risk(
    city: str = Query("Udaipur"),
    lat: float = Query(None),
    lon: float = Query(None),
):
    """
    Calculate disaster risk assessment for a city.
    Combines weather data + geographic factors.
    """
    # Get weather data
    if lat is not None and lon is not None:
        weather = await fetch_weather(city)  # fallback
        weather.update(await fetch_weather_coords(city, lat, lon))
    else:
        weather = await fetch_weather(city)

    # Extract weather variables
    temp      = weather.get("temperature", 30)
    humidity  = weather.get("humidity", 50)
    wind_speed = weather.get("wind_speed", 10)
    rain_mm   = weather.get("rain_mm", 0)
    pressure  = weather.get("pressure", 1013)
    aqi       = weather.get("aqi", 50)
    uv        = weather.get("uv_index", 5)
    weather_code = weather.get("weather_code", 0)

    # Calculate risks
    flood_risk, flood_label = _calculate_flood_risk(rain_mm, temp, humidity)
    heat_risk, heat_label   = _calculate_heatwave_risk(temp, humidity, uv)
    rain_risk, rain_label   = _calculate_rain_risk(rain_mm, pressure)
    storm_risk, storm_label  = _calculate_storm_risk(weather_code, wind_speed)
    aqi_risk, aqi_label     = _calculate_aqi_risk(aqi)

    risks = [
        {"type": "flood",         "level": flood_risk, "label": flood_label,  **DISASTER_TYPES["flood"]},
        {"type": "heatwave",      "level": heat_risk,  "label": heat_label,   **DISASTER_TYPES["heatwave"]},
        {"type": "heavy_rain",    "level": rain_risk,  "label": rain_label,   **DISASTER_TYPES["heavy_rain"]},
        {"type": "thunderstorm",   "level": storm_risk, "label": storm_label,  **DISASTER_TYPES["thunderstorm"]},
        {"type": "air_quality",   "level": aqi_risk,   "label": aqi_label,    **DISASTER_TYPES["air_quality"]},
    ]

    # Overall risk = max of all
    max_risk = max(risks, key=lambda x: x["level"])

    # Get city coords
    coords = get_coords_for_city(city)
    city_lat = coords[0] if coords else 0.0
    city_lon = coords[1] if coords else 0.0

    return JSONResponse({
        "city": city,
        "lat": city_lat,
        "lon": city_lon,
        "overall_risk": max_risk["type"],
        "overall_label": max_risk["label"],
        "overall_level": max_risk["level"],
        "risks": risks,
        "weather_summary": {
            "temperature": temp,
            "humidity": humidity,
            "wind_speed": wind_speed,
            "rain_mm": rain_mm,
            "pressure": pressure,
            "aqi": aqi,
            "uv": uv,
            "condition": weather.get("condition", "Unknown"),
        },
        "at": datetime.now().strftime("%H:%M:%S"),
    })


@router.get("/alerts")
async def get_disaster_alerts(
    city: str = Query("Udaipur"),
):
    """
    Get active disaster alerts for a city.
    """
    risk_data = await get_disaster_risk(city)
    risks = risk_data.body.decode() if hasattr(risk_data, 'body') else {}
    import json
    risks = json.loads(risk_data.body)

    alerts = []
    for r in risks.get("risks", []):
        if r["level"] >= 2:  # Moderate or higher
            level = r["level"]
            if level == 4:
                severity = "EXTREME"
            elif level == 3:
                severity = "HIGH"
            elif level == 2:
                severity = "MEDIUM"
            else:
                severity = "LOW"

            alerts.append({
                "type": r["type"],
                "severity": severity,
                "level": level,
                "emoji": r["emoji"],
                "title": f"{r['label']} {r['type'].replace('_', ' ').title()}",
                "body": f"{r['label']} conditions detected in {city}. Take appropriate precautions.",
                "action": SAFETY_TIPS.get(r["type"], ["Stay safe"])[0],
            })

    return JSONResponse({
        "city": city,
        "alerts": alerts,
        "at": datetime.now().strftime("%H:%M:%S"),
    })


@router.get("/safety")
async def get_safety_tips(
    disaster_type: str = Query(None),  # flood, heatwave, etc.
):
    """
    Get safety tips for specific disaster type(s).
    """
    if disaster_type:
        tips = SAFETY_TIPS.get(disaster_type.lower(), [])
        return JSONResponse({
            "type": disaster_type,
            "tips": tips,
            "at": datetime.now().strftime("%H:%M:%S"),
        })

    # Return all
    return JSONResponse({
        "tips": {k: v for k, v in SAFETY_TIPS.items()},
        "at": datetime.now().strftime("%H:%M:%S"),
    })


@router.get("/zones")
async def get_vulnerable_zones(city: str = Query("Udaipur")):
    """
    Get vulnerable zones for a city (simulated for hackathon demo).
    In production: integrate with GIS data and historical disaster data.
    """
    coords = get_coords_for_city(city)
    city_lat = coords[0] if coords else 0.0
    city_lon = coords[1] if coords else 0.0

    # Simulated vulnerable zones
    zones = [
        {"name": "Low-Lying Area A", "risk": "flood", "distance_km": 1.2, "lat": city_lat + 0.005, "lon": city_lon + 0.003, "population": 2500},
        {"name": "Industrial Zone B", "risk": "air_quality", "distance_km": 2.5, "lat": city_lat - 0.008, "lon": city_lon + 0.007, "population": 5000},
        {"name": "Open Ground C", "risk": "thunderstorm", "distance_km": 0.8, "lat": city_lat + 0.012, "lon": city_lon - 0.004, "population": 200},
        {"name": "Urban Heat Island D", "risk": "heatwave", "distance_km": 1.5, "lat": city_lat - 0.003, "lon": city_lon - 0.009, "population": 8000},
    ]

    return JSONResponse({
        "city": city,
        "zones": zones,
        "at": datetime.now().strftime("%H:%M:%S"),
    })
