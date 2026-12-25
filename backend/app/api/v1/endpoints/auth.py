from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.cookies import clear_auth_cookies, set_auth_cookies
from app.core.database import get_db
from app.core.deps import get_current_claims, get_current_user
from app.core.rate_limit import rate_limit
from app.models.user import User
from app.schemas.auth import (
    BootstrapRequest,
    ChangePasswordRequest,
    CurrentUserResponse,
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
async def bootstrap(
    req: BootstrapRequest, response: Response, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    result = await auth_service.bootstrap_organization(db, req)
    set_auth_cookies(response, access_token=result.access_token, refresh_token=result.refresh_token)
    return result


@router.post("/login", response_model=LoginResponse, dependencies=[Depends(login_rate_limit)])
async def login(
    req: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)
) -> LoginResponse:
    result = await auth_service.authenticate_user(
        db,
        org_slug=req.org_slug,
        email=req.email,
        password=req.password,
        device_trust_token=req.device_trust_token,
    )
    if not result.mfa_required:
        set_auth_cookies(
            response, access_token=result.access_token, refresh_token=result.refresh_token
        )
    return result


@router.post(
    "/mfa/verify", response_model=TokenResponse, dependencies=[Depends(mfa_verify_rate_limit)]
)
async def verify_mfa(
    req: MfaVerifyRequest, response: Response, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    result = await auth_service.verify_mfa_and_login(
        db,
        challenge_token=req.mfa_challenge_token,
        code=req.code,
        remember_device=req.remember_device,
    )
    set_auth_cookies(response, access_token=result.access_token, refresh_token=result.refresh_token)
    return result


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    request: Request,
    response: Response,
    req: RefreshRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    refresh_token = (req.refresh_token if req else None) or request.cookies.get("refresh_token")
    if refresh_token is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token required")
    result = await auth_service.refresh_access_token(db, refresh_token)
    set_auth_cookies(response, access_token=result.access_token, refresh_token=result.refresh_token)
    return result


@router.post("/logout", status_code=204)
async def logout(response: Response) -> None:
    """Clears the httpOnly auth cookies. Not wired into the frontend yet —
    added now since it's purely additive (a new endpoint, nothing existing
    depends on it) rather than holding it for the phase that switches
    reading over to cookies."""
    clear_auth_cookies(response)


@router.get("/me", response_model=CurrentUserResponse)
async def get_me(claims: dict = Depends(get_current_claims)) -> CurrentUserResponse:
    """What the frontend used to get by decoding the access token JWT
    client-side (role/must_change_password/email_verified) — now a real
    endpoint, since those claims live in an httpOnly cookie that JS can no
    longer read at all once the frontend switches over to it."""
    return CurrentUserResponse(
        user_id=claims["sub"],
        org_id=claims["org_id"],
        role=claims["role"],
        must_change_password=claims["must_change_password"],
        email_verified=claims["email_verified"],
    )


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
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    result = await auth_service.change_password(
        db,
        user_id=current_user.id,
        current_password=req.current_password,
        new_password=req.new_password,
    )
    set_auth_cookies(response, access_token=result.access_token, refresh_token=result.refresh_token)
    return result


@router.post(
    "/forgot-password", status_code=204, dependencies=[Depends(forgot_password_rate_limit)]
)
async def forgot_password(req: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)) -> None:
    await auth_service.forgot_password(db, org_slug=req.org_slug, email=req.email)


@router.post("/reset-password", response_model=LoginResponse)
async def reset_password(
    req: ResetPasswordRequest, response: Response, db: AsyncSession = Depends(get_db)
) -> LoginResponse:
    result = await auth_service.reset_password(db, token=req.token, new_password=req.new_password)
    if not result.mfa_required:
        set_auth_cookies(
            response, access_token=result.access_token, refresh_token=result.refresh_token
        )
    return result


@router.post("/verify-email", response_model=TokenResponse)
async def verify_email(
    req: VerifyEmailRequest, response: Response, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    result = await auth_service.verify_email(db, token=req.token)
    set_auth_cookies(response, access_token=result.access_token, refresh_token=result.refresh_token)
    return result


@router.post("/logout-everywhere", status_code=204)
async def logout_everywhere(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await auth_service.logout_everywhere(db, user_id=current_user.id)
    clear_auth_cookies(response)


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
