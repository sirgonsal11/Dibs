from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session


def test_health_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_reports_database_down(
    client: TestClient, session: Session, monkeypatch
) -> None:
    def fail(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("down"))

    monkeypatch.setattr(session, "execute", fail)

    assert client.get("/health").status_code == 503


def test_tests_use_the_test_database(session: Session) -> None:
    assert session.scalar(text("SELECT DATABASE()")).endswith("_test")
