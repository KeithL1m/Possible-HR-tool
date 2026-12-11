import logging

import pyotp

from app.tests.conftest import bootstrap_org, extract_from_email_log


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _enroll_and_confirm(client, headers: dict) -> tuple[str, list[str]]:
    """Enrolls MFA for the account behind `headers` and confirms it,
    returning the raw TOTP secret and the plaintext recovery codes."""
    enroll_resp = await client.post("/api/v1/auth/mfa/enroll", headers=headers)
    assert enroll_resp.status_code == 200, enroll_resp.text
    secret = enroll_resp.json()["secret"]

    code = pyotp.TOTP(secret).now()
    confirm_resp = await client.post(
        "/api/v1/auth/mfa/confirm", headers=headers, json={"code": code}
    )
    assert confirm_resp.status_code == 200, confirm_resp.text
    recovery_codes = confirm_resp.json()["recovery_codes"]
    assert len(recovery_codes) == 10

    return secret, recovery_codes


async def test_mfa_status_reflects_enrollment(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    before = await client.get("/api/v1/auth/mfa/status", headers=headers)
    assert before.json()["mfa_enabled"] is False

    await _enroll_and_confirm(client, headers)

    after = await client.get("/api/v1/auth/mfa/status", headers=headers)
    assert after.json()["mfa_enabled"] is True


async def test_enroll_and_confirm_mfa(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    secret, recovery_codes = await _enroll_and_confirm(client, headers)
    assert secret
    assert len(set(recovery_codes)) == 10  # all unique


async def test_confirm_rejects_wrong_code(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    await client.post("/api/v1/auth/mfa/enroll", headers=headers)
    resp = await client.post(
        "/api/v1/auth/mfa/confirm", headers=headers, json={"code": "000000"}
    )
    assert resp.status_code == 401


async def test_login_requires_mfa_code_once_enabled(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    secret, _ = await _enroll_and_confirm(client, headers)

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    assert login_resp.status_code == 200, login_resp.text
    body = login_resp.json()
    assert body["mfa_required"] is True
    assert body["access_token"] is None
    challenge_token = body["mfa_challenge_token"]
    assert challenge_token

    code = pyotp.TOTP(secret).now()
    verify_resp = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": challenge_token, "code": code},
    )
    assert verify_resp.status_code == 200, verify_resp.text
    assert "access_token" in verify_resp.json()


async def test_mfa_verify_rejects_wrong_code(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _enroll_and_confirm(client, headers)

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    challenge_token = login_resp.json()["mfa_challenge_token"]

    resp = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": challenge_token, "code": "000000"},
    )
    assert resp.status_code == 401


async def test_mfa_verify_accepts_recovery_code_once(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    _secret, recovery_codes = await _enroll_and_confirm(client, headers)

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    challenge_token = login_resp.json()["mfa_challenge_token"]

    first_use = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": challenge_token, "code": recovery_codes[0]},
    )
    assert first_use.status_code == 200, first_use.text

    # same recovery code, fresh challenge — single use only
    login_resp_2 = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    challenge_token_2 = login_resp_2.json()["mfa_challenge_token"]
    second_use = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": challenge_token_2, "code": recovery_codes[0]},
    )
    assert second_use.status_code == 401


async def test_disable_mfa_requires_correct_password(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _enroll_and_confirm(client, headers)

    wrong_resp = await client.post(
        "/api/v1/auth/mfa/disable", headers=headers, json={"password": "wrong"}
    )
    assert wrong_resp.status_code == 401

    resp = await client.post(
        "/api/v1/auth/mfa/disable",
        headers=headers,
        json={"password": "correct-horse-battery-staple"},
    )
    assert resp.status_code == 204

    # login no longer requires a second step
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    assert login_resp.json()["mfa_required"] is False
    assert login_resp.json()["access_token"] is not None


async def test_reset_password_still_requires_mfa_when_enabled(client, caplog):
    import logging
    import re

    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    secret, _ = await _enroll_and_confirm(client, headers)

    with caplog.at_level(logging.INFO, logger="app.email"):
        await client.post(
            "/api/v1/auth/forgot-password",
            json={"org_slug": "acme", "email": "admin@acme-corp.com"},
        )
    match = re.search(r"Reset token: (\S+)", caplog.text)
    assert match
    reset_token = match.group(1)

    reset_resp = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "a-brand-new-password-123"},
    )
    assert reset_resp.status_code == 200, reset_resp.text
    body = reset_resp.json()
    assert body["mfa_required"] is True
    assert body["access_token"] is None

    code = pyotp.TOTP(secret).now()
    verify_resp = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": body["mfa_challenge_token"], "code": code},
    )
    assert verify_resp.status_code == 200


async def test_admin_can_force_disable_another_users_mfa(client, caplog):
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
    await _enroll_and_confirm(client, jane_headers)

    resp = await client.post(f"/api/v1/users/{jane_id}/mfa/disable", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["mfa_enabled"] is False


async def test_mfa_verify_rate_limited_per_ip_after_threshold(client):
    # Garbage challenge tokens, same account-agnostic approach as the login
    # rate-limit test — isolates the per-IP throttle from the separate
    # per-account lockout (decode_token fails before lockout logic ever runs).
    for i in range(10):
        resp = await client.post(
            "/api/v1/auth/mfa/verify",
            json={"mfa_challenge_token": f"not-a-real-token-{i}", "code": "000000"},
        )
        assert resp.status_code == 401

    resp = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": "not-a-real-token-11", "code": "000000"},
    )
    assert resp.status_code == 429
