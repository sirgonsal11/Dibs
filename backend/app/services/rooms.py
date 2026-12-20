from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Membership, MembershipStatus, Role, Room, RoomSettings
from app.services import permissions


def create_room(session: Session, user_id: int, name: str) -> Room:
    """The creator becomes the owner, permanently: there is no ownership transfer."""
    room = Room(name=name, created_by=user_id)
    session.add(room)
    session.flush()
    session.add(RoomSettings(room_id=room.id))
    session.add(
        Membership(
            room_id=room.id,
            user_id=user_id,
            role=Role.OWNER,
            status=MembershipStatus.ACTIVE,
        )
    )
    session.commit()
    session.refresh(room)
    return room


def list_rooms(session: Session, user_id: int) -> list[tuple[Room, Membership]]:
    """Every room the user has joined, including ones still waiting for approval."""
    rows = session.execute(
        select(Room, Membership)
        .join(Membership, Membership.room_id == Room.id)
        .where(Membership.user_id == user_id)
        .order_by(Room.name, Room.id)
    )
    return [(room, membership) for room, membership in rows]


def get_room(
    session: Session, room_id: int, user_id: int
) -> tuple[Room, Membership, RoomSettings]:
    membership = permissions.require_member(session, room_id, user_id)
    room = session.get(Room, room_id)
    settings = session.get(RoomSettings, room_id)
    return room, membership, settings


def update_settings(
    session: Session, room_id: int, user_id: int, changes: dict
) -> RoomSettings:
    """Admins and the owner. Only the given fields change."""
    permissions.require_admin(session, room_id, user_id)
    settings = session.get(RoomSettings, room_id, with_for_update=True)
    for name, value in changes.items():
        setattr(settings, name, value)
    session.commit()
    return settings


def delete_room(session: Session, room_id: int, user_id: int) -> None:
    permissions.require_owner(session, room_id, user_id)
    # The database cascades to settings, memberships, invites and tasks.
    session.delete(session.get(Room, room_id))
    session.commit()
