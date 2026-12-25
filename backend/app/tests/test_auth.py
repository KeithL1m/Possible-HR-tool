import logging
from datetime import UTC, datetime, timedelta

from jose import jwt as jose_jwt
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.user import User
from app.tests.conftest import BOOTSTRAP_PAYLOAD, bootstrap_org
from app.tests.conftest import extract_from_email_log as _extract_token


def _unverified_claims(token: str) -> dict:
    return jose_jwt.get_unverified_claims(token)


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


async def test_login_sets_httponly_auth_cookies(client):
    await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    assert resp.status_code == 200, resp.text
    set_cookie_headers = resp.headers.get_list("set-cookie")
    access_cookie = next(h for h in set_cookie_headers if h.startswith("access_token="))
    refresh_cookie = next(h for h in set_cookie_headers if h.startswith("refresh_token="))
    assert "HttpOnly" in access_cookie
    assert "Path=/;" in access_cookie
    assert "HttpOnly" in refresh_cookie
    assert "Path=/api/v1/auth/refresh" in refresh_cookie


async def test_authenticated_request_accepts_cookie_without_header(client):
    tokens = await bootstrap_org(client)
    resp = await client.get(
        "/api/v1/organizations/me", cookies={"access_token": tokens["access_token"]}
    )
    assert resp.status_code == 200, resp.text


async def test_cookie_token_takes_priority_over_header_when_both_present(client):
    tokens = await bootstrap_org(client)
    # A garbage Authorization header should be ignored since a valid cookie is present.
    resp = await client.get(
        "/api/v1/organizations/me",
        cookies={"access_token": tokens["access_token"]},
        headers={"Authorization": "Bearer garbage"},
    )
    assert resp.status_code == 200, resp.text


async def test_request_rejected_without_cookie_or_header(client):
    await bootstrap_org(client)
    resp = await client.get("/api/v1/organizations/me")
    assert resp.status_code == 401


async def test_refresh_accepts_token_from_cookie_without_body(client):
    tokens = await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/refresh", cookies={"refresh_token": tokens["refresh_token"]}
    )
    assert resp.status_code == 200, resp.text
    assert "access_token" in resp.json()


async def test_refresh_rejects_when_neither_cookie_nor_body_token_present(client):
    await bootstrap_org(client)
    resp = await client.post("/api/v1/auth/refresh")
    assert resp.status_code == 401


async def test_csrf_blocks_cookie_authenticated_mutation_without_header(client):
    tokens = await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/logout-everywhere",
        cookies={"access_token": tokens["access_token"], "csrf_token": "some-csrf-value"},
    )
    assert resp.status_code == 403
    assert "CSRF" in resp.json()["detail"]


async def test_csrf_blocks_cookie_authenticated_mutation_with_mismatched_token(client):
    tokens = await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/logout-everywhere",
        cookies={"access_token": tokens["access_token"], "csrf_token": "cookie-value"},
        headers={"x-csrf-token": "a-different-value"},
    )
    assert resp.status_code == 403


async def test_csrf_allows_cookie_authenticated_mutation_with_matching_token(client):
    tokens = await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/logout-everywhere",
        cookies={"access_token": tokens["access_token"], "csrf_token": "matching-value"},
        headers={"x-csrf-token": "matching-value"},
    )
    assert resp.status_code == 204


async def test_csrf_not_enforced_for_header_only_auth(client):
    tokens = await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/logout-everywhere",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert resp.status_code == 204


async def test_csrf_not_enforced_on_safe_methods(client):
    tokens = await bootstrap_org(client)
    resp = await client.get(
        "/api/v1/organizations/me", cookies={"access_token": tokens["access_token"]}
    )
    assert resp.status_code == 200


async def test_me_returns_current_user_claims(client):
    tokens = await bootstrap_org(client)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    resp = await client.get("/api/v1/auth/me", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["role"] == "admin"
    assert body["must_change_password"] is False
    assert body["email_verified"] is False
    assert "user_id" in body
    assert "org_id" in body


async def test_me_works_via_cookie_too(client):
    tokens = await bootstrap_org(client)
    resp = await client.get(
        "/api/v1/auth/me", cookies={"access_token": tokens["access_token"]}
    )
    assert resp.status_code == 200, resp.text


async def test_me_requires_authentication(client):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401


async def test_csrf_exempt_on_refresh(client):
    tokens = await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/refresh",
        cookies={"access_token": tokens["access_token"], "refresh_token": tokens["refresh_token"]},
    )
    assert resp.status_code == 200, resp.text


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


async def test_invited_user_must_change_password_until_they_do(client, caplog):
    tokens = await bootstrap_org(client)
    admin_headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    with caplog.at_level(logging.INFO, logger="app.email"):
        create_resp = await client.post(
            "/api/v1/users",
            headers=admin_headers,
            json={"email": "new.hire@acme-corp.com", "role": "employee"},
        )
    assert create_resp.status_code == 201, create_resp.text
    temp_password = _extract_token(caplog.text, "Temporary password")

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


async def test_bootstrap_rejects_too_short_admin_password(client):
    short_payload = {**BOOTSTRAP_PAYLOAD, "admin_password": "short1234"}
    resp = await client.post("/api/v1/auth/bootstrap", json=short_payload)
    assert resp.status_code == 422


