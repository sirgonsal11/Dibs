from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_session
from app.services.health import database_is_up

router = APIRouter(tags=["health"])


@router.get("/health")
def health(session: Session = Depends(get_session)) -> dict[str, str]:
    if not database_is_up(session):
        raise HTTPException(status_code=503, detail="database unavailable")
    return {"status": "ok"}
