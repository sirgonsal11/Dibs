from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Membership, User
from app.routers.deps import get_current_user
from app.schemas.members import ChangeRoleRequest, MemberResponse
from app.services import members

router = APIRouter(tags=["members"])


def _response(membership: Membership, user: User) -> MemberResponse:
    return MemberResponse(
        user_id=membership.user_id,
        display_name=user.display_name,
        role=membership.role,
        status=membership.status,
        joined_at=membership.joined_at,
        promoted_by=membership.promoted_by,
    )


@router.get("/rooms/{room_id}/members", response_model=list[MemberResponse])
def list_members(
    room_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[MemberResponse]:
    """Everyone in the room with their role, status and who promoted them. Active members only."""
    return [_response(m, u) for m, u in members.list_members(session, room_id, user.id)]


@router.post(
    "/rooms/{room_id}/members/{member_id}/approve", response_model=MemberResponse
)
def approve_member(
    room_id: int,
    member_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> MemberResponse:
    """Lets a pending joiner in. Admins and the owner."""
    return _response(*members.approve_member(session, room_id, user.id, member_id))


@router.patch("/rooms/{room_id}/members/{member_id}", response_model=MemberResponse)
def change_role(
    room_id: int,
    member_id: int,
    body: ChangeRoleRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> MemberResponse:
    """Promotes a member to admin or demotes an admin. Admins can only demote admins beneath them in the promotion tree; the owner can change anyone but themselves."""
    return _response(
        *members.change_role(session, room_id, user.id, member_id, body.role)
    )


@router.delete("/rooms/{room_id}/members/{member_id}", status_code=204)
def remove_member(
    room_id: int,
    member_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> None:
    """Removes a member, or leaves the room if the id is your own. Any admin or the owner can remove a plain member; admins can remove only admins beneath them. The owner cannot leave."""
    members.remove_member(session, room_id, user.id, member_id)
