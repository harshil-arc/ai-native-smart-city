"""backend/routes/weather.py"""

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from backend.core.weather_engine import fetch_weather, fetch_weather_coords
from backend.core.cities import CITIES, CITIES_BY_STATE, get_all_states, get_cities_for_state, get_state_for_city, get_coords_for_city

router = APIRouter()


@router.get("")
async def get_weather(city: str = Query("Udaipur")):
    data = await fetch_weather(city)
    return JSONResponse(data)


@router.get("/coords")
async def get_weather_coords(
    lat:  float = Query(...),
    lon:  float = Query(...),
    name: str   = Query("Custom"),
):
    data = await fetch_weather_coords(name, lat, lon)
    return JSONResponse(data)


@router.get("/cities")
async def list_cities():
    """
    Returns full state→cities mapping for the dropdown.
    Also returns flat lists for backward compatibility.
    """
    return {
        "cities": sorted(CITIES.keys()),
        "states": get_all_states(),
        # New: full state→cities mapping for efficient dropdown
        "state_cities": {state: sorted(cities) for state, cities in CITIES_BY_STATE.items()},
    }


@router.get("/lookup")
async def lookup_city(city: str = Query(...)):
    """Look up full city info: state, lat, lon, elevation."""
    info = CITIES.get(city)
    if not info:
        return JSONResponse({"error": f"City '{city}' not found"}, status_code=404)
    return JSONResponse({
        "city": city,
        **info,
        "state": info.get("state", ""),
    })


@router.get("/state")
async def get_state_cities(state: str = Query(...)):
    """Get all cities for a given state."""
    cities = get_cities_for_state(state)
    if not cities:
        return JSONResponse({"error": f"State '{state}' not found"}, status_code=404)
    return {"state": state, "cities": sorted(cities)}
