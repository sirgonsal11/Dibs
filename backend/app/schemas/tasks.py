from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.models import Task, TaskCategory, TaskEvent, TaskStatus, TaskType
from app.schemas.common import UtcDatetime
from app.services import tasks as task_service


class TaskResponse(BaseModel):
    id: int
    room_id: int
    type: TaskType
    category: TaskCategory
    note: str
    reporter_id: int
    responsible_id: int
    status: TaskStatus
    created_at: UtcDatetime
    due_at: UtcDatetime | None
    overdue: bool
    completed_by: int | None
    verifier_id: int | None
    completed_at: UtcDatetime | None
    resolved_at: UtcDatetime | None
    reject_reason: str | None
    # Photos are fetched from /tasks/{id}/photo/before and /after.
    has_before_photo: bool
    has_after_photo: bool

    @classmethod
    def of(cls, task: Task, now: datetime) -> "TaskResponse":
        return cls(
            id=task.id,
            room_id=task.room_id,
            type=task.type,
            category=task.category,
            note=task.note,
            reporter_id=task.reporter_id,
            responsible_id=task.responsible_id,
            status=task.status,
            created_at=task.created_at,
            due_at=task.due_at,
            overdue=task_service.is_overdue(task, now),
            completed_by=task.completed_by,
            verifier_id=task.verifier_id,
            completed_at=task.completed_at,
            resolved_at=task.resolved_at,
            reject_reason=task.reject_reason,
            has_before_photo=task.before_photo is not None,
            has_after_photo=task.after_photo is not None,
        )


class EventResponse(BaseModel):
    id: int
    # None means the system (a background job) made the change.
    actor_id: int | None
    from_status: TaskStatus | None
    to_status: TaskStatus
    at: UtcDatetime

    @classmethod
    def of(cls, event: TaskEvent) -> "EventResponse":
        return cls(
            id=event.id,
            actor_id=event.actor_id,
            from_status=event.from_status,
            to_status=event.to_status,
            at=event.at,
        )


class RejectRequest(BaseModel):
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]
