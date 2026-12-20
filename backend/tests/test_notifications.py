"""Notifications: who is told about what, and the inbox.

Same room as test_tasks.py: Mia is a plain member and owns most tasks; Owen is
the owner; Ada, Bo and Dee are admins; Ned is waiting for approval.
"""

from sqlalchemy import select

from app.models import Notification
from tests.helpers import client_for, new_user
from tests.test_tasks import (
    complete,
    new_task,
    pending_review,
    settings,
)


def inbox(client, **params) -> list[tuple[str, int]]:
    response = client.get("/notifications", params=params)
    assert response.status_code == 200, response.text
    return [(n["kind"], n["task_id"]) for n in response.json()]


def kinds(client) -> list[str]:
    return [kind for kind, _ in inbox(client)]


def everyone_else_is_quiet(tree, *told: str) -> None:
    for name, client in tree.clients.items():
        if name not in told:
            assert inbox(client) == [], f"{name} should have no notifications"


# --- which events notify whom -----------------------------------------------


def test_posting_a_task_notifies_nobody(tree) -> None:
    new_task(tree.clients["Mia"], tree.room_id)
    new_task(tree.clients["Mia"], tree.room_id, type="log")
    everyone_else_is_quiet(tree)


def test_self_clean_asks_the_chosen_verifier_to_review(tree) -> None:
    task = pending_review(tree, verifier="Ada")
    assert inbox(tree.clients["Ada"]) == [("review_requested", task["id"])]
    everyone_else_is_quiet(tree, "Ada")


def test_a_helper_asks_the_owner_to_review(tree) -> None:
    task = pending_review(tree, helper="Dee")
    assert inbox(tree.clients["Mia"]) == [("review_requested", task["id"])]
    everyone_else_is_quiet(tree, "Mia")


def test_without_verification_the_owner_hears_a_helper_finished_it(tree, session) -> None:
    settings(session, tree.room_id).require_verification = False
    session.flush()
    task = new_task(tree.clients["Mia"], tree.room_id)
    assert complete(tree.clients["Dee"], task["id"]).status_code == 200
    assert inbox(tree.clients["Mia"]) == [("task_completed", task["id"])]
    everyone_else_is_quiet(tree, "Mia")


def test_without_verification_cleaning_your_own_task_tells_nobody(tree, session) -> None:
    settings(session, tree.room_id).require_verification = False
    session.flush()
    task = new_task(tree.clients["Mia"], tree.room_id)
    assert complete(tree.clients["Mia"], task["id"]).status_code == 200
    everyone_else_is_quiet(tree)


def test_approving_tells_the_helper_but_not_the_approver(tree) -> None:
    task = pending_review(tree, helper="Dee")
    assert tree.clients["Mia"].post(f"/tasks/{task['id']}/approve").status_code == 200
    assert inbox(tree.clients["Dee"]) == [("task_approved", task["id"])]
    # Mia only has the earlier review request; approving added nothing for her.
    assert kinds(tree.clients["Mia"]) == ["review_requested"]
    everyone_else_is_quiet(tree, "Dee", "Mia")


def test_approving_your_own_task_tells_the_owner(tree) -> None:
    task = pending_review(tree, verifier="Ada")
    assert tree.clients["Ada"].post(f"/tasks/{task['id']}/approve").status_code == 200
    assert inbox(tree.clients["Mia"]) == [("task_approved", task["id"])]
    assert kinds(tree.clients["Ada"]) == ["review_requested"]


def test_an_admin_overriding_the_verifier_tells_both(tree) -> None:
    task = pending_review(tree, verifier="Ada")
    assert tree.clients["Owen"].post(f"/tasks/{task['id']}/approve").status_code == 200
    assert kinds(tree.clients["Mia"]) == ["task_approved"]
    assert sorted(kinds(tree.clients["Ada"])) == ["review_requested", "task_approved"]
    everyone_else_is_quiet(tree, "Mia", "Ada")


def test_rejecting_tells_the_person_who_cleaned(tree) -> None:
    task = pending_review(tree, helper="Dee")
    response = tree.clients["Mia"].post(f"/tasks/{task['id']}/reject", json={"reason": "greasy"})
    assert response.status_code == 200
    assert inbox(tree.clients["Dee"]) == [("task_rejected", task["id"])]
    everyone_else_is_quiet(tree, "Dee", "Mia")


def test_a_rejected_self_clean_tells_the_owner(tree) -> None:
    task = pending_review(tree, verifier="Ada")
    response = tree.clients["Ada"].post(f"/tasks/{task['id']}/reject", json={"reason": "no"})
    assert response.status_code == 200
    assert kinds(tree.clients["Mia"]) == ["task_rejected"]


def test_an_admin_cancelling_tells_the_owner_and_anyone_involved(tree) -> None:
    task = pending_review(tree, helper="Dee")
    assert tree.clients["Owen"].delete(f"/tasks/{task['id']}").status_code == 200
    assert kinds(tree.clients["Dee"]) == ["task_cancelled"]
    assert sorted(kinds(tree.clients["Mia"])) == ["review_requested", "task_cancelled"]
    everyone_else_is_quiet(tree, "Dee", "Mia")


def test_cancelling_your_own_task_tells_nobody(tree) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)
    assert tree.clients["Mia"].delete(f"/tasks/{task['id']}").status_code == 200
    everyone_else_is_quiet(tree)


