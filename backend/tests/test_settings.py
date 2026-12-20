"""Room settings: who may change them and what values are allowed."""

from datetime import datetime, timedelta, timezone

import pytest

from tests.test_tasks import new_task

DEFAULTS = {
    "due_hours": 24,
    "retention_days": 7,
    "require_verification": True,
    "auto_approve_hours": 24,
    "join_approval": False,
}


def patch(client, room_id: int, body: dict):
    return client.patch(f"/rooms/{room_id}/settings", json=body)


@pytest.mark.parametrize("name", ["Owen", "Ada", "Cy"])
def test_the_owner_and_admins_can_change_settings(tree, name) -> None:
    response = patch(tree.clients[name], tree.room_id, {"retention_days": 30})
    assert response.status_code == 200
    assert response.json() == {**DEFAULTS, "retention_days": 30}


def test_a_plain_member_cannot_change_settings(tree) -> None:
    assert patch(tree.clients["Mia"], tree.room_id, {"due_hours": 2}).status_code == 403
    detail = tree.clients["Mia"].get(f"/rooms/{tree.room_id}").json()
    assert detail["settings"] == DEFAULTS


@pytest.mark.parametrize("name", ["Ned", "Zed"])
def test_pending_members_and_outsiders_get_404(tree, make_client, name) -> None:
    client = tree.clients["Ned"] if name == "Ned" else make_client("Zed")
    assert patch(client, tree.room_id, {"due_hours": 2}).status_code == 404


def test_settings_need_login(tree, client) -> None:
    assert client.patch(f"/rooms/{tree.room_id}/settings", json={"due_hours": 2}).status_code == 401


def test_only_the_given_settings_change(tree) -> None:
    owen = tree.clients["Owen"]
    patch(owen, tree.room_id, {"due_hours": 12, "join_approval": True})
    response = patch(owen, tree.room_id, {"require_verification": False})
    assert response.json() == {
        "due_hours": 12,
        "retention_days": 7,
        "require_verification": False,
        "auto_approve_hours": 24,
        "join_approval": True,
    }
    assert owen.get(f"/rooms/{tree.room_id}").json()["settings"] == response.json()


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"unknown": 1},
        {"due_hours": None},
        {"due_hours": 0},
        {"due_hours": 73},
        {"retention_days": 0},
        {"retention_days": 366},
        {"auto_approve_hours": 0},
        {"auto_approve_hours": 169},
        {"require_verification": "maybe"},
        {"join_approval": 5},
    ],
)
def test_invalid_settings_are_rejected_and_change_nothing(tree, body) -> None:
    assert patch(tree.clients["Owen"], tree.room_id, body).status_code == 422
    detail = tree.clients["Owen"].get(f"/rooms/{tree.room_id}").json()
    assert detail["settings"] == DEFAULTS


@pytest.mark.parametrize(
    "body",
    [
        {"due_hours": 1},
        {"due_hours": 72},
        {"retention_days": 1},
        {"retention_days": 365},
        {"auto_approve_hours": 1},
        {"auto_approve_hours": 168},
    ],
)
def test_the_limits_themselves_are_allowed(tree, body) -> None:
    assert patch(tree.clients["Owen"], tree.room_id, body).status_code == 200


def test_the_due_window_applies_to_new_tasks(tree) -> None:
    patch(tree.clients["Ada"], tree.room_id, {"due_hours": 2})
    task = new_task(tree.clients["Mia"], tree.room_id)
    due = datetime.fromisoformat(task["due_at"])
    expected = datetime.now(timezone.utc) + timedelta(hours=2)
    assert abs((due - expected).total_seconds()) < 60
