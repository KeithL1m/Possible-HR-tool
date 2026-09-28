from app.tests.conftest import bootstrap_org
from app.tests.test_attendance import _create_employee_for_admin
from app.tests.test_employees import _create_employee_role_user


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_employee_can_create_and_view_own_request(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type": "vacation",
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Family trip",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    assert create_resp.json()["status"] == "pending"

    mine_resp = await client.get("/api/v1/leave-requests/me", headers=headers)
    assert mine_resp.status_code == 200
    assert len(mine_resp.json()) == 1


async def test_end_date_before_start_date_rejected(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)

    resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type": "sick",
            "start_date": "2026-10-09",
            "end_date": "2026-10-05",
            "reason": "N/A",
        },
    )
    assert resp.status_code == 422


async def test_overlapping_request_rejected(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)

    await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type": "vacation",
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Family trip",
        },
    )

    overlap_resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type": "sick",
            "start_date": "2026-10-08",
            "end_date": "2026-10-11",
            "reason": "Unrelated",
        },
    )
    assert overlap_resp.status_code == 409


async def test_manager_can_approve_request(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type": "vacation",
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Family trip",
        },
    )
    request_id = create_resp.json()["id"]

    approve_resp = await client.patch(
        f"/api/v1/leave-requests/{request_id}/approve", headers=headers
    )
    assert approve_resp.status_code == 200, approve_resp.text
    body = approve_resp.json()
    assert body["status"] == "approved"
    assert body["decided_by"] is not None
    assert body["decided_at"] is not None


async def test_manager_can_reject_request(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type": "unpaid",
            "start_date": "2026-10-05",
            "end_date": "2026-10-05",
            "reason": "Personal",
        },
    )
    request_id = create_resp.json()["id"]

    reject_resp = await client.patch(f"/api/v1/leave-requests/{request_id}/reject", headers=headers)
    assert reject_resp.status_code == 200, reject_resp.text
    assert reject_resp.json()["status"] == "rejected"


async def test_cannot_decide_a_request_twice(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type": "vacation",
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Family trip",
        },
    )
    request_id = create_resp.json()["id"]

    await client.patch(f"/api/v1/leave-requests/{request_id}/approve", headers=headers)
    second = await client.patch(f"/api/v1/leave-requests/{request_id}/reject", headers=headers)
    assert second.status_code == 409


async def test_employee_role_cannot_approve_requests(client):
    tokens = await bootstrap_org(client)
    admin_headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, admin_headers)

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=admin_headers,
        json={
            "leave_type": "vacation",
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Family trip",
        },
    )
    request_id = create_resp.json()["id"]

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
        f"/api/v1/leave-requests/{request_id}/approve", headers=worker_headers
    )
    assert resp.status_code == 403


async def test_leave_requires_linked_employee(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    # no employee record created/linked for this admin

    resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type": "vacation",
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Family trip",
        },
    )
    assert resp.status_code == 403
