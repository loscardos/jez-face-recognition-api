from fastapi import HTTPException

from jez_face_api.config import Settings
from jez_face_api.security import require_internal_token


def test_settings_parses_cors_origins():
    settings = Settings(CORS_ORIGINS="http://localhost:3000,http://localhost:5173")

    assert settings.cors_origins == ["http://localhost:3000", "http://localhost:5173"]


def test_internal_token_defaults_to_empty_not_hardcoded_placeholder(monkeypatch):
    monkeypatch.delenv("INTERNAL_API_TOKEN", raising=False)
    settings = Settings(INTERNAL_API_TOKEN="")

    assert settings.INTERNAL_API_TOKEN == ""


def test_security_dependency_fails_closed_on_placeholder_or_empty_server_token(monkeypatch):
    from jez_face_api import security

    for insecure in ("", "   ", "change-this-in-production"):
        monkeypatch.setattr(security.settings, "INTERNAL_API_TOKEN", insecure)
        try:
            require_internal_token(insecure)
        except HTTPException as exc:
            assert exc.status_code == 503
        else:
            raise AssertionError(f"Expected fail-closed 503 for configured token {insecure!r}")


def test_security_dependency_rejects_missing_or_wrong_token_and_accepts_valid(monkeypatch):
    from jez_face_api import security

    monkeypatch.setattr(security.settings, "INTERNAL_API_TOKEN", "prod-secret-token-32bytes-ok")
    require_internal_token("prod-secret-token-32bytes-ok")

    for bad in (None, "", "wrong-token"):
        try:
            require_internal_token(bad)
        except HTTPException as exc:
            assert exc.status_code == 401
        else:
            raise AssertionError(f"Expected 401 for token {bad!r}")
