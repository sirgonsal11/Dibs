"""Tasks and their life cycle.

Every status change goes through `_transition`, which checks the move is
allowed and writes the audit row. Endpoints call the functions here and never
set `status` themselves.

    open --complete--> pending_review --approve--> done
      |                     |   `--reject--> open
      |                     `--cancel (admin)--> cancelled
      |--complete, no verification needed--> done
      `--cancel--> cancelled          done --cancel (log entry, 10 min)--> cancelled
"""

import logging
from datetime import datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.errors import Conflict, Forbidden, Invalid, NotFound
from app.models import (
    Membership,
    MembershipStatus,
    Role,
    RoomSettings,
    Task,
    TaskCategory,
    TaskEvent,
    TaskStatus,
    TaskType,
)
from app.services import permissions, photos
from app.services.notifications import Kind, notify
from app.storage import Storage

logger = logging.getLogger(__name__)

CANCEL_WINDOW = timedelta(minutes=10)
MIN_DUE_HOURS, MAX_DUE_HOURS = 1, 72

_ALLOWED_TRANSITIONS = {
    TaskStatus.OPEN: {TaskStatus.PENDING_REVIEW, TaskStatus.DONE, TaskStatus.CANCELLED},
    TaskStatus.PENDING_REVIEW: {TaskStatus.DONE, TaskStatus.OPEN, TaskStatus.CANCELLED},
    # Only a log entry the poster undoes straight away; see cancel_task.
    TaskStatus.DONE: {TaskStatus.CANCELLED},
    TaskStatus.CANCELLED: set(),
}


def is_overdue(task: Task, now: datetime) -> bool:
    return task.status == TaskStatus.OPEN and task.due_at is not None and task.due_at < now


def _record_event(
    session: Session,
    task: Task,
    from_status: TaskStatus | None,
    to_status: TaskStatus,
    actor_id: int | None,
    now: datetime,
) -> None:
    session.add(
        TaskEvent(
            task_id=task.id,
            actor_id=actor_id,
            from_status=from_status,
            to_status=to_status,
            at=now,
        )
    )


def _transition(
    session: Session,
    task: Task,
    to_status: TaskStatus,
    actor_id: int | None,
    now: datetime,
) -> None:
    """The one place a task's status changes. `actor_id` None means a background job."""
    if to_status not in _ALLOWED_TRANSITIONS[task.status]:
        raise Conflict(f"A {task.status.value} task cannot become {to_status.value}")
    _record_event(session, task, task.status, to_status, actor_id, now)
    task.status = to_status


def _load(
    session: Session, task_id: int, user_id: int, lock: bool = False
) -> tuple[Task, Membership]:
    """The task and the caller's membership. Outsiders get 404, as for rooms."""
    task = session.get(Task, task_id, with_for_update=lock)
    if task is None:
        raise NotFound("Task not found")
    membership = permissions.require_member(session, task.room_id, user_id)
    return task, membership


def _discard(storage: Storage, key: str | None) -> None:
    """Deletes a photo file, never failing the request over it."""
    if key is None:
        return
    try:
        storage.delete(key)
    except OSError:
        logger.warning("Could not delete photo %s", key, exc_info=True)


def _is_admin(membership: Membership) -> bool:
    return membership.role in (Role.OWNER, Role.ADMIN)


# --- creating ---------------------------------------------------------------


