"""Who may do what in a room. Step 5 extends this with member management."""

from sqlalchemy.orm import Session

from app.errors import Forbidden, NotFound
from app.models import Membership, MembershipStatus, Role


def require_member(session: Session, room_id: int, user_id: int) -> Membership:
    """The caller's active membership. Anyone else gets 404, as if the room did not exist."""
    membership = session.get(Membership, (room_id, user_id))
    if membership is None or membership.status != MembershipStatus.ACTIVE:
        raise NotFound("Room not found")
    return membership


def require_admin(session: Session, room_id: int, user_id: int) -> Membership:
    membership = require_member(session, room_id, user_id)
    if membership.role not in (Role.OWNER, Role.ADMIN):
        raise Forbidden()
    return membership


def require_owner(session: Session, room_id: int, user_id: int) -> Membership:
    membership = require_member(session, room_id, user_id)
    if membership.role != Role.OWNER:
        raise Forbidden()
    return membership
