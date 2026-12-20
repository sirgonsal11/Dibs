"""The task life cycle, using the room built in tests/helpers.py.

Mia is a plain member and owns most tasks here. Ada, Bo and Dee are admins,
Owen is the owner, and Ned is waiting for approval.
"""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.errors import Conflict
from app.models import RoomSettings, Task, TaskCategory, TaskEvent, TaskStatus
from app.services import tasks as task_service
from app.services.photos import MAX_BYTES
from tests.helpers import make_task, photo_file


def when(text: str) -> datetime:
    return datetime.fromisoformat(text)


def hours_from_now(text: str) -> float:
    return (when(text) - datetime.now(timezone.utc)).total_seconds() / 3600


def create(client, room_id: int, files=None, **data):
    data = {"category": "dishes", **data}
    files = {"photo": photo_file()} if files is None else files
    return client.post(f"/rooms/{room_id}/tasks", data=data, files=files)


def new_task(client, room_id: int, **data) -> dict:
    response = create(client, room_id, **data)
    assert response.status_code == 201, response.text
    return response.json()


def complete(client, task_id: int, verifier_id: int | None = None, files=None):
    data = {} if verifier_id is None else {"verifier_id": str(verifier_id)}
    files = {"photo": photo_file()} if files is None else files
    return client.post(f"/tasks/{task_id}/complete", data=data, files=files)


def pending_review(tree, verifier: str = "Ada", helper: str | None = None) -> dict:
    """Mia's task, completed and waiting for review."""
    task = new_task(tree.clients["Mia"], tree.room_id)
    if helper is None:
        response = complete(tree.clients["Mia"], task["id"], tree.ids[verifier])
    else:
        response = complete(tree.clients[helper], task["id"])
    assert response.status_code == 200, response.text
    return response.json()


def events(client, task_id: int) -> list[tuple]:
    response = client.get(f"/tasks/{task_id}/events")
    assert response.status_code == 200
    return [(e["from_status"], e["to_status"], e["actor_id"]) for e in response.json()]


def photo_count(storage) -> int:
    return len(list(storage.root.glob("*.jpg")))


def make_old(session: Session, task_id: int, minutes: int) -> None:
    session.execute(
        update(Task)
        .where(Task.id == task_id)
        .values(created_at=utcnow() - timedelta(minutes=minutes))
    )


def settings(session: Session, room_id: int) -> RoomSettings:
    return session.get(RoomSettings, room_id)


# --- creating ---------------------------------------------------------------


def test_create_pending_task(tree, storage) -> None:
    mia = tree.clients["Mia"]

    task = new_task(mia, tree.room_id, note="  sink is full  ")

    assert task["status"] == "open"
    assert task["type"] == "pending"
    assert task["note"] == "sink is full"
    assert task["reporter_id"] == task["responsible_id"] == tree.ids["Mia"]
    assert task["has_before_photo"] is True
    assert task["has_after_photo"] is False
    assert task["overdue"] is False
    assert task["verifier_id"] is None
    assert 23.9 < hours_from_now(task["due_at"]) < 24.1
    assert photo_count(storage) == 1
    assert mia.get(f"/tasks/{task['id']}/photo/before").status_code == 200
    assert events(mia, task["id"]) == [(None, "open", tree.ids["Mia"])]


def test_due_time_follows_the_room_setting(tree, session) -> None:
    settings(session, tree.room_id).due_hours = 12

    task = new_task(tree.clients["Mia"], tree.room_id)

    assert 11.9 < hours_from_now(task["due_at"]) < 12.1


@pytest.mark.parametrize("hours", [1, 72])
def test_poster_can_choose_1_to_72_hours(tree, hours: int) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id, due_hours=hours)

    assert hours - 0.1 < hours_from_now(task["due_at"]) < hours + 0.1


@pytest.mark.parametrize("hours", ["0", "73", "-5", "abc"])
def test_due_hours_outside_the_range_are_rejected(tree, storage, hours: str) -> None:
    response = create(tree.clients["Mia"], tree.room_id, due_hours=hours)

    assert response.status_code == 422
    assert photo_count(storage) == 0


