from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import MYSQL_OPTIONS, Base, created_at_column, enum_column
from app.models.task import TaskStatus


class TaskEvent(Base):
    __tablename__ = "task_events"
    __table_args__ = MYSQL_OPTIONS

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"), index=True
    )
    # NULL means the system (a background job) made the change.
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    # NULL for the event that records the task's creation.
    from_status: Mapped[TaskStatus | None] = mapped_column(
        enum_column(TaskStatus, "from_status")
    )
    to_status: Mapped[TaskStatus] = mapped_column(
        enum_column(TaskStatus, "to_status")
    )
    at: Mapped[datetime] = created_at_column()
