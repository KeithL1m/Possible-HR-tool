from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.auth import (
    BootstrapRequest,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    ResetPasswordRequest,
    TokenResponse,
    VerifyEmailRequest,
    VerifyPasswordRequest,
)
from app.services import auth_service

router = APIRouter()


@router.post("/bootstrap", response_model=TokenResponse)
async def bootstrap(req: BootstrapRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    return await auth_service.bootstrap_organization(db, req)


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    return await auth_service.authenticate_user(
        db, org_slug=req.org_slug, email=req.email, password=req.password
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


@router.post("/forgot-password", status_code=204)
async def forgot_password(req: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)) -> None:
    await auth_service.forgot_password(db, org_slug=req.org_slug, email=req.email)


@router.post("/reset-password", response_model=TokenResponse)
async def reset_password(
    req: ResetPasswordRequest, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    return await auth_service.reset_password(db, token=req.token, new_password=req.new_password)


@router.post("/verify-email", response_model=TokenResponse)
async def verify_email(
    req: VerifyEmailRequest, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    return await auth_service.verify_email(db, token=req.token)


@router.post("/resend-verification", status_code=204)
async def resend_verification(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await auth_service.resend_verification(db, user_id=current_user.id)
