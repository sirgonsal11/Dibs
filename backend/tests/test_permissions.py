"""The permissions matrix, using the tree built in tests/helpers.py.

    Owen (owner)
    |-- Ada (admin)
    |     `-- Bo (admin)
    |           `-- Cy (admin)
    `-- Dee (admin)
    Mia (member), Ned (pending)
"""

import pytest
from sqlalchemy.orm import Session

from app.models import Membership
from app.services import permissions

ADMINS = ["Ada", "Bo", "Cy", "Dee"]
ACTORS = ["Owen", "Ada", "Bo", "Cy", "Dee", "Mia"]

# Which admins each person may demote or remove: themselves excluded, only their subtree.
CAN_MANAGE = {
    "Owen": {"Ada", "Bo", "Cy", "Dee"},
    "Ada": {"Bo", "Cy"},
    "Bo": {"Cy"},
    "Cy": set(),
    "Dee": set(),
    "Mia": set(),
}

PAIRS = [(a, t) for a in ACTORS for t in ADMINS if a != t]


def url(tree, name: str) -> str:
    return f"/rooms/{tree.room_id}/members/{tree.ids[name]}"


@pytest.mark.parametrize(("actor", "target"), PAIRS)
def test_remove_admin_matrix(tree, actor: str, target: str) -> None:
    expected = 204 if target in CAN_MANAGE[actor] else 403

    response = tree.clients[actor].delete(url(tree, target))

    assert response.status_code == expected


@pytest.mark.parametrize(("actor", "target"), PAIRS)
def test_demote_admin_matrix(tree, actor: str, target: str) -> None:
    expected = 200 if target in CAN_MANAGE[actor] else 403

    response = tree.clients[actor].patch(url(tree, target), json={"role": "member"})

    assert response.status_code == expected


def test_cannot_demote_your_promoter(tree) -> None:
    response = tree.clients["Bo"].patch(url(tree, "Ada"), json={"role": "member"})

    assert response.status_code == 403
    assert tree.clients["Owen"].get(f"/rooms/{tree.room_id}/members").status_code == 200


def test_cannot_demote_anyone_above_you(tree) -> None:
    for target in ("Ada", "Bo", "Owen"):
        response = tree.clients["Cy"].patch(url(tree, target), json={"role": "member"})
        assert response.status_code == 403


def test_admins_in_other_branches_cannot_touch_each_other(tree) -> None:
    assert tree.clients["Dee"].delete(url(tree, "Bo")).status_code == 403
    assert tree.clients["Ada"].delete(url(tree, "Dee")).status_code == 403


@pytest.mark.parametrize("actor", ["Owen", "Ada", "Bo", "Cy", "Dee"])
def test_any_admin_can_remove_a_plain_member(tree, actor: str) -> None:
    assert tree.clients[actor].delete(url(tree, "Mia")).status_code == 204


@pytest.mark.parametrize("actor", ["Owen", "Ada", "Cy"])
def test_nobody_can_remove_the_owner(tree, actor: str) -> None:
    assert tree.clients[actor].delete(url(tree, "Owen")).status_code == 403


@pytest.mark.parametrize("target", ["Owen", "Ada", "Ned"])
def test_plain_members_cannot_manage_anyone(tree, target: str) -> None:
    mia = tree.clients["Mia"]

    assert mia.delete(url(tree, target)).status_code == 403
    assert mia.patch(url(tree, target), json={"role": "admin"}).status_code == 403
    assert mia.post(url(tree, "Ned") + "/approve").status_code == 403


def test_is_ancestor_follows_the_whole_chain(session: Session, tree) -> None:
    ids = tree.ids

    def check(ancestor: str, descendant: str) -> bool:
        return permissions.is_ancestor(
            session, tree.room_id, ids[ancestor], ids[descendant]
        )

    assert check("Ada", "Bo")
    assert check("Ada", "Cy")
    assert check("Owen", "Cy")
    assert not check("Cy", "Ada")
    assert not check("Dee", "Cy")
    assert not check("Ada", "Ada")
    assert not check("Ada", "Mia")


def test_is_ancestor_is_scoped_to_the_room(session: Session, tree) -> None:
    other_room = tree.room_id + 1000

    assert not permissions.is_ancestor(
        session, other_room, tree.ids["Ada"], tree.ids["Bo"]
    )


def test_is_ancestor_stops_on_a_promotion_loop(session: Session, tree) -> None:
    # Bad data: Ada and Bo each "promoted" the other.
    ada = session.get(Membership, (tree.room_id, tree.ids["Ada"]))
    ada.promoted_by = tree.ids["Bo"]
    session.flush()

    assert not permissions.is_ancestor(
        session, tree.room_id, tree.ids["Mia"], tree.ids["Cy"]
    )
