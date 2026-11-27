from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.rate_limit import rate_limit
from app.models.user import User
from app.schemas.auth import (
    BootstrapRequest,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    RefreshRequest,
    ResetPasswordRequest,
    TokenResponse,
    VerifyEmailRequest,
    VerifyPasswordRequest,
)
from app.schemas.mfa import (
    MfaConfirmRequest,
    MfaConfirmResponse,
    MfaDisableRequest,
    MfaEnrollResponse,
    MfaStatusResponse,
    MfaVerifyRequest,
)
from app.services import auth_service

router = APIRouter()

# Per-IP throttles, on top of the account-specific lockout in auth_service.
# Separate buckets per endpoint so one doesn't eat into another's allowance.
login_rate_limit = rate_limit(
    "login",
    max_requests=settings.login_rate_limit_max,
    window_seconds=settings.login_rate_limit_window_minutes * 60,
)
forgot_password_rate_limit = rate_limit(
    "forgot-password",
    max_requests=settings.email_rate_limit_max,
    window_seconds=settings.email_rate_limit_window_minutes * 60,
)
resend_verification_rate_limit = rate_limit(
    "resend-verification",
    max_requests=settings.email_rate_limit_max,
    window_seconds=settings.email_rate_limit_window_minutes * 60,
)
# A 6-digit TOTP code only has 1,000,000 possibilities — brute-forcing it
# within the challenge token's short lifetime is feasible without a limit.
mfa_verify_rate_limit = rate_limit(
    "mfa-verify",
    max_requests=settings.login_rate_limit_max,
    window_seconds=settings.login_rate_limit_window_minutes * 60,
)


@router.post("/bootstrap", response_model=TokenResponse)
async def bootstrap(req: BootstrapRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    return await auth_service.bootstrap_organization(db, req)


@router.post("/login", response_model=LoginResponse, dependencies=[Depends(login_rate_limit)])
async def login(req: LoginRequest, db: AsyncSession = Depends(get_db)) -> LoginResponse:
    return await auth_service.authenticate_user(
        db,
        org_slug=req.org_slug,
        email=req.email,
        password=req.password,
        device_trust_token=req.device_trust_token,
    )


@router.post(
    "/mfa/verify", response_model=TokenResponse, dependencies=[Depends(mfa_verify_rate_limit)]
)
async def verify_mfa(req: MfaVerifyRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    return await auth_service.verify_mfa_and_login(
        db,
        challenge_token=req.mfa_challenge_token,
        code=req.code,
        remember_device=req.remember_device,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(req: RefreshRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    return await auth_service.refresh_access_token(db, req.refresh_token)


@router.post("/verify-password", status_code=204)
async def verify_password(
    req: VerifyPasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await auth_service.verify_password_for_user(db, user_id=current_user.id, password=req.password)


@router.post("/change-password", response_model=TokenResponse)
async def change_password(
    req: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    return await auth_service.change_password(
        db,
        user_id=current_user.id,
        current_password=req.current_password,
        new_password=req.new_password,
    )


@router.post(
    "/forgot-password", status_code=204, dependencies=[Depends(forgot_password_rate_limit)]
)
async def forgot_password(req: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)) -> None:
    await auth_service.forgot_password(db, org_slug=req.org_slug, email=req.email)


@router.post("/reset-password", response_model=LoginResponse)
async def reset_password(
    req: ResetPasswordRequest, db: AsyncSession = Depends(get_db)
) -> LoginResponse:
    return await auth_service.reset_password(db, token=req.token, new_password=req.new_password)


@router.post("/verify-email", response_model=TokenResponse)
async def verify_email(
    req: VerifyEmailRequest, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    return await auth_service.verify_email(db, token=req.token)


@router.post("/logout-everywhere", status_code=204)
async def logout_everywhere(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await auth_service.logout_everywhere(db, user_id=current_user.id)


@router.post(
    "/resend-verification",
    status_code=204,
    dependencies=[Depends(resend_verification_rate_limit)],
)
async def resend_verification(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await auth_service.resend_verification(db, user_id=current_user.id)


@router.get("/mfa/status", response_model=MfaStatusResponse)
async def mfa_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MfaStatusResponse:
    return await auth_service.get_mfa_status(db, user_id=current_user.id)


@router.post("/mfa/enroll", response_model=MfaEnrollResponse)
async def enroll_mfa(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MfaEnrollResponse:
    return await auth_service.enroll_mfa(db, user_id=current_user.id)


@router.post("/mfa/confirm", response_model=MfaConfirmResponse)
async def confirm_mfa(
    req: MfaConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MfaConfirmResponse:
    return await auth_service.confirm_mfa_enrollment(db, user_id=current_user.id, code=req.code)


@router.post("/mfa/disable", status_code=204)
async def disable_mfa(
    req: MfaDisableRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await auth_service.disable_mfa(db, user_id=current_user.id, password=req.password)
