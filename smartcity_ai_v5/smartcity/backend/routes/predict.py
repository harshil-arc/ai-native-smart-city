"""backend/routes/predict.py"""

from fastapi import APIRouter
from pydantic import BaseModel, Field
from backend.core import ml_engine

router = APIRouter()


class PredictRequest(BaseModel):
    traffic_volume:    int   = Field(2000,  ge=0, le=10000)
    temperature:       float = Field(30.0)
    humidity:          float = Field(55.0,  ge=0, le=100)
    population:        int   = Field(8000,  ge=100)
    hour:              int   = Field(12,    ge=0, le=23)
    is_weekend:        bool  = False
    weather_condition: str   = "Partly Cloudy"
    road_quality:      str   = "Good"


@router.post("")
async def predict_resources(req: PredictRequest):
    return ml_engine.predict(
        req.traffic_volume, req.temperature, req.humidity,
        req.population, req.hour, req.is_weekend,
        req.weather_condition, req.road_quality,
    )
