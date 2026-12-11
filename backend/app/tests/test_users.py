import logging

from app.tests.conftest import bootstrap_org, extract_from_email_log
from app.tests.test_employees import _create_employee_role_user


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_admin_can_create_standalone_user(client, caplog):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    with caplog.at_level(logging.INFO, logger="app.email"):
        resp = await client.post(
            "/api/v1/users",
            headers=headers,
            json={"email": "new.manager@acme-corp.com", "role": "manager"},
        )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["email"] == "new.manager@acme-corp.com"
    assert body["role"] == "manager"
    # the temp password is no longer in the response — it only travels by email now
    assert "temporary_password" not in body
    temp_password = extract_from_email_log(caplog.text, "Temporary password")

    # the temporary password actually works
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "new.manager@acme-corp.com",
            "password": temp_password,
        },
    )
    assert login_resp.status_code == 200, login_resp.text


async def test_admin_can_create_user_linked_to_employee(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    employee_resp = await client.post(
        "/api/v1/employees",
        headers=headers,
        json={
            "first_name": "Jane",
            "last_name": "Doe",
            "job_title": "Engineer",
            "hire_date": "2024-01-15",
        },
    )
    employee_id = employee_resp.json()["id"]

    resp = await client.post(
        "/api/v1/users",
        headers=headers,
        json={"email": "jane@acme-corp.com", "role": "employee", "employee_id": employee_id},
    )
    assert resp.status_code == 201, resp.text
    new_user_id = resp.json()["id"]

    get_resp = await client.get(f"/api/v1/employees/{employee_id}", headers=headers)
    assert get_resp.json()["user_id"] == new_user_id


async def test_cannot_link_user_to_employee_that_already_has_one(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    employee_resp = await client.post(
        "/api/v1/employees",
        headers=headers,
        json={
            "first_name": "Jane",
            "last_name": "Doe",
            "job_title": "Engineer",
            "hire_date": "2024-01-15",
        },
    )
    employee_id = employee_resp.json()["id"]

    await client.post(
        "/api/v1/users",
        headers=headers,
        json={"email": "jane@acme-corp.com", "role": "employee", "employee_id": employee_id},
    )
    second = await client.post(
        "/api/v1/users",
        headers=headers,
        json={"email": "jane2@acme-corp.com", "role": "employee", "employee_id": employee_id},
    )
    assert second.status_code == 409


async def test_cannot_create_user_with_duplicate_email(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    resp = await client.post(
        "/api/v1/users",
        headers=headers,
        json={"email": "admin@acme-corp.com", "role": "manager"},
    )
    assert resp.status_code == 409


async def test_employee_role_cannot_create_users(client):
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

    resp = await client.post(
        "/api/v1/users", headers=headers, json={"email": "x@acme-corp.com", "role": "employee"}
    )
    assert resp.status_code == 403


async def test_manager_role_cannot_create_users(client, caplog):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    with caplog.at_level(logging.INFO, logger="app.email"):
        manager_resp = await client.post(
            "/api/v1/users", headers=headers, json={"email": "manager@acme-corp.com", "role": "manager"}
        )
    assert manager_resp.status_code == 201, manager_resp.text
    manager_password = extract_from_email_log(caplog.text, "Temporary password")

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "manager@acme-corp.com", "password": manager_password},
    )
    manager_headers = _auth_header(login_resp.json()["access_token"])

    resp = await client.post(
        "/api/v1/users",
        headers=manager_headers,
        json={"email": "x@acme-corp.com", "role": "employee"},
    )
    assert resp.status_code == 403


async def test_admin_can_list_users(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    await client.post(
        "/api/v1/users", headers=headers, json={"email": "manager@acme-corp.com", "role": "manager"}
    )

    resp = await client.get("/api/v1/users", headers=headers)
    assert resp.status_code == 200
    emails = {u["email"] for u in resp.json()}
    assert "manager@acme-corp.com" in emails
    assert "admin@acme-corp.com" in emails


async def test_admin_can_deactivate_and_reactivate_a_user(client, caplog):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    with caplog.at_level(logging.INFO, logger="app.email"):
        create_resp = await client.post(
            "/api/v1/users", headers=headers, json={"email": "worker@acme-corp.com", "role": "employee"}
        )
    assert create_resp.status_code == 201, create_resp.text
    user_id = create_resp.json()["id"]
    temp_password = extract_from_email_log(caplog.text, "Temporary password")

    deactivate_resp = await client.patch(
        f"/api/v1/users/{user_id}", headers=headers, json={"is_active": False}
    )
    assert deactivate_resp.status_code == 200, deactivate_resp.text
    assert deactivate_resp.json()["is_active"] is False

    blocked_login = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "worker@acme-corp.com", "password": temp_password},
    )
    assert blocked_login.status_code == 401

    reactivate_resp = await client.patch(
        f"/api/v1/users/{user_id}", headers=headers, json={"is_active": True}
    )
    assert reactivate_resp.json()["is_active"] is True

    allowed_login = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "worker@acme-corp.com", "password": temp_password},
    )
    assert allowed_login.status_code == 200


async def test_deactivating_a_user_blocks_their_existing_token_immediately(client, caplog):
    tokens = await bootstrap_org(client)
    admin_headers = _auth_header(tokens["access_token"])

    with caplog.at_level(logging.INFO, logger="app.email"):
        create_resp = await client.post(
            "/api/v1/users",
            headers=admin_headers,
            json={"email": "worker@acme-corp.com", "role": "employee"},
        )
    assert create_resp.status_code == 201, create_resp.text
    user_id = create_resp.json()["id"]
    temp_password = extract_from_email_log(caplog.text, "Temporary password")

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "worker@acme-corp.com", "password": temp_password},
    )
    worker_headers = _auth_header(login_resp.json()["access_token"])

    await client.patch(f"/api/v1/users/{user_id}", headers=admin_headers, json={"is_active": False})

    # the worker's already-issued access token should stop working immediately,
    # not just block future logins
    resp = await client.get("/api/v1/employees", headers=worker_headers)
    assert resp.status_code == 401


async def test_non_admin_cannot_update_users(client, caplog):
    tokens = await bootstrap_org(client)
    admin_headers = _auth_header(tokens["access_token"])

    with caplog.at_level(logging.INFO, logger="app.email"):
        create_resp = await client.post(
            "/api/v1/users",
            headers=admin_headers,
            json={"email": "worker@acme-corp.com", "role": "employee"},
        )
    assert create_resp.status_code == 201, create_resp.text
    user_id = create_resp.json()["id"]
    temp_password = extract_from_email_log(caplog.text, "Temporary password")

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "worker@acme-corp.com", "password": temp_password},
    )
    worker_headers = _auth_header(login_resp.json()["access_token"])

    resp = await client.patch(
        f"/api/v1/users/{user_id}", headers=worker_headers, json={"is_active": False}
    )
    assert resp.status_code == 403
