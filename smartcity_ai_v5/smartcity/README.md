# 🏙️ SmartCity AI v5.0 — Hackathon Edition

> AI-powered traffic · weather · waste intelligence system  
> **FastAPI backend · YOLO detection · Live weather · ML predictor · SSE alerts**

---

## Why FastAPI Instead of Streamlit?

| Feature | Streamlit | FastAPI ✅ |
|---|---|---|
| API-first design | ❌ | ✅ REST endpoints |
| Async / non-blocking | ❌ | ✅ asyncio + httpx |
| Custom frontend | ❌ locked to Python UI | ✅ any HTML/JS |
| YOLO file upload | clunky | ✅ multipart/form-data |
| SSE / WebSockets | ❌ | ✅ native Starlette |
| Deployment size | heavy | lightweight |
| Auto Swagger docs | ❌ | ✅ /docs |

---

## Project Structure

```
smartcity/
├── backend/
│   ├── main.py              # FastAPI app, CORS, routers, lifespan
│   ├── core/
│   │   ├── yolo_engine.py   # YOLOv8 detection + simulation fallback
│   │   ├── weather_engine.py# Async Open-Meteo fetch + AQI calculation
│   │   ├── ml_engine.py     # RandomForest traffic predictor
│   │   └── cities.py        # India city coordinates DB
│   └── routes/
│       ├── traffic.py       # GET /api/traffic  POST /api/traffic/detect
│       ├── weather.py       # GET /api/weather
│       ├── waste.py         # GET /api/waste    POST /api/waste/dispatch
│       ├── predict.py       # POST /api/predict
│       └── alerts.py        # GET /api/alerts/stream (SSE)
├── frontend/
│   ├── templates/index.html # Full dashboard HTML
│   └── static/
│       ├── css/style.css
│       └── js/app.js
├── models/
│   └── model.pkl            # (optional) pre-trained RF model
├── requirements.txt
├── Dockerfile
└── render.yaml
```

---

## Quick Start (Local Dev)

```bash
# 1. Clone / unzip project
cd smartcity

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the server
uvicorn backend.main:app --reload --port 5000
```

Open: **http://localhost:5000**  
Swagger docs: **http://localhost:5000/docs**

---

## API Reference

### Traffic
```
GET  /api/traffic?city=Udaipur          → congestion summary
POST /api/traffic/detect                → multipart: file + conf → YOLO result
GET  /api/traffic/history?city=Udaipur  → last 30 detections
```

### Weather
```
GET /api/weather?city=Jaipur            → full weather + AQI
GET /api/weather/coords?lat=24.5&lon=73.7&name=Custom
GET /api/weather/cities                 → list of all cities
```

### Waste
```
GET  /api/waste?city=Udaipur            → all bin statuses + zone fill %
POST /api/waste/dispatch?city=Udaipur   → trigger pickup for critical bins
```

### ML Predict
```
POST /api/predict
Body: {
  traffic_volume: 2500,
  temperature: 32.0,
  humidity: 60,
  population: 8000,
  hour: 8,
  is_weekend: false,
  weather_condition: "Partly Cloudy",
  road_quality: "Good"
}
```

### Alerts (SSE)
```
GET /api/alerts/stream     → Server-Sent Events stream
GET /api/alerts            → snapshot of current alerts
POST /api/alerts/ack/{id}  → acknowledge alert
```

---

## Key Bug Fixes vs Original Streamlit App

### 1. YOLO Accuracy
```python
# BEFORE (original): no class filter → detected people as traffic
results = model(img, verbose=False, conf=0.35)[0]

# AFTER: vehicle-only classes, proper NMS IoU
results = model(img, verbose=False, conf=0.35, iou=0.45,
                classes=[1,2,3,5,7], imgsz=640)[0]
```

### 2. Weather Accuracy
```python
# BEFORE: blocking requests, no AQI, no cache
r = requests.get(OPEN_METEO_URL, ...)   # blocks event loop

# AFTER: async httpx, PM2.5→AQI conversion, 5-min cache
async with httpx.AsyncClient() as client:
    r = await client.get(OPEN_METEO_URL, ...)
aqi = _pm25_to_aqi(pm25)  # EPA breakpoints
```

### 3. Performance
- YOLO model loaded **once** at startup (not per request)
- Weather responses cached for **5 minutes**
- YOLO inference runs in **thread pool** → event loop free for concurrent requests

---

## Deployment Options

### Option 1: Render.com (Recommended for hackathon)
```bash
# Push to GitHub, connect on render.com, click Deploy
# Uses render.yaml config automatically
# Free tier works with YOLO simulation mode
```

### Option 2: Railway.app
```bash
railway login
railway init
railway up
```

### Option 3: Docker (VPS / AWS / GCP)
```bash
docker build -t smartcity-ai .
docker run -p 8000:8000 smartcity-ai
```

### Option 4: Local + ngrok (quick demo share)
```bash
uvicorn backend.main:app --port 5000
ngrok http 5000
# Share the ngrok URL with judges
```

---

## Bonus Features (Hackathon Differentiators)

### 1. Real-Time Alert System (SSE)
- `EventSource` stream pushes alerts to browser instantly
- Zero polling — browser holds one long-lived HTTP connection
- Alerts for bin overflow, AQI spikes, traffic surges

### 2. Live AQI from PM2.5 Data
- Open-Meteo's `pm2_5` hourly field → EPA AQI formula
- No paid AQI API needed

### 3. ML Feature Importance
- RandomForest shows which factor (rush hour, temperature, rain) drove prediction
- Visual confidence bars per class

### 4. Waste Dispatch API
- POST triggers "pickup" → bins reset to near-empty on next poll
- Simulates full IoT feedback loop

---

## Judging Talking Points

- **Real ML**: RandomForest with 5000-sample training, feature importance
- **Real YOLO**: YOLOv8n with proper vehicle-class filtering & NMS
- **Real weather**: Open-Meteo API (free, no key needed) with PM2.5 AQI
- **Real-time**: SSE push alerts, 5-min auto-refresh
- **Production-ready**: Docker, CORS, async, input validation via Pydantic
- **Clean API**: Swagger at /docs, REST design, proper HTTP status codes
