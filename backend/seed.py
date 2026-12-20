"""Fills the database with a demo flat so the whole chore loop can be tried at once.

    python seed.py            # add the demo flat (does nothing if it already exists)
    python seed.py --reset    # remove the demo flat and its users first, then add it

Everything goes through the same services the API uses. The demo accounts are
for local use only: they all share the password below.
"""

import argparse
from datetime import timedelta
from io import BytesIO

from PIL import Image, ImageDraw
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.config import get_settings
from app.db import SessionLocal
from app.jobs.reminders import send_reminders
from app.models import Role, Room, Task, TaskCategory, TaskType, User
from app.services import auth, invites, members, rooms
from app.services import tasks as task_service
from app.storage import LocalStorage, Storage

PASSWORD = "demo-password"
ROOM_NAME = "Demo Flat"
PEOPLE = ["Alex Rivera", "Blake Chen", "Casey Morgan", "Dana Okafor"]


def email_for(name: str) -> str:
    return f"{name.split()[0].lower()}@example.com"


def photo(label: str, color: str) -> bytes:
    """A small stand-in picture, so the demo needs no real photos."""
    image = Image.new("RGB", (640, 480), color)
    ImageDraw.Draw(image).text((24, 24), label, fill="white")
    output = BytesIO()
    image.save(output, "JPEG")
    return output.getvalue()


def reset(session: Session, storage: Storage) -> None:
    """Removes the demo flat, its photos and the demo users."""
    room_ids = session.scalars(select(Room.id).where(Room.name == ROOM_NAME)).all()
    users = session.scalars(select(User).where(User.email.in_([email_for(n) for n in PEOPLE])))
    user_ids = [user.id for user in users]
    for room_id in room_ids:
        for task in session.scalars(select(Task).where(Task.room_id == room_id)):
            for key in (task.before_photo, task.after_photo):
                if key:
                    storage.delete(key)
        session.delete(session.get(Room, room_id))
    session.flush()
    for user_id in user_ids:
        session.delete(session.get(User, user_id))
    session.commit()


def seed(session: Session, storage: Storage) -> dict:
    """Creates the demo flat. Returns the room id and each person's user id."""
    users = {
        name.split()[0]: auth.register(session, email_for(name), PASSWORD, name)
        for name in PEOPLE
    }
    alex, blake, casey, dana = (users[n] for n in ("Alex", "Blake", "Casey", "Dana"))

    room = rooms.create_room(session, alex.id, ROOM_NAME)
    invite = invites.create_invite(session, room.id, alex.id, max_uses=None, expires_in_days=7)
    for person in (blake, casey, dana):
        invites.join(session, person.id, code=invite.code)
    members.change_role(session, room.id, alex.id, blake.id, Role.ADMIN)

    def post(user, category, label, color, **options):
        return task_service.create_task(
            session,
            storage,
            room.id,
            user.id,
            photo(label, color),
            category,
            options.pop("task_type", TaskType.PENDING),
            options.pop("note", ""),
            options.pop("due_hours", None),
        )

    def clean(task, by, verifier=None):
        return task_service.complete_task(
            session,
            storage,
            task.id,
            by.id,
            photo("after", "seagreen"),
            verifier.id if verifier else None,
        )

    def back_date(task, hours_ago: float, took_hours: float | None = None) -> None:
        """Pretends the task was posted `hours_ago` ago (and took `took_hours`)."""
        posted = utcnow() - timedelta(hours=hours_ago)
        values = {"created_at": posted, "due_at": posted + timedelta(hours=24)}
        if took_hours is not None:
            values["completed_at"] = values["resolved_at"] = posted + timedelta(hours=took_hours)
        session.execute(update(Task).where(Task.id == task.id).values(**values))
        session.commit()

    # Finished work, a few days old, so the stats have something to show.
    old = post(casey, TaskCategory.DISHES, "dishes", "slategray", note="Pans from Sunday")
    clean(old, casey, verifier=blake)
    task_service.approve_task(session, old.id, blake.id)
    back_date(old, hours_ago=72, took_hours=3)

    helped = post(dana, TaskCategory.DISHES, "dishes", "slategray", note="Dinner for six")
    clean(helped, casey)
    task_service.approve_task(session, helped.id, dana.id)
    back_date(helped, hours_ago=50, took_hours=6)

    # Work in progress, one of each state.
    post(casey, TaskCategory.DISHES, "dishes", "slategray", note="Left the lasagne tray to soak")
    overdue = post(dana, TaskCategory.LAUNDRY, "laundry", "steelblue", note="Towels on the floor")
    back_date(overdue, hours_ago=30)
    awaiting_alex = post(casey, TaskCategory.VACUUM, "vacuum", "peru", note="Hallway")
    clean(awaiting_alex, casey, verifier=alex)
    awaiting_dana = post(dana, TaskCategory.DISHES, "dishes", "slategray")
    clean(awaiting_dana, blake)
    post(alex, TaskCategory.TRASH, "trash", "darkolivegreen", task_type=TaskType.LOG,
         note="Took the bins out")
    mistake = post(blake, TaskCategory.CUSTOM, "oops", "firebrick", note="Posted by mistake")
    task_service.cancel_task(session, mistake.id, blake.id)

    send_reminders(session, utcnow())  # the overdue laundry gets its reminder
    return {"room_id": room.id, "users": {name: user.id for name, user in users.items()}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--reset", action="store_true", help="remove the demo flat first")
    args = parser.parse_args()

    storage = LocalStorage(get_settings().storage_dir)
    with SessionLocal() as session:
        if args.reset:
            reset(session, storage)
        elif session.scalar(select(User).where(User.email == email_for(PEOPLE[0]))):
            print("The demo flat already exists. Run with --reset to rebuild it.")
            return
        seed(session, storage)

    print(f"Seeded '{ROOM_NAME}'. Log in at http://localhost:8000/docs (POST /auth/login) with:")
    for name in PEOPLE:
        print(f"  {email_for(name)}  /  {PASSWORD}")


if __name__ == "__main__":
    main()
