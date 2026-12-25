import threading

from fastapi.testclient import TestClient

from app import main as main_module
from app.core.config import Settings


class FakePool:
    pass


def make_settings(enabled: bool) -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        ethereum_ingestion_enabled=enabled,
    )


def test_worker_is_not_started_when_ingestion_is_disabled(monkeypatch):
    def unexpected_worker(*args, **kwargs):
        raise AssertionError("Worker must not start when ingestion is disabled")

    monkeypatch.setattr(
        main_module,
        "run_ethereum_ingestion_worker",
        unexpected_worker,
    )

    application = main_module.create_app(
        settings=make_settings(False),
        db_pool=FakePool(),
    )

    with TestClient(application):
        assert not hasattr(
            application.state,
            "ethereum_ingestion_task",
        )


def test_worker_starts_and_stops_with_application(monkeypatch):
    started = threading.Event()
    stopped = threading.Event()

    async def fake_worker(pool, settings, stop_event):
        started.set()
        await stop_event.wait()
        stopped.set()

    monkeypatch.setattr(
        main_module,
        "run_ethereum_ingestion_worker",
        fake_worker,
    )

    application = main_module.create_app(
        settings=make_settings(True),
        db_pool=FakePool(),
    )

    with TestClient(application):
        assert started.wait(timeout=2)
        assert application.state.ethereum_ingestion_task is not None

    assert stopped.wait(timeout=2)
