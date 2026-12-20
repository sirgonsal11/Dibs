import pytest
from sqlalchemy.orm import Session

from app.models import MembershipStatus, RoomSettings
from tests.helpers import add_member, make_room


def members(client, room_id: int) -> dict[str, dict]:
    response = client.get(f"/rooms/{room_id}/members")
    assert response.status_code == 200
    return {m["display_name"]: m for m in response.json()}


def url(tree, name: str) -> str:
    return f"/rooms/{tree.room_id}/members/{tree.ids[name]}"


def test_member_list_shape_and_order(tree) -> None:
    listed = members(tree.clients["Mia"], tree.room_id)

    assert listed["Owen"]["role"] == "owner"
    assert listed["Owen"]["promoted_by"] is None
    assert listed["Bo"]["promoted_by"] == tree.ids["Ada"]
    assert set(listed["Mia"]) == {
        "user_id",
        "display_name",
        "role",
        "status",
        "joined_at",
        "promoted_by",
    }


def test_only_admins_see_pending_members(tree) -> None:
    assert "Ned" not in members(tree.clients["Mia"], tree.room_id)
    assert members(tree.clients["Dee"], tree.room_id)["Ned"]["status"] == "pending"


def test_member_list_is_hidden_from_outsiders(tree, make_client) -> None:
    outsider = make_client("Zed")

    assert outsider.get(f"/rooms/{tree.room_id}/members").status_code == 404
    assert tree.clients["Ned"].get(f"/rooms/{tree.room_id}/members").status_code == 404


def test_admin_approves_a_pending_member(tree) -> None:
    response = tree.clients["Ada"].post(url(tree, "Ned") + "/approve")

    assert response.status_code == 200
    assert response.json()["status"] == "active"
    assert tree.clients["Ned"].get(f"/rooms/{tree.room_id}").status_code == 200


def test_approving_an_active_member_is_a_conflict(tree) -> None:
    assert tree.clients["Owen"].post(url(tree, "Mia") + "/approve").status_code == 409


def test_approving_a_stranger_is_404(tree, make_client) -> None:
    zed = make_client("Zed")

    response = tree.clients["Owen"].post(
        f"/rooms/{tree.room_id}/members/{zed.user['id']}/approve"
    )

    assert response.status_code == 404


def test_promoting_records_who_promoted(tree) -> None:
    by_owner = tree.clients["Owen"].patch(url(tree, "Mia"), json={"role": "admin"})
    assert by_owner.status_code == 200
    assert by_owner.json()["role"] == "admin"
    assert by_owner.json()["promoted_by"] == tree.ids["Owen"]

    # Ned is pending, so approve first, then an admin promotes.
    tree.clients["Owen"].post(url(tree, "Ned") + "/approve")
    by_admin = tree.clients["Bo"].patch(url(tree, "Ned"), json={"role": "admin"})
    assert by_admin.json()["promoted_by"] == tree.ids["Bo"]


def test_promoting_a_pending_member_is_a_conflict(tree) -> None:
    response = tree.clients["Owen"].patch(url(tree, "Ned"), json={"role": "admin"})

    assert response.status_code == 409


def test_promoting_an_admin_or_demoting_a_member_is_a_conflict(tree) -> None:
    owen = tree.clients["Owen"]

    assert owen.patch(url(tree, "Ada"), json={"role": "admin"}).status_code == 409
    assert owen.patch(url(tree, "Mia"), json={"role": "member"}).status_code == 409


def test_nobody_can_change_their_own_role_or_the_owners(tree) -> None:
    assert tree.clients["Ada"].patch(url(tree, "Ada"), json={"role": "member"}).status_code == 403
    assert tree.clients["Ada"].patch(url(tree, "Owen"), json={"role": "member"}).status_code == 403
    assert tree.clients["Owen"].patch(url(tree, "Owen"), json={"role": "admin"}).status_code == 403


def test_the_owner_role_cannot_be_assigned(tree) -> None:
    response = tree.clients["Owen"].patch(url(tree, "Mia"), json={"role": "owner"})

    assert response.status_code == 422


def test_demoting_moves_the_admins_below_up_to_the_promoter(tree) -> None:
    owen = tree.clients["Owen"]

    response = owen.patch(url(tree, "Bo"), json={"role": "member"})

    assert response.status_code == 200
    assert response.json()["role"] == "member"
    assert response.json()["promoted_by"] is None
    listed = members(owen, tree.room_id)
    assert listed["Cy"]["promoted_by"] == tree.ids["Ada"]
    assert listed["Cy"]["role"] == "admin"


