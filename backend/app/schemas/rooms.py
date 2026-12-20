from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models import MembershipStatus, Role
from app.schemas.common import UtcDatetime

RoomName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class CreateRoomRequest(BaseModel):
    name: RoomName


class SettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    due_hours: int
    retention_days: int
    require_verification: bool
    auto_approve_hours: int
    join_approval: bool


class RoomSummary(BaseModel):
    id: int
    name: str
    role: Role
    status: MembershipStatus


class RoomDetail(BaseModel):
    id: int
    name: str
    created_by: int
    created_at: UtcDatetime
    my_role: Role
    settings: SettingsResponse


class CreateInviteRequest(BaseModel):
    max_uses: int | None = Field(default=None, ge=1, le=1000)
    expires_in_days: int = Field(default=7, ge=1, le=30)


class InviteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    room_id: int
    token: str
    code: str
    expires_at: UtcDatetime
    max_uses: int | None
    uses: int
    revoked: bool
    active: bool


class JoinRequest(BaseModel):
    token: str | None = Field(default=None, max_length=64)
    code: str | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def exactly_one(self) -> "JoinRequest":
        if (self.token is None) == (self.code is None):
            raise ValueError("Send either token or code")
        return self


class MembershipResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    room_id: int
    role: Role
    status: MembershipStatus
