# SafeRoute Guardian AI

AI-powered civic safety and smart city platform for citizen reporting, emergency SOS, safe routing, and city intelligence dashboards.

## Stack

- **App:** Streamlit, Folium, Pandas
- **Core services:** Python, SQLAlchemy async, AI safety/routing/report services
- **Local database:** SQLite by default
- **Legacy API:** FastAPI routers are retained for future API compatibility, but Streamlit is the primary local UI
- **Optional deploy services:** PostgreSQL/PostGIS and Redis via Docker Compose

## Quick Start

### 1. Install Python dependencies

```powershell
cd C:\Users\yeshw\OneDrive\Desktop\hack1\backend
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Run the Streamlit app

```powershell
cd C:\Users\yeshw\OneDrive\Desktop\hack1\backend
.\venv\Scripts\python.exe -m streamlit run ..\streamlit_app.py
```

Open http://localhost:8501.

The Streamlit app initializes the SQLite database automatically and does not require the Vite frontend or FastAPI server for the main local flow.

## Streamlit Features

- Session-based login and registration
- Home dashboard with safety score, recent reports, and predictive alerts
- Citizen report creation with category suggestion and optional upload
- Report list and city map with Folium markers
- Safe route planner using place/address search instead of latitude/longitude input
- Safety intelligence scoring for current location or searched places

## Environment Variables

The local app reads `backend/.env` when present. Useful values:

```env
SECRET_KEY=local-development-secret-key
DATABASE_URL=sqlite+aiosqlite:///./saferoute.db
REDIS_URL=redis://localhost:6379/0
GEMINI_API_KEY=
OPENROUTESERVICE_API_KEY=
OPENWEATHER_API_KEY=
DEBUG=true
```

External API keys are optional for local demos. Routing falls back to a generated route when OpenRouteService is unavailable.

## Tests

```powershell
cd C:\Users\yeshw\OneDrive\Desktop\hack1\backend
.\venv\Scripts\python.exe -m pytest tests/ -v
```

## Legacy React/FastAPI Path

The existing React frontend and FastAPI routers remain in the repository, but they are no longer the primary local workflow. If needed, the old full-stack Docker setup can still be explored from `docker-compose.yml`.

## API Overview

The retained FastAPI modules expose:

| Module | Prefix | Description |
|--------|--------|-------------|
| Auth | `/api/v1/auth` | Register, login, profile, location |
| Reports | `/api/v1/reports` | Citizen issues + AI analysis |
| Routes | `/api/v1/routes` | Safest / fastest / shortest routes |
| SOS | `/api/v1/sos` | Emergency trigger, contacts |
| Safety | `/api/v1/safety` | Area safety scores |
| Dashboard | `/api/v1/dashboard` | Admin analytics & heatmap |
| Predictive | `/api/v1/predictive` | Hotspot alerts |
| Guardians | `/api/v1/guardians` | Guardian circles |
| Admin | `/api/v1/admin` | Users, incidents |

## License

Proprietary - SafeRoute Guardian AI.