def test_a_demoted_admin_loses_admin_powers(tree) -> None:
    tree.clients["Owen"].patch(url(tree, "Ada"), json={"role": "member"})

    assert tree.clients["Ada"].delete(url(tree, "Mia")).status_code == 403


def test_removing_an_admin_moves_the_admins_below_up(tree) -> None:
    owen = tree.clients["Owen"]

    assert owen.delete(url(tree, "Ada")).status_code == 204

    listed = members(owen, tree.room_id)
    assert "Ada" not in listed
    assert listed["Bo"]["promoted_by"] == tree.ids["Owen"]
    assert listed["Cy"]["promoted_by"] == tree.ids["Bo"]


def test_a_removed_member_loses_access(tree) -> None:
    tree.clients["Owen"].delete(url(tree, "Mia"))

    mia = tree.clients["Mia"]
    assert mia.get(f"/rooms/{tree.room_id}").status_code == 404
    assert mia.get("/rooms").json() == []


def test_a_removed_member_can_join_again_with_an_invite(tree) -> None:
    owen, mia = tree.clients["Owen"], tree.clients["Mia"]
    owen.delete(url(tree, "Mia"))
    invite = owen.post(f"/rooms/{tree.room_id}/invites", json={}).json()

    response = mia.post("/join", json={"token": invite["token"]})

    assert response.json() == {
        "room_id": tree.room_id,
        "role": "member",
        "status": "active",
    }


def test_removing_a_stranger_is_404(tree, make_client) -> None:
    zed = make_client("Zed")

    response = tree.clients["Owen"].delete(
        f"/rooms/{tree.room_id}/members/{zed.user['id']}"
    )

    assert response.status_code == 404


def test_admin_can_decline_a_pending_request(tree) -> None:
    assert tree.clients["Dee"].delete(url(tree, "Ned")).status_code == 204
    assert "Ned" not in members(tree.clients["Dee"], tree.room_id)


def test_a_member_can_leave(tree) -> None:
    mia = tree.clients["Mia"]

    assert mia.delete(url(tree, "Mia")).status_code == 204
    assert mia.get("/rooms").json() == []


def test_a_pending_member_can_withdraw(tree) -> None:
    assert tree.clients["Ned"].delete(url(tree, "Ned")).status_code == 204
    assert "Ned" not in members(tree.clients["Owen"], tree.room_id)


def test_an_admin_who_leaves_moves_the_admins_below_up(tree) -> None:
    assert tree.clients["Bo"].delete(url(tree, "Bo")).status_code == 204

    listed = members(tree.clients["Owen"], tree.room_id)
    assert listed["Cy"]["promoted_by"] == tree.ids["Ada"]


def test_the_owner_cannot_leave(tree) -> None:
    owen = tree.clients["Owen"]

    assert owen.delete(url(tree, "Owen")).status_code == 403
    assert owen.get(f"/rooms/{tree.room_id}").status_code == 200


def test_outsiders_get_404_on_every_member_route(tree, make_client) -> None:
    zed = make_client("Zed")

    assert zed.get(f"/rooms/{tree.room_id}/members").status_code == 404
    assert zed.delete(url(tree, "Mia")).status_code == 404
    assert zed.patch(url(tree, "Mia"), json={"role": "admin"}).status_code == 404
    assert zed.post(url(tree, "Ned") + "/approve").status_code == 404


def test_member_routes_require_login(client) -> None:
    assert client.get("/rooms/1/members").status_code == 401
    assert client.delete("/rooms/1/members/1").status_code == 401


def test_join_with_approval_then_approve_end_to_end(make_client, session: Session) -> None:
    sam, alex = make_client("Sam"), make_client("Alex")
    room = make_room(sam)
    session.get(RoomSettings, room["id"]).join_approval = True
    session.flush()
    invite = sam.post(f"/rooms/{room['id']}/invites", json={}).json()

    alex.post("/join", json={"code": invite["code"]})
    assert alex.get(f"/rooms/{room['id']}").status_code == 404
    pending = members(sam, room["id"])["Alex"]
    assert pending["status"] == MembershipStatus.PENDING.value

    sam.post(f"/rooms/{room['id']}/members/{alex.user['id']}/approve")

    assert alex.get(f"/rooms/{room['id']}").status_code == 200
