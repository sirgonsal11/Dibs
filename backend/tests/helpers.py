from io import BytesIO
from types import SimpleNamespace

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.main import app
from app.models import (
    Membership,
    MembershipStatus,
    Role,
    Room,
    RoomSettings,
    Task,
    TaskCategory,
    TaskStatus,
    TaskType,
    User,
)
from app.services import auth


def image_bytes(fmt: str = "JPEG", size=(64, 48), mode: str = "RGB", exif=None) -> bytes:
    image = Image.new(mode, size, "red" if mode != "1" else 1)
    output = BytesIO()
    options = {"exif": exif} if exif is not None else {}
    image.save(output, fmt, **options)
    return output.getvalue()


def photo_file(data: bytes | None = None, name: str = "photo.png") -> tuple:
    """A multipart file entry for the `photo` field."""
    return (name, data if data is not None else image_bytes("PNG"), "image/png")


def make_room(client: TestClient, name: str = "Flat") -> dict:
    response = client.post("/rooms", json={"name": name})
    assert response.status_code == 201
    return response.json()


def add_member(
    session: Session,
    room_id: int,
    client: TestClient,
    role: Role = Role.MEMBER,
    promoted_by: int | None = None,
    status: MembershipStatus = MembershipStatus.ACTIVE,
) -> None:
    """Puts a user in a room directly, without going through an invite."""
    session.add(
        Membership(
            room_id=room_id,
            user_id=client.user["id"],
            role=role,
            promoted_by=promoted_by,
            status=status,
        )
    )
    session.flush()


def make_task(
    session: Session,
    room_id: int,
    user_id: int,
    before_photo: str | None = None,
    after_photo: str | None = None,
) -> Task:
    """An open task, inserted directly (the task endpoints come in step 7)."""
    task = Task(
        room_id=room_id,
        type=TaskType.PENDING,
        category=TaskCategory.DISHES,
        reporter_id=user_id,
        responsible_id=user_id,
        status=TaskStatus.OPEN,
        before_photo=before_photo,
        after_photo=after_photo,
    )
    session.add(task)
    session.flush()
    return task


def new_user(session: Session, name: str) -> User:
    user = User(
        email=f"{name.lower()}@example.com", password_hash="unused", display_name=name
    )
    session.add(user)
    session.flush()
    return user


def client_for(user: User) -> TestClient:
    """A client logged in as this user, without paying for a password check."""
    client = TestClient(app)
    client.cookies.set("access_token", auth.create_token(user.id))
    return client


def build_tree(session: Session) -> SimpleNamespace:
    """A room with this admin tree, one plain member and one pending request.

        Owen (owner)
        |-- Ada (admin)
        |     `-- Bo (admin)
        |           `-- Cy (admin)
        `-- Dee (admin)
        Mia (member), Ned (pending)
    """
    users = {
        name: new_user(session, name)
        for name in ("Owen", "Ada", "Bo", "Cy", "Dee", "Mia", "Ned")
    }
    ids = {name: user.id for name, user in users.items()}

    room = Room(name="Flat", created_by=ids["Owen"])
    session.add(room)
    session.flush()
    session.add(RoomSettings(room_id=room.id))

    rows = [
        ("Owen", Role.OWNER, None, MembershipStatus.ACTIVE),
        ("Ada", Role.ADMIN, "Owen", MembershipStatus.ACTIVE),
        ("Bo", Role.ADMIN, "Ada", MembershipStatus.ACTIVE),
        ("Cy", Role.ADMIN, "Bo", MembershipStatus.ACTIVE),
        ("Dee", Role.ADMIN, "Owen", MembershipStatus.ACTIVE),
        ("Mia", Role.MEMBER, None, MembershipStatus.ACTIVE),
        ("Ned", Role.MEMBER, None, MembershipStatus.PENDING),
    ]
    for name, role, promoter, status in rows:
        session.add(
            Membership(
                room_id=room.id,
                user_id=ids[name],
                role=role,
                promoted_by=ids[promoter] if promoter else None,
                status=status,
            )
        )
    session.flush()

    return SimpleNamespace(
        room_id=room.id,
        ids=ids,
        clients={name: client_for(user) for name, user in users.items()},
    )
