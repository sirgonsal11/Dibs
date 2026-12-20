from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.models import User
from app.routers.deps import AUTH_COOKIE, get_current_user
from app.schemas.auth import LoginRequest, RegisterRequest, UserResponse
from app.services import auth

router = APIRouter(tags=["auth"])


def _cookie_options() -> dict:
    return {
        "httponly": True,
        "samesite": "lax",
        "secure": get_settings().cookie_secure,
    }


@router.post("/auth/register", response_model=UserResponse, status_code=201)
def register(body: RegisterRequest, session: Session = Depends(get_session)) -> User:
    """Creates an account. The email must be new (409 if taken); the password needs 8 or more characters."""
    return auth.register(session, body.email, body.password, body.display_name)


@router.post("/auth/login", response_model=UserResponse)
def login(
    body: LoginRequest,
    response: Response,
    session: Session = Depends(get_session),
) -> User:
    """Checks the email and password and sets the login cookie, valid for 7 days. Do this first in /docs, then try the other routes."""
    user = auth.authenticate(session, body.email, body.password)
    response.set_cookie(
        AUTH_COOKIE,
        auth.create_token(user.id),
        max_age=int(auth.TOKEN_LIFETIME.total_seconds()),
        **_cookie_options(),
    )
    return user


@router.post("/auth/logout", status_code=204)
def logout(response: Response, _: User = Depends(get_current_user)) -> None:
    """Clears the login cookie."""
    response.delete_cookie(AUTH_COOKIE, **_cookie_options())


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)) -> User:
    """The logged-in user."""
    return user
