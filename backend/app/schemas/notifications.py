from pydantic import BaseModel

from app.models import Notification, TaskCategory
from app.schemas.common import UtcDatetime


class NotificationResponse(BaseModel):
    id: int
    kind: str
    task_id: int | None
    # Where to open it from; None when the notification has no task.
    room_id: int | None
    category: TaskCategory | None
    created_at: UtcDatetime
    read_at: UtcDatetime | None

    @classmethod
    def of(
        cls, notification: Notification, room_id: int | None, category: TaskCategory | None
    ) -> "NotificationResponse":
        return cls(
            id=notification.id,
            kind=notification.kind,
            task_id=notification.task_id,
            room_id=room_id,
            category=category,
            created_at=notification.created_at,
            read_at=notification.read_at,
        )


class UnreadCount(BaseModel):
    unread: int


class MarkedRead(BaseModel):
    updated: int
