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
    """Creates a room. The caller becomes its owner, permanently, and gets the default settings."""
    room = rooms.create_room(session, user.id, body.name)
    _, membership, _ = rooms.get_room(session, room.id, user.id)
    return _summary(room, membership)


@router.get("/rooms", response_model=list[RoomSummary])
def list_rooms(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[RoomSummary]:
    """Every room the caller has joined, including ones still waiting for admin approval."""
    return [_summary(room, m) for room, m in rooms.list_rooms(session, user.id)]


@router.get("/rooms/{room_id}", response_model=RoomDetail)
def get_room(
    room_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> RoomDetail:
    """Room details, the caller's role and the current settings. Active members only (404 otherwise)."""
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
    """Deletes the room with its tasks, members and invites. Owner only."""
    rooms.delete_room(session, room_id, user.id)
