from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Invite, Membership, User
from app.routers.deps import get_current_user
from app.schemas.rooms import (
    CreateInviteRequest,
    InviteResponse,
    JoinRequest,
    MembershipResponse,
)
from app.services import invites

router = APIRouter(tags=["invites"])


def _response(invite: Invite) -> InviteResponse:
    return InviteResponse(
        id=invite.id,
        room_id=invite.room_id,
        token=invite.token,
        code=invite.code,
        expires_at=invite.expires_at,
        max_uses=invite.max_uses,
        uses=invite.uses,
        revoked=invite.revoked,
        active=invites.is_active(invite),
    )


@router.post("/rooms/{room_id}/invites", response_model=InviteResponse, status_code=201)
def create_invite(
    room_id: int,
    body: CreateInviteRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> InviteResponse:
    """Makes an invite with a link token and a 6-character code. Admins and the owner."""
    invite = invites.create_invite(
        session, room_id, user.id, body.max_uses, body.expires_in_days
    )
    return _response(invite)


@router.get("/rooms/{room_id}/invites", response_model=list[InviteResponse])
def list_invites(
    room_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[InviteResponse]:
    """The room's invites, newest first. Admins and the owner."""
    return [_response(i) for i in invites.list_invites(session, room_id, user.id)]


@router.delete("/invites/{invite_id}", status_code=204)
def revoke_invite(
    invite_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> None:
    """Stops an invite from working. Admins and the owner."""
    invites.revoke_invite(session, invite_id, user.id)


@router.post("/join", response_model=MembershipResponse)
def join(
    body: JoinRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Membership:
    """Joins a room with an invite token or code (send exactly one). Joining a room you are already in returns your membership. 409 if the invite is expired, revoked or used up. The member is `pending` if the room requires approval."""
    return invites.join(session, user.id, token=body.token, code=body.code)
