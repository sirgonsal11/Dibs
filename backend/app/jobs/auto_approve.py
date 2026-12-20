from datetime import datetime

from sqlalchemy import func, literal_column, select
from sqlalchemy.orm import Session

from app.models import RoomSettings, Task, TaskStatus
from app.services import tasks as task_service


def auto_approve(session: Session, now: datetime) -> int:
    """Approves tasks whose verifier has not answered within the room's
    auto-approve window, counted from when the task was marked done. The actor
    is the system. Returns how many tasks it approved."""
    due = session.scalars(
        select(Task)
        .join(RoomSettings, RoomSettings.room_id == Task.room_id)
        .where(
            Task.status == TaskStatus.PENDING_REVIEW,
            Task.completed_at.is_not(None),
            func.timestampadd(
                literal_column("HOUR"), RoomSettings.auto_approve_hours, Task.completed_at
            )
            <= now,
        )
        # A verifier approving right now holds the row; leave that one alone.
        .with_for_update(skip_locked=True, of=Task)
    ).all()
    for task in due:
        task_service.auto_approve_task(session, task, now)
    session.commit()
    return len(due)
