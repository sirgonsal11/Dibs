from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Role
from tests.helpers import add_member, make_room


def test_creator_becomes_owner(make_client) -> None:
    sam = make_client("Sam")

    room = make_room(sam)

    assert room["name"] == "Flat"
    assert room["role"] == "owner"
    assert room["status"] == "active"


def test_new_room_has_default_settings(make_client) -> None:
    sam = make_client("Sam")
    room = make_room(sam)

    detail = sam.get(f"/rooms/{room['id']}").json()

    assert detail["my_role"] == "owner"
    assert detail["created_by"] == sam.user["id"]
    assert detail["settings"] == {
        "due_hours": 24,
        "retention_days": 7,
        "require_verification": True,
        "auto_approve_hours": 24,
        "join_approval": False,
    }
    created = datetime.fromisoformat(detail["created_at"])
    assert created.tzinfo == timezone.utc


def test_rooms_require_login(client: TestClient) -> None:
    assert client.post("/rooms", json={"name": "Flat"}).status_code == 401
    assert client.get("/rooms").status_code == 401
    assert client.get("/rooms/1").status_code == 401


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_invalid_room_name_is_rejected(make_client, name: str) -> None:
    sam = make_client("Sam")

    assert sam.post("/rooms", json={"name": name}).status_code == 422


def test_list_shows_only_my_rooms(make_client) -> None:
    sam, alex = make_client("Sam"), make_client("Alex")
    make_room(sam, "Sam's flat")
    make_room(alex, "Alex's flat")

    rooms = sam.get("/rooms").json()

    assert [room["name"] for room in rooms] == ["Sam's flat"]


def test_non_member_gets_404_not_403(make_client) -> None:
    sam, alex = make_client("Sam"), make_client("Alex")
    room = make_room(sam)

    assert alex.get(f"/rooms/{room['id']}").status_code == 404
    assert alex.get("/rooms/999999").status_code == 404


def test_owner_can_delete_the_room(make_client) -> None:
    sam = make_client("Sam")
    room = make_room(sam)

    assert sam.delete(f"/rooms/{room['id']}").status_code == 204
    assert sam.get(f"/rooms/{room['id']}").status_code == 404
    assert sam.get("/rooms").json() == []


def test_admin_cannot_delete_the_room(make_client, session: Session) -> None:
    sam, alex = make_client("Sam"), make_client("Alex")
    room = make_room(sam)
    add_member(session, room["id"], alex, Role.ADMIN)

    assert alex.delete(f"/rooms/{room['id']}").status_code == 403
    assert sam.get(f"/rooms/{room['id']}").status_code == 200


def test_non_member_cannot_delete_the_room(make_client) -> None:
    sam, alex = make_client("Sam"), make_client("Alex")
    room = make_room(sam)

    assert alex.delete(f"/rooms/{room['id']}").status_code == 404
