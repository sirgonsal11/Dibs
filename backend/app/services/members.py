"""Listing, approving, promoting, demoting and removing members."""

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.errors import Conflict, Forbidden, NotFound
from app.models import Membership, MembershipStatus, Role, User
from app.services import permissions


def _get_target(session: Session, room_id: int, user_id: int) -> Membership:
    target = session.get(Membership, (room_id, user_id))
    if target is None:
        raise NotFound("Member not found")
    return target


def _reparent_children(
    session: Session, room_id: int, user_id: int, new_parent: int | None
) -> None:
    """Admins promoted by `user_id` move up to that person's own promoter."""
    session.execute(
        update(Membership)
        .where(Membership.room_id == room_id, Membership.promoted_by == user_id)
        .values(promoted_by=new_parent)
    )


def list_members(
    session: Session, room_id: int, user_id: int
) -> list[tuple[Membership, User]]:
    """Active members, plus people waiting for approval if the caller is an admin."""
    caller = permissions.require_member(session, room_id, user_id)
    query = (
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(Membership.room_id == room_id)
        .order_by(Membership.joined_at, Membership.user_id)
    )
    if caller.role == Role.MEMBER:
        query = query.where(Membership.status == MembershipStatus.ACTIVE)
    return [(membership, user) for membership, user in session.execute(query)]


def approve_member(
    session: Session, room_id: int, actor_id: int, target_id: int
) -> tuple[Membership, User]:
    permissions.require_admin(session, room_id, actor_id)
    target = _get_target(session, room_id, target_id)
    if target.status != MembershipStatus.PENDING:
        raise Conflict("This member is not waiting for approval")
    target.status = MembershipStatus.ACTIVE
    session.commit()
    return target, session.get(User, target_id)


def change_role(
    session: Session, room_id: int, actor_id: int, target_id: int, new_role: Role
) -> tuple[Membership, User]:
    actor = permissions.require_admin(session, room_id, actor_id)
    target = _get_target(session, room_id, target_id)
    if target_id == actor_id:
        raise Forbidden("You cannot change your own role")
    if target.role == Role.OWNER:
        raise Forbidden("The owner's role cannot be changed")
    if target.status != MembershipStatus.ACTIVE:
        raise Conflict("Approve this member first")

    if new_role == Role.ADMIN:
        if target.role == Role.ADMIN:
            raise Conflict("This member is already an admin")
        target.role = Role.ADMIN
        target.promoted_by = actor_id
    else:
        if target.role == Role.MEMBER:
            raise Conflict("This member is already a plain member")
        permissions.require_can_manage_admin(session, actor, target_id)
        _reparent_children(session, room_id, target_id, target.promoted_by)
        target.role = Role.MEMBER
        target.promoted_by = None

    session.commit()
    return target, session.get(User, target_id)


def remove_member(
    session: Session, room_id: int, actor_id: int, target_id: int
) -> None:
    """Removes someone, or lets the caller leave when they are the target."""
    if target_id == actor_id:
        # Leaving does not need an active membership: pending requests can be withdrawn.
        target = _get_target(session, room_id, actor_id)
        if target.role == Role.OWNER:
            raise Forbidden("The owner cannot leave; delete the room instead")
    else:
        actor = permissions.require_admin(session, room_id, actor_id)
        target = _get_target(session, room_id, target_id)
        if target.role == Role.OWNER:
            raise Forbidden("The owner cannot be removed")
        if target.role == Role.ADMIN:
            permissions.require_can_manage_admin(session, actor, target_id)

    _reparent_children(session, room_id, target_id, target.promoted_by)
    session.delete(target)
    session.commit()
