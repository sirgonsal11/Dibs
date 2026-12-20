"""The background jobs, run directly with a fake clock (a plain `now` argument).

Same room as test_tasks.py: Mia is a plain member and owns most tasks.
"""

from contextlib import nullcontext
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.jobs.auto_approve import auto_approve
from app.jobs.reminders import send_reminders
from app.jobs.retention import purge_expired_photos
from app.jobs.scheduler import _run, build_scheduler
from app.models import Membership, Notification, Task, TaskEvent, TaskStatus
from tests.test_notifications import inbox, kinds
from tests.test_tasks import complete, events, new_task, pending_review, photo_count, settings


def created(session, task: dict):
    return session.get(Task, task["id"]).created_at


def ids_of(session, kind: str) -> list[int]:
    return list(
        session.scalars(select(Notification.user_id).where(Notification.kind == kind))
    )


# --- reminders --------------------------------------------------------------


def test_halfway_reminder_goes_to_the_owner_once(tree, session) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)  # due in 24 hours
    start = created(session, task)

    assert send_reminders(session, start + timedelta(hours=11, minutes=59)) == 0
    assert send_reminders(session, start + timedelta(hours=12)) == 1
    assert kinds(tree.clients["Mia"]) == ["reminder_halfway"]
    # The job runs every five minutes; the same reminder is never repeated.
    assert send_reminders(session, start + timedelta(hours=12, minutes=5)) == 0
    assert send_reminders(session, start + timedelta(hours=23)) == 0
    assert len(inbox(tree.clients["Mia"])) == 1
    for name in ("Owen", "Ada", "Dee"):
        assert inbox(tree.clients[name]) == []


def test_overdue_reminder_follows_the_halfway_one(tree, session) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)
    start = created(session, task)
    send_reminders(session, start + timedelta(hours=13))

    assert send_reminders(session, start + timedelta(hours=24)) == 1
    assert send_reminders(session, start + timedelta(hours=30)) == 0
    assert sorted(kinds(tree.clients["Mia"])) == ["reminder_halfway", "task_overdue"]
    assert inbox(tree.clients["Mia"])[0][1] == task["id"]


def test_a_task_first_seen_overdue_gets_only_the_overdue_reminder(tree, session) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)
    send_reminders(session, created(session, task) + timedelta(days=3))
    assert kinds(tree.clients["Mia"]) == ["task_overdue"]


def test_the_halfway_point_follows_the_chosen_due_time(tree, session) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id, due_hours="2")
    start = created(session, task)
    assert send_reminders(session, start + timedelta(minutes=59)) == 0
    assert send_reminders(session, start + timedelta(hours=1)) == 1


@pytest.mark.parametrize("state", ["pending_review", "done", "cancelled", "log"])
def test_only_open_tasks_get_reminders(tree, session, state) -> None:
    if state == "log":
        task = new_task(tree.clients["Mia"], tree.room_id, type="log")
    else:
        task = pending_review(tree, verifier="Ada")
        if state == "done":
            tree.clients["Ada"].post(f"/tasks/{task['id']}/approve")
        if state == "cancelled":
            tree.clients["Owen"].delete(f"/tasks/{task['id']}")
    before = len(inbox(tree.clients["Mia"]))
    assert send_reminders(session, created(session, task) + timedelta(days=5)) == 0
    assert len(inbox(tree.clients["Mia"])) == before


def test_a_rejected_task_does_not_repeat_reminders(tree, session) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)
    start = created(session, task)
    send_reminders(session, start + timedelta(hours=25))
    complete(tree.clients["Mia"], task["id"], tree.ids["Ada"])
    tree.clients["Ada"].post(f"/tasks/{task['id']}/reject", json={"reason": "again"})

    assert send_reminders(session, start + timedelta(hours=26)) == 0
    assert kinds(tree.clients["Mia"]).count("task_overdue") == 1


def test_no_reminders_for_someone_who_left(tree, session) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)
    tree.clients["Mia"].delete(f"/rooms/{tree.room_id}/members/{tree.ids['Mia']}")
    assert send_reminders(session, created(session, task) + timedelta(days=2)) == 0


def test_reminders_for_many_tasks_and_people(tree, session) -> None:
    a = new_task(tree.clients["Mia"], tree.room_id)
    b = new_task(tree.clients["Dee"], tree.room_id)
    assert send_reminders(session, created(session, a) + timedelta(days=2)) == 2
    assert ids_of(session, "task_overdue").count(tree.ids["Mia"]) == 1
    assert ids_of(session, "task_overdue").count(tree.ids["Dee"]) == 1
    assert inbox(tree.clients["Dee"])[0][1] == b["id"]