def test_log_entry_is_done_immediately(tree) -> None:
    mia = tree.clients["Mia"]

    task = new_task(mia, tree.room_id, type="log", category="trash")

    assert task["status"] == "done"
    assert task["due_at"] is None
    assert task["completed_by"] == tree.ids["Mia"]
    assert task["resolved_at"] is not None
    assert task["overdue"] is False
    assert events(mia, task["id"]) == [(None, "done", tree.ids["Mia"])]


def test_a_photo_is_required(tree) -> None:
    response = tree.clients["Mia"].post(
        f"/rooms/{tree.room_id}/tasks", data={"category": "dishes"}
    )

    assert response.status_code == 422


def test_an_unreadable_photo_is_rejected_and_nothing_is_stored(tree, storage) -> None:
    files = {"photo": ("notes.txt", b"not an image", "text/plain")}

    response = create(tree.clients["Mia"], tree.room_id, files=files)

    assert response.status_code == 422
    assert photo_count(storage) == 0


def test_an_oversized_photo_is_rejected(tree, storage) -> None:
    files = {"photo": ("big.jpg", b"x" * (MAX_BYTES + 1), "image/jpeg")}

    response = create(tree.clients["Mia"], tree.room_id, files=files)

    assert response.status_code == 422
    assert photo_count(storage) == 0


@pytest.mark.parametrize(
    "data",
    [{"category": "garden"}, {"type": "weird"}, {"note": "x" * 501}],
    ids=["category", "type", "note"],
)
def test_invalid_fields_are_rejected(tree, data: dict) -> None:
    response = create(tree.clients["Mia"], tree.room_id, **data)

    assert response.status_code == 422


def test_outsiders_cannot_create_tasks(tree, make_client, client) -> None:
    zed = make_client("Zed")

    assert create(zed, tree.room_id).status_code == 404
    assert create(tree.clients["Ned"], tree.room_id).status_code == 404
    assert create(client, tree.room_id).status_code == 401


# --- completing: the owner cleans it ----------------------------------------


def test_owner_completes_and_picks_a_verifier(tree, storage) -> None:
    mia = tree.clients["Mia"]
    task = new_task(mia, tree.room_id)

    response = complete(mia, task["id"], tree.ids["Ada"])

    assert response.status_code == 200
    done = response.json()
    assert done["status"] == "pending_review"
    assert done["completed_by"] == tree.ids["Mia"]
    assert done["verifier_id"] == tree.ids["Ada"]
    assert done["has_after_photo"] is True
    assert photo_count(storage) == 2
    assert mia.get(f"/tasks/{task['id']}/photo/after").status_code == 200
    assert events(mia, task["id"])[-1] == ("open", "pending_review", tree.ids["Mia"])


@pytest.mark.parametrize("verifier", ["Ada", "Bo", "Owen", "Dee"])
def test_the_verifier_can_be_any_other_active_member(tree, verifier: str) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)

    response = complete(tree.clients["Mia"], task["id"], tree.ids[verifier])

    assert response.status_code == 200


def test_a_plain_member_can_verify_too(tree) -> None:
    # Dee posts; Mia, a plain member, verifies.
    task = new_task(tree.clients["Dee"], tree.room_id)

    response = complete(tree.clients["Dee"], task["id"], tree.ids["Mia"])

    assert response.status_code == 200


def test_the_owner_must_name_a_verifier(tree, storage) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)

    response = complete(tree.clients["Mia"], task["id"])

    assert response.status_code == 422
    assert photo_count(storage) == 1


@pytest.mark.parametrize("verifier", ["Mia", "Ned"])
def test_the_verifier_must_be_another_active_member(tree, verifier: str) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)

    response = complete(tree.clients["Mia"], task["id"], tree.ids[verifier])

    assert response.status_code == 422


