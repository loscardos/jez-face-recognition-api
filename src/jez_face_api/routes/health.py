import hashlib
import hmac
from datetime import datetime, timezone

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import JSONResponse

from jez_face_api.cache import face_template_cache
from jez_face_api.config import settings
from jez_face_api.routes import faces

router = APIRouter()


@router.get("/health")
@router.get("/health/live")
def health_check() -> dict[str, str]:
    return {
        "status": "healthy",
        "service": "face_recognition",
        "version": "0.1.0",
    }


@router.get("/health/ready")
def readiness_check() -> JSONResponse:
    backend_state, model_loaded, _ = faces.backend_status_snapshot()
    cached_templates = len(face_template_cache.snapshot().user_ids)
    if backend_state == "unavailable":
        return JSONResponse(
            status_code=503,
            headers={"Cache-Control": "no-store"},
            content={
                "status": "not_ready",
                "service": "sz-face-recognition-api",
                "reason": "model_backend_unavailable",
                "backend_state": backend_state,
                "model_loaded": False,
                "cached_templates": cached_templates,
            },
        )
    if settings.FACE_PRELOAD_MODEL and not model_loaded:
        return JSONResponse(
            status_code=503,
            headers={"Cache-Control": "no-store"},
            content={
                "status": "not_ready",
                "service": "sz-face-recognition-api",
                "reason": "model_not_loaded",
                "backend_state": backend_state,
                "model_loaded": False,
                "cached_templates": cached_templates,
            },
        )
    return JSONResponse(
        status_code=200,
        headers={"Cache-Control": "no-store"},
        content={
            "status": "ready",
            "service": "sz-face-recognition-api",
            "backend_state": backend_state,
            "model_loaded": model_loaded,
            "cached_templates": cached_templates,
        },
    )


def _valid_system_health_token(supplied: str | None) -> bool:
    expected = settings.SYSTEM_HEALTH_READ_TOKEN
    if not expected or not supplied or len(supplied) > 256 or len(expected) > 256:
        return False
    return hmac.compare_digest(
        hashlib.sha256(supplied.encode("utf-8")).digest(),
        hashlib.sha256(expected.encode("utf-8")).digest(),
    )


@router.get("/internal/system-health/v1", include_in_schema=False)
def system_health(
    x_system_health_token: str | None = Header(default=None, alias="X-System-Health-Token"),
) -> JSONResponse:
    if not _valid_system_health_token(x_system_health_token):
        raise HTTPException(status_code=401, detail="Unauthorized")

    now = datetime.now(timezone.utc).isoformat()
    backend_state, model_loaded, _ = faces.backend_status_snapshot()
    snapshot = face_template_cache.snapshot()
    cached_templates = len(snapshot.user_ids)

    if backend_state == "unavailable":
        model_check = {
            "key": "model_backend",
            "status": "critical",
            "reason_code": "model_backend_unavailable",
            "reason": "Face recognition backend failed to initialize.",
            "evidence_at": now,
        }
    elif model_loaded:
        model_check = {
            "key": "model_backend",
            "status": "healthy",
            "reason_code": "model_loaded",
            "reason": "Face recognition model is loaded and ready.",
            "evidence_at": now,
        }
    elif settings.FACE_PRELOAD_MODEL:
        model_check = {
            "key": "model_backend",
            "status": "critical",
            "reason_code": "model_not_preloaded",
            "reason": "FACE_PRELOAD_MODEL is enabled but model is not loaded.",
            "evidence_at": now,
        }
    else:
        model_check = {
            "key": "model_backend",
            "status": "warning",
            "reason_code": "model_cold_lazy",
            "reason": "Model is in lazy cold state (FACE_PRELOAD_MODEL=false).",
            "evidence_at": now,
        }

    if cached_templates > 0:
        cache_check = {
            "key": "template_cache",
            "status": "healthy",
            "reason_code": "templates_loaded",
            "reason": f"Face template cache loaded with {cached_templates} users.",
            "evidence_at": now,
            "total": cached_templates,
        }
    else:
        cache_check = {
            "key": "template_cache",
            "status": "warning",
            "reason_code": "template_cache_empty",
            "reason": "Face template cache currently contains 0 users.",
            "evidence_at": now,
            "total": 0,
        }

    checks = [model_check, cache_check]
    statuses = [c["status"] for c in checks]
    overall = (
        "critical"
        if "critical" in statuses
        else "warning"
        if "warning" in statuses
        else "unknown"
        if "unknown" in statuses
        else "healthy"
    )
    return JSONResponse(
        status_code=200,
        headers={"Cache-Control": "no-store"},
        content={
            "service": "sz-face-recognition-api",
            "status": overall,
            "checked_at": now,
            "checks": checks,
        },
    )
