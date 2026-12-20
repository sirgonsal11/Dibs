from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Membership, MembershipStatus, Notification, Task, TaskStatus, TaskType
from app.services.notifications import Kind, notify

_KINDS = (Kind.REMINDER_HALFWAY.value, Kind.TASK_OVERDUE.value)


def send_reminders(session: Session, now: datetime) -> int:
    """Reminds the owner of each open task at the halfway point and again when it
    is overdue. Each reminder is sent once per task, however often this runs, and
    a task already overdue when first seen gets only the overdue reminder.
    Returns how many notifications it wrote."""
    tasks = session.scalars(
        select(Task)
        .join(
            Membership,
            (Membership.room_id == Task.room_id)
            & (Membership.user_id == Task.responsible_id)
            & (Membership.status == MembershipStatus.ACTIVE),
        )
        .where(
            Task.type == TaskType.PENDING,
            Task.status == TaskStatus.OPEN,
            Task.due_at.is_not(None),
        )
    ).all()
    if not tasks:
        return 0

    already_sent = set(
        session.execute(
            select(Notification.task_id, Notification.kind).where(
                Notification.task_id.in_([task.id for task in tasks]),
                Notification.kind.in_(_KINDS),
            )
        ).tuples()
    )

    written = 0
    for task in tasks:
        if task.due_at <= now:
            kind = Kind.TASK_OVERDUE
        elif task.created_at + (task.due_at - task.created_at) / 2 <= now:
            kind = Kind.REMINDER_HALFWAY
        else:
            continue
        if (task.id, kind.value) in already_sent:
            continue
        notify(session, [task.responsible_id], kind, task, None, now)
        written += 1
    session.commit()
    return written
