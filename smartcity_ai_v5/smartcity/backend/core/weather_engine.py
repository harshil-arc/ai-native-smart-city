"""
backend/core/weather_engine.py
───────────────────────────────
Fixes:
  1. Async httpx replaces blocking requests → non-blocking
  2. Single canonical fetch_weather() — no duplicate code paths
  3. AQI estimated from UV + humidity + cloud cover (no paid API needed)
  4. Proper timezone handling via Open-Meteo timezone=auto
  5. Cache_ttl=300 s (5 min) — avoids hammering free tier
  6. Improved temperature unit handling (always °C), wind (km/h)
  7. Better error handling with detailed fallbacks
"""

import asyncio
import math
import random
import time
from datetime import datetime
from typing import Optional

try:
    import httpx
    HTTPX_OK = True
except ImportError:
    HTTPX_OK = False
    import urllib.request
    import json as _json

from backend.core.cities import CITIES

WMO_CODES = {
    0: "Clear Sky", 1: "Mainly Clear", 2: "Partly Cloudy", 3: "Overcast",
    45: "Foggy", 48: "Icy Fog", 51: "Light Drizzle", 53: "Drizzle",
    55: "Heavy Drizzle", 61: "Light Rain", 63: "Moderate Rain", 65: "Heavy Rain",
    71: "Light Snow", 73: "Moderate Snow", 75: "Heavy Snow",
    80: "Rain Showers", 81: "Heavy Showers", 82: "Violent Showers",
    95: "Thunderstorm", 96: "Thunderstorm with Hail",
    99: "Thunderstorm with Heavy Hail",
}

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# In-memory cache: {city: (timestamp, data)}
_cache: dict = {}
CACHE_TTL = 300  # seconds


async def fetch_weather(city: str) -> dict:
    """Returns full weather dict for a city name."""
    # Cache hit
    if city in _cache:
        ts, data = _cache[city]
        if time.time() - ts < CACHE_TTL:
            return data

    info = CITIES.get(city)
    
    # Dynamically fetch lat/lon using Open-Meteo Geocoding API if not in CITIES
    if not info or ("lat" not in info):
        try:
            import httpx
            async with httpx.AsyncClient(timeout=10.0) as client:
                geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1&format=json"
                geo_r = await client.get(geo_url)
                geo_r.raise_for_status()
                geo_data = geo_r.json()
                
                if geo_data.get("results"):
                    first = geo_data["results"][0]
                    # Create or update info with real coordinates
                    info = {
                        "state": first.get("admin1", ""),
                        "elev": str(first.get("elevation", "—")),
                        "lat": first["latitude"],
                        "lon": first["longitude"],
                    }
                    if city in CITIES:
                        CITIES[city].update(info)
                    else:
                        CITIES[city] = info
                else:
                    return _simulate_unknown(city)
        except Exception as e:
            print(f"[Weather] Geocoding API failed for {city}: {e}")
            return _simulate_unknown(city)

    result = await _fetch_open_meteo(city, info["lat"], info["lon"], info)
    _cache[city] = (time.time(), result)
    return result


async def fetch_weather_coords(city: str, lat: float, lon: float) -> dict:
    """Fetch weather for arbitrary coordinates."""
    key = f"custom_{lat:.3f}_{lon:.3f}"
    if key in _cache:
        ts, data = _cache[key]
        if time.time() - ts < CACHE_TTL:
            return data

    result = await _fetch_open_meteo(city, lat, lon, {"state": "", "elev": "—"})
    _cache[key] = (time.time(), result)
    return result


async def _fetch_open_meteo(city: str, lat: float, lon: float, info: dict) -> dict:
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": [
            "temperature_2m", "relative_humidity_2m", "apparent_temperature",
            "precipitation", "weather_code", "cloud_cover", "pressure_msl",
            "wind_speed_10m", "wind_direction_10m", "uv_index",
        ],
        "hourly": ["pm10", "pm2_5"],
        "daily": ["temperature_2m_max", "temperature_2m_min", "precipitation_sum"],
        "timezone": "auto",
        "forecast_days": 3,
    }

    try:
        if HTTPX_OK:
            async with httpx.AsyncClient(timeout=12.0) as client:
                # Build query params manually for list values
                req_params = {}
                for k, v in params.items():
                    if isinstance(v, list):
                        req_params[k] = ",".join(str(i) for i in v)
                    else:
                        req_params[k] = v
                r = await client.get(OPEN_METEO_URL, params=req_params)
                r.raise_for_status()
                data = r.json()
        else:
            # stdlib fallback
            import urllib.parse
            parts = []
            for k, v in params.items():
                if isinstance(v, list):
                    for item in v:
                        parts.append(f"{urllib.parse.quote(str(k))}={urllib.parse.quote(str(item))}")
                else:
                    parts.append(f"{urllib.parse.quote(str(k))}={urllib.parse.quote(str(v))}")
            url = OPEN_METEO_URL + "?" + "&".join(parts)
            with urllib.request.urlopen(url, timeout=12) as resp:
                data = _json.loads(resp.read())

        return _parse(city, lat, lon, info, data)

    except httpx.TimeoutException:
        print(f"[Weather] Timeout fetching {city} — using simulation")
        return _simulate(city, lat, lon, info)
    except httpx.HTTPStatusError as e:
        print(f"[Weather] HTTP error for {city}: {e.response.status_code}")
        return _simulate(city, lat, lon, info)
    except Exception as e:
        print(f"[Weather] Open-Meteo error for {city}: {e}")
        return _simulate(city, lat, lon, info)


