from pydantic import BaseModel, EmailStr


class BootstrapRequest(BaseModel):
    setup_token: str
    org_name: str
    org_slug: str
    admin_email: EmailStr
    admin_password: str


class LoginRequest(BaseModel):
    org_slug: str
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class VerifyPasswordRequest(BaseModel):
    password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class ForgotPasswordRequest(BaseModel):
    org_slug: str
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class VerifyEmailRequest(BaseModel):
    token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