def test_refused_actions_add_no_notifications(tree, session) -> None:
    task = pending_review(tree, verifier="Ada")
    before = len(session.scalars(select(Notification)).all())
    assert tree.clients["Mia"].post(f"/tasks/{task['id']}/approve").status_code == 403
    assert tree.clients["Ned"].post(f"/tasks/{task['id']}/approve").status_code == 404
    assert len(session.scalars(select(Notification)).all()) == before

    assert tree.clients["Ada"].post(f"/tasks/{task['id']}/approve").status_code == 200
    # Approving twice is a conflict and must not tell Mia a second time.
    assert tree.clients["Ada"].post(f"/tasks/{task['id']}/approve").status_code == 409
    assert kinds(tree.clients["Mia"]) == ["task_approved"]


def test_a_failed_complete_creates_no_notification(tree, session) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)
    bad_photo = {"photo": ("x.txt", b"not an image", "text/plain")}
    response = complete(tree.clients["Mia"], task["id"], tree.ids["Ada"], files=bad_photo)
    assert response.status_code == 422
    assert session.scalars(select(Notification)).all() == []


# --- the inbox --------------------------------------------------------------


def test_the_inbox_requires_login(client) -> None:
    assert client.get("/notifications").status_code == 401
    assert client.get("/notifications/unread-count").status_code == 401
    assert client.post("/notifications/read-all").status_code == 401
    assert client.post("/notifications/1/read").status_code == 401


def test_an_empty_inbox(tree) -> None:
    assert inbox(tree.clients["Mia"]) == []
    assert tree.clients["Mia"].get("/notifications/unread-count").json() == {"unread": 0}


def test_the_inbox_says_where_to_open_each_notification(tree) -> None:
    task = pending_review(tree, verifier="Ada")
    [entry] = tree.clients["Ada"].get("/notifications").json()
    assert entry["room_id"] == tree.room_id
    assert entry["category"] == "dishes"
    assert entry["task_id"] == task["id"]
    assert entry["read_at"] is None
    assert entry["created_at"].endswith("+00:00")


def test_newest_first_and_unread_before_read(tree) -> None:
    first = pending_review(tree, verifier="Ada")
    second = pending_review(tree, verifier="Ada")
    ada = tree.clients["Ada"]
    assert [t for _, t in inbox(ada)] == [second["id"], first["id"]]

    newest = ada.get("/notifications").json()[0]
    assert ada.post(f"/notifications/{newest['id']}/read").status_code == 200
    # The newer one is read now, so the older unread one comes first.
    assert [t for _, t in inbox(ada)] == [first["id"], second["id"]]


def test_unread_only_and_paging(tree) -> None:
    for _ in range(3):
        pending_review(tree, verifier="Ada")
    ada = tree.clients["Ada"]
    ids = [n["id"] for n in ada.get("/notifications").json()]
    ada.post(f"/notifications/{ids[0]}/read")

    unread = ada.get("/notifications", params={"unread_only": True}).json()
    assert [n["id"] for n in unread] == ids[1:]
    # Reading ids[0] moved it to the end: the order is now ids[1], ids[2], ids[0].
    page = ada.get("/notifications", params={"limit": 1, "offset": 1}).json()
    assert [n["id"] for n in page] == [ids[2]]
    assert ada.get("/notifications", params={"limit": 0}).status_code == 422


def test_unread_count_follows_reading(tree) -> None:
    for _ in range(2):
        pending_review(tree, verifier="Ada")
    ada = tree.clients["Ada"]
    assert ada.get("/notifications/unread-count").json() == {"unread": 2}
    first = ada.get("/notifications").json()[0]
    ada.post(f"/notifications/{first['id']}/read")
    assert ada.get("/notifications/unread-count").json() == {"unread": 1}


def test_mark_read_sets_the_time_once(tree) -> None:
    pending_review(tree, verifier="Ada")
    ada = tree.clients["Ada"]
    entry = ada.get("/notifications").json()[0]

    first = ada.post(f"/notifications/{entry['id']}/read")
    assert first.status_code == 200
    assert first.json()["read_at"] is not None
    assert first.json()["room_id"] == tree.room_id
    again = ada.post(f"/notifications/{entry['id']}/read")
    assert again.status_code == 200
    assert again.json()["read_at"] == first.json()["read_at"]


def test_you_cannot_read_someone_elses_notification(tree) -> None:
    pending_review(tree, verifier="Ada")
    entry = tree.clients["Ada"].get("/notifications").json()[0]
    assert tree.clients["Mia"].post(f"/notifications/{entry['id']}/read").status_code == 404
    assert tree.clients["Ada"].get("/notifications/unread-count").json() == {"unread": 1}


def test_a_missing_notification_is_404(tree) -> None:
    assert tree.clients["Mia"].post("/notifications/999999/read").status_code == 404


def test_read_all_marks_only_my_notifications(tree) -> None:
    for _ in range(2):
        pending_review(tree, verifier="Ada")
    pending_review(tree, verifier="Bo")

    ada = tree.clients["Ada"]
    response = ada.post("/notifications/read-all")
    assert response.status_code == 200
    assert response.json() == {"updated": 2}
    assert ada.get("/notifications/unread-count").json() == {"unread": 0}
    assert tree.clients["Bo"].get("/notifications/unread-count").json() == {"unread": 1}
    assert ada.post("/notifications/read-all").json() == {"updated": 0}


def test_notifications_about_a_room_you_left_are_hidden(tree) -> None:
    pending_review(tree, verifier="Ada")
    ada = tree.clients["Ada"]
    assert ada.get("/notifications/unread-count").json() == {"unread": 1}

    left = ada.delete(f"/rooms/{tree.room_id}/members/{tree.ids['Ada']}")
    assert left.status_code in (200, 204)
    assert inbox(ada) == []
    assert ada.get("/notifications/unread-count").json() == {"unread": 0}


def test_users_outside_every_room_have_empty_inboxes(session, client) -> None:
    stranger = client_for(new_user(session, "Zed"))
    assert inbox(stranger) == []
