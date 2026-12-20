"""The demo seed: a fresh database gets a flat that shows every state."""

import pytest
from sqlalchemy import func, select

import seed as seed_script
from app.models import Room, User
from tests.helpers import client_for


@pytest.fixture
def seeded(session, storage):
    result = seed_script.seed(session, storage)
    clients = {
        name: client_for(session.get(User, user_id)) for name, user_id in result["users"].items()
    }
    return result["room_id"], result["users"], clients


def test_the_demo_flat_shows_every_task_state(client, seeded) -> None:
    room_id, _, clients = seeded
    tasks = clients["Alex"].get(f"/rooms/{room_id}/tasks").json()
    by_status = {}
    for task in tasks:
        by_status.setdefault(task["status"], []).append(task)

    assert {s: len(t) for s, t in by_status.items()} == {
        "open": 2,
        "pending_review": 2,
        "done": 3,  # two finished chores and a log entry
        "cancelled": 1,
    }
    assert sum(task["overdue"] for task in tasks) == 1


def test_the_roles_and_admin_tree(client, seeded) -> None:
    room_id, users, clients = seeded
    rows = {m["display_name"]: m for m in clients["Casey"].get(f"/rooms/{room_id}/members").json()}
    assert rows["Alex Rivera"]["role"] == "owner"
    assert rows["Blake Chen"]["role"] == "admin"
    assert rows["Blake Chen"]["promoted_by"] == users["Alex"]
    assert rows["Casey Morgan"]["role"] == rows["Dana Okafor"]["role"] == "member"


def test_each_person_has_something_waiting(client, seeded) -> None:
    _, _, clients = seeded
    assert [n["kind"] for n in clients["Alex"].get("/notifications").json()] == ["review_requested"]
    dana = sorted(n["kind"] for n in clients["Dana"].get("/notifications").json())
    # Review requests for the finished helped task and the one still waiting.
    assert dana == ["review_requested", "review_requested", "task_overdue"]


def test_the_stats_have_data(client, seeded) -> None:
    room_id, _, clients = seeded
    rows = {r["display_name"]: r for r in clients["Alex"].get(f"/rooms/{room_id}/stats").json()}
    assert rows["Casey Morgan"]["did_myself"] == 1
    assert rows["Casey Morgan"]["did_for_others"] == 1
    assert rows["Dana Okafor"]["done_for_me"] == 1
    assert rows["Dana Okafor"]["overdue"] == 1


def test_the_demo_users_can_log_in(client, seeded) -> None:
    response = client.post(
        "/auth/login", json={"email": "alex@example.com", "password": seed_script.PASSWORD}
    )
    assert response.status_code == 200


def test_photos_are_viewable_through_the_api(client, seeded) -> None:
    room_id, _, clients = seeded
    task = clients["Alex"].get(f"/rooms/{room_id}/tasks").json()[0]
    assert clients["Alex"].get(f"/tasks/{task['id']}/photo/before").status_code == 200


def test_reset_removes_the_flat_and_its_photos(session, storage, seeded) -> None:
    seed_script.reset(session, storage)
    assert session.scalar(select(func.count()).select_from(Room).where(Room.name == "Demo Flat")) == 0
    assert session.scalar(select(User).where(User.email == "alex@example.com")) is None
    assert list(storage.root.glob("*.jpg")) == []
    seed_script.seed(session, storage)  # and it can be seeded again
