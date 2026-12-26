import hmac

from fastapi import Header, HTTPException, status

from jez_face_api.config import settings

INSECURE_PLACEHOLDER_TOKENS = frozenset({"", "change-this-in-production"})


def require_internal_token(x_internal_token: str | None = Header(default=None)) -> None:
    expected = (settings.INTERNAL_API_TOKEN or "").strip()
    if expected in INSECURE_PLACEHOLDER_TOKENS:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Internal service token is not securely configured",
        )
    if not x_internal_token or not hmac.compare_digest(x_internal_token, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid internal service token",
        )