def create_task(
    session: Session,
    storage: Storage,
    room_id: int,
    user_id: int,
    photo: bytes,
    category: TaskCategory,
    task_type: TaskType,
    note: str,
    due_hours: int | None,
) -> Task:
    permissions.require_member(session, room_id, user_id)
    if due_hours is not None and not MIN_DUE_HOURS <= due_hours <= MAX_DUE_HOURS:
        raise Invalid(f"Due hours must be between {MIN_DUE_HOURS} and {MAX_DUE_HOURS}")

    settings = session.get(RoomSettings, room_id)
    now = utcnow()
    key = photos.store_photo(storage, photo)

    task = Task(
        room_id=room_id,
        type=task_type,
        category=category,
        note=note.strip(),
        reporter_id=user_id,
        responsible_id=user_id,
        before_photo=key,
        created_at=now,
    )
    if task_type == TaskType.PENDING:
        task.status = TaskStatus.OPEN
        task.due_at = now + timedelta(hours=due_hours or settings.due_hours)
    else:
        # A log entry records a chore that is already done: no verification.
        task.status = TaskStatus.DONE
        task.completed_by = user_id
        task.completed_at = task.resolved_at = now

    try:
        session.add(task)
        session.flush()
        _record_event(session, task, None, task.status, user_id, now)
        session.commit()
    except Exception:
        session.rollback()
        _discard(storage, key)
        raise
    session.refresh(task)
    return task


# --- completing, approving, rejecting ---------------------------------------


def _check_verifier(session: Session, task: Task, verifier_id: int) -> None:
    membership = session.get(Membership, (task.room_id, verifier_id))
    if (
        verifier_id == task.responsible_id
        or membership is None
        or membership.status != MembershipStatus.ACTIVE
    ):
        raise Invalid("The verifier must be another active member of the room")


def complete_task(
    session: Session,
    storage: Storage,
    task_id: int,
    user_id: int,
    photo: bytes,
    verifier_id: int | None,
) -> Task:
    """Self-clean: the owner finishes it and names a verifier.
    Helper: anyone else finishes it and the owner verifies."""
    task, _ = _load(session, task_id, user_id, lock=True)
    if task.type != TaskType.PENDING:
        raise Conflict("Log entries are already done")
    if task.status != TaskStatus.OPEN:
        raise Conflict("Only an open task can be completed")

    settings = session.get(RoomSettings, task.room_id)
    verifier: int | None = None
    if settings.require_verification:
        if user_id == task.responsible_id:
            if verifier_id is None:
                raise Invalid("Choose who will verify this")
            _check_verifier(session, task, verifier_id)
            verifier = verifier_id
        else:
            if verifier_id not in (None, task.responsible_id):
                raise Invalid("When someone helps, the owner verifies")
            verifier = task.responsible_id

    now = utcnow()
    key = photos.store_photo(storage, photo)
    try:
        task.after_photo = key
        task.completed_by = user_id
        task.completed_at = now
        task.verifier_id = verifier
        task.reject_reason = None
        if verifier is None:
            task.resolved_at = now
            _transition(session, task, TaskStatus.DONE, user_id, now)
            notify(session, [task.responsible_id], Kind.TASK_COMPLETED, task, user_id, now)
        else:
            _transition(session, task, TaskStatus.PENDING_REVIEW, user_id, now)
            notify(session, [verifier], Kind.REVIEW_REQUESTED, task, user_id, now)
        session.commit()
    except Exception:
        session.rollback()
        _discard(storage, key)
        raise
    return task


def _involved(task: Task) -> list[int | None]:
    """Everyone with a stake in the task: whose it is, who cleaned it, who checks it."""
    return [task.responsible_id, task.completed_by, task.verifier_id]


def _require_can_decide(task: Task, membership: Membership) -> None:
    """The verifier decides. An admin may step in, but never on their own work."""
    if membership.user_id == task.verifier_id:
        return
    if _is_admin(membership) and membership.user_id != task.completed_by:
        return
    raise Forbidden("Only the verifier can decide this")


def approve_task(session: Session, task_id: int, user_id: int) -> Task:
    task, membership = _load(session, task_id, user_id, lock=True)
    _require_can_decide(task, membership)
    if task.status != TaskStatus.PENDING_REVIEW:
        raise Conflict("Only a task waiting for review can be approved")

    now = utcnow()
    task.resolved_at = now
    _transition(session, task, TaskStatus.DONE, user_id, now)
    notify(session, _involved(task), Kind.TASK_APPROVED, task, user_id, now)
    session.commit()
    return task


