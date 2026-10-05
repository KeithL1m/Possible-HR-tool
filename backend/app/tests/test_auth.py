import logging
import re

from jose import jwt as jose_jwt

from app.tests.conftest import BOOTSTRAP_PAYLOAD, bootstrap_org


def _unverified_claims(token: str) -> dict:
    return jose_jwt.get_unverified_claims(token)


def _extract_token(log_text: str, label: str) -> str:
    match = re.search(rf"{label}: (\S+)", log_text)
    assert match, f"could not find {label!r} in logged email:\n{log_text}"
    return match.group(1)


async def test_bootstrap_creates_org_and_admin(client):
    tokens = await bootstrap_org(client)
    assert "access_token" in tokens
    assert "refresh_token" in tokens


async def test_bootstrap_rejects_wrong_setup_token(client):
    bad_payload = {**BOOTSTRAP_PAYLOAD, "setup_token": "wrong"}
    resp = await client.post("/api/v1/auth/bootstrap", json=bad_payload)
    assert resp.status_code == 403


async def test_bootstrap_rejects_duplicate_slug(client):
    await bootstrap_org(client)
    resp = await client.post("/api/v1/auth/bootstrap", json=BOOTSTRAP_PAYLOAD)
    assert resp.status_code == 409


async def test_login_succeeds_with_correct_credentials(client):
    await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    assert resp.status_code == 200
    assert "access_token" in resp.json()


async def test_login_rejects_wrong_password(client):
    await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "admin@acme-corp.com", "password": "wrong"},
    )
    assert resp.status_code == 401


async def test_refresh_issues_new_access_token(client):
    tokens = await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert resp.status_code == 200
    assert "access_token" in resp.json()


async def test_refresh_rejects_access_token_used_as_refresh_token(client):
    tokens = await bootstrap_org(client)
    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert resp.status_code == 401


async def test_verify_password_accepts_correct_password(client):
    tokens = await bootstrap_org(client)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    resp = await client.post(
        "/api/v1/auth/verify-password",
        headers=headers,
        json={"password": "correct-horse-battery-staple"},
    )
    assert resp.status_code == 204


async def test_verify_password_rejects_wrong_password(client):
    tokens = await bootstrap_org(client)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    resp = await client.post(
        "/api/v1/auth/verify-password", headers=headers, json={"password": "wrong"}
    )
    assert resp.status_code == 401


async def test_verify_password_requires_authentication(client):
    resp = await client.post("/api/v1/auth/verify-password", json={"password": "anything"})
    assert resp.status_code in (401, 403)


async def test_bootstrap_admin_does_not_need_password_change(client):
    tokens = await bootstrap_org(client)
    assert _unverified_claims(tokens["access_token"])["must_change_password"] is False


async def test_invited_user_must_change_password_until_they_do(client):
    tokens = await bootstrap_org(client)
    admin_headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    create_resp = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={"email": "new.hire@acme-corp.com", "role": "employee"},
    )
    temp_password = create_resp.json()["temporary_password"]

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "new.hire@acme-corp.com", "password": temp_password},
    )
    login_claims = _unverified_claims(login_resp.json()["access_token"])
    assert login_claims["must_change_password"] is True

    change_resp = await client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {login_resp.json()['access_token']}"},
        json={"current_password": temp_password, "new_password": "a-brand-new-password-123"},
    )
    assert change_resp.status_code == 200, change_resp.text
    new_claims = _unverified_claims(change_resp.json()["access_token"])
    assert new_claims["must_change_password"] is False

    # the new password actually works, and the old one no longer does
    relogin = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "new.hire@acme-corp.com",
            "password": "a-brand-new-password-123",
        },
    )
    assert relogin.status_code == 200
    old_password_login = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "new.hire@acme-corp.com", "password": temp_password},
    )
    assert old_password_login.status_code == 401


async def test_change_password_rejects_wrong_current_password(client):
    tokens = await bootstrap_org(client)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    resp = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "wrong", "new_password": "whatever-123"},
    )
    assert resp.status_code == 401


