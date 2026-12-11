import logging
import uuid
from datetime import UTC, datetime, timedelta

import pyotp
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.trusted_device import TrustedDevice
from app.models.user import User
from app.tests.conftest import bootstrap_org, extract_from_email_log


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _enroll_and_confirm(client, headers: dict) -> str:
    enroll_resp = await client.post("/api/v1/auth/mfa/enroll", headers=headers)
    secret = enroll_resp.json()["secret"]
    code = pyotp.TOTP(secret).now()
    confirm_resp = await client.post(
        "/api/v1/auth/mfa/confirm", headers=headers, json={"code": code}
    )
    assert confirm_resp.status_code == 200, confirm_resp.text
    return secret


async def _login_and_get_challenge(client) -> str:
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    return login_resp.json()["mfa_challenge_token"]


async def test_remember_device_issues_trust_token(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    secret = await _enroll_and_confirm(client, headers)

    challenge_token = await _login_and_get_challenge(client)
    code = pyotp.TOTP(secret).now()
    resp = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": challenge_token, "code": code, "remember_device": True},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["device_trust_token"]


async def test_without_remember_device_no_trust_token_issued(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    secret = await _enroll_and_confirm(client, headers)

    challenge_token = await _login_and_get_challenge(client)
    code = pyotp.TOTP(secret).now()
    resp = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": challenge_token, "code": code},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["device_trust_token"] is None


async def test_login_with_valid_trust_token_skips_mfa_challenge(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    secret = await _enroll_and_confirm(client, headers)

    challenge_token = await _login_and_get_challenge(client)
    code = pyotp.TOTP(secret).now()
    verify_resp = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": challenge_token, "code": code, "remember_device": True},
    )
    device_token = verify_resp.json()["device_trust_token"]

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
            "device_trust_token": device_token,
        },
    )
    assert login_resp.status_code == 200, login_resp.text
    body = login_resp.json()
    assert body["mfa_required"] is False
    assert body["access_token"] is not None


async def test_login_with_garbage_trust_token_still_challenges(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _enroll_and_confirm(client, headers)

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
            "device_trust_token": "not-a-real-token",
        },
    )
    assert login_resp.status_code == 200, login_resp.text
    assert login_resp.json()["mfa_required"] is True


async def test_login_with_expired_trust_token_still_challenges(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    secret = await _enroll_and_confirm(client, headers)

    challenge_token = await _login_and_get_challenge(client)
    code = pyotp.TOTP(secret).now()
    verify_resp = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": challenge_token, "code": code, "remember_device": True},
    )
    device_token = verify_resp.json()["device_trust_token"]

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.email == "admin@acme-corp.com"))
        user = result.scalar_one()
        td_result = await db.execute(
            select(TrustedDevice).where(TrustedDevice.user_id == user.id)
        )
        device = td_result.scalar_one()
        device.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        await db.commit()

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
            "device_trust_token": device_token,
        },
    )
    assert login_resp.json()["mfa_required"] is True


async def test_logout_everywhere_revokes_trusted_devices(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    secret = await _enroll_and_confirm(client, headers)

    challenge_token = await _login_and_get_challenge(client)
    code = pyotp.TOTP(secret).now()
    verify_resp = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": challenge_token, "code": code, "remember_device": True},
    )
    device_token = verify_resp.json()["device_trust_token"]
    new_access = verify_resp.json()["access_token"]

    logout_resp = await client.post(
        "/api/v1/auth/logout-everywhere", headers=_auth_header(new_access)
    )
    assert logout_resp.status_code == 204

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
            "device_trust_token": device_token,
        },
    )
    assert login_resp.json()["mfa_required"] is True


async def test_disable_mfa_revokes_trusted_devices(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    secret = await _enroll_and_confirm(client, headers)

    challenge_token = await _login_and_get_challenge(client)
    code = pyotp.TOTP(secret).now()
    verify_resp = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": challenge_token, "code": code, "remember_device": True},
    )
    device_token = verify_resp.json()["device_trust_token"]
    new_access = verify_resp.json()["access_token"]

    disable_resp = await client.post(
        "/api/v1/auth/mfa/disable",
        headers=_auth_header(new_access),
        json={"password": "correct-horse-battery-staple"},
    )
    assert disable_resp.status_code == 204

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.email == "admin@acme-corp.com"))
        user = result.scalar_one()
        td_result = await db.execute(
            select(TrustedDevice).where(TrustedDevice.user_id == user.id)
        )
        assert td_result.scalar_one_or_none() is None

    # re-enrolling and logging in with the old (now orphaned) device token
    # must not matter — the row is gone, so it can't match anything.
    _ = device_token


async def test_admin_disable_mfa_revokes_trusted_devices(client, caplog):
    tokens = await bootstrap_org(client)
    admin_headers = _auth_header(tokens["access_token"])

    create_resp = await client.post(
        "/api/v1/employees",
        headers=admin_headers,
        json={
            "first_name": "Jane",
            "last_name": "Doe",
            "job_title": "Engineer",
            "hire_date": "2024-01-15",
        },
    )
    employee_id = create_resp.json()["id"]
    with caplog.at_level(logging.INFO, logger="app.email"):
        user_resp = await client.post(
            "/api/v1/users",
            headers=admin_headers,
            json={"email": "jane@acme-corp.com", "role": "employee", "employee_id": employee_id},
        )
    assert user_resp.status_code == 201, user_resp.text
    jane_id = user_resp.json()["id"]
    temp_password = extract_from_email_log(caplog.text, "Temporary password")

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "jane@acme-corp.com", "password": temp_password},
    )
    jane_headers = _auth_header(login_resp.json()["access_token"])
    secret = await _enroll_and_confirm(client, jane_headers)

    jane_login_resp = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "jane@acme-corp.com", "password": temp_password},
    )
    challenge_token = jane_login_resp.json()["mfa_challenge_token"]
    code = pyotp.TOTP(secret).now()
    verify_resp = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": challenge_token, "code": code, "remember_device": True},
    )
    device_token = verify_resp.json()["device_trust_token"]
    assert device_token

    await client.post(f"/api/v1/users/{jane_id}/mfa/disable", headers=admin_headers)

    # jane re-enrolls, then the OLD device token must no longer apply
    new_login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "jane@acme-corp.com",
            "password": temp_password,
            "device_trust_token": device_token,
        },
    )
    # MFA is off entirely now, so this just logs in normally either way —
    # the real assertion is that the row is gone server-side.
    assert new_login_resp.status_code == 200

    async with AsyncSessionLocal() as db:
        td_result = await db.execute(
            select(TrustedDevice).where(TrustedDevice.user_id == uuid.UUID(jane_id))
        )
        assert td_result.scalar_one_or_none() is None
