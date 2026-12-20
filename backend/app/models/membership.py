import enum
from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import MYSQL_OPTIONS, Base, created_at_column, enum_column


class Role(enum.Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"


class MembershipStatus(enum.Enum):
    ACTIVE = "active"
    PENDING = "pending"


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = MYSQL_OPTIONS

    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), primary_key=True, index=True
    )
    role: Mapped[Role] = mapped_column(enum_column(Role, "role"))
    # Forms the admin tree.
    promoted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    joined_at: Mapped[datetime] = created_at_column()
    status: Mapped[MembershipStatus] = mapped_column(
        enum_column(MembershipStatus, "status")
    )