async def test_change_password_rejects_too_short_new_password(client):
    tokens = await bootstrap_org(client)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    resp = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "correct-horse-battery-staple", "new_password": "short1234"},
    )
    assert resp.status_code == 422


async def test_reset_password_rejects_too_short_new_password(client, caplog):
    await bootstrap_org(client)

    with caplog.at_level(logging.INFO, logger="app.email"):
        await client.post(
            "/api/v1/auth/forgot-password",
            json={"org_slug": "acme", "email": "admin@acme-corp.com"},
        )
    reset_token = _extract_token(caplog.text, "Reset token")

    resp = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "short1234"},
    )
    assert resp.status_code == 422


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


async def test_account_locks_after_repeated_wrong_passwords(client):
    await bootstrap_org(client)

    for _ in range(5):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"org_slug": "acme", "email": "admin@acme-corp.com", "password": "wrong"},
        )
        assert resp.status_code == 401

    # the 6th attempt is now locked out, even with the correct password
    locked_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    assert locked_resp.status_code == 429


async def test_lockout_clears_after_window_passes(client):
    await bootstrap_org(client)

    for _ in range(5):
        await client.post(
            "/api/v1/auth/login",
            json={"org_slug": "acme", "email": "admin@acme-corp.com", "password": "wrong"},
        )

    # simulate the lockout window having already passed
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.email == "admin@acme-corp.com"))
        user = result.scalar_one()
        user.locked_until = datetime.now(UTC) - timedelta(seconds=1)
        await db.commit()

    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    assert resp.status_code == 200, resp.text


async def test_successful_login_resets_failed_attempt_count(client):
    await bootstrap_org(client)

    for _ in range(3):
        await client.post(
            "/api/v1/auth/login",
            json={"org_slug": "acme", "email": "admin@acme-corp.com", "password": "wrong"},
        )

    good_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    assert good_resp.status_code == 200

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.email == "admin@acme-corp.com"))
        user = result.scalar_one()
        assert user.failed_login_attempts == 0
        assert user.locked_until is None


async def test_login_rate_limited_per_ip_after_threshold(client):
    # Distinct nonexistent emails each time, so this isolates the per-IP
    # throttle from the separate per-account lockout tested above.
    await bootstrap_org(client)

    for i in range(10):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"org_slug": "acme", "email": f"nobody-{i}@acme-corp.com", "password": "wrong"},
        )
        assert resp.status_code == 401

    resp = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "nobody-11@acme-corp.com", "password": "wrong"},
    )
    assert resp.status_code == 429


async def test_logout_everywhere_revokes_existing_access_and_refresh_tokens(client):
    tokens = await bootstrap_org(client)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    logout_resp = await client.post("/api/v1/auth/logout-everywhere", headers=headers)
    assert logout_resp.status_code == 204

    # the just-used access token is now stale, even though it hasn't expired
    stale_access_resp = await client.get("/api/v1/employees", headers=headers)
    assert stale_access_resp.status_code == 401

    # the old refresh token is stale too
    stale_refresh_resp = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert stale_refresh_resp.status_code == 401


async def test_logging_in_again_after_logout_everywhere_works(client):
    tokens = await bootstrap_org(client)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    await client.post("/api/v1/auth/logout-everywhere", headers=headers)

    relogin = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    assert relogin.status_code == 200, relogin.text
    new_headers = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    resp = await client.get("/api/v1/employees", headers=new_headers)
    assert resp.status_code == 200


async def test_logout_everywhere_requires_authentication(client):
    resp = await client.post("/api/v1/auth/logout-everywhere")
    assert resp.status_code in (401, 403)


async def test_change_password_revokes_other_sessions(client):
    tokens = await bootstrap_org(client)
    old_headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    change_resp = await client.post(
        "/api/v1/auth/change-password",
        headers=old_headers,
        json={
            "current_password": "correct-horse-battery-staple",
            "new_password": "a-brand-new-password-123",
        },
    )
    assert change_resp.status_code == 200, change_resp.text

    # the token from before the password change no longer works
    stale_resp = await client.get("/api/v1/employees", headers=old_headers)
    assert stale_resp.status_code == 401

    # but the freshly issued token from the change-password response does
    new_headers = {"Authorization": f"Bearer {change_resp.json()['access_token']}"}
    resp = await client.get("/api/v1/employees", headers=new_headers)
    assert resp.status_code == 200


async def test_reset_password_revokes_other_sessions(client, caplog):
    tokens = await bootstrap_org(client)
    old_headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    with caplog.at_level(logging.INFO, logger="app.email"):
        await client.post(
            "/api/v1/auth/forgot-password",
            json={"org_slug": "acme", "email": "admin@acme-corp.com"},
        )
    reset_token = _extract_token(caplog.text, "Reset token")

    reset_resp = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "a-new-password-456"},
    )
    assert reset_resp.status_code == 200, reset_resp.text

    stale_resp = await client.get("/api/v1/employees", headers=old_headers)
    assert stale_resp.status_code == 401


async def test_forgot_password_rate_limited_per_ip_after_threshold(client):
    await bootstrap_org(client)

    for _ in range(5):
        resp = await client.post(
            "/api/v1/auth/forgot-password",
            json={"org_slug": "acme", "email": "admin@acme-corp.com"},
        )
        assert resp.status_code == 204

    resp = await client.post(
        "/api/v1/auth/forgot-password",
        json={"org_slug": "acme", "email": "admin@acme-corp.com"},
    )
    assert resp.status_code == 429