def test_a_stranger_cannot_be_the_verifier(tree, make_client) -> None:
    zed = make_client("Zed")
    task = new_task(tree.clients["Mia"], tree.room_id)

    response = complete(tree.clients["Mia"], task["id"], zed.user["id"])

    assert response.status_code == 422


def test_an_after_photo_is_required(tree) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)

    response = tree.clients["Mia"].post(
        f"/tasks/{task['id']}/complete", data={"verifier_id": str(tree.ids["Ada"])}
    )

    assert response.status_code == 422


def test_a_bad_after_photo_changes_nothing(tree, storage) -> None:
    mia = tree.clients["Mia"]
    task = new_task(mia, tree.room_id)

    response = complete(
        mia, task["id"], tree.ids["Ada"], files={"photo": ("x.txt", b"nope", "text/plain")}
    )

    assert response.status_code == 422
    assert mia.get(f"/tasks/{task['id']}").json()["status"] == "open"
    assert photo_count(storage) == 1


def test_without_verification_completing_finishes_the_task(tree, session) -> None:
    settings(session, tree.room_id).require_verification = False
    mia = tree.clients["Mia"]
    task = new_task(mia, tree.room_id)

    response = complete(mia, task["id"])

    assert response.status_code == 200
    done = response.json()
    assert done["status"] == "done"
    assert done["verifier_id"] is None
    assert done["resolved_at"] is not None
    assert events(mia, task["id"])[-1] == ("open", "done", tree.ids["Mia"])


# --- completing: someone helps ----------------------------------------------


def test_a_helper_completes_and_the_owner_verifies(tree) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)

    response = complete(tree.clients["Bo"], task["id"])

    assert response.status_code == 200
    done = response.json()
    assert done["status"] == "pending_review"
    assert done["completed_by"] == tree.ids["Bo"]
    assert done["verifier_id"] == tree.ids["Mia"]


def test_a_helper_may_name_the_owner_but_nobody_else(tree) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)

    assert complete(tree.clients["Bo"], task["id"], tree.ids["Ada"]).status_code == 422
    assert complete(tree.clients["Bo"], task["id"], tree.ids["Mia"]).status_code == 200


def test_outsiders_cannot_complete(tree, make_client) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)

    assert complete(make_client("Zed"), task["id"]).status_code == 404
    assert complete(tree.clients["Ned"], task["id"]).status_code == 404
    assert complete(tree.clients["Mia"], 999999, tree.ids["Ada"]).status_code == 404


@pytest.mark.parametrize("state", ["pending_review", "done", "cancelled"])
def test_only_an_open_task_can_be_completed(tree, state: str) -> None:
    task = pending_review(tree)
    if state == "done":
        tree.clients["Ada"].post(f"/tasks/{task['id']}/approve")
    elif state == "cancelled":
        tree.clients["Ada"].delete(f"/tasks/{task['id']}")

    response = complete(tree.clients["Bo"], task["id"])

    assert response.status_code == 409


def test_a_log_entry_cannot_be_completed(tree) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id, type="log")

    assert complete(tree.clients["Bo"], task["id"]).status_code == 409


# --- approving --------------------------------------------------------------


def test_the_verifier_approves(tree) -> None:
    task = pending_review(tree, verifier="Ada")

    response = tree.clients["Ada"].post(f"/tasks/{task['id']}/approve")

    assert response.status_code == 200
    assert response.json()["status"] == "done"
    assert response.json()["resolved_at"] is not None
    assert events(tree.clients["Ada"], task["id"])[-1] == (
        "pending_review",
        "done",
        tree.ids["Ada"],
    )


def test_the_owner_verifies_when_a_helper_cleaned(tree) -> None:
    task = pending_review(tree, helper="Bo")

    assert tree.clients["Mia"].post(f"/tasks/{task['id']}/approve").status_code == 200


def test_only_the_verifier_or_an_admin_can_approve(tree) -> None:
    task = pending_review(tree, verifier="Ada")

    assert tree.clients["Mia"].post(f"/tasks/{task['id']}/approve").status_code == 403
    assert tree.clients["Ned"].post(f"/tasks/{task['id']}/approve").status_code == 404


