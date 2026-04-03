"""
backend/core/ml_engine.py
──────────────────────────
RandomForest traffic resource predictor.
Loads saved model.pkl if present, else trains synthetic fallback in <2s.
"""

import os
import pickle
import random
from datetime import datetime

import numpy as np

try:
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
    from sklearn.preprocessing import StandardScaler
    SK_OK = True
except ImportError:
    SK_OK = False

_model = None
_model_type = "unavailable"

WEATHER_MAP = {"Clear": 0, "Partly Cloudy": 1, "Overcast": 2, "Rain": 3, "Heavy Rain": 4, "Fog": 5}
ROAD_MAP    = {"Poor": 0, "Below Average": 1, "Average": 2, "Good": 3, "Excellent": 4}
FEATURES    = ["Traffic", "Temp", "Humidity", "Population", "Hour", "Weekend", "Weather", "Road"]


def warm_up():
    global _model, _model_type
    pkl = os.path.join(os.path.dirname(__file__), "..", "..", "models", "model.pkl")
    if os.path.exists(pkl):
        try:
            with open(pkl, "rb") as f:
                _model = pickle.load(f)
                _model_type = "trained"
                print("[ML] Loaded model.pkl")
                return
        except Exception:
            pass

    if not SK_OK:
        _model_type = "unavailable"
        return

    _model, _model_type = _train_synthetic(), "fallback-RF"
    print(f"[ML] Trained synthetic RandomForest ({_model_type})")


def _train_synthetic():
    """
    Trains on 5 000 synthetic samples with realistic Indian traffic patterns.
    Includes rush-hour spikes, monsoon effect, weekend bias.
    """
    np.random.seed(42)
    N = 5000
    tv  = np.random.randint(50, 5000, N).astype(float)
    T   = np.random.uniform(15, 48, N)
    H   = np.random.uniform(15, 98, N)
    pop = np.random.randint(200, 55000, N).astype(float)
    hr  = np.random.randint(0, 24, N).astype(float)
    we  = np.random.randint(0, 2, N).astype(float)
    wc  = np.random.randint(0, 6, N).astype(float)
    rq  = np.random.randint(0, 5, N).astype(float)

    X = np.column_stack([tv, T, H, pop, hr, we, wc, rq])

    score = (
        tv / 5000 * 40
        + np.clip((T - 20) / 30, 0, 1) * 15
        + H / 100 * 10
        + pop / 55000 * 15
        + np.where((hr >= 7) & (hr <= 9), 15, 0)
        + np.where((hr >= 17) & (hr <= 20), 15, 0)
        + (1 - we) * 6
        + np.where(wc >= 3, 10, 0)      # rain/fog → high congestion
        + (4 - rq) / 4 * 8
        + np.random.normal(0, 5, N)
    )
    labels = np.where(score >= 65, "HIGH", np.where(score >= 38, "MEDIUM", "LOW"))

    m = RandomForestClassifier(
        n_estimators=100,
        max_depth=10,
        min_samples_split=5,
        random_state=42,
        n_jobs=-1,
    )
    m.fit(X, labels)
    return m


def predict(
    traffic_volume: int,
    temperature: float,
    humidity: float,
    population: int,
    hour: int,
    is_weekend: bool,
    weather_condition: str,
    road_quality: str,
) -> dict:
    wc = WEATHER_MAP.get(weather_condition, 1)
    rq = ROAD_MAP.get(road_quality, 2)
    X = np.array([[traffic_volume, temperature, humidity, population,
                   hour, int(is_weekend), wc, rq]])

    if _model is None:
        # Rule-based fallback
        d = "HIGH" if traffic_volume > 3500 else "MEDIUM" if traffic_volume > 1500 else "LOW"
        return {"density": d, "probabilities": {"HIGH": .6, "MEDIUM": .3, "LOW": .1},
                "model_type": "rule-based", "feature_importance": {}}

    pred = str(_model.predict(X)[0])
    probs = {}
    if hasattr(_model, "predict_proba"):
        for cls, p in zip(_model.classes_, _model.predict_proba(X)[0]):
            probs[cls] = round(float(p), 3)
    for k in ["HIGH", "MEDIUM", "LOW"]:
        probs.setdefault(k, 0.0)

    fi = {}
    if hasattr(_model, "feature_importances_"):
        fi = {FEATURES[i]: round(float(v), 4)
              for i, v in enumerate(_model.feature_importances_)}

    # Actionable interpretation
    top_feature = max(fi, key=fi.get) if fi else "Traffic"
    explanation = _explain(pred, top_feature, traffic_volume, temperature, weather_condition)

    return {
        "density":          pred,
        "probabilities":    probs,
        "model_type":       _model_type,
        "feature_importance": fi,
        "top_driver":       top_feature,
        "explanation":      explanation,
        "at":               datetime.now().strftime("%H:%M:%S"),
    }


def _explain(density: str, top_feat: str, tv: int, T: float, wc: str) -> str:
    msgs = {
        "HIGH":   f"High resource demand driven mainly by {top_feat.lower()}. "
                  f"Volume at {tv:,} vehicles with {wc} conditions.",
        "MEDIUM": f"Moderate demand. Primary factor: {top_feat.lower()}. "
                  f"Monitor and prepare standby resources.",
        "LOW":    f"Conditions favourable. {top_feat.capitalize()} is the key metric to watch."
    }
    return msgs.get(density, "")
