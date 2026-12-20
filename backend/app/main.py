from fastapi import FastAPI

from app.routers import health

app = FastAPI(title="Dibs")
app.include_router(health.router)
