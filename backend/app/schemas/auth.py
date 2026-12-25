import uuid

from pydantic import BaseModel, EmailStr, Field

# Length-only policy (no required character classes) — current NIST SP
# 800-63B-4 guidance favors length over composition rules, which tend to push
# people toward predictable patterns rather than stronger passwords. Only
# applies where a NEW password is being set; login/verify-password check an
# existing password and must stay unrestricted so accounts created before
# this rule existed aren't locked out of their own sessions.
MIN_PASSWORD_LENGTH = 12


class BootstrapRequest(BaseModel):
    setup_token: str
    org_name: str
    org_slug: str
    admin_email: EmailStr
    admin_password: str = Field(min_length=MIN_PASSWORD_LENGTH)


class LoginRequest(BaseModel):
    org_slug: str
    email: EmailStr
    password: str
    # A previously-issued "remember this device" token, if the browser has
    # one stored for this account. A valid, unexpired match lets this login
    # skip the MFA challenge even though the account has MFA enabled.
    device_trust_token: str | None = None


class RefreshRequest(BaseModel):
    # Optional because a cookie-based client has nothing to put here — the
    # refresh token arrives via the httpOnly cookie instead (see the endpoint).
    refresh_token: str | None = None


class VerifyPasswordRequest(BaseModel):
    password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH)


class ForgotPasswordRequest(BaseModel):
    org_slug: str
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH)


class VerifyEmailRequest(BaseModel):
    token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    # Only set when a new trust was just established (remember_device=True
    # on the MFA verify call that produced these tokens) — the client should
    # store it and send it back as device_trust_token on future logins.
    device_trust_token: str | None = None


class CurrentUserResponse(BaseModel):
    """What the frontend used to get by decoding the access token JWT
    client-side — now a real endpoint instead, since an httpOnly cookie
    can't be read by JS at all (that's the point of httpOnly)."""

    user_id: uuid.UUID
    org_id: uuid.UUID
    role: str
    must_change_password: bool
    email_verified: bool


class LoginResponse(BaseModel):
    """Either a real token pair (mfa_required=False) or, when the account
    has MFA enabled, a short-lived challenge token the client must pass to
    POST /auth/mfa/verify along with the user's code — no real tokens are
    issued until that second step succeeds."""

    mfa_required: bool = False
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str = "bearer"
    mfa_challenge_token: str | None = None
