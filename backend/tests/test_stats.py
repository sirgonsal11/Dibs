"""Per-member stats on a seeded room (see the definitions in services/stats.py)."""

from datetime import timedelta

from sqlalchemy import update

from app.clock import utcnow
from app.models import Task
from tests.test_tasks import complete, new_task


def set_times(session, task_id: int, created_hours_ago: float, took_hours: float | None) -> None:
    created = utcnow() - timedelta(hours=created_hours_ago)
    values = {"created_at": created}
    if took_hours is not None:
        values["resolved_at"] = created + timedelta(hours=took_hours)
    session.execute(update(Task).where(Task.id == task_id).values(**values))


def finish(tree, session, owner, helper, verifier, took_hours, created_hours_ago=10):
    """`owner`'s task, cleaned by `helper` (or by the owner) and approved."""
    task = new_task(tree.clients[owner], tree.room_id)
    if helper == owner:
        complete(tree.clients[owner], task["id"], tree.ids[verifier])
    else:
        complete(tree.clients[helper], task["id"])
    approve = tree.clients[verifier].post(f"/tasks/{task['id']}/approve")
    assert approve.status_code == 200
    set_times(session, task["id"], created_hours_ago, took_hours)
    return task


def stats(client, room_id: int) -> dict:
    response = client.get(f"/rooms/{room_id}/stats")
    assert response.status_code == 200, response.text
    return {row["display_name"]: row for row in response.json()}


def seed(tree, session) -> None:
    finish(tree, session, "Mia", "Mia", "Ada", took_hours=2)  # did it myself
    finish(tree, session, "Mia", "Dee", "Mia", took_hours=4)  # Dee did it for Mia
    finish(tree, session, "Dee", "Mia", "Dee", took_hours=1)  # Mia did it for Dee

    cancelled = new_task(tree.clients["Mia"], tree.room_id)
    assert tree.clients["Mia"].delete(f"/tasks/{cancelled['id']}").status_code == 200

    overdue = new_task(tree.clients["Mia"], tree.room_id)
    session.execute(
        update(Task).where(Task.id == overdue["id"]).values(due_at=utcnow() - timedelta(hours=1))
    )
    new_task(tree.clients["Mia"], tree.room_id, type="log")

    waiting = new_task(tree.clients["Mia"], tree.room_id)  # cleaned, not yet approved
    assert complete(tree.clients["Dee"], waiting["id"]).status_code == 200


def test_stats_match_the_definitions(tree, session) -> None:
    seed(tree, session)
    result = stats(tree.clients["Mia"], tree.room_id)

    mia = result["Mia"]
    assert mia["posted"] == 5  # 2 finished, overdue, log, waiting; not the cancelled one or Dee's
    assert mia["did_myself"] == 2  # the first task and the log entry
    assert mia["done_for_me"] == 1
    assert mia["did_for_others"] == 1
    assert mia["avg_resolve_seconds"] == 3 * 3600  # (2h + 4h) / 2; the log entry is left out
    assert mia["overdue"] == 1

    dee = result["Dee"]
    assert dee["posted"] == 1
    assert dee["did_myself"] == 0
    assert dee["done_for_me"] == 1
    assert dee["did_for_others"] == 1  # the waiting task is not finished yet
    assert dee["avg_resolve_seconds"] == 3600
    assert dee["overdue"] == 0


def test_members_with_no_tasks_have_zero_stats(tree, session) -> None:
    seed(tree, session)
    ada = stats(tree.clients["Mia"], tree.room_id)["Ada"]
    assert ada == {
        "user_id": tree.ids["Ada"],
        "display_name": "Ada",
        "posted": 0,
        "did_myself": 0,
        "done_for_me": 0,
        "did_for_others": 0,
        "avg_resolve_seconds": None,
        "overdue": 0,
    }


def test_only_active_members_are_listed_in_name_order(tree) -> None:
    response = tree.clients["Mia"].get(f"/rooms/{tree.room_id}/stats")
    names = [row["display_name"] for row in response.json()]
    assert names == ["Ada", "Bo", "Cy", "Dee", "Mia", "Owen"]  # not Ned, who is pending


def test_stats_are_the_same_for_every_member(tree, session) -> None:
    seed(tree, session)
    assert stats(tree.clients["Mia"], tree.room_id) == stats(tree.clients["Owen"], tree.room_id)


def test_an_admin_override_counts_as_the_completer(tree, session) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)
    complete(tree.clients["Dee"], task["id"])
    assert tree.clients["Owen"].post(f"/tasks/{task['id']}/approve").status_code == 200
    result = stats(tree.clients["Mia"], tree.room_id)
    assert result["Dee"]["did_for_others"] == 1
    assert result["Mia"]["done_for_me"] == 1


def test_stats_are_per_room(tree, session, make_client) -> None:
    seed(tree, session)
    other = make_client("Mia2")
    room = other.post("/rooms", json={"name": "Elsewhere"}).json()
    assert stats(other, room["id"])["Mia2"]["posted"] == 0


def test_outsiders_and_pending_members_get_404(tree, make_client) -> None:
    assert tree.clients["Ned"].get(f"/rooms/{tree.room_id}/stats").status_code == 404
    assert make_client("Zed").get(f"/rooms/{tree.room_id}/stats").status_code == 404


def test_stats_need_login(tree, client) -> None:
    assert client.get(f"/rooms/{tree.room_id}/stats").status_code == 401
