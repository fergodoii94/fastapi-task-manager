from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.main import app


def test_liveness_check_does_not_require_database(client):
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_check_confirms_database_connection(client):
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_readiness_check_returns_503_when_database_query_fails(client, monkeypatch):
    def fail_execute(self, statement, *args, **kwargs):
        raise SQLAlchemyError("private database details")

    monkeypatch.setattr(Session, "execute", fail_execute)
    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
