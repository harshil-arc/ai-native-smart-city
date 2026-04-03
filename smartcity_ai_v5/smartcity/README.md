# Smart AI City System

![Dashboard Preview](https://img.shields.io/badge/Status-Active-brightgreen.svg)
![Python Version](https://img.shields.io/badge/Python-3.10%2B-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

The **Smart AI City System** is a next-generation intelligence platform designed to power modern metropolitan areas. It brings together cutting-edge AI for traffic management, hyper-localized weather analytics, predictive analytics for resource distribution, and real-time smart waste tracking into a single, cohesive dashboard.

## 🌟 Features

* **🚗 Traffic Detection (YOLO)**: Real-time traffic density estimation utilizing YOLOv8 object detection, dynamically identifying congestion levels.
* **🌤️ Weather & AQI Monitoring**: Live weather indicators coupled with Air Quality Index (AQI), PM 2.5/10 tracking, and UV forecasting.
* **🗑️ Smart Waste Management**: Zone-based bin capacity tracking and automated dispatch systems for critical fill levels.
* **🧠 ML Resource Predictions**: Machine learning models predicting urban resource needs based on traffic volume, population, and hyper-local conditions.
* **🚨 Real-Time Alerts**: Server-Sent Events (SSE) stream delivering instant priority alerts directly to the dashboard.

## 💻 Tech Stack

* **Backend**: FastAPI, Python 3.10+, Uvicorn
* **Frontend**: HTML5, Vanilla CSS3, Vanilla JavaScript (Fetch API/SSE)
* **AI/ML**: Ultralytics YOLOv8, Scikit-learn
* **Database**: Supabase (PostgreSQL architecture integration)
* **DevOps**: Docker, Render Cloud Deployment

## 📂 Folder Structure

```text
smartcity/
├── .env.example             # Environment variable templates
├── Dockerfile               # Production Docker configuration
├── render.yaml              # Render.com deployment script
├── backend/                 # FastAPI Application
│   ├── main.py              # Application entrypoint
│   ├── requirements.txt     # Python dependencies
│   ├── core/                # System Engines (YOLO, Weather, ML, Database Config)
│   └── routes/              # API Endpoints (Traffic, Weather, Predict, etc.)
└── frontend/                # Client Application
    ├── templates/           # HTML structure
    └── static/              # CSS Stylesheets and JS Application
```

## 🚀 Setup Instructions

### 1. Local Development (Native)
First, ensure you have Python 3.10+ installed.

```bash
# Clone the repository
git clone https://github.com/harshil-arc/ai-native-smart-city.git
cd ai-native-smart-city/smartcity

# Create environment configuration
cp .env.example .env

# Set up virtual environment and install requirements
python -m venv venv
source venv/bin/activate  # On Windows use: venv\Scripts\activate
pip install -r backend/requirements.txt

# Start the application
uvicorn backend.main:app --reload --port 5000
```
Open your browser to `http://localhost:5000` to view the dashboard!

### 2. Docker Deployment
```bash
# Build the image locally
docker build -t smart-ai-city .

# Run the container
docker run -p 8000:8000 --env-file .env smart-ai-city
```
The app will be accessible at `http://localhost:8000`.

## 📡 API Endpoints Overview

The backend is fully documented via Swagger UI, accessible natively by appending `/docs` to the domain.

* **`/api/traffic/detect`** (POST): Upload an image to receive bounding boxed vehicles and calculated congestion percentile.
* **`/api/weather`** (GET): Fetch canonical hyper-local weather datasets and calculated real-time AQI.
* **`/api/waste`** (GET): Retrieve zone metrics for waste capacity mappings.
* **`/api/predict`** (POST): Submits feature payload to return a probabilistic classification array for resource needs.
* **`/api/alerts/stream`** (GET): SSE endpoint for push notification triggers.

## 🔮 Future Improvements

- Fully transition caching models (Redis) for larger-scale API aggregations.
- Enhanced map overlay integration leveraging Mapbox/OpenStreetMap for visual tracking.
- Train custom YOLO weights trained specifically on CCTV angled footage for complex intersections.
- Implement more robust identity and authentication flows powered by Supabase Auth.