def test_a_helper_cannot_approve_their_own_work(tree) -> None:
    task = pending_review(tree, helper="Bo")

    # Bo is an admin, but not allowed to override on work they did themselves.
    assert tree.clients["Bo"].post(f"/tasks/{task['id']}/approve").status_code == 403


def test_an_admin_can_step_in_for_the_verifier(tree) -> None:
    task = pending_review(tree, verifier="Ada")

    assert tree.clients["Dee"].post(f"/tasks/{task['id']}/approve").status_code == 200


def test_an_admin_can_step_in_when_the_verifier_has_left(tree) -> None:
    task = pending_review(tree, verifier="Ada")
    tree.clients["Owen"].delete(f"/rooms/{tree.room_id}/members/{tree.ids['Ada']}")

    assert tree.clients["Ada"].post(f"/tasks/{task['id']}/approve").status_code == 404
    assert tree.clients["Dee"].post(f"/tasks/{task['id']}/approve").status_code == 200


def test_approving_needs_a_task_waiting_for_review(tree) -> None:
    mia = tree.clients["Mia"]
    open_task = new_task(mia, tree.room_id)
    task = pending_review(tree)
    tree.clients["Ada"].post(f"/tasks/{task['id']}/approve")

    assert tree.clients["Dee"].post(f"/tasks/{open_task['id']}/approve").status_code == 409
    assert tree.clients["Ada"].post(f"/tasks/{task['id']}/approve").status_code == 409
    assert mia.post(f"/tasks/{open_task['id']}/approve").status_code == 403
    assert tree.clients["Ada"].post("/tasks/999999/approve").status_code == 404


# --- rejecting --------------------------------------------------------------


def test_reject_reopens_the_task_and_clears_the_completion(tree, storage) -> None:
    task = pending_review(tree, verifier="Ada")
    assert photo_count(storage) == 2

    response = tree.clients["Ada"].post(
        f"/tasks/{task['id']}/reject", json={"reason": "  still greasy  "}
    )

    assert response.status_code == 200
    reopened = response.json()
    assert reopened["status"] == "open"
    assert reopened["reject_reason"] == "still greasy"
    assert reopened["completed_by"] is None
    assert reopened["verifier_id"] is None
    assert reopened["completed_at"] is None
    assert reopened["has_after_photo"] is False
    assert reopened["has_before_photo"] is True
    assert photo_count(storage) == 1
    assert tree.clients["Mia"].get(f"/tasks/{task['id']}/photo/after").status_code == 404
    assert events(tree.clients["Ada"], task["id"])[-1] == (
        "pending_review",
        "open",
        tree.ids["Ada"],
    )


def test_after_a_rejection_the_task_can_be_completed_again(tree) -> None:
    task = pending_review(tree, verifier="Ada")
    tree.clients["Ada"].post(f"/tasks/{task['id']}/reject", json={"reason": "no"})

    again = complete(tree.clients["Mia"], task["id"], tree.ids["Bo"])

    assert again.status_code == 200
    assert again.json()["status"] == "pending_review"
    assert again.json()["verifier_id"] == tree.ids["Bo"]
    assert again.json()["reject_reason"] is None
    assert tree.clients["Bo"].post(f"/tasks/{task['id']}/approve").status_code == 200


@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}, {"reason": "x" * 501}])
def test_a_reason_is_required(tree, body: dict) -> None:
    task = pending_review(tree)

    response = tree.clients["Ada"].post(f"/tasks/{task['id']}/reject", json=body)

    assert response.status_code == 422


def test_only_the_verifier_or_an_admin_can_reject(tree) -> None:
    task = pending_review(tree, verifier="Ada")

    assert tree.clients["Mia"].post(f"/tasks/{task['id']}/reject", json={"reason": "x"}).status_code == 403
    assert tree.clients["Ned"].post(f"/tasks/{task['id']}/reject", json={"reason": "x"}).status_code == 404
    assert tree.clients["Dee"].post(f"/tasks/{task['id']}/reject", json={"reason": "x"}).status_code == 200


