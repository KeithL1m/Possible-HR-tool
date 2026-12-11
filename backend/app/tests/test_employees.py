import logging

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.organization import Organization
from app.models.user import User, UserRole
from app.tests.conftest import bootstrap_org, extract_from_email_log


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _create_employee_role_user(email: str, password: str) -> None:
    async with AsyncSessionLocal() as db:
        org = (
            await db.execute(select(Organization).where(Organization.slug == "acme"))
        ).scalar_one()
        db.add(
            User(
                org_id=org.id,
                email=email,
                hashed_password=hash_password(password),
                role=UserRole.EMPLOYEE,
            )
        )
        await db.commit()


async def test_admin_can_create_and_list_employees(client):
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
    assert create_resp.status_code == 201, create_resp.text
    employee_id = create_resp.json()["id"]

    list_resp = await client.get("/api/v1/employees", headers=headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    get_resp = await client.get(f"/api/v1/employees/{employee_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["first_name"] == "Jane"


async def test_admin_can_update_employee(client):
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

    update_resp = await client.patch(
        f"/api/v1/employees/{employee_id}", headers=headers, json={"job_title": "Senior Engineer"}
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["job_title"] == "Senior Engineer"


async def test_employee_role_cannot_create_employees(client):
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
    headers = _auth_header(login_resp.json()["access_token"])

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
    assert create_resp.status_code == 403


async def test_employee_role_can_list_employees(client):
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
    headers = _auth_header(login_resp.json()["access_token"])

    list_resp = await client.get("/api/v1/employees", headers=headers)
    assert list_resp.status_code == 200


async def test_employee_can_view_own_employee_record(client, caplog):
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

    # Link this employee to a fresh login via the invite flow, then check /me as them.
    with caplog.at_level(logging.INFO, logger="app.email"):
        user_resp = await client.post(
            "/api/v1/users",
            headers=headers,
            json={"email": "jane@acme-corp.com", "role": "employee", "employee_id": employee_id},
        )
    assert user_resp.status_code == 201, user_resp.text
    temp_password = extract_from_email_log(caplog.text, "Temporary password")
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "jane@acme-corp.com", "password": temp_password},
    )
    jane_headers = _auth_header(login_resp.json()["access_token"])

    me_resp = await client.get("/api/v1/employees/me", headers=jane_headers)
    assert me_resp.status_code == 200, me_resp.text
    assert me_resp.json()["id"] == employee_id
    assert me_resp.json()["first_name"] == "Jane"


async def test_unlinked_user_cannot_view_own_employee_record(client):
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
    headers = _auth_header(login_resp.json()["access_token"])

    resp = await client.get("/api/v1/employees/me", headers=headers)
    assert resp.status_code == 403


async def test_unauthenticated_request_is_rejected(client):
    resp = await client.get("/api/v1/employees")
    assert resp.status_code in (401, 403)


async def test_admin_can_view_and_update_personal_info(client):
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

    get_resp = await client.get(f"/api/v1/employees/{employee_id}/personal-info", headers=headers)
    assert get_resp.status_code == 200, get_resp.text
    assert get_resp.json()["personal_email"] is None

    update_resp = await client.patch(
        f"/api/v1/employees/{employee_id}/personal-info",
        headers=headers,
        json={"personal_email": "jane.personal@example.com", "phone_number": "555-0100"},
    )
    assert update_resp.status_code == 200, update_resp.text
    assert update_resp.json()["personal_email"] == "jane.personal@example.com"
    assert update_resp.json()["phone_number"] == "555-0100"


async def test_viewing_personal_info_is_audit_logged(client):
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

    await client.get(f"/api/v1/employees/{employee_id}/personal-info", headers=headers)

    logs_resp = await client.get(
        f"/api/v1/audit-logs?entity_type=employee&entity_id={employee_id}", headers=headers
    )
    actions = {entry["action"] for entry in logs_resp.json()}
    assert "employee.personal_info.viewed" in actions


async def test_employee_can_view_and_update_own_personal_info(client, caplog):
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

    with caplog.at_level(logging.INFO, logger="app.email"):
        user_resp = await client.post(
            "/api/v1/users",
            headers=headers,
            json={"email": "jane@acme-corp.com", "role": "employee", "employee_id": employee_id},
        )
    assert user_resp.status_code == 201, user_resp.text
    temp_password = extract_from_email_log(caplog.text, "Temporary password")
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "jane@acme-corp.com", "password": temp_password},
    )
    jane_headers = _auth_header(login_resp.json()["access_token"])

    get_resp = await client.get("/api/v1/employees/me/personal-info", headers=jane_headers)
    assert get_resp.status_code == 200, get_resp.text
    assert get_resp.json()["personal_email"] is None

    update_resp = await client.patch(
        "/api/v1/employees/me/personal-info",
        headers=jane_headers,
        json={"personal_email": "jane.personal@example.com", "phone_number": "555-0100"},
    )
    assert update_resp.status_code == 200, update_resp.text
    assert update_resp.json()["personal_email"] == "jane.personal@example.com"
    assert update_resp.json()["phone_number"] == "555-0100"


async def test_unlinked_user_cannot_view_own_personal_info(client):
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
    headers = _auth_header(login_resp.json()["access_token"])

    resp = await client.get("/api/v1/employees/me/personal-info", headers=headers)
    assert resp.status_code == 403


async def test_employee_role_cannot_view_personal_info(client):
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

    resp = await client.get(
        f"/api/v1/employees/{employee_id}/personal-info", headers=worker_headers
    )
    assert resp.status_code == 403