def reject_task(
    session: Session, storage: Storage, task_id: int, user_id: int, reason: str
) -> Task:
    task, membership = _load(session, task_id, user_id, lock=True)
    _require_can_decide(task, membership)
    if task.status != TaskStatus.PENDING_REVIEW:
        raise Conflict("Only a task waiting for review can be rejected")

    old_photo = task.after_photo
    involved = _involved(task)  # before the completer and verifier are cleared
    task.completed_by = None
    task.verifier_id = None
    task.after_photo = None
    task.completed_at = None
    task.reject_reason = reason
    now = utcnow()
    _transition(session, task, TaskStatus.OPEN, user_id, now)
    notify(session, involved, Kind.TASK_REJECTED, task, user_id, now)
    session.commit()
    # The event log keeps the history, not the discarded photo.
    _discard(storage, old_photo)
    return task


def auto_approve_task(session: Session, task: Task, now: datetime) -> None:
    """For the auto-approve job: the verifier took too long, so the system approves.
    Does not commit; the job commits its whole batch."""
    task.resolved_at = now
    _transition(session, task, TaskStatus.DONE, None, now)
    notify(session, _involved(task), Kind.TASK_AUTO_APPROVED, task, None, now)


# --- cancelling -------------------------------------------------------------


def cancel_task(session: Session, task_id: int, user_id: int) -> Task:
    """Poster: within 10 minutes of posting, for an open task or a log entry.
    Admins: any task that is not done."""
    task, membership = _load(session, task_id, user_id, lock=True)
    now = utcnow()

    if task.status == TaskStatus.CANCELLED:
        raise Conflict("This task is already cancelled")

    poster_may = (
        user_id == task.reporter_id
        and now - task.created_at <= CANCEL_WINDOW
        and (
            task.status == TaskStatus.OPEN
            or (task.type == TaskType.LOG and task.status == TaskStatus.DONE)
        )
    )
    admin_may = _is_admin(membership) and task.status != TaskStatus.DONE
    if not (poster_may or admin_may):
        if task.status == TaskStatus.DONE:
            raise Conflict("A finished task cannot be cancelled")
        raise Forbidden("You cannot cancel this task")

    task.resolved_at = now
    _transition(session, task, TaskStatus.CANCELLED, user_id, now)
    notify(session, _involved(task), Kind.TASK_CANCELLED, task, user_id, now)
    session.commit()
    return task


# --- reading ----------------------------------------------------------------


def get_task(session: Session, task_id: int, user_id: int) -> Task:
    return _load(session, task_id, user_id)[0]


def list_events(session: Session, task_id: int, user_id: int) -> list[TaskEvent]:
    task = get_task(session, task_id, user_id)
    return list(
        session.scalars(
            select(TaskEvent)
            .where(TaskEvent.task_id == task.id)
            .order_by(TaskEvent.at, TaskEvent.id)
        )
    )


def list_tasks(
    session: Session,
    room_id: int,
    user_id: int,
    status: TaskStatus | None = None,
    mine: bool = False,
    category: TaskCategory | None = None,
    finished_within_days: int | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Task]:
    """Newest first. `mine` means tasks I own, did or am asked to verify.
    `finished_within_days` trims only finished tasks; unfinished ones always stay."""
    permissions.require_member(session, room_id, user_id)
    query = select(Task).where(Task.room_id == room_id)
    if status is not None:
        query = query.where(Task.status == status)
    if category is not None:
        query = query.where(Task.category == category)
    if mine:
        query = query.where(
            or_(
                Task.responsible_id == user_id,
                Task.completed_by == user_id,
                Task.verifier_id == user_id,
            )
        )
    if finished_within_days is not None:
        cutoff = utcnow() - timedelta(days=finished_within_days)
        query = query.where(
            or_(
                Task.status.in_([TaskStatus.OPEN, TaskStatus.PENDING_REVIEW]),
                Task.resolved_at >= cutoff,
            )
        )
    query = query.order_by(Task.created_at.desc(), Task.id.desc())
    return list(session.scalars(query.limit(limit).offset(offset)))
