# AGENTS.md

Guidance for AI coding agents working in this repository.

## Project Overview

This checkout is a Python Streamlit version of SafeRoute Guardian AI. The root entry point is `streamlit_app.py`. It loads helper functions from `app/streamlit_helpers.py`, which in turn uses SQLAlchemy models and services from the `app/` package.

The `saferoute-streamlit/` directory contains the original Streamlit-oriented source and dependency list. The active app currently runs from the repository root and the `app/` package.

## Important Files

- `streamlit_app.py`: main Streamlit UI and routing between pages.
- `app/config.py`: Pydantic settings and environment loading.
- `app/database.py`: async SQLAlchemy engine/session setup and table creation.
- `app/streamlit_helpers.py`: application actions used directly by Streamlit.
- `app/models/`: SQLAlchemy models.
- `app/services/`: safety, route, AI, notification, and guardian services.
- `.env`: local development settings. Current local DB should be SQLite.
- `saferoute-streamlit/requirements.txt`: dependency list to install for local runs.

## Local Setup

Use Python 3.11+ if possible. The current machine has Python 3.13 available and the app has been verified with it.

Install dependencies from the Streamlit requirements file:

```powershell
pip install -r saferoute-streamlit\requirements.txt
```

The expected local `.env` is:

```text
DATABASE_URL=sqlite+aiosqlite:///./saferoute.db
DEBUG=true
```

`app/config.py` intentionally loads `.env` from the repository root and gives it priority over a system-level `DATABASE_URL`. Do not change this unless the user explicitly wants Postgres.

## Run The App

From the repository root:

```powershell
streamlit run streamlit_app.py
```

If a port is needed explicitly:

```powershell
streamlit run streamlit_app.py --server.port 8501 --server.headless true
```

Then open:

```text
http://localhost:8501
```

## Verification Commands

Compile the key Python files:

```powershell
python -m py_compile streamlit_app.py app\config.py app\database.py app\streamlit_helpers.py
```

Verify the effective database URL:

```powershell
python -c "from app.config import get_settings; print(get_settings().DATABASE_URL)"
```

Expected output:

```text
sqlite+aiosqlite:///./saferoute.db
```

Verify database initialization:

```powershell
python -c "from app.streamlit_helpers import run_async, initialize_database; run_async(initialize_database()); print('ok')"
```

Expected final output includes:

```text
ok
```

## Development Notes

- Keep changes scoped. This is a hackathon-style app with a single large Streamlit entry point plus helper modules.
- Prefer adding logic to `app/streamlit_helpers.py` or `app/services/` instead of expanding `streamlit_app.py` unless the change is UI-only.
- Keep SQLite dev support working. Many model columns use compatibility logic for SQLite in `app/database.py` and `app/streamlit_helpers.py`.
- The app may call external services for geocoding and route APIs. For local demos, preserve graceful fallbacks where they exist.
- Do not commit generated/local files such as `saferoute.db`, `*.db`, `__pycache__/`, `.pytest_cache/`, uploads, or virtual environments.
- Do not store real API keys or secrets in committed files. Use `.env` or Streamlit secrets locally.

## Troubleshooting

If the app tries to connect to Postgres and fails with `ConnectionRefusedError`, check:

1. `.env` contains the SQLite `DATABASE_URL` shown above.
2. `app/config.py` still uses `ROOT_DIR / ".env"` for `model_config`.
3. `settings_customise_sources` still puts `dotenv_settings` before `env_settings`.
4. Restart Streamlit after config changes, because cached imports may keep old settings.

If Streamlit starts but pages fail after login/register, run the database initialization verification command above and inspect the model/helper function named in the traceback.