def test_rejecting_needs_a_task_waiting_for_review(tree) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)

    response = tree.clients["Dee"].post(f"/tasks/{task['id']}/reject", json={"reason": "x"})

    assert response.status_code == 409


# --- cancelling -------------------------------------------------------------


def test_the_poster_can_cancel_soon_after_posting(tree) -> None:
    mia = tree.clients["Mia"]
    task = new_task(mia, tree.room_id)

    response = mia.delete(f"/tasks/{task['id']}")

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["resolved_at"] is not None
    assert events(mia, task["id"])[-1] == ("open", "cancelled", tree.ids["Mia"])
    # It is cancelled, not erased.
    assert mia.get(f"/tasks/{task['id']}").status_code == 200


def test_the_poster_cannot_cancel_after_10_minutes(tree, session) -> None:
    mia = tree.clients["Mia"]
    task = new_task(mia, tree.room_id)
    make_old(session, task["id"], 11)

    assert mia.delete(f"/tasks/{task['id']}").status_code == 403


def test_the_window_is_10_minutes(tree, session) -> None:
    mia = tree.clients["Mia"]
    task = new_task(mia, tree.room_id)
    make_old(session, task["id"], 9)

    assert mia.delete(f"/tasks/{task['id']}").status_code == 200


def test_the_poster_cannot_cancel_a_task_in_review(tree) -> None:
    task = pending_review(tree)

    assert tree.clients["Mia"].delete(f"/tasks/{task['id']}").status_code == 403


def test_other_members_cannot_cancel(tree) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)
    dees = new_task(tree.clients["Dee"], tree.room_id)

    assert tree.clients["Ned"].delete(f"/tasks/{task['id']}").status_code == 404
    assert tree.clients["Mia"].delete(f"/tasks/{dees['id']}").status_code == 403


@pytest.mark.parametrize("stage", ["open", "pending_review"])
def test_an_admin_can_cancel_any_unfinished_task(tree, session, stage: str) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id) if stage == "open" else pending_review(tree)
    make_old(session, task["id"], 60)

    response = tree.clients["Dee"].delete(f"/tasks/{task['id']}")

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


def test_a_finished_task_cannot_be_cancelled(tree) -> None:
    task = pending_review(tree)
    tree.clients["Ada"].post(f"/tasks/{task['id']}/approve")

    assert tree.clients["Dee"].delete(f"/tasks/{task['id']}").status_code == 409
    assert tree.clients["Mia"].delete(f"/tasks/{task['id']}").status_code == 409


def test_a_cancelled_task_cannot_be_cancelled_again(tree) -> None:
    mia = tree.clients["Mia"]
    task = new_task(mia, tree.room_id)
    mia.delete(f"/tasks/{task['id']}")

    assert mia.delete(f"/tasks/{task['id']}").status_code == 409
    assert tree.clients["Dee"].delete(f"/tasks/{task['id']}").status_code == 409


def test_a_cancelled_task_cannot_be_completed_or_approved(tree) -> None:
    mia = tree.clients["Mia"]
    task = new_task(mia, tree.room_id)
    mia.delete(f"/tasks/{task['id']}")

    assert complete(tree.clients["Bo"], task["id"]).status_code == 409
    assert tree.clients["Dee"].post(f"/tasks/{task['id']}/approve").status_code == 409


def test_a_log_entry_can_be_undone_by_its_poster_within_10_minutes(tree, session) -> None:
    mia = tree.clients["Mia"]
    entry = new_task(mia, tree.room_id, type="log")

    assert tree.clients["Dee"].delete(f"/tasks/{entry['id']}").status_code == 409
    assert mia.delete(f"/tasks/{entry['id']}").json()["status"] == "cancelled"

    old = new_task(mia, tree.room_id, type="log")
    make_old(session, old["id"], 11)
    assert mia.delete(f"/tasks/{old['id']}").status_code == 409


