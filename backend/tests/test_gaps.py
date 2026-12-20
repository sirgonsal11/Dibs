"""Rules found untested when reviewing coverage for step 11."""

import logging

import pytest

from app.models import TaskCategory, TaskType, User
from app.services import auth
from app.services import tasks as task_service
from tests.helpers import client_for, image_bytes, new_user
from tests.test_tasks import new_task, photo_count


def test_an_unknown_email_cannot_log_in_with_the_decoy_password(client) -> None:
    # Unknown emails are checked against a decoy hash so timing does not give
    # them away. Its password must still never let anyone in.
    response = client.post(
        "/auth/login", json={"email": "nobody@example.com", "password": "no such user"}
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Wrong email or password"}


def test_a_token_for_a_deleted_user_is_rejected(session, client) -> None:
    user = new_user(session, "Gone")
    token_client = client_for(user)
    assert token_client.get("/me").status_code == 200
    session.delete(user)
    session.flush()
    assert token_client.get("/me").status_code == 401


@pytest.mark.parametrize("token", ["garbage", "", auth.create_token(1)[:-3]])
def test_a_bad_token_is_rejected(client, token) -> None:
    client.cookies.set("access_token", token)
    assert client.get("/me").status_code == 401


def boom(*args, **kwargs):
    raise RuntimeError("database went away")


def test_a_failed_create_leaves_no_photo_behind(tree, session, storage, monkeypatch) -> None:
    monkeypatch.setattr(session, "commit", boom)
    with pytest.raises(RuntimeError):
        task_service.create_task(
            session, storage, tree.room_id, tree.ids["Mia"], image_bytes(),
            TaskCategory.DISHES, TaskType.PENDING, "", None,
        )
    assert photo_count(storage) == 0


def test_a_failed_complete_leaves_no_new_photo_behind(tree, session, storage, monkeypatch) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)
    assert photo_count(storage) == 1
    monkeypatch.setattr(session, "commit", boom)
    with pytest.raises(RuntimeError):
        task_service.complete_task(
            session, storage, task["id"], tree.ids["Mia"], image_bytes(), tree.ids["Ada"]
        )
    assert photo_count(storage) == 1  # only the original before photo


def test_a_photo_that_cannot_be_deleted_is_logged_not_fatal(
    tree, session, storage, monkeypatch, caplog
) -> None:
    task = new_task(tree.clients["Mia"], tree.room_id)

    def locked(key: str) -> None:
        raise PermissionError("locked")

    monkeypatch.setattr(storage, "delete", locked)
    monkeypatch.setattr(session, "commit", boom)
    with caplog.at_level(logging.WARNING), pytest.raises(RuntimeError):
        task_service.complete_task(
            session, storage, task["id"], tree.ids["Mia"], image_bytes(), tree.ids["Ada"]
        )
    assert "Could not delete photo" in caplog.text