# --- auto-approve -----------------------------------------------------------


def completed_at(session, task: dict):
    return session.get(Task, task["id"]).completed_at


def test_auto_approve_after_the_window(tree, session) -> None:
    task = pending_review(tree, verifier="Ada")
    done_at = completed_at(session, task)

    assert auto_approve(session, done_at + timedelta(hours=23, minutes=59)) == 0
    assert tree.clients["Mia"].get(f"/tasks/{task['id']}").json()["status"] == "pending_review"

    now = done_at + timedelta(hours=24)
    assert auto_approve(session, now) == 1
    result = tree.clients["Mia"].get(f"/tasks/{task['id']}").json()
    assert result["status"] == "done"
    assert result["resolved_at"].startswith(now.isoformat()[:19])
    # The system is the actor, shown in the timeline as null.
    assert events(tree.clients["Mia"], task["id"])[-1] == ("pending_review", "done", None)


def test_auto_approve_tells_the_owner_and_the_verifier(tree, session) -> None:
    task = pending_review(tree, verifier="Ada")
    auto_approve(session, completed_at(session, task) + timedelta(days=2))
    assert "task_auto_approved" in kinds(tree.clients["Mia"])
    assert sorted(kinds(tree.clients["Ada"])) == ["review_requested", "task_auto_approved"]
    assert inbox(tree.clients["Dee"]) == []


def test_auto_approve_in_the_helper_flow(tree, session) -> None:
    task = pending_review(tree, helper="Dee")
    auto_approve(session, completed_at(session, task) + timedelta(days=2))
    assert kinds(tree.clients["Dee"]) == ["task_auto_approved"]
    assert sorted(kinds(tree.clients["Mia"])) == ["review_requested", "task_auto_approved"]


def test_auto_approve_uses_each_rooms_window(tree, session) -> None:
    settings(session, tree.room_id).auto_approve_hours = 2
    session.flush()
    task = pending_review(tree, verifier="Ada")
    done_at = completed_at(session, task)
    assert auto_approve(session, done_at + timedelta(hours=1, minutes=59)) == 0
    assert auto_approve(session, done_at + timedelta(hours=2)) == 1


def test_auto_approve_runs_once_and_late_manual_approval_conflicts(tree, session) -> None:
    task = pending_review(tree, verifier="Ada")
    now = completed_at(session, task) + timedelta(days=2)
    assert auto_approve(session, now) == 1
    assert auto_approve(session, now + timedelta(minutes=5)) == 0
    assert tree.clients["Ada"].post(f"/tasks/{task['id']}/approve").status_code == 409
    assert kinds(tree.clients["Mia"]).count("task_auto_approved") == 1
    assert session.scalars(
        select(TaskEvent).where(TaskEvent.task_id == task["id"], TaskEvent.actor_id.is_(None))
    ).one().to_status == TaskStatus.DONE


def test_auto_approve_leaves_other_tasks_alone(tree, session) -> None:
    open_task = new_task(tree.clients["Mia"], tree.room_id)
    log = new_task(tree.clients["Mia"], tree.room_id, type="log")
    waiting = pending_review(tree, verifier="Ada")
    assert auto_approve(session, completed_at(session, waiting) + timedelta(days=9)) == 1
    for task, status in ((open_task, "open"), (log, "done")):
        assert tree.clients["Mia"].get(f"/tasks/{task['id']}").json()["status"] == status


# --- retention --------------------------------------------------------------


def finished_task(tree, session) -> dict:
    """Mia's task, cleaned by Mia and approved by Ada: two photos, resolved now."""
    task = pending_review(tree, verifier="Ada")
    assert tree.clients["Ada"].post(f"/tasks/{task['id']}/approve").status_code == 200
    return task


def resolved_at(session, task: dict):
    return session.get(Task, task["id"]).resolved_at


def test_photos_are_deleted_after_the_retention_days(tree, session, storage) -> None:
    task = finished_task(tree, session)
    assert photo_count(storage) == 2
    resolved = resolved_at(session, task)

    assert purge_expired_photos(session, storage, resolved + timedelta(days=7) - timedelta(minutes=1)) == 0
    assert photo_count(storage) == 2

    assert purge_expired_photos(session, storage, resolved + timedelta(days=7)) == 2
    assert photo_count(storage) == 0
    assert purge_expired_photos(session, storage, resolved + timedelta(days=8)) == 0