async def test_forgot_password_returns_204_for_known_and_unknown_email_alike(client, caplog):
    await bootstrap_org(client)

    known = await client.post(
        "/api/v1/auth/forgot-password",
        json={"org_slug": "acme", "email": "admin@acme-corp.com"},
    )
    unknown_email = await client.post(
        "/api/v1/auth/forgot-password",
        json={"org_slug": "acme", "email": "nobody@acme-corp.com"},
    )
    unknown_org = await client.post(
        "/api/v1/auth/forgot-password",
        json={"org_slug": "no-such-org", "email": "admin@acme-corp.com"},
    )
    assert known.status_code == unknown_email.status_code == unknown_org.status_code == 204


async def test_forgot_password_then_reset_password_happy_path(client, caplog):
    await bootstrap_org(client)

    with caplog.at_level(logging.INFO, logger="app.email"):
        resp = await client.post(
            "/api/v1/auth/forgot-password",
            json={"org_slug": "acme", "email": "admin@acme-corp.com"},
        )
    assert resp.status_code == 204
    reset_token = _extract_token(caplog.text, "Reset token")

    reset_resp = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "a-new-password-456"},
    )
    assert reset_resp.status_code == 200, reset_resp.text

    relogin = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "a-new-password-456",
        },
    )
    assert relogin.status_code == 200

    old_password_login = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    assert old_password_login.status_code == 401

    # single-use: the same reset token cannot be replayed
    replay_resp = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "yet-another-password"},
    )
    assert replay_resp.status_code == 400


async def test_reset_password_rejects_invalid_token(client):
    resp = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": "not-a-real-token", "new_password": "whatever-123"},
    )
    assert resp.status_code == 400


async def test_bootstrap_admin_starts_unverified(client):
    tokens = await bootstrap_org(client)
    assert _unverified_claims(tokens["access_token"])["email_verified"] is False


async def test_verify_email_happy_path(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.email"):
        tokens = await bootstrap_org(client)
    verification_token = _extract_token(caplog.text, "Verification token")

    resp = await client.post(
        "/api/v1/auth/verify-email", json={"token": verification_token}
    )
    assert resp.status_code == 200, resp.text
    assert _unverified_claims(resp.json()["access_token"])["email_verified"] is True

    # single-use: replaying the same token fails
    replay_resp = await client.post(
        "/api/v1/auth/verify-email", json={"token": verification_token}
    )
    assert replay_resp.status_code == 400

    # the original tokens issued at bootstrap are now stale (still show unverified)
    assert _unverified_claims(tokens["access_token"])["email_verified"] is False


async def test_verify_email_rejects_invalid_token(client):
    resp = await client.post("/api/v1/auth/verify-email", json={"token": "garbage"})
    assert resp.status_code == 400


async def test_resend_verification_sends_new_token_and_rejects_once_verified(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.email"):
        tokens = await bootstrap_org(client)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    first_token = _extract_token(caplog.text, "Verification token")

    caplog.clear()
    with caplog.at_level(logging.INFO, logger="app.email"):
        resend_resp = await client.post("/api/v1/auth/resend-verification", headers=headers)
    assert resend_resp.status_code == 204
    second_token = _extract_token(caplog.text, "Verification token")
    assert second_token != first_token

    # the original (bootstrap) token no longer works since a new one replaced it
    stale_resp = await client.post("/api/v1/auth/verify-email", json={"token": first_token})
    assert stale_resp.status_code == 400

    verify_resp = await client.post("/api/v1/auth/verify-email", json={"token": second_token})
    assert verify_resp.status_code == 200

    already_verified_resp = await client.post(
        "/api/v1/auth/resend-verification", headers=headers
    )
    assert already_verified_resp.status_code == 400


async def test_resend_verification_requires_authentication(client):
    resp = await client.post("/api/v1/auth/resend-verification")
    assert resp.status_code in (401, 403)
