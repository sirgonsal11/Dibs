from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.errors import AppError
from app.jobs.scheduler import build_scheduler
from app.routers.deps import get_storage
from app.routers import auth, health, invites, members, notifications, rooms, stats, tasks

@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler = None
    if get_settings().scheduler_enabled:
        scheduler = build_scheduler(get_storage())
        scheduler.start()
    yield
    if scheduler is not None:
        scheduler.shutdown(wait=False)


DESCRIPTION = """
Roommates post a photo of a chore they are putting off, and a second person
verifies it once it is done.

**Try it from this page:** `POST /auth/login` first (the demo accounts from
`python seed.py` work), then the other routes use the login cookie. Run
`python seed.py` to fill a demo flat; see the README for the accounts.
"""

app = FastAPI(title="Dibs", description=DESCRIPTION, lifespan=lifespan)
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(rooms.router)
app.include_router(invites.router)
app.include_router(members.router)
app.include_router(tasks.router)
app.include_router(notifications.router)
app.include_router(stats.router)


@app.exception_handler(AppError)
def handle_app_error(request: Request, error: AppError) -> JSONResponse:
    return JSONResponse({"detail": error.detail}, status_code=error.status_code)
