from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

import app.db.init_db as init_db_module
from app.main import app


def _database_unavailable(*args, **kwargs):
    raise OperationalError(
        "CREATE TABLE users",
        {},
        ConnectionRefusedError(111, "Connection refused"),
    )


def test_init_db_returns_false_when_database_is_unavailable(monkeypatch):
    monkeypatch.setattr(
        init_db_module.Base.metadata, "create_all", _database_unavailable
    )

    assert init_db_module.init_db() is False


def test_app_startup_does_not_connect_to_the_database(monkeypatch):
    calls = []

    def record_database_call(*args, **kwargs):
        calls.append(True)
        raise AssertionError("App startup must not connect to the database")

    monkeypatch.setattr(
        init_db_module.Base.metadata, "create_all", record_database_call
    )

    with TestClient(app) as client:
        health = client.get("/api/health")
        languages = client.get("/api/tools/image-to-text/languages")

    assert calls == []
    assert health.status_code == 200
    assert health.json() == {"status": "healthy"}
    assert languages.status_code == 200
    assert languages.json()["languages"][0]["code"] == "khm+eng"
