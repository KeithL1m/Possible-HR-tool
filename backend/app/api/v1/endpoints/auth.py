from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.auth import BootstrapRequest, LoginRequest, RefreshRequest, TokenResponse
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
