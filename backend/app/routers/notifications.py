from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import User
from app.routers.deps import get_current_user
from app.schemas.notifications import MarkedRead, NotificationResponse, UnreadCount
from app.services import notifications as notification_service

router = APIRouter(tags=["notifications"])


@router.get("/notifications", response_model=list[NotificationResponse])
def list_notifications(
    unread_only: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[NotificationResponse]:
    """The inbox: unread first, then newest first."""
    rows = notification_service.list_notifications(
        session, user.id, unread_only=unread_only, limit=limit, offset=offset
    )
    return [NotificationResponse.of(*row) for row in rows]


@router.get("/notifications/unread-count", response_model=UnreadCount)
def unread_count(
    user: User = Depends(get_current_user), session: Session = Depends(get_session)
) -> UnreadCount:
    """For the unread badge."""
    return UnreadCount(unread=notification_service.unread_count(session, user.id))


@router.post("/notifications/read-all", response_model=MarkedRead)
def read_all(
    user: User = Depends(get_current_user), session: Session = Depends(get_session)
) -> MarkedRead:
    """Marks all of the caller's notifications as read."""
    return MarkedRead(updated=notification_service.mark_all_read(session, user.id))


@router.post("/notifications/{notification_id}/read", response_model=NotificationResponse)
def read_one(
    notification_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> NotificationResponse:
    """Marks one notification as read. Safe to repeat."""
    notification = notification_service.mark_read(session, notification_id, user.id)
    room_id, category = notification_service.get_context(session, notification)
    return NotificationResponse.of(notification, room_id, category)
