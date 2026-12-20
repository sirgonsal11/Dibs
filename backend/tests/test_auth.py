from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User
from app.services import auth

ACCOUNT = {
    "email": "sam@example.com",
    "password": "correct-horse",
    "display_name": "Sam",
}
CREDENTIALS = {"email": ACCOUNT["email"], "password": ACCOUNT["password"]}


@pytest.fixture
def registered(client: TestClient) -> dict:
    response = client.post("/auth/register", json=ACCOUNT)
    assert response.status_code == 201
    return response.json()


def test_register_returns_user_without_password(registered: dict) -> None:
    assert registered == {
        "id": registered["id"],
        "email": ACCOUNT["email"],
        "display_name": "Sam",
    }


def test_password_is_stored_hashed(registered: dict, session: Session) -> None:
    user = session.scalar(select(User).where(User.id == registered["id"]))

    assert user.password_hash.startswith("$argon2")
    assert ACCOUNT["password"] not in user.password_hash


@pytest.mark.parametrize("email", ["sam@example.com", "SAM@Example.com"])
def test_duplicate_email_is_rejected(
    client: TestClient, registered: dict, email: str
) -> None:
    response = client.post("/auth/register", json={**ACCOUNT, "email": email})

    assert response.status_code == 409


@pytest.mark.parametrize(
    "change",
    [{"email": "not-an-email"}, {"password": "short"}, {"display_name": "   "}],
)
def test_invalid_registration_is_rejected(client: TestClient, change: dict) -> None:
    response = client.post("/auth/register", json={**ACCOUNT, **change})

    assert response.status_code == 422


def test_login_sets_an_http_only_cookie_for_7_days(
    client: TestClient, registered: dict
) -> None:
    response = client.post("/auth/login", json=CREDENTIALS)

    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("access_token=")
    assert "httponly" in cookie
    assert "max-age=604800" in cookie
    assert "samesite=lax" in cookie


@pytest.mark.parametrize(
    "credentials",
    [
        {**CREDENTIALS, "password": "wrong-password"},
        {**CREDENTIALS, "email": "nobody@example.com"},
    ],
)
def test_bad_credentials_give_the_same_error(
    client: TestClient, registered: dict, credentials: dict
) -> None:
    response = client.post("/auth/login", json=credentials)

    assert response.status_code == 401
    assert response.json() == {"detail": "Wrong email or password"}
    assert "set-cookie" not in response.headers


def test_me_requires_login(client: TestClient) -> None:
    assert client.get("/me").status_code == 401


def test_me_returns_the_logged_in_user(client: TestClient, registered: dict) -> None:
    client.post("/auth/login", json=CREDENTIALS)

    response = client.get("/me")

    assert response.status_code == 200
    assert response.json() == registered


def test_forged_token_is_rejected(client: TestClient, registered: dict) -> None:
    claims = {
        "sub": str(registered["id"]),
        "exp": datetime.now(timezone.utc) + timedelta(days=1),
    }
    client.cookies.set("access_token", jwt.encode(claims, "x" * 32, algorithm="HS256"))

    assert client.get("/me").status_code == 401


def test_expired_token_is_rejected(client: TestClient, registered: dict) -> None:
    long_ago = datetime.now(timezone.utc) - auth.TOKEN_LIFETIME - timedelta(minutes=1)
    client.cookies.set("access_token", auth.create_token(registered["id"], long_ago))

    assert client.get("/me").status_code == 401


def test_logout_clears_the_cookie(client: TestClient, registered: dict) -> None:
    client.post("/auth/login", json=CREDENTIALS)

    assert client.post("/auth/logout").status_code == 204
    assert client.get("/me").status_code == 401


def test_logout_requires_login(client: TestClient) -> None:
    assert client.post("/auth/logout").status_code == 401
