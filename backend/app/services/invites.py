"""Invite links and short codes, and joining a room with one."""

import secrets
from datetime import timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.errors import InviteUnusable, NotFound
from app.models import (
    Invite,
    Membership,
    MembershipStatus,
    Role,
    RoomSettings,
)
from app.services import permissions

# A-Z and 2-9, without the look-alikes 0, O, 1 and I.
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6
_CODE_ATTEMPTS = 20


def _random_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def is_active(invite: Invite) -> bool:
    return (
        not invite.revoked
        and invite.expires_at > utcnow()
        and (invite.max_uses is None or invite.uses < invite.max_uses)
    )


def _unused_code(session: Session) -> str:
    """A code that no active invite is using."""
    for _ in range(_CODE_ATTEMPTS):
        code = _random_code()
        candidates = session.scalars(select(Invite).where(Invite.code == code))
        if not any(is_active(invite) for invite in candidates):
            return code
    raise RuntimeError("Could not find an unused invite code")


def create_invite(
    session: Session,
    room_id: int,
    user_id: int,
    max_uses: int | None,
    expires_in_days: int,
) -> Invite:
    permissions.require_admin(session, room_id, user_id)
    invite = Invite(
        room_id=room_id,
        token=secrets.token_urlsafe(32),
        code=_unused_code(session),
        expires_at=utcnow() + timedelta(days=expires_in_days),
        max_uses=max_uses,
    )
    session.add(invite)
    session.commit()
    session.refresh(invite)
    return invite


def list_invites(session: Session, room_id: int, user_id: int) -> list[Invite]:
    permissions.require_admin(session, room_id, user_id)
    return list(
        session.scalars(
            select(Invite).where(Invite.room_id == room_id).order_by(Invite.id.desc())
        )
    )


def revoke_invite(session: Session, invite_id: int, user_id: int) -> None:
    invite = session.get(Invite, invite_id)
    if invite is None:
        raise NotFound("Invite not found")
    permissions.require_admin(session, invite.room_id, user_id)
    invite.revoked = True
    session.commit()


def _find_invite(session: Session, token: str | None, code: str | None) -> Invite:
    if token is not None:
        invite = session.scalar(select(Invite).where(Invite.token == token))
    else:
        # Old codes can repeat, so prefer the active invite; otherwise report on the newest.
        matches = session.scalars(
            select(Invite)
            .where(Invite.code == code.strip().upper())
            .order_by(Invite.id.desc())
        ).all()
        invite = next((i for i in matches if is_active(i)), None) or next(
            iter(matches), None
        )
    if invite is None:
        raise NotFound("Invite not found")
    return invite


def _why_unusable(invite: Invite) -> str:
    if invite.revoked:
        return "This invite was revoked"
    if invite.expires_at <= utcnow():
        return "This invite has expired"
    return "This invite has been used the maximum number of times"


def join(
    session: Session, user_id: int, token: str | None = None, code: str | None = None
) -> Membership:
    invite = _find_invite(session, token, code)

    existing = session.get(Membership, (invite.room_id, user_id))
    if existing is not None:
        return existing

    # One statement checks the rules and counts the use, so two people
    # cannot both take the last place on an invite.
    claimed = session.execute(
        update(Invite)
        .where(
            Invite.id == invite.id,
            Invite.revoked.is_(False),
            Invite.expires_at > utcnow(),
            or_(Invite.max_uses.is_(None), Invite.uses < Invite.max_uses),
        )
        .values(uses=Invite.uses + 1)
    )
    if claimed.rowcount == 0:
        session.refresh(invite)
        raise InviteUnusable(_why_unusable(invite))

    settings = session.get(RoomSettings, invite.room_id)
    status = MembershipStatus.PENDING if settings.join_approval else MembershipStatus.ACTIVE
    session.add(
        Membership(
            room_id=invite.room_id, user_id=user_id, role=Role.MEMBER, status=status
        )
    )
    try:
        session.commit()
    except IntegrityError:
        # The same person joined in a second request at the same moment.
        session.rollback()
        return session.get(Membership, (invite.room_id, user_id))
    return session.get(Membership, (invite.room_id, user_id))
