from app.tests.conftest import bootstrap_org, get_leave_type_id
from app.tests.test_attendance import _create_employee_for_admin
from app.tests.test_employees import _create_employee_role_user


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_employee_can_create_and_view_own_request(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)
    vacation_id = await get_leave_type_id(client, headers, "Vacation")

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": vacation_id,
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
    sick_id = await get_leave_type_id(client, headers, "Sick")

    resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": sick_id,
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
    vacation_id = await get_leave_type_id(client, headers, "Vacation")
    sick_id = await get_leave_type_id(client, headers, "Sick")

    await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": vacation_id,
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Family trip",
        },
    )

    overlap_resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": sick_id,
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
    vacation_id = await get_leave_type_id(client, headers, "Vacation")

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": vacation_id,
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
    unpaid_id = await get_leave_type_id(client, headers, "Unpaid")

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": unpaid_id,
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
    vacation_id = await get_leave_type_id(client, headers, "Vacation")

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": vacation_id,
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
    vacation_id = await get_leave_type_id(client, admin_headers, "Vacation")

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=admin_headers,
        json={
            "leave_type_id": vacation_id,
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


async def test_default_leave_balance_matches_bootstrap_seed(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)

    resp = await client.get("/api/v1/leave-requests/me/balance", headers=headers)
    assert resp.status_code == 200, resp.text
    balances = {b["leave_type_name"]: b for b in resp.json()}
    assert balances["Vacation"]["allocated"] == 15
    assert balances["Vacation"]["available"] == 15
    assert balances["Sick"]["allocated"] == 7
    assert balances["Sick"]["available"] == 7
    # Unlimited types still show up, just with null allocated/available.
    assert balances["Unpaid"]["allocated"] is None
    assert balances["Unpaid"]["available"] is None


async def test_approved_request_reduces_balance(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)
    vacation_id = await get_leave_type_id(client, headers, "Vacation")

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": vacation_id,
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",  # 5 days inclusive
            "reason": "Trip",
        },
    )
    request_id = create_resp.json()["id"]

    # Still pending — shouldn't count against the balance yet.
    before_approval = await client.get("/api/v1/leave-requests/me/balance", headers=headers)
    vacation = next(b for b in before_approval.json() if b["leave_type_name"] == "Vacation")
    assert vacation["available"] == 15

    await client.patch(f"/api/v1/leave-requests/{request_id}/approve", headers=headers)

    after_approval = await client.get("/api/v1/leave-requests/me/balance", headers=headers)
    vacation = next(b for b in after_approval.json() if b["leave_type_name"] == "Vacation")
    assert vacation["used"] == 5
    assert vacation["available"] == 10


async def test_rejected_request_does_not_reduce_balance(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)
    sick_id = await get_leave_type_id(client, headers, "Sick")

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": sick_id,
            "start_date": "2026-10-05",
            "end_date": "2026-10-06",
            "reason": "Flu",
        },
    )
    request_id = create_resp.json()["id"]
    await client.patch(f"/api/v1/leave-requests/{request_id}/reject", headers=headers)

    resp = await client.get("/api/v1/leave-requests/me/balance", headers=headers)
    sick = next(b for b in resp.json() if b["leave_type_name"] == "Sick")
    assert sick["available"] == 7


async def test_request_exceeding_balance_is_rejected(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)
    sick_id = await get_leave_type_id(client, headers, "Sick")

    resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": sick_id,
            "start_date": "2026-10-05",
            "end_date": "2026-10-12",  # 8 days, exceeds the 7-day default
            "reason": "Extended illness",
        },
    )
    assert resp.status_code == 409
    assert "7" in resp.json()["detail"]


async def test_unpaid_leave_has_no_balance_limit(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)
    unpaid_id = await get_leave_type_id(client, headers, "Unpaid")

    resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": unpaid_id,
            "start_date": "2026-10-05",
            "end_date": "2026-12-05",  # 2 months — would fail any real allotment
            "reason": "Sabbatical",
        },
    )
    assert resp.status_code == 201, resp.text