def test_the_task_record_stays_but_loses_its_photos(tree, session, storage) -> None:
    task = finished_task(tree, session)
    purge_expired_photos(session, storage, resolved_at(session, task) + timedelta(days=30))

    mia = tree.clients["Mia"]
    shown = mia.get(f"/tasks/{task['id']}").json()
    assert shown["status"] == "done"
    assert shown["has_before_photo"] is False
    assert shown["has_after_photo"] is False
    assert mia.get(f"/tasks/{task['id']}/photo/before").status_code == 404
    assert mia.get(f"/tasks/{task['id']}/photo/after").status_code == 404
    assert len(events(mia, task["id"])) == 3  # the history is kept
    # So stats stay accurate.
    me = next(r for r in mia.get(f"/rooms/{tree.room_id}/stats").json() if r["user_id"] == tree.ids["Mia"])
    assert me["posted"] == 1 and me["did_myself"] == 1


def test_cancelled_and_log_tasks_lose_photos_too(tree, session, storage) -> None:
    cancelled = new_task(tree.clients["Mia"], tree.room_id)
    tree.clients["Mia"].delete(f"/tasks/{cancelled['id']}")
    log = new_task(tree.clients["Mia"], tree.room_id, type="log")
    assert photo_count(storage) == 2

    now = resolved_at(session, cancelled) + timedelta(days=8)
    assert purge_expired_photos(session, storage, now) == 2
    assert photo_count(storage) == 0
    assert tree.clients["Mia"].get(f"/tasks/{log['id']}").json()["has_before_photo"] is False


def test_unfinished_tasks_keep_their_photos(tree, session, storage) -> None:
    new_task(tree.clients["Mia"], tree.room_id)  # open
    waiting = pending_review(tree, verifier="Ada")  # pending_review
    assert purge_expired_photos(session, storage, completed_at(session, waiting) + timedelta(days=60)) == 0
    assert photo_count(storage) == 3


def test_each_room_has_its_own_retention_days(tree, session, storage) -> None:
    settings(session, tree.room_id).retention_days = 30
    session.flush()
    task = finished_task(tree, session)
    resolved = resolved_at(session, task)
    assert purge_expired_photos(session, storage, resolved + timedelta(days=29)) == 0
    assert purge_expired_photos(session, storage, resolved + timedelta(days=30)) == 2


def test_a_file_that_cannot_be_deleted_does_not_stop_the_rest(tree, session, storage) -> None:
    first = finished_task(tree, session)
    second = finished_task(tree, session)
    real_delete = storage.delete
    failures = []

    def flaky(key: str) -> None:
        if not failures:
            failures.append(key)
            raise PermissionError("locked")
        real_delete(key)

    storage.delete = flaky
    now = resolved_at(session, second) + timedelta(days=9)
    assert purge_expired_photos(session, storage, now) == 3  # 4 files, 1 failed
    assert photo_count(storage) == 1  # the orphan, not served by any task
    for task in (first, second):
        assert tree.clients["Mia"].get(f"/tasks/{task['id']}").json()["has_before_photo"] is False


# --- scheduling -------------------------------------------------------------


def test_the_scheduler_registers_the_three_jobs(storage) -> None:
    scheduler = build_scheduler(storage)
    scheduler.start(paused=True)
    try:
        jobs = {job.id: job for job in scheduler.get_jobs()}
        assert set(jobs) == {"reminders", "auto_approve", "retention"}
        assert jobs["reminders"].trigger.interval == timedelta(minutes=5)
        assert jobs["auto_approve"].trigger.interval == timedelta(minutes=5)
        assert str(jobs["retention"].trigger) == "cron[hour='3', minute='0']"
    finally:
        scheduler.shutdown(wait=False)


def test_a_failing_job_is_logged_and_does_not_raise(session, caplog) -> None:
    def broken(_session):
        raise RuntimeError("boom")

    _run("broken", broken, lambda: nullcontext(session))
    assert "Job broken failed" in caplog.text


def test_a_job_run_gets_a_session_from_the_factory(session) -> None:
    seen = []
    _run("probe", lambda s: seen.append(s) or "ok", lambda: nullcontext(session))
    assert seen == [session]


def test_tests_do_not_start_the_scheduler(client) -> None:
    from app.config import get_settings

    assert get_settings().scheduler_enabled is False
