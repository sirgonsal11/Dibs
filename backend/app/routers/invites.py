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
    return [_response(i) for i in invites.list_invites(session, room_id, user.id)]


@router.delete("/invites/{invite_id}", status_code=204)
def revoke_invite(
    invite_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> None:
    invites.revoke_invite(session, invite_id, user.id)


@router.post("/join", response_model=MembershipResponse)
def join(
    body: JoinRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Membership:
    return invites.join(session, user.id, token=body.token, code=body.code)
