"""Tests run against a separate MySQL database, rolled back after each test."""

import os
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
# Tests call the job functions directly; the timer must not run behind their back.
os.environ.setdefault("SCHEDULER_ENABLED", "false")

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.main import app
from app.routers.deps import get_storage
from app.storage import LocalStorage
from tests.helpers import build_tree


def alembic_config(url: str) -> Config:
    config = Config(Path(__file__).parents[1] / "alembic.ini")
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    url = get_settings().test_database_url
    # Refuse to run against anything that is not clearly a test database.
    if not (make_url(url).database or "").endswith("_test"):
        pytest.exit("TEST_DATABASE_URL must name a database ending in _test")
    command.upgrade(alembic_config(url), "head")
    engine = create_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with engine.connect() as connection:
        transaction = connection.begin()
        # Commits inside the code under test become savepoints.
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def storage(tmp_path: Path) -> LocalStorage:
    """Photos go to a temporary folder that disappears after each test."""
    return LocalStorage(tmp_path / "photos")


@pytest.fixture
def client(session: Session, storage: LocalStorage) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_storage] = lambda: storage
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def tree(session: Session, client: TestClient) -> SimpleNamespace:
    """A room with a known admin tree. See helpers.build_tree."""
    return build_tree(session)


@pytest.fixture
def make_client(client: TestClient) -> Callable[[str], TestClient]:
    """Registers and logs in a new user, returning a client with its own cookies.

    The user's details are on the returned client as `.user`.
    """

    def make(name: str) -> TestClient:
        other = TestClient(app)
        account = {
            "email": f"{name.lower()}@example.com",
            "password": "correct-horse",
            "display_name": name,
        }
        registered = other.post("/auth/register", json=account)
        assert registered.status_code == 201
        assert other.post("/auth/login", json=account).status_code == 200
        other.user = registered.json()
        return other

    return make
