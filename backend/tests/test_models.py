"""The guarantees the database itself makes: defaults, checks and cascades."""

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Membership,
    MembershipStatus,
    Notification,
    Role,
    Room,
    RoomSettings,
    Task,
    TaskCategory,
    TaskEvent,
    TaskStatus,
    TaskType,
    User,
)


@pytest.fixture
def user(session: Session) -> User:
    user = User(email="a@example.com", password_hash="x", display_name="A")
    session.add(user)
    session.flush()
    return user


@pytest.fixture
def room(session: Session, user: User) -> Room:
    room = Room(name="Flat", created_by=user.id)
    session.add(room)
    session.flush()
    return room


def test_room_settings_defaults(session: Session, room: Room) -> None:
    settings = RoomSettings(room_id=room.id)
    session.add(settings)
    session.flush()
    session.refresh(settings)

    assert settings.due_hours == 24
    assert settings.retention_days == 7
    assert settings.require_verification is True
    assert settings.auto_approve_hours == 24
    assert settings.join_approval is False


def test_email_is_unique(session: Session, user: User) -> None:
    session.add(User(email=user.email, password_hash="x", display_name="B"))

    with pytest.raises(IntegrityError):
        session.flush()


def test_database_rejects_unknown_role(session: Session, user: User, room: Room) -> None:
    statement = text(
        "INSERT INTO memberships (room_id, user_id, role, status) "
        "VALUES (:room, :user, 'boss', 'active')"
    )

    with pytest.raises(DBAPIError):
        session.execute(statement, {"room": room.id, "user": user.id})


def test_deleting_a_room_cascades(session: Session, user: User, room: Room) -> None:
    session.add_all(
        [
            RoomSettings(room_id=room.id),
            Membership(
                room_id=room.id,
                user_id=user.id,
                role=Role.OWNER,
                status=MembershipStatus.ACTIVE,
            ),
        ]
    )
    task = Task(
        room_id=room.id,
        type=TaskType.PENDING,
        category=TaskCategory.DISHES,
        reporter_id=user.id,
        responsible_id=user.id,
        status=TaskStatus.OPEN,
    )
    session.add(task)
    session.flush()
    session.add_all(
        [
            TaskEvent(task_id=task.id, actor_id=user.id, to_status=TaskStatus.OPEN),
            Notification(user_id=user.id, task_id=task.id, kind="test"),
        ]
    )
    session.flush()

    session.delete(room)
    session.flush()

    for model in (RoomSettings, Membership, Task, TaskEvent, Notification):
        assert session.scalar(select(func.count()).select_from(model)) == 0


def test_database_accepts_every_task_category(session: Session, user: User, room: Room) -> None:
    for category in TaskCategory:
        session.add(
            Task(
                room_id=room.id,
                type=TaskType.PENDING,
                category=category,
                reporter_id=user.id,
                responsible_id=user.id,
                status=TaskStatus.OPEN,
            )
        )
    session.flush()


def test_database_rejects_unknown_task_category(session: Session, user: User, room: Room) -> None:
    statement = text(
        "INSERT INTO tasks (room_id, type, category, note, reporter_id, responsible_id, status) "
        "VALUES (:room, 'pending', 'gardening', '', :user, :user, 'open')"
    )

    with pytest.raises(DBAPIError):
        session.execute(statement, {"room": room.id, "user": user.id})
