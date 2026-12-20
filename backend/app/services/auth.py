"""Accounts, password hashing and login tokens."""

from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import EmailTaken, NotLoggedIn, WrongCredentials
from app.models import User

TOKEN_LIFETIME = timedelta(days=7)
_ALGORITHM = "HS256"
_hasher = PasswordHasher()
# Checked when the email is unknown, so both failures take about as long.
_DUMMY_HASH = _hasher.hash("no such user")


def register(session: Session, email: str, password: str, display_name: str) -> User:
    user = User(
        email=email.lower(),
        password_hash=_hasher.hash(password),
        display_name=display_name,
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        # The unique constraint decides, so two simultaneous sign-ups are safe.
        session.rollback()
        raise EmailTaken() from None
    return user


def authenticate(session: Session, email: str, password: str) -> User:
    user = session.scalar(select(User).where(User.email == email.lower()))
    try:
        _hasher.verify(user.password_hash if user else _DUMMY_HASH, password)
    except VerificationError:
        raise WrongCredentials() from None
    if user is None:
        raise WrongCredentials()
    return user


def create_token(user_id: int, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "iat": now, "exp": now + TOKEN_LIFETIME}
    return jwt.encode(claims, get_settings().jwt_secret, algorithm=_ALGORITHM)


def user_from_token(session: Session, token: str) -> User:
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        raise NotLoggedIn() from None
    user = session.get(User, user_id)
    if user is None:
        raise NotLoggedIn()
    return user
