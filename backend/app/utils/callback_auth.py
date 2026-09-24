import hmac

from fastapi import Header, HTTPException, status

from app.config import settings


def require_callback_token(x_callback_token: str | None = Header(default=None)) -> None:
    """Admit a callback only when it carries the shared callback token.

    The subscribers and the backend read the same CALLBACK_TOKEN from the
    environment. A deployment that has not set one gets a clear 503 rather
    than an open endpoint.
    """
    if not settings.callback_token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Callbacks are not configured; set CALLBACK_TOKEN",
        )
    if not x_callback_token or not hmac.compare_digest(
        x_callback_token, settings.callback_token
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid callback token is required",
        )
