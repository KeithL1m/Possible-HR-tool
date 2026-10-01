from app.tests.conftest import bootstrap_org
from app.tests.test_employees import _create_employee_role_user


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_admin_sees_audit_log_after_employee_change(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    create_resp = await client.post(
        "/api/v1/employees",
        headers=headers,
        json={
            "first_name": "Jane",
            "last_name": "Doe",
            "job_title": "Engineer",
            "hire_date": "2024-01-15",
        },
    )
    employee_id = create_resp.json()["id"]

    await client.patch(
        f"/api/v1/employees/{employee_id}", headers=headers, json={"job_title": "Senior Engineer"}
    )

    resp = await client.get("/api/v1/audit-logs", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body) == 2
    actions = {entry["action"] for entry in body}
    assert actions == {"employee.created", "employee.updated"}
    assert all(entry["actor_email"] is not None for entry in body)


async def test_audit_log_filters_by_entity(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    first = await client.post(
        "/api/v1/employees",
        headers=headers,
        json={
            "first_name": "Jane",
            "last_name": "Doe",
            "job_title": "Engineer",
            "hire_date": "2024-01-15",
        },
    )
    first_id = first.json()["id"]
    await client.post(
        "/api/v1/employees",
        headers=headers,
        json={
            "first_name": "Sam",
            "last_name": "Lee",
            "job_title": "Designer",
            "hire_date": "2024-02-01",
        },
    )
    await client.patch(
        f"/api/v1/employees/{first_id}", headers=headers, json={"job_title": "Senior Engineer"}
    )

    resp = await client.get(
        f"/api/v1/audit-logs?entity_type=employee&entity_id={first_id}", headers=headers
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body) == 2
    assert all(entry["entity_id"] == first_id for entry in body)


async def test_audit_log_respects_limit(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    for i in range(3):
        await client.post(
            "/api/v1/employees",
            headers=headers,
            json={
                "first_name": f"Person{i}",
                "last_name": "Test",
                "job_title": "Engineer",
                "hire_date": "2024-01-15",
            },
        )

    resp = await client.get("/api/v1/audit-logs?limit=2", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()) == 2


async def test_employee_role_cannot_view_audit_logs(client):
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

    resp = await client.get("/api/v1/audit-logs", headers=worker_headers)
    assert resp.status_code == 403
