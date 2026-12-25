import secrets

from fastapi import Response

from app.core.config import settings

# Scoped to the one endpoint that needs it, not "/" like the access token —
# narrows which requests the browser ever attaches this cookie to.
REFRESH_TOKEN_COOKIE_PATH = "/api/v1/auth/refresh"

CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "x-csrf-token"


def set_auth_cookies(response: Response, *, access_token: str, refresh_token: str) -> None:
    """Issues httpOnly cookies alongside the existing JSON-body tokens.
    Transitional (see deferred_scope_auth_security memory): the backend
    only reads these as a fallback behind the Authorization header so far,
    and nothing should stop working if a client ignores them entirely —
    this is additive, not a replacement, until the frontend is ready to
    switch over.

    Also issues a double-submit CSRF cookie alongside them — deliberately
    NOT httpOnly, since the frontend has to be able to read it and echo it
    back as a header. It only matters once a client is actually
    cookie-authenticated (see csrf.py's enforcement, which is a no-op for
    the still-current header-only frontend)."""
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
        max_age=settings.access_token_expire_minutes * 60,
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path=REFRESH_TOKEN_COOKIE_PATH,
        max_age=settings.refresh_token_expire_days * 86400,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=secrets.token_urlsafe(32),
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
        max_age=settings.access_token_expire_minutes * 60,
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path=REFRESH_TOKEN_COOKIE_PATH)
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/")
