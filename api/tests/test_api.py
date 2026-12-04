from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from byterex.api import routes
from byterex.main import app, create_app
from byterex.settings import Settings
from fakes import FakeDriver


def test_default_app_serves_health_and_disabled_state_without_lerobot(monkeypatch):
    monkeypatch.setenv("BYTEREX_SO101_ENABLED", "false")
    with TestClient(app) as client:
        assert client.get("/v1/health").json() == {"status": "ok"}
        response = client.get("/v1/state")
        assert response.status_code == 200
        assert response.json() == {
            "connection": "disabled",
            "measurement_status": "unavailable",
            "joints": [],
            "last_observed_at": None,
            "connection_error": None,
            "read_error": None,
        }


def test_http_reports_unavailable_during_first_blocking_read(make_controller):
    driver = FakeDriver(pause_on_read=1)
    controller = make_controller(driver)
    with TestClient(create_app(controller)) as client:
        try:
            assert driver.read_paused.wait(3)
            response = client.get("/v1/state")
            assert response.status_code == 200
            assert response.json() == {
                "connection": "connected",
                "measurement_status": "unavailable",
                "joints": [],
                "last_observed_at": None,
                "connection_error": None,
                "read_error": None,
            }
            assert client.get("/v1/health").status_code == 200
        finally:
            driver.release_read.set()
    assert driver.disconnected.is_set()


def test_http_marks_retained_positions_stale_on_age_and_read_failure(make_controller, monkeypatch):
    driver = FakeDriver(pause_on_read=2, fail_on_read=2)
    controller = make_controller(driver)
    with TestClient(create_app(controller)) as client:
        try:
            assert driver.read_paused.wait(3)

            observation = controller.snapshot().observation
            assert observation is not None
            fresh = client.get("/v1/state").json()
            assert fresh["connection"] == "connected"
            assert fresh["measurement_status"] == "fresh"
            assert fresh["read_error"] is None
            assert fresh["connection_error"] is None
            assert datetime.fromisoformat(fresh["last_observed_at"].replace("Z", "+00:00")) == (
                observation.captured_at
            )
            assert fresh["joints"] == [
                {"name": joint.name, "value": joint.value, "unit": joint.unit}
                for joint in observation.joints
            ]

            monkeypatch.setattr(
                routes, "monotonic", lambda: observation.captured_monotonic + 2.0
            )
            assert client.get("/v1/state").json() == {**fresh, "measurement_status": "stale"}

            driver.release_read.set()
            assert driver.disconnected.wait(3)
            failed = client.get("/v1/state").json()
            assert failed == {
                **fresh,
                "connection": "disconnected",
                "measurement_status": "stale",
                "read_error": "ConnectionError: read failed",
            }
        finally:
            driver.release_read.set()


def test_enabled_hardware_requires_port(monkeypatch):
    monkeypatch.setenv("BYTEREX_SO101_ENABLED", "true")
    monkeypatch.delenv("BYTEREX_SO101_PORT", raising=False)
    with pytest.raises(ValidationError, match="BYTEREX_SO101_PORT is required"):
        Settings()


def test_staleness_threshold_must_exceed_poll_interval():
    with pytest.raises(ValidationError, match="BYTEREX_STALE_AFTER_SECONDS must exceed"):
        Settings(poll_interval_seconds=1, stale_after_seconds=1)
