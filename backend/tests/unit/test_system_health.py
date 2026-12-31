import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


class TestPool:
    pass


def make_client() -> TestClient:
    settings = Settings(_env_file=None, app_env="test", app_version="test-version")
    return TestClient(create_app(settings, db_pool=TestPool()))


def test_health_reports_service_without_dependency_disclosure() -> None:
    with make_client() as client:
        response = client.get("/system/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "chainshield-api",
        "environment": "test",
        "version": "test-version",
    }


def test_readiness_returns_503_when_a_dependency_is_down(monkeypatch) -> None:
    async def fake_checks(_settings):
        return {"postgres": True, "neo4j": False, "valkey": True}

    monkeypatch.setattr("app.api.system.check_dependencies", fake_checks)
    with make_client() as client:
        response = client.get("/system/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"postgres": True, "neo4j": False, "valkey": True},
    }


def test_readiness_returns_200_when_all_dependencies_are_healthy(monkeypatch) -> None:
    async def fake_checks(_settings):
        return {"postgres": True, "neo4j": True, "valkey": True}

    monkeypatch.setattr("app.api.system.check_dependencies", fake_checks)
    with make_client() as client:
        response = client.get("/system/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_production_settings_reject_weak_or_missing_secrets(monkeypatch) -> None:
    for name in (
        "APP_SECRET_KEY",
        "POSTGRES_PASSWORD",
        "NEO4J_PASSWORD",
        "VALKEY_PASSWORD",
    ):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production")


def test_cors_origins_are_parsed_without_empty_entries() -> None:
    settings = Settings(_env_file=None, cors_origins="http://localhost:3000, ,http://127.0.0.1:3000")

    assert settings.cors_origin_list == [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

def test_empty_optional_ethereum_ingestion_start_block_is_ignored(monkeypatch) -> None:
    monkeypatch.setenv("ETHEREUM_INGESTION_START_BLOCK", "")

    settings = Settings(_env_file=None)

    assert settings.ethereum_ingestion_start_block is None
