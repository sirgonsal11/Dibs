# Dibs

A chore accountability app for roommates. The backend (FastAPI, MySQL 8) comes first.

## Run it

With Docker Desktop running:

```powershell
docker compose up -d --build --wait
```

The API is at http://localhost:8000, with docs at http://localhost:8000/docs.

Database migrations are applied automatically when the backend container starts.

## Test it

Tests use the `dibs_test` database in the same MySQL container. Run these from `backend/`:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```
