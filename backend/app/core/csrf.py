import secrets

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.cookies import CSRF_COOKIE_NAME, CSRF_HEADER_NAME

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

# Endpoints callable without an existing cookie session — either they're how
# a session gets established in the first place (bootstrap/login), or they
# authenticate via a different, single-purpose token entirely (mfa/verify's
# short-lived challenge token, refresh's own refresh_token cookie, the
# forgot/reset/verify-email flows' emailed tokens) rather than the
# access_token cookie this check is actually guarding.
EXEMPT_PATHS = {
    "/api/v1/auth/bootstrap",
    "/api/v1/auth/login",
    "/api/v1/auth/mfa/verify",
    "/api/v1/auth/refresh",
    "/api/v1/auth/forgot-password",
    "/api/v1/auth/reset-password",
    "/api/v1/auth/verify-email",
}


class CSRFMiddleware(BaseHTTPMiddleware):
    """Double-submit CSRF check: a mutating request from a cookie-
    authenticated client must echo the csrf_token cookie's value back as a
    header, which only same-origin JS can read (the cookie isn't httpOnly,
    but a cross-site attacker page can't read it either — the browser's
    same-origin policy blocks that, not the cookie's own flags).

    Deliberately a no-op for anything that isn't actually cookie-
    authenticated (no access_token cookie present on the request) — the
    current frontend and test suite both still authenticate purely via the
    Authorization header while the httpOnly-cookies migration is in
    progress, and header-based auth was never vulnerable to CSRF in the
    first place (a cross-site request can't forge an Authorization header
    the way it can rely on cookies auto-attaching)."""

    async def dispatch(self, request: Request, call_next):
        if request.method not in SAFE_METHODS and request.url.path not in EXEMPT_PATHS:
            access_cookie = request.cookies.get("access_token")
            if access_cookie:
                csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
                csrf_header = request.headers.get(CSRF_HEADER_NAME)
                if (
                    not csrf_cookie
                    or not csrf_header
                    or not secrets.compare_digest(csrf_cookie, csrf_header)
                ):
                    return JSONResponse(
                        status_code=403, content={"detail": "CSRF token missing or invalid"}
                    )
        return await call_next(request)
