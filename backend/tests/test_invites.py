from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.models import Invite, Membership, Role, RoomSettings
from app.services import invites as invite_service
from tests.helpers import add_member, make_room


def make_invite(client: TestClient, room_id: int, **body) -> dict:
    response = client.post(f"/rooms/{room_id}/invites", json=body)
    assert response.status_code == 201
    return response.json()


def join_with(client: TestClient, invite: dict, field: str = "token"):
    return client.post("/join", json={field: invite[field]})


@pytest.fixture
def flat(make_client):
    """Sam owns a room; Alex has an account but has not joined."""
    sam, alex = make_client("Sam"), make_client("Alex")
    return sam, alex, make_room(sam)


def test_owner_creates_an_invite_with_defaults(flat) -> None:
    sam, _, room = flat

    invite = make_invite(sam, room["id"])

    assert len(invite["token"]) == 43
    assert len(invite["code"]) == invite_service.CODE_LENGTH
    assert set(invite["code"]) <= set(invite_service.CODE_ALPHABET)
    assert not set(invite["code"]) & set("01OI")
    assert invite["max_uses"] is None
    assert invite["uses"] == 0
    assert invite["active"] is True
    expires = datetime.fromisoformat(invite["expires_at"])
    remaining = expires - datetime.now(timezone.utc)
    assert timedelta(days=6, hours=23) < remaining < timedelta(days=7, minutes=1)


def test_admin_can_create_but_member_cannot(flat, session: Session) -> None:
    _, alex, room = flat
    add_member(session, room["id"], alex, Role.MEMBER)

    assert alex.post(f"/rooms/{room['id']}/invites", json={}).status_code == 403
    assert alex.get(f"/rooms/{room['id']}/invites").status_code == 403

    session.execute(
        update(Membership)
        .where(Membership.user_id == alex.user["id"])
        .values(role=Role.ADMIN)
    )
    assert alex.post(f"/rooms/{room['id']}/invites", json={}).status_code == 201


def test_non_member_cannot_create_invites(flat) -> None:
    _, alex, room = flat

    assert alex.post(f"/rooms/{room['id']}/invites", json={}).status_code == 404


@pytest.mark.parametrize("body", [{"max_uses": 0}, {"expires_in_days": 0}, {"expires_in_days": 31}])
def test_invalid_invite_options_are_rejected(flat, body: dict) -> None:
    sam, _, room = flat

    assert sam.post(f"/rooms/{room['id']}/invites", json=body).status_code == 422


def test_codes_are_unique_among_active_invites(flat, monkeypatch) -> None:
    sam, _, room = flat
    codes = iter(["AAAAAA", "AAAAAA", "BBBBBB"])
    monkeypatch.setattr(invite_service, "_random_code", lambda: next(codes))

    first = make_invite(sam, room["id"])
    second = make_invite(sam, room["id"])

    assert (first["code"], second["code"]) == ("AAAAAA", "BBBBBB")


def test_join_with_token(flat) -> None:
    sam, alex, room = flat
    invite = make_invite(sam, room["id"])

    response = join_with(alex, invite)

    assert response.status_code == 200
    assert response.json() == {"room_id": room["id"], "role": "member", "status": "active"}
    assert alex.get(f"/rooms/{room['id']}").json()["my_role"] == "member"
    assert [r["name"] for r in alex.get("/rooms").json()] == ["Flat"]


def test_join_with_code_ignores_case_and_spaces(flat) -> None:
    sam, alex, room = flat
    invite = make_invite(sam, room["id"])

    response = alex.post("/join", json={"code": f" {invite['code'].lower()} "})

    assert response.status_code == 200


def test_joining_again_returns_the_membership_and_uses_no_invite_place(flat) -> None:
    sam, alex, room = flat
    invite = make_invite(sam, room["id"], max_uses=1)

    first = join_with(alex, invite)
    second = join_with(alex, invite)

    assert first.json() == second.json()
    listed = sam.get(f"/rooms/{room['id']}/invites").json()
    assert listed[0]["uses"] == 1


