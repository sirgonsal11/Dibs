from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Membership, MembershipStatus, Role


def make_room(client: TestClient, name: str = "Flat") -> dict:
    response = client.post("/rooms", json={"name": name})
    assert response.status_code == 201
    return response.json()


def add_member(
    session: Session, room_id: int, client: TestClient, role: Role = Role.MEMBER
) -> None:
    """Puts a user in a room directly, without going through an invite."""
    session.add(
        Membership(
            room_id=room_id,
            user_id=client.user["id"],
            role=role,
            status=MembershipStatus.ACTIVE,
        )
    )
    session.flush()
