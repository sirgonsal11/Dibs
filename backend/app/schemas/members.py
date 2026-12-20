from pydantic import BaseModel, field_validator

from app.models import MembershipStatus, Role
from app.schemas.common import UtcDatetime


class MemberResponse(BaseModel):
    user_id: int
    display_name: str
    role: Role
    status: MembershipStatus
    joined_at: UtcDatetime
    promoted_by: int | None


class ChangeRoleRequest(BaseModel):
    role: Role

    @field_validator("role")
    @classmethod
    def not_owner(cls, role: Role) -> Role:
        if role == Role.OWNER:
            raise ValueError("The owner role cannot be assigned")
        return role
