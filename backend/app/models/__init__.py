"""Importing this package registers every table on Base.metadata."""

from app.models.base import Base
from app.models.invite import Invite
from app.models.membership import Membership, MembershipStatus, Role
from app.models.notification import Notification
from app.models.room import Room
from app.models.room_settings import RoomSettings
from app.models.task import Task, TaskCategory, TaskStatus, TaskType
from app.models.task_event import TaskEvent
from app.models.user import User

__all__ = [
    "Base",
    "Invite",
    "Membership",
    "MembershipStatus",
    "Notification",
    "Role",
    "Room",
    "RoomSettings",
    "Task",
    "TaskCategory",
    "TaskEvent",
    "TaskStatus",
    "TaskType",
    "User",
]
