from pydantic import BaseModel


class MfaStatusResponse(BaseModel):
    mfa_enabled: bool


class MfaEnrollResponse(BaseModel):
    secret: str
    otpauth_uri: str


class MfaConfirmRequest(BaseModel):
    code: str


class MfaConfirmResponse(BaseModel):
    recovery_codes: list[str]


class MfaDisableRequest(BaseModel):
    password: str


class MfaVerifyRequest(BaseModel):
    mfa_challenge_token: str
    code: str
    remember_device: bool = False