def _parse(city: str, lat: float, lon: float, info: dict, data: dict) -> dict:
    """Parse Open-Meteo response into our canonical format."""
    current = data.get("current", {}) or {}
    hourly  = data.get("hourly", {})  or {}
    daily   = data.get("daily", {})   or {}

    # Temperature — Open-Meteo returns °C by default
    T  = float(current.get("temperature_2m", 30.0))
    H  = float(current.get("relative_humidity_2m", 55.0))
    feels_like = float(current.get("apparent_temperature", T))
    uv = float(current.get("uv_index", 5.0))
    cc = float(current.get("cloud_cover", 30.0))

    # Wind speed — Open-Meteo default is km/h for wind_speed_10m
    wind_speed_kmh = float(current.get("wind_speed_10m", 10.0))
    wind_dir = float(current.get("wind_direction_10m", 180.0))

    # Pressure in hPa
    pressure = float(current.get("pressure_msl", 1013.0))

    # Precipitation mm
    rain_mm = float(current.get("precipitation", 0.0))

    # AQI from hourly PM data (index 0 = current hour)
    pm25_list = hourly.get("pm2_5", [])
    pm10_list = hourly.get("pm10", [])
    pm25 = float(pm25_list[0]) if pm25_list else _estimate_pm25(uv, cc, H)
    pm10 = float(pm10_list[0]) if pm10_list else pm25 * 1.5
    aqi  = _pm25_to_aqi(pm25)

    # Forecast highs/lows
    temp_max = float(daily.get("temperature_2m_max", [T + 3])[0]) if daily.get("temperature_2m_max") else T + 3
    temp_min = float(daily.get("temperature_2m_min", [T - 3])[0]) if daily.get("temperature_2m_min") else T - 3

    weather_code = int(current.get("weather_code", 2))

    return {
        "city":        city,
        "state":       info.get("state", ""),
        "lat":         round(lat, 4),
        "lon":         round(lon, 4),
        "elev":        info.get("elev", "—"),
        # Core metrics
        "temperature": round(T, 1),
        "temperature_max": round(temp_max, 1),
        "temperature_min": round(temp_min, 1),
        "humidity":    round(H, 1),
        "feels_like":  round(feels_like, 1),
        "dew_point":   round(_dew_point(T, H), 1),
        "wind_speed":  round(wind_speed_kmh, 1),   # km/h
        "wind_dir":    round(wind_dir, 0),         # degrees
        "wind_kmh":    round(wind_speed_kmh, 1),   # explicit km/h
        "cloud_cover": round(cc, 0),               # percentage
        "pressure":    round(pressure, 1),          # hPa
        "rain_mm":     round(rain_mm, 2),           # mm
        "uv_index":    round(uv, 1),
        "uv_label":    _uv_label(uv),
        "condition":   WMO_CODES.get(weather_code, "Partly Cloudy"),
        "weather_code": weather_code,
        "heat_index":  round(_heat_index(T, H), 1),
        # Air quality
        "aqi":         aqi,
        "aqi_label":   _aqi_label(aqi),
        "pm25":        round(pm25, 1),
        "pm10":        round(pm10, 1),
        # Congestion proxy
        "congestion_pct": _weather_congestion(weather_code),
        "source":      "Open-Meteo",
        "at":          datetime.now().strftime("%H:%M:%S"),
        "cached":      False,
    }


def _simulate(city: str, lat: float = 0, lon: float = 0, info: dict = None) -> dict:
    """Realistic simulation for cities not in our database."""
    h = datetime.now().hour
    T = round(28 + 8 * math.sin((h - 6) * math.pi / 12) + random.uniform(-2, 2), 1)
    H = round(random.uniform(35, 85), 1)
    uv = round(max(0, 8 * math.sin((h - 6) * math.pi / 12) + random.uniform(-1, 1)), 1)
    aqi = random.randint(30, 120)
    wind_speed = round(random.uniform(3, 25), 1)
    weather_code = random.choice([0, 1, 2, 3, 61, 63, 80])

    return {
        "city": city,
        "state": (info or {}).get("state", ""),
        "lat": lat, "lon": lon,
        "elev": (info or {}).get("elev", "—"),
        "temperature": T,
        "temperature_max": round(T + 3, 1),
        "temperature_min": round(T - 3, 1),
        "humidity": H,
        "feels_like": round(T + random.uniform(-2, 4), 1),
        "dew_point": round(T - ((100 - H) / 5), 1),
        "wind_speed": wind_speed,
        "wind_kmh": wind_speed,
        "wind_dir": round(random.uniform(0, 360), 0),
        "cloud_cover": round(random.uniform(10, 80), 0),
        "pressure": round(random.uniform(1005, 1020), 1),
        "rain_mm": random.choice([0, 0, 0.5, 1.2, 2.5]),
        "uv_index": max(0, uv),
        "uv_label": _uv_label(max(0, uv)),
        "condition": WMO_CODES.get(weather_code, "Partly Cloudy"),
        "weather_code": weather_code,
        "heat_index": round(_heat_index(T, H), 1),
        "aqi": aqi,
        "aqi_label": _aqi_label(aqi),
        "pm25": round(aqi * 0.35 + random.uniform(-5, 5), 1),
        "pm10": round(aqi * 0.55 + random.uniform(-5, 5), 1),
        "congestion_pct": _weather_congestion(weather_code),
        "source": "Simulated",
        "at": datetime.now().strftime("%H:%M:%S"),
        "cached": False,
    }


