<<<<<<< HEAD
# Spotter RouteShield — Weather-Aware Truck Routing

A full-stack **React + Vite + Tailwind CSS + Leaflet** and **Django + Django REST Framework** web application that helps commercial truck drivers and dispatchers evaluate three alternative routes by sampling weather forecasts at each checkpoint's **estimated arrival time (ETA)**, applying **load-weight wind restrictions**, visualizing a **0–48 hour corridor weather heatmap**, and recommending the safest route.

---

## Table of Contents

1. [Features](#features)
2. [Technology Stack](#technology-stack)
3. [Architecture](#architecture)
4. [Risk Rules & Route Recommendation Logic](#risk-rules--route-recommendation-logic)
5. [External API Integrations & Limitations](#external-api-integrations--limitations)
6. [Environment Variables](#environment-variables)
7. [Local Installation & Running](#local-installation--running)
8. [Testing](#testing)
9. [Deployment Instructions](#deployment-instructions)
10. [Known Limitations](#known-limitations)

---

## Features

- **Trip & Load Input**: Origin, destination (city/state or `lat, lon`), departure date & time (UTC), truck load weight (lbs), and selectable checkpoint sampling interval (**10**, **25**, or **50 miles**).
- **3 Alternative Routes**: Generates three distinct drivable corridors with total distance, travel duration, polyline geometry, and interpolated checkpoints.
- **ETA-Synchronized Weather Forecasting**: Computes cumulative travel time to every checkpoint and retrieves the forecast for that exact coordinate and estimated arrival timestamp (never static current weather).
- **Load-Aware Risk Engine**: Evaluates wind speed, rainfall intensity, snowfall intensity, and truck load-weight wind escalation rules (`>30,000 lbs` and `>40,000 lbs`).
- **Strict Route Recommendation**: Compares routes strictly by:
  1. Safe status (No Travel routes flagged unsafe and deprioritized)
  2. Fewest Severe miles
  3. Fewest High-risk miles
  4. Lowest average risk score
  5. Shortest travel time
- **Interactive Multi-Route Map (React Leaflet)**: Color-coded routes, origin/destination markers, risk-coded checkpoint markers, popups with full weather & rule details, and a clear color legend.
- **0–48 Hour Corridor Weather Heatmap**: Canvas-rendered corridor heatmap on Leaflet with a **0–48 hour forecast slider**, playback controls, estimated truck position tracker, metric toggles (Overall Risk, Wind, Rain, Snow), and hover/click corridor inspection.
- **Checkpoint Telemetry Table**: Filterable table synced with map markers.

---

## Technology Stack

### Frontend
- **React 18** + **Vite 6** (JavaScript)
- **Tailwind CSS 3**
- **React Leaflet** + **Leaflet** (CartoDB Positron / OpenStreetMap tiles + custom Canvas corridor heatmap)
- **Lucide React** icons

### Backend
- **Python 3.13**
- **Django 6** + **Django REST Framework**
- **django-cors-headers**, **requests**, **python-dotenv**, **gunicorn**, **whitenoise**

---

## Architecture

```text
weather-aware-truck-routing/
├── .env.example
├── README.md
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── Procfile
│   ├── config/                # Django settings, root URLs, WSGI
│   └── routing_app/
│       ├── serializers.py     # Request & payload validation
│       ├── views.py           # DRF API endpoints
│       ├── urls.py
│       ├── services/
│       │   ├── geocoding.py       # Nominatim geocoding + caching + fallback
│       │   ├── routing.py         # OSRM / ORS 3-route generation
│       │   ├── checkpoints.py     # 10/25/50-mile interpolation & ETAs
│       │   ├── weather.py         # Open-Meteo ETA + 0-48h heatmap fetcher
│       │   ├── risk.py            # Weather & load-weight risk engine
│       │   └── recommendation.py  # Strict priority route ranker
│       └── tests/                 # Unit & API integration tests
└── frontend/
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── services/api.js        # Backend API client
        ├── utils/                 # Risk colors & formatters
        └── components/            # Modular dashboard, map & heatmap UI
```

### Key REST API Endpoints
- `GET /api/health/` — Service status and active external providers.
- `POST /api/plan-route/` — Full end-to-end trip analysis (geocode → 3 routes → checkpoints → ETA weather + 0–48h heatmap → risk summary → recommendation).
- `POST /api/routes/generate/` — Generate 3 alternative routes and checkpoints.
- `POST /api/weather/forecast/` — Retrieve weather and load-adjusted risk for a specific coordinate and timestamp.
- `POST /api/risk/calculate/` — Evaluate weather + load-weight risk rules directly.
- `POST /api/routes/recommend/` — Rank evaluated routes using the strict priority order.

---

## Risk Rules & Route Recommendation Logic

| Condition | Low | Moderate | High | Severe | No Travel |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Wind** | `< 25 mph` | `25–34 mph` | `35–44 mph` | `45–54 mph` | `>= 55 mph` |
| **Rain** | `< 0.10 in/hr` | `0.10–0.25 in/hr` | `0.25–0.50 in/hr` | `0.50–1.00 in/hr` | `> 1.00 in/hr` |
| **Snow** | `< 0.5 in/hr` | `0.5–1.0 in/hr` | `1.0–2.0 in/hr` | `2.0–3.0 in/hr` | `> 3.0 in/hr` |

### Load-Based Wind Escalations
- **Wind ≥ 55 mph** → **No Travel** for any load.
- **Wind 45–54 mph AND Load > 30,000 lbs** → **No Travel**.
- **Wind 35–44 mph AND Load > 40,000 lbs** → **Severe**.

Each checkpoint's overall risk equals the most severe applicable condition across wind (after load rules), rain, and snow.

---

## External API Integrations & Limitations

| Capability | Primary Provider (Free / Zero-Key) | Optional Provider | Limitations & Fallback Behavior |
| :--- | :--- | :--- | :--- |
| **Geocoding** | **OpenStreetMap Nominatim** | — | Rate-limited to 1 request/sec (enforced & cached in backend). Invalid locations return HTTP `400`. If Nominatim is unreachable and `ENABLE_MOCK_FALLBACK=True`, falls back to major US freight hub gazetteer (`data_source: "mock"`). |
| **Routing** | **OSRM Public Demo Server** | **OpenRouteService** (`ORS_API_KEY`) | Public OSRM server can occasionally return `<3` alternatives on long corridors or experience rate limits. Backend queries perpendicular corridor waypoints to obtain 3 distinct road routes; if offline and `ENABLE_MOCK_FALLBACK=True`, generates 3 geometric corridor routes (`data_source: "mock"`). |
| **Weather** | **Open-Meteo Forecast API** | — | Hourly forecasts cover ~16 days ahead (`past_days=2` to `+15 days`). Timestamps outside this horizon are honestly flagged `weather_available: false` (`Unknown` risk). If Open-Meteo is unreachable and `ENABLE_MOCK_FALLBACK=True`, deterministic simulated weather is used and explicitly flagged in `data_sources` and `warnings`. |
| **Map Tiles** | **CartoDB Positron / OSM** | — | Standard public tile usage policy. |

---

## Environment Variables

Copy `.env.example` to `.env` at the project root (or inside `backend/.env`):

```ini
DJANGO_SECRET_KEY=replace-with-a-secure-random-secret-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

NOMINATIM_BASE_URL=https://nominatim.openstreetmap.org
GEOCODING_USER_AGENT=SpotterWeatherAwareTruckRouting/1.0
OSRM_BASE_URL=https://router.project-osrm.org
OPEN_METEO_BASE_URL=https://api.open-meteo.com

# Optional upgraded keys (leave blank to use free zero-key providers)
ORS_API_KEY=
OPENWEATHER_API_KEY=

API_TIMEOUT_SECONDS=12
ENABLE_MOCK_FALLBACK=True

VITE_API_BASE_URL=http://localhost:8000/api
```

> **Security**: External API keys are read strictly on the Django backend from environment variables and are never exposed in frontend code.

---

## Local Installation & Running

### 1. Backend Setup (Django + DRF)

```bash
cd backend
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8000
```

The API will be available at `http://localhost:8000/api/`.

### 2. Frontend Setup (React + Vite)

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api` requests to `http://127.0.0.1:8000` during local development.

---

## Testing

Run the full Django unit & API test suite (24 tests covering all 12 assessment scenarios):

```bash
cd backend
python manage.py test routing_app --verbosity=2
```

Build the production frontend bundle:

```bash
cd frontend
npm run build
```

---

## Deployment Instructions

### Backend (Render / Railway / Fly.io)
1. Set root directory to `backend/`.
2. Build command: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`
3. Start command (also defined in `backend/Procfile`):
   `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`
4. Set environment variables: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS=<your-backend-domain>`, `CORS_ALLOWED_ORIGINS=https://<your-frontend-domain>`, and optional `ORS_API_KEY`.

### Frontend (Vercel / Netlify)
1. Set root directory to `frontend/`.
2. Build command: `npm run build`
3. Output directory: `dist`
4. Set environment variable: `VITE_API_BASE_URL=https://<your-backend-domain>/api`

---

## Known Limitations

- Public **OSRM** and **Nominatim** demo servers enforce usage/rate limits and do not apply commercial truck-specific bridge height or hazmat restrictions (for production heavy-duty truck restrictions, configure `ORS_API_KEY` with `driving-hgv` or a commercial routing engine like HERE/PC*MILER).
- **Open-Meteo** hourly forecast data covers up to ~16 days from the current UTC date; trips scheduled beyond that horizon report `Unavailable` checkpoint weather.
- Departure and checkpoint arrival timestamps are standardized in **UTC** to remain consistent across multi-timezone US freight corridors.
=======
# weather-aware-truck-routing
Spotter Assignemnt 
>>>>>>> fbf0bbb2134e56cb6207d59f3523b8f8c44b0ef6
