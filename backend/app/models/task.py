import enum
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import MYSQL_OPTIONS, Base, created_at_column, enum_column


class TaskType(enum.Enum):
    PENDING = "pending"
    LOG = "log"


class TaskCategory(enum.Enum):
    DISHES = "dishes"
    LAUNDRY = "laundry"
    VACUUM = "vacuum"
    TRASH = "trash"
    BATHROOM = "bathroom"
    KITCHEN = "kitchen"
    COOKING = "cooking"
    GROCERIES = "groceries"
    FLOORS = "floors"
    TIDYING = "tidying"
    CUSTOM = "custom"


class TaskStatus(enum.Enum):
    OPEN = "open"
    PENDING_REVIEW = "pending_review"
    DONE = "done"
    CANCELLED = "cancelled"


def _user_column() -> Mapped[int]:
    return mapped_column(ForeignKey("users.id"), index=True)


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        Index(None, "room_id", "status", "due_at"),
        MYSQL_OPTIONS,
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"))
    type: Mapped[TaskType] = mapped_column(enum_column(TaskType, "type"))
    category: Mapped[TaskCategory] = mapped_column(
        enum_column(TaskCategory, "category")
    )
    note: Mapped[str] = mapped_column(String(500), server_default="")
    reporter_id: Mapped[int] = _user_column()
    responsible_id: Mapped[int] = _user_column()
    # Photo paths become NULL once retention deletes the files; the row stays.
    before_photo: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = created_at_column()
    due_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[TaskStatus] = mapped_column(enum_column(TaskStatus, "status"))
    completed_by: Mapped[int | None] = _user_column()
    verifier_id: Mapped[int | None] = _user_column()
    after_photo: Mapped[str | None] = mapped_column(String(255))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)
    reject_reason: Mapped[str | None] = mapped_column(String(500))
