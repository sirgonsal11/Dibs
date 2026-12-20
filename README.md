# Dibs

A chore accountability app for roommates: a FastAPI and MySQL backend, and a React frontend.

## Run it

With Docker Desktop running:

```powershell
docker compose up -d --build --wait
```

The API is at http://localhost:8000, with docs at http://localhost:8000/docs.

Database migrations are applied automatically when the backend container starts.

To fill a demo flat to try it with, see [backend/README.md](backend/README.md).

The frontend is in [frontend/](frontend/README.md): `npm install` then `npm run dev` from there, and open http://localhost:5173.

## Test it

Tests use the `dibs_test` database in the same MySQL container. Run these from `backend/`:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```
