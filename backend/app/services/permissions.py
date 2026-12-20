"""Who may do what in a room.

Roles are owner, admin and member. Each membership records `promoted_by`, which
links admins into a tree rooted at the owner. An admin may demote or remove only
admins beneath them in that tree; the owner may act on anyone but themselves.
"""

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.errors import Forbidden, NotFound
from app.models import Membership, MembershipStatus, Role

# Guards the recursive query if bad data ever created a promotion loop.
_MAX_TREE_DEPTH = 100

# Walks up from the descendant, one promoter at a time, and looks for the ancestor.
_IS_ANCESTOR = text(
    """
    WITH RECURSIVE chain (user_id, promoted_by, depth) AS (
        SELECT user_id, promoted_by, 0
        FROM memberships
        WHERE room_id = :room_id AND user_id = :descendant_id
        UNION ALL
        SELECT m.user_id, m.promoted_by, chain.depth + 1
        FROM memberships m
        JOIN chain ON m.user_id = chain.promoted_by
        WHERE m.room_id = :room_id AND chain.depth < :max_depth
    )
    SELECT 1 FROM chain WHERE user_id = :ancestor_id AND depth > 0 LIMIT 1
    """
)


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


def is_ancestor(
    session: Session, room_id: int, ancestor_id: int, descendant_id: int
) -> bool:
    """True if `ancestor_id` promoted `descendant_id`, directly or through a chain."""
    row = session.execute(
        _IS_ANCESTOR,
        {
            "room_id": room_id,
            "descendant_id": descendant_id,
            "ancestor_id": ancestor_id,
            "max_depth": _MAX_TREE_DEPTH,
        },
    ).first()
    return row is not None


def require_can_manage_admin(
    session: Session, actor: Membership, target_user_id: int
) -> None:
    """Demoting or removing an admin: only the owner or someone above them in the tree."""
    if actor.user_id == target_user_id:
        raise Forbidden()
    if actor.role == Role.OWNER:
        return
    if actor.role == Role.ADMIN and is_ancestor(
        session, actor.room_id, actor.user_id, target_user_id
    ):
        return
    raise Forbidden()
