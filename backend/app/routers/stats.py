from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import User
from app.routers.deps import get_current_user
from app.schemas.stats import MemberStats
from app.services import stats

router = APIRouter(tags=["stats"])


@router.get("/rooms/{room_id}/stats", response_model=list[MemberStats])
def room_stats(
    room_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[MemberStats]:
    """One entry per active member, alphabetical by name."""
    return [MemberStats(**row) for row in stats.room_stats(session, room_id, user.id)]