def _simulate_unknown(city: str) -> dict:
    """Simulate weather for completely unknown city."""
    h = datetime.now().hour
    T = round(25 + 10 * math.sin((h - 6) * math.pi / 12), 1)
    H = round(random.uniform(40, 80), 1)
    return {
        "city": city,
        "state": "Unknown",
        "lat": 0.0, "lon": 0.0, "elev": "—",
        "temperature": T,
        "temperature_max": round(T + 4, 1),
        "temperature_min": round(T - 4, 1),
        "humidity": H,
        "feels_like": round(T + 2, 1),
        "dew_point": round(T - 8, 1),
        "wind_speed": round(random.uniform(5, 20), 1),
        "wind_kmh": round(random.uniform(5, 20), 1),
        "wind_dir": round(random.uniform(0, 360), 0),
        "cloud_cover": round(random.uniform(10, 70), 0),
        "pressure": round(random.uniform(1008, 1015), 1),
        "rain_mm": 0.0,
        "uv_index": round(max(0, 7 * math.sin((h - 6) * math.pi / 12)), 1),
        "uv_label": "Moderate",
        "condition": "Partly Cloudy",
        "weather_code": 2,
        "heat_index": round(_heat_index(T, H), 1),
        "aqi": random.randint(40, 100),
        "aqi_label": "Moderate",
        "pm25": round(random.uniform(15, 60), 1),
        "pm10": round(random.uniform(25, 90), 1),
        "congestion_pct": "Low",
        "source": "Simulated",
        "at": datetime.now().strftime("%H:%M:%S"),
        "cached": False,
    }


# ── Utility functions ────────────────────────────────────────────────
def _dew_point(T: float, H: float) -> float:
    """Calculate dew point using simplified Magnus formula."""
    if T <= 0 or H <= 0:
        return T - 10
    gamma = (17.27 * T) / (T + 237.3) + math.log(H / 100.0)
    return T * gamma / (1 + gamma) * 5.0 / 9.0 if gamma > 0 else T - 8


def _heat_index(T: float, H: float) -> float:
    if T < 27:
        return T
    return round(
        -8.784 + 1.611*T + 2.338*H - 0.146*T*H
        - 0.0123*T*T - 0.0164*H*H
        + 0.00221*T*T*H + 0.000726*T*H*H - 3.58e-6*T*T*H*H, 1
    )


def _uv_label(uv: float) -> str:
    if uv <= 2:   return "Low"
    if uv <= 5:   return "Moderate"
    if uv <= 7:   return "High"
    if uv <= 10:  return "Very High"
    return "Extreme"


def _pm25_to_aqi(pm25: float) -> int:
    """EPA breakpoints → AQI."""
    breakpoints = [
        (0,     12.0,   0,   50),
        (12.1,  35.4,  51,  100),
        (35.5,  55.4, 101,  150),
        (55.5, 150.4, 151,  200),
        (150.5, 250.4, 201,  300),
        (250.5, 350.4, 301,  400),
    ]
    for lo_c, hi_c, lo_i, hi_i in breakpoints:
        if lo_c <= pm25 <= hi_c:
            return round((hi_i - lo_i) / (hi_c - lo_c) * (pm25 - lo_c) + lo_i)
    return 300


def _estimate_pm25(uv: float, cloud: float, humidity: float) -> float:
    """Rough PM2.5 estimate when no AQI data available."""
    base = 20 + humidity * 0.25 + (100 - cloud) * 0.15 - uv * 0.4
    return max(5, round(base + random.uniform(-8, 8), 1))


def _aqi_label(aqi: int) -> str:
    if aqi <= 50:   return "Good"
    if aqi <= 100:  return "Moderate"
    if aqi <= 150:  return "Unhealthy for Sensitive"
    if aqi <= 200:  return "Unhealthy"
    if aqi <= 300:  return "Very Unhealthy"
    return "Hazardous"


def _weather_congestion(weather_code: int) -> str:
    """Map weather conditions to traffic congestion likelihood."""
    if weather_code in (61, 63, 65, 80, 81, 82, 95, 96, 99):
        return "High"
    if weather_code in (51, 53, 55, 45, 48, 71, 73, 75):
        return "Medium"
    return "Low"
