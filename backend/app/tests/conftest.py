import os

# Must be set before any `app.*` import triggers Settings()/engine creation.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("BOOTSTRAP_SETUP_TOKEN", "test-bootstrap-token")

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.database import Base, engine
from app.main import app


@pytest_asyncio.fixture(autouse=True)
async def _fresh_schema():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


BOOTSTRAP_PAYLOAD = {
    "setup_token": "test-bootstrap-token",
    "org_name": "Acme Inc",
    "org_slug": "acme",
    "admin_email": "admin@acme-corp.com",
    "admin_password": "correct-horse-battery-staple",
}


async def bootstrap_org(client: AsyncClient) -> dict:
    resp = await client.post("/api/v1/auth/bootstrap", json=BOOTSTRAP_PAYLOAD)
    assert resp.status_code == 200, resp.text
    return resp.json()