def test_cancelling_requires_membership(tree, make_client) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)

    assert make_client("Zed").delete(f"/tasks/{task['id']}").status_code == 404
    assert tree.clients["Mia"].delete("/tasks/999999").status_code == 404


# --- every transition, allowed or not ---------------------------------------

ALLOWED = {
    (TaskStatus.OPEN, TaskStatus.PENDING_REVIEW),
    (TaskStatus.OPEN, TaskStatus.DONE),
    (TaskStatus.OPEN, TaskStatus.CANCELLED),
    (TaskStatus.PENDING_REVIEW, TaskStatus.DONE),
    (TaskStatus.PENDING_REVIEW, TaskStatus.OPEN),
    (TaskStatus.PENDING_REVIEW, TaskStatus.CANCELLED),
    (TaskStatus.DONE, TaskStatus.CANCELLED),
}


@pytest.mark.parametrize("source", list(TaskStatus))
@pytest.mark.parametrize("target", list(TaskStatus))
def test_state_machine_allows_exactly_the_listed_transitions(
    tree, session: Session, source: TaskStatus, target: TaskStatus
) -> None:
    task = make_task(session, tree.room_id, tree.ids["Mia"])
    task.status = source
    session.flush()

    def logged() -> int:
        return len(session.scalars(select(TaskEvent).where(TaskEvent.task_id == task.id)).all())

    if (source, target) in ALLOWED:
        task_service._transition(session, task, target, None, utcnow())
        assert task.status == target
        assert logged() == 1
        assert session.scalars(select(TaskEvent.actor_id)).first() is None
    else:
        with pytest.raises(Conflict):
            task_service._transition(session, task, target, None, utcnow())
        assert task.status == source
        assert logged() == 0


# --- reading and listing ----------------------------------------------------


def test_get_task_and_overdue_flag(tree, session) -> None:
    mia = tree.clients["Mia"]
    task = new_task(mia, tree.room_id)
    assert mia.get(f"/tasks/{task['id']}").json()["overdue"] is False

    session.execute(
        update(Task).where(Task.id == task["id"]).values(due_at=utcnow() - timedelta(hours=1))
    )

    assert mia.get(f"/tasks/{task['id']}").json()["overdue"] is True
    # Once someone has done it, it is no longer overdue.
    complete(tree.clients["Bo"], task["id"])
    assert mia.get(f"/tasks/{task['id']}").json()["overdue"] is False


def test_outsiders_cannot_read_tasks(tree, make_client, client) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)
    zed = make_client("Zed")

    for path in (f"/tasks/{task['id']}", f"/tasks/{task['id']}/events"):
        assert zed.get(path).status_code == 404
        assert tree.clients["Ned"].get(path).status_code == 404
        assert client.get(path).status_code == 401
    assert zed.get(f"/rooms/{tree.room_id}/tasks").status_code == 404
    assert tree.clients["Ned"].get(f"/rooms/{tree.room_id}/tasks").status_code == 404
    assert tree.clients["Mia"].get("/tasks/999999").status_code == 404


def test_the_event_log_tells_the_whole_story(tree) -> None:
    task = pending_review(tree, verifier="Ada")
    tree.clients["Ada"].post(f"/tasks/{task['id']}/reject", json={"reason": "no"})
    complete(tree.clients["Mia"], task["id"], tree.ids["Ada"])
    tree.clients["Ada"].post(f"/tasks/{task['id']}/approve")

    log = events(tree.clients["Mia"], task["id"])

    mia, ada = tree.ids["Mia"], tree.ids["Ada"]
    assert log == [
        (None, "open", mia),
        ("open", "pending_review", mia),
        ("pending_review", "open", ada),
        ("open", "pending_review", mia),
        ("pending_review", "done", ada),
    ]


