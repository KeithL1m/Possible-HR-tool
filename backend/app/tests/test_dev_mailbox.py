from app.tests.conftest import bootstrap_org
from app.tests.test_employees import _create_employee_role_user


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_admin_can_list_mailbox(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    # Bootstrap itself already sends a verification email, so the mailbox
    # should have at least that one entry.
    resp = await client.get("/api/v1/dev-mailbox", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body) >= 1
    assert body[0]["to_email"] == "admin@acme-corp.com"
    assert "Verification token" in body[0]["body"]


async def test_mailbox_captures_forgot_password_email(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    await client.post(
        "/api/v1/auth/forgot-password",
        json={"org_slug": "acme", "email": "admin@acme-corp.com"},
    )

    resp = await client.get("/api/v1/dev-mailbox", headers=headers)
    assert resp.status_code == 200
    subjects = [e["subject"] for e in resp.json()]
    assert "Reset your HR Tool password" in subjects


async def test_non_admin_cannot_list_mailbox(client):
    await bootstrap_org(client)
    await _create_employee_role_user("worker@acme-corp.com", "worker-password-123")
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "worker@acme-corp.com",
            "password": "worker-password-123",
        },
    )
    worker_headers = _auth_header(login_resp.json()["access_token"])

    resp = await client.get("/api/v1/dev-mailbox", headers=worker_headers)
    assert resp.status_code == 403


async def test_mailbox_is_scoped_to_org(client):
    tokens = await bootstrap_org(client)
    acme_headers = _auth_header(tokens["access_token"])

    other_bootstrap = {
        "setup_token": "test-bootstrap-token",
        "org_name": "Other Co",
        "org_slug": "other-co",
        "admin_email": "admin@other-co.com",
        "admin_password": "a-different-password-123",
    }
    other_resp = await client.post("/api/v1/auth/bootstrap", json=other_bootstrap)
    other_headers = _auth_header(other_resp.json()["access_token"])

    acme_mailbox = (await client.get("/api/v1/dev-mailbox", headers=acme_headers)).json()
    other_mailbox = (await client.get("/api/v1/dev-mailbox", headers=other_headers)).json()

    assert all(e["to_email"] == "admin@acme-corp.com" for e in acme_mailbox)
    assert all(e["to_email"] == "admin@other-co.com" for e in other_mailbox)
