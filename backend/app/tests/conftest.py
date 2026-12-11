import os
import re

# Must be set before any `app.*` import triggers Settings()/engine creation.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("BOOTSTRAP_SETUP_TOKEN", "test-bootstrap-token")
# Force-pinned, not setdefault: tests must never depend on whatever the real
# .env's EMAIL_PROVIDER happens to be set to. Without this, a dev .env with
# EMAIL_PROVIDER=smtp makes every test attempt a real network SMTP call —
# slow, flaky, and a real risk of sending actual email during a test run.
os.environ["EMAIL_PROVIDER"] = "simulated"

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core import rate_limit
from app.core.database import Base, engine
from app.main import app


def extract_from_email_log(log_text: str, label: str) -> str:
    """Pulls a secret (temp password, reset/verification token) back out of
    the simulated-email log line, e.g. "Temporary password: abc123" — the
    only way to recover it in tests now that the API responses that used to
    also return it directly (POST /users) no longer do."""
    match = re.search(rf"{label}: (\S+)", log_text)
    assert match, f"could not find {label!r} in logged email:\n{log_text}"
    return match.group(1)


@pytest_asyncio.fixture(autouse=True)
async def _fresh_schema():
    rate_limit.reset()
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


async def get_leave_type_id(client: AsyncClient, headers: dict, name: str) -> str:
    """bootstrap_org auto-seeds Vacation/Sick/Unpaid for the new org — tests
    look up the id for whichever one they need rather than hardcoding one."""
    resp = await client.get("/api/v1/leave-types", headers=headers)
    assert resp.status_code == 200, resp.text
    leave_type = next(lt for lt in resp.json() if lt["name"] == name)
    return leave_type["id"]
