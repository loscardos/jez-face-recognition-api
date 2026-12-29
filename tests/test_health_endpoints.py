from fastapi.testclient import TestClient

from jez_face_api.app import create_app
from jez_face_api.config import settings
from jez_face_api.routes import faces


class LoadedFakeBackend:
    def model_info(self) -> dict:
        return {"backend": "insightface", "model_name": "buffalo_m", "loaded": True}


def test_health_live_is_always_200():
    client = TestClient(create_app())
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_readiness_returns_503_when_backend_unavailable(monkeypatch):
    monkeypatch.setattr(settings, "INTERNAL_API_TOKEN", "test-internal-token")
    monkeypatch.setattr(faces, "_backend", faces.UnavailableBackend("insightface", RuntimeError("missing weights")))
    client = TestClient(create_app())

    ready = client.get("/health/ready")
    assert ready.status_code == 503
    assert ready.json()["reason"] == "model_backend_unavailable"

    status_resp = client.get("/api/v1/faces/status", headers={"X-Internal-Token": settings.INTERNAL_API_TOKEN})
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "unavailable"


def test_readiness_returns_503_when_preload_enabled_and_model_unloaded(monkeypatch):
    monkeypatch.setattr(settings, "FACE_PRELOAD_MODEL", True)
    monkeypatch.setattr(faces, "_backend", None)
    client = TestClient(create_app())

    ready = client.get("/health/ready")
    assert ready.status_code == 503
    assert ready.json()["reason"] == "model_not_loaded"


def test_lifespan_preloads_model_when_flag_enabled(monkeypatch):
    called = {"count": 0}

    def fake_get_backend():
        called["count"] += 1
        faces._backend = LoadedFakeBackend()
        return faces._backend

    monkeypatch.setattr(settings, "FACE_PRELOAD_MODEL", True)
    monkeypatch.setattr(faces, "_backend", None)
    monkeypatch.setattr(faces, "get_backend", fake_get_backend)

    with TestClient(create_app()) as client:
        assert called["count"] == 1
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["model_loaded"] is True


def test_system_health_token_guard_and_contract(monkeypatch):
    monkeypatch.setattr(settings, "SYSTEM_HEALTH_READ_TOKEN", "face-health-secret")
    monkeypatch.setattr(settings, "FACE_PRELOAD_MODEL", True)
    monkeypatch.setattr(faces, "_backend", LoadedFakeBackend())
    faces.face_template_cache.reload_from_users_face_data({101: {"samples": [[1.0, 0.0, 0.0]]}})
    client = TestClient(create_app())

    assert client.get("/internal/system-health/v1").status_code == 401
    assert client.get("/internal/system-health/v1", headers={"X-System-Health-Token": "wrong"}).status_code == 401

    ok = client.get("/internal/system-health/v1", headers={"X-System-Health-Token": "face-health-secret"})
    assert ok.status_code == 200
    body = ok.json()
    assert body["service"] == "sz-face-recognition-api"
    assert body["status"] == "healthy"
    assert len(body["checks"]) == 2

    faces.face_template_cache.reload_from_users_face_data({})
    degraded = client.get("/internal/system-health/v1", headers={"X-System-Health-Token": "face-health-secret"})
    assert degraded.status_code == 200
    assert degraded.json()["status"] == "warning"

    monkeypatch.setattr(faces, "_backend", faces.UnavailableBackend("insightface", RuntimeError("boom")))
    critical = client.get("/internal/system-health/v1", headers={"X-System-Health-Token": "face-health-secret"})
    assert critical.status_code == 200
    assert critical.json()["status"] == "critical"