def test_list_is_newest_first_and_scoped_to_the_room(tree, make_client) -> None:
    mia = tree.clients["Mia"]
    first = new_task(mia, tree.room_id, category="laundry")
    second = new_task(mia, tree.room_id)
    zed = make_client("Zed")
    elsewhere = zed.post("/rooms", json={"name": "Other"}).json()
    new_task(zed, elsewhere["id"])

    listed = mia.get(f"/rooms/{tree.room_id}/tasks").json()

    assert [t["id"] for t in listed] == [second["id"], first["id"]]


def test_filter_by_status_and_category(tree) -> None:
    mia = tree.clients["Mia"]
    dishes = new_task(mia, tree.room_id)
    laundry = new_task(mia, tree.room_id, category="laundry")
    review = pending_review(tree)
    base = f"/rooms/{tree.room_id}/tasks"

    def ids(query: str) -> set[int]:
        return {t["id"] for t in mia.get(f"{base}?{query}").json()}

    assert ids("status=open") == {dishes["id"], laundry["id"]}
    assert ids("status=pending_review") == {review["id"]}
    assert ids("category=laundry") == {laundry["id"]}
    assert ids("status=open&category=laundry") == {laundry["id"]}
    assert mia.get(f"{base}?status=bogus").status_code == 422
    assert mia.get(f"{base}?category=bogus").status_code == 422


def test_filter_mine(tree) -> None:
    mia, bo = tree.clients["Mia"], tree.clients["Bo"]
    mias = new_task(mia, tree.room_id)
    bos = new_task(bo, tree.room_id)
    helped = new_task(tree.clients["Dee"], tree.room_id)
    complete(bo, helped["id"])  # Bo did it for Dee
    to_verify = new_task(tree.clients["Dee"], tree.room_id)
    complete(tree.clients["Dee"], to_verify["id"], tree.ids["Bo"])  # Bo verifies
    unrelated = new_task(tree.clients["Ada"], tree.room_id)

    def ids(client) -> set[int]:
        response = client.get(f"/rooms/{tree.room_id}/tasks?mine=true")
        return {t["id"] for t in response.json()}

    assert ids(mia) == {mias["id"]}
    assert ids(bo) == {bos["id"], helped["id"], to_verify["id"]}
    assert unrelated["id"] not in ids(bo) | ids(mia)


def test_filter_finished_within_days(tree, session) -> None:
    mia = tree.clients["Mia"]
    open_task = new_task(mia, tree.room_id)
    recent = new_task(mia, tree.room_id, type="log")
    old = new_task(mia, tree.room_id, type="log")
    session.execute(
        update(Task).where(Task.id == old["id"]).values(resolved_at=utcnow() - timedelta(days=10))
    )

    everything = mia.get(f"/rooms/{tree.room_id}/tasks").json()
    trimmed = mia.get(f"/rooms/{tree.room_id}/tasks?finished_within_days=7").json()

    assert {t["id"] for t in everything} == {open_task["id"], recent["id"], old["id"]}
    assert {t["id"] for t in trimmed} == {open_task["id"], recent["id"]}
    assert mia.get(f"/rooms/{tree.room_id}/tasks?finished_within_days=0").status_code == 422


def test_limit_and_offset(tree) -> None:
    mia = tree.clients["Mia"]
    made = [new_task(mia, tree.room_id)["id"] for _ in range(3)]
    base = f"/rooms/{tree.room_id}/tasks"

    page = mia.get(f"{base}?limit=2").json()
    rest = mia.get(f"{base}?limit=2&offset=2").json()

    assert [t["id"] for t in page] == [made[2], made[1]]
    assert [t["id"] for t in rest] == [made[0]]
    assert mia.get(f"{base}?limit=0").status_code == 422


def test_task_routes_require_login(client) -> None:
    assert client.get("/rooms/1/tasks").status_code == 401
    assert client.post("/tasks/1/approve").status_code == 401
    assert client.post("/tasks/1/reject", json={"reason": "x"}).status_code == 401
    assert client.delete("/tasks/1").status_code == 401
