"""The in-app notification inbox.

Task services call `notify` inside their own transaction, so a notification
exists exactly when the change it describes was committed. Web push and email
(step 20) can later read the same rows.
"""

from collections.abc import Iterable
from datetime import datetime
from enum import Enum

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.errors import NotFound
from app.models import Membership, MembershipStatus, Notification, Task


class Kind(str, Enum):
    REVIEW_REQUESTED = "review_requested"  # to the verifier: please check this
    TASK_COMPLETED = "task_completed"  # someone cleaned up your task, nothing to verify
    TASK_APPROVED = "task_approved"
    TASK_REJECTED = "task_rejected"
    TASK_CANCELLED = "task_cancelled"
    # Written by background jobs (the actor is the system):
    REMINDER_HALFWAY = "reminder_halfway"  # to the owner: half the time is gone
    TASK_OVERDUE = "task_overdue"  # to the owner: it is past due
    TASK_AUTO_APPROVED = "task_auto_approved"  # nobody reviewed it in time


def notify(
    session: Session,
    user_ids: Iterable[int | None],
    kind: Kind,
    task: Task,
    actor_id: int | None,
    now: datetime,
) -> None:
    """Adds one notification per distinct recipient. Does not commit.

    The person who caused the event is never told about their own action, and
    `None` entries (a task with no verifier, say) are skipped.
    """
    recipients = {user_id for user_id in user_ids if user_id is not None}
    recipients.discard(actor_id)
    for user_id in sorted(recipients):
        session.add(
            Notification(user_id=user_id, kind=kind.value, task_id=task.id, created_at=now)
        )


def _visible(user_id: int):
    """Notifications about a room the user has since left are hidden."""
    return (
        select(Notification, Task.room_id, Task.category)
        .outerjoin(Task, Task.id == Notification.task_id)
        .outerjoin(
            Membership,
            (Membership.room_id == Task.room_id)
            & (Membership.user_id == user_id)
            & (Membership.status == MembershipStatus.ACTIVE),
        )
        .where(
            Notification.user_id == user_id,
            (Notification.task_id.is_(None)) | (Membership.user_id.is_not(None)),
        )
    )


def list_notifications(
    session: Session,
    user_id: int,
    unread_only: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> list[tuple[Notification, int | None, object]]:
    """Unread first, then newest first. Each row is (notification, room_id, category)."""
    query = _visible(user_id)
    if unread_only:
        query = query.where(Notification.read_at.is_(None))
    query = query.order_by(
        Notification.read_at.is_not(None),  # false (unread) sorts first
        Notification.created_at.desc(),
        Notification.id.desc(),
    )
    return [tuple(row) for row in session.execute(query.limit(limit).offset(offset))]


def unread_count(session: Session, user_id: int) -> int:
    subquery = _visible(user_id).where(Notification.read_at.is_(None)).subquery()
    return session.scalar(select(func.count()).select_from(subquery)) or 0


def mark_read(session: Session, notification_id: int, user_id: int) -> Notification:
    """Idempotent: marking a read notification again keeps its first read time.
    Someone else's notification is reported as missing."""
    notification = session.get(Notification, notification_id, with_for_update=True)
    if notification is None or notification.user_id != user_id:
        raise NotFound("Notification not found")
    if notification.read_at is None:
        notification.read_at = utcnow()
        session.commit()
    return notification


def mark_all_read(session: Session, user_id: int) -> int:
    """Returns how many notifications changed."""
    result = session.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.read_at.is_(None))
        .values(read_at=utcnow())
    )
    session.commit()
    return result.rowcount


def get_context(session: Session, notification: Notification) -> tuple[int | None, object]:
    """(room_id, category) of the notification's task."""
    if notification.task_id is None:
        return None, None
    task = session.get(Task, notification.task_id)
    return task.room_id, task.category