def test_owner_joining_their_own_room_stays_owner(flat) -> None:
    sam, _, room = flat
    invite = make_invite(sam, room["id"])

    assert join_with(sam, invite).json()["role"] == "owner"


def test_expired_invite_is_rejected(flat, session: Session) -> None:
    sam, alex, room = flat
    invite = make_invite(sam, room["id"])
    session.execute(
        update(Invite)
        .where(Invite.id == invite["id"])
        .values(expires_at=utcnow() - timedelta(minutes=1))
    )

    response = join_with(alex, invite)

    assert response.status_code == 409
    assert "expired" in response.json()["detail"]
    assert alex.get("/rooms").json() == []


def test_revoked_invite_is_rejected(flat) -> None:
    sam, alex, room = flat
    invite = make_invite(sam, room["id"])
    assert sam.delete(f"/invites/{invite['id']}").status_code == 204

    for field in ("token", "code"):
        response = join_with(alex, invite, field)
        assert response.status_code == 409
        assert "revoked" in response.json()["detail"]


def test_max_uses_is_enforced(make_client) -> None:
    sam, alex, casey = make_client("Sam"), make_client("Alex"), make_client("Casey")
    room = make_room(sam)
    invite = make_invite(sam, room["id"], max_uses=1)

    assert join_with(alex, invite).status_code == 200
    response = join_with(casey, invite)

    assert response.status_code == 409
    assert "maximum" in response.json()["detail"]


def test_unknown_token_and_code_give_404(flat) -> None:
    _, alex, _ = flat

    assert alex.post("/join", json={"token": "nope"}).status_code == 404
    assert alex.post("/join", json={"code": "ZZZZZZ"}).status_code == 404


@pytest.mark.parametrize("body", [{}, {"token": "a", "code": "ABCDEF"}])
def test_join_needs_exactly_one_of_token_or_code(flat, body: dict) -> None:
    _, alex, _ = flat

    assert alex.post("/join", json=body).status_code == 422


def test_join_requires_login(client: TestClient) -> None:
    assert client.post("/join", json={"token": "x"}).status_code == 401


def test_join_approval_makes_new_members_pending(flat, session: Session) -> None:
    sam, alex, room = flat
    session.execute(
        update(RoomSettings)
        .where(RoomSettings.room_id == room["id"])
        .values(join_approval=True)
    )
    invite = make_invite(sam, room["id"])

    response = join_with(alex, invite)

    assert response.json()["status"] == "pending"
    assert alex.get(f"/rooms/{room['id']}").status_code == 404
    assert alex.get("/rooms").json()[0]["status"] == "pending"


def test_member_cannot_revoke_but_owner_can(flat, session: Session) -> None:
    sam, alex, room = flat
    add_member(session, room["id"], alex, Role.MEMBER)
    invite = make_invite(sam, room["id"])

    assert alex.delete(f"/invites/{invite['id']}").status_code == 403
    assert sam.delete(f"/invites/{invite['id']}").status_code == 204
    assert sam.delete(f"/invites/{invite['id']}").status_code == 204
    assert sam.delete("/invites/999999").status_code == 404


def test_invites_of_another_room_are_hidden(make_client) -> None:
    sam, alex = make_client("Sam"), make_client("Alex")
    make_room(sam)
    other_room = make_room(alex, "Other")
    invite = make_invite(alex, other_room["id"])

    assert sam.delete(f"/invites/{invite['id']}").status_code == 404
    assert sam.get(f"/rooms/{other_room['id']}/invites").status_code == 404


def test_list_shows_invites_newest_first_with_state(flat) -> None:
    sam, _, room = flat
    first = make_invite(sam, room["id"])
    second = make_invite(sam, room["id"])
    sam.delete(f"/invites/{first['id']}")

    listed = sam.get(f"/rooms/{room['id']}/invites").json()

    assert [i["id"] for i in listed] == [second["id"], first["id"]]
    assert [i["active"] for i in listed] == [True, False]
