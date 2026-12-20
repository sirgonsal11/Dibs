from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Room, User
from app.routers.deps import get_current_user
from app.schemas.rooms import (
    CreateRoomRequest,
    RoomDetail,
    RoomSummary,
    SettingsResponse,
    SettingsUpdate,
)
from app.services import rooms

router = APIRouter(tags=["rooms"])


def _summary(room: Room, membership) -> RoomSummary:
    return RoomSummary(
        id=room.id, name=room.name, role=membership.role, status=membership.status
    )


@router.post("/rooms", response_model=RoomSummary, status_code=201)
def create_room(
    body: CreateRoomRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> RoomSummary:
    room = rooms.create_room(session, user.id, body.name)
    _, membership, _ = rooms.get_room(session, room.id, user.id)
    return _summary(room, membership)


@router.get("/rooms", response_model=list[RoomSummary])
def list_rooms(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[RoomSummary]:
    return [_summary(room, m) for room, m in rooms.list_rooms(session, user.id)]


@router.get("/rooms/{room_id}", response_model=RoomDetail)
def get_room(
    room_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> RoomDetail:
    room, membership, settings = rooms.get_room(session, room_id, user.id)
    return RoomDetail(
        id=room.id,
        name=room.name,
        created_by=room.created_by,
        created_at=room.created_at,
        my_role=membership.role,
        settings=SettingsResponse.model_validate(settings),
    )


@router.patch("/rooms/{room_id}/settings", response_model=SettingsResponse)
def update_settings(
    room_id: int,
    body: SettingsUpdate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> SettingsResponse:
    """Changes apply to tasks from now on: existing due times are not moved."""
    settings = rooms.update_settings(session, room_id, user.id, body.changes())
    return SettingsResponse.model_validate(settings)


@router.delete("/rooms/{room_id}", status_code=204)
def delete_room(
    room_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> None:
    rooms.delete_room(session, room_id, user.id)