async def test_admin_can_change_leave_type_default(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)
    vacation_id = await get_leave_type_id(client, headers, "Vacation")
    sick_id = await get_leave_type_id(client, headers, "Sick")

    await client.patch(
        f"/api/v1/leave-types/{vacation_id}", headers=headers, json={"default_days_per_year": 20}
    )
    await client.patch(
        f"/api/v1/leave-types/{sick_id}", headers=headers, json={"default_days_per_year": 10}
    )

    resp = await client.get("/api/v1/leave-requests/me/balance", headers=headers)
    balances = {b["leave_type_name"]: b for b in resp.json()}
    assert balances["Vacation"]["allocated"] == 20
    assert balances["Sick"]["allocated"] == 10


async def test_leave_requires_linked_employee(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    # no employee record created/linked for this admin
    vacation_id = await get_leave_type_id(client, headers, "Vacation")

    resp = await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": vacation_id,
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Family trip",
        },
    )
    assert resp.status_code == 403


async def test_admin_can_create_rename_and_delete_leave_type(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])

    create_resp = await client.post(
        "/api/v1/leave-types",
        headers=headers,
        json={"name": "Marriage Leave", "default_days_per_year": 8},
    )
    assert create_resp.status_code == 201, create_resp.text
    leave_type_id = create_resp.json()["id"]

    rename_resp = await client.patch(
        f"/api/v1/leave-types/{leave_type_id}", headers=headers, json={"name": "Wedding Leave"}
    )
    assert rename_resp.status_code == 200
    assert rename_resp.json()["name"] == "Wedding Leave"

    delete_resp = await client.delete(f"/api/v1/leave-types/{leave_type_id}", headers=headers)
    assert delete_resp.status_code == 204

    list_resp = await client.get("/api/v1/leave-types", headers=headers)
    assert "Wedding Leave" not in [lt["name"] for lt in list_resp.json()]


async def test_cannot_delete_leave_type_in_use(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)
    vacation_id = await get_leave_type_id(client, headers, "Vacation")

    await client.post(
        "/api/v1/leave-requests",
        headers=headers,
        json={
            "leave_type_id": vacation_id,
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Trip",
        },
    )

    resp = await client.delete(f"/api/v1/leave-types/{vacation_id}", headers=headers)
    assert resp.status_code == 409


async def test_non_admin_cannot_manage_leave_types(client):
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

    resp = await client.post(
        "/api/v1/leave-types",
        headers=worker_headers,
        json={"name": "Bonus Leave", "default_days_per_year": 5},
    )
    assert resp.status_code == 403


async def test_employee_override_takes_precedence_over_org_default(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    employee_id = await _create_employee_for_admin(client, headers)
    vacation_id = await get_leave_type_id(client, headers, "Vacation")

    set_resp = await client.put(
        f"/api/v1/employees/{employee_id}/leave-overrides/{vacation_id}",
        headers=headers,
        json={"days_per_year": 25},
    )
    assert set_resp.status_code == 204, set_resp.text

    resp = await client.get("/api/v1/leave-requests/me/balance", headers=headers)
    vacation = next(b for b in resp.json() if b["leave_type_name"] == "Vacation")
    assert vacation["allocated"] == 25

    overrides_resp = await client.get(
        f"/api/v1/employees/{employee_id}/leave-overrides", headers=headers
    )
    vacation_override = next(
        o for o in overrides_resp.json() if o["leave_type_name"] == "Vacation"
    )
    assert vacation_override["is_override"] is True
    assert vacation_override["days_per_year"] == 25


async def test_clearing_override_reverts_to_org_default(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    employee_id = await _create_employee_for_admin(client, headers)
    vacation_id = await get_leave_type_id(client, headers, "Vacation")

    await client.put(
        f"/api/v1/employees/{employee_id}/leave-overrides/{vacation_id}",
        headers=headers,
        json={"days_per_year": 25},
    )
    clear_resp = await client.delete(
        f"/api/v1/employees/{employee_id}/leave-overrides/{vacation_id}", headers=headers
    )
    assert clear_resp.status_code == 204

    resp = await client.get("/api/v1/leave-requests/me/balance", headers=headers)
    vacation = next(b for b in resp.json() if b["leave_type_name"] == "Vacation")
    assert vacation["allocated"] == 15
