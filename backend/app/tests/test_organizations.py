from app.tests.conftest import bootstrap_org
from app.tests.test_employees import _create_employee_role_user


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_admin_can_view_organization(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    resp = await client.get("/api/v1/organizations/me", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["name"] == "Acme Inc"
    assert body["slug"] == "acme"
    assert body["overtime_threshold_hours"] == 40


async def test_admin_can_update_organization_name_and_threshold(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    resp = await client.patch(
        "/api/v1/organizations/me",
        headers=headers,
        json={"name": "Acme Corporation", "overtime_threshold_hours": 37},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["name"] == "Acme Corporation"
    assert body["overtime_threshold_hours"] == 37

    get_resp = await client.get("/api/v1/organizations/me", headers=headers)
    assert get_resp.json()["name"] == "Acme Corporation"
    assert get_resp.json()["overtime_threshold_hours"] == 37


async def test_update_organization_rejects_out_of_range_threshold(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    resp = await client.patch(
        "/api/v1/organizations/me", headers=headers, json={"overtime_threshold_hours": 0}
    )
    assert resp.status_code == 422

    too_high = await client.patch(
        "/api/v1/organizations/me", headers=headers, json={"overtime_threshold_hours": 200}
    )
    assert too_high.status_code == 422


async def test_non_admin_cannot_update_organization(client):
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

    resp = await client.patch(
        "/api/v1/organizations/me", headers=worker_headers, json={"name": "Hijacked"}
    )
    assert resp.status_code == 403


async def test_non_admin_can_view_organization(client):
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

    resp = await client.get("/api/v1/organizations/me", headers=worker_headers)
    assert resp.status_code == 200
