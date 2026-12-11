import logging

from app.tests.conftest import bootstrap_org, extract_from_email_log, get_leave_type_id
from app.tests.test_attendance import _create_employee_for_admin


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _create_linked_worker(
    client, admin_headers, caplog, email: str = "worker@acme-corp.com"
) -> dict:
    """Creates an Employee + an employee-role login linked to it, logs in as
    them, and returns their tokens plus the employee id."""
    employee_resp = await client.post(
        "/api/v1/employees",
        headers=admin_headers,
        json={"first_name": "Jamie", "last_name": "Worker", "job_title": "Engineer", "hire_date": "2024-01-01"},
    )
    employee_id = employee_resp.json()["id"]

    with caplog.at_level(logging.INFO, logger="app.email"):
        user_resp = await client.post(
            "/api/v1/users",
            headers=admin_headers,
            json={"email": email, "role": "employee", "employee_id": employee_id},
        )
    assert user_resp.status_code == 201, user_resp.text
    temp_password = extract_from_email_log(caplog.text, "Temporary password")

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": email, "password": temp_password},
    )
    return {"tokens": login_resp.json(), "employee_id": employee_id}


async def test_leave_submission_notifies_managers_but_not_the_submitter(client, caplog):
    tokens = await bootstrap_org(client)
    admin_headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, admin_headers)

    worker = await _create_linked_worker(client, admin_headers, caplog)
    worker_headers = _auth_header(worker["tokens"]["access_token"])
    vacation_id = await get_leave_type_id(client, admin_headers, "Vacation")
    sick_id = await get_leave_type_id(client, admin_headers, "Sick")

    # The admin submitting their own request shouldn't notify themselves.
    await client.post(
        "/api/v1/leave-requests",
        headers=admin_headers,
        json={
            "leave_type_id": vacation_id,
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Trip",
        },
    )
    admin_unread = await client.get("/api/v1/notifications/unread-count", headers=admin_headers)
    assert admin_unread.json()["count"] == 0

    # The worker submitting should notify the admin (the only manager/admin here).
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="app.email"):
        submit_resp = await client.post(
            "/api/v1/leave-requests",
            headers=worker_headers,
            json={
                "leave_type_id": sick_id,
                "start_date": "2026-10-10",
                "end_date": "2026-10-10",
                "reason": "Flu",
            },
        )
    assert submit_resp.status_code == 201, submit_resp.text

    admin_unread_after = await client.get(
        "/api/v1/notifications/unread-count", headers=admin_headers
    )
    assert admin_unread_after.json()["count"] == 1

    admin_list = await client.get("/api/v1/notifications", headers=admin_headers)
    assert "Jamie Worker" in admin_list.json()[0]["message"]
    assert "Sick" in admin_list.json()[0]["message"]

    # The same message also went out as an email to the admin.
    assert "New leave request to review" in caplog.text
    assert "To: admin@acme-corp.com" in caplog.text
    assert "Jamie Worker" in caplog.text

    # The worker themselves shouldn't be notified about their own submission.
    worker_unread = await client.get("/api/v1/notifications/unread-count", headers=worker_headers)
    assert worker_unread.json()["count"] == 0


async def test_leave_decision_notifies_the_employee(client, caplog):
    tokens = await bootstrap_org(client)
    admin_headers = _auth_header(tokens["access_token"])

    worker = await _create_linked_worker(client, admin_headers, caplog)
    worker_headers = _auth_header(worker["tokens"]["access_token"])
    vacation_id = await get_leave_type_id(client, admin_headers, "Vacation")

    create_resp = await client.post(
        "/api/v1/leave-requests",
        headers=worker_headers,
        json={
            "leave_type_id": vacation_id,
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Trip",
        },
    )
    request_id = create_resp.json()["id"]

    caplog.clear()
    with caplog.at_level(logging.INFO, logger="app.email"):
        await client.patch(f"/api/v1/leave-requests/{request_id}/approve", headers=admin_headers)

    worker_unread = await client.get("/api/v1/notifications/unread-count", headers=worker_headers)
    assert worker_unread.json()["count"] == 1

    worker_list = await client.get("/api/v1/notifications", headers=worker_headers)
    assert "approved" in worker_list.json()[0]["message"]
    assert worker_list.json()[0]["entity_type"] == "leave_request"
    assert worker_list.json()[0]["entity_id"] == request_id

    # The same decision also went out as an email to the worker.
    assert "Your leave request was approved" in caplog.text
    assert "To: worker@acme-corp.com" in caplog.text


async def test_overtime_submission_and_decision_notify_correctly(client, caplog):
    tokens = await bootstrap_org(client)
    admin_headers = _auth_header(tokens["access_token"])

    worker = await _create_linked_worker(client, admin_headers, caplog)
    worker_headers = _auth_header(worker["tokens"]["access_token"])

    caplog.clear()
    with caplog.at_level(logging.INFO, logger="app.email"):
        create_resp = await client.post(
            "/api/v1/overtime-requests",
            headers=worker_headers,
            json={"date": "2026-10-01", "expected_hours": 3.5, "reason": "Launch prep"},
        )
    request_id = create_resp.json()["id"]

    admin_unread = await client.get("/api/v1/notifications/unread-count", headers=admin_headers)
    assert admin_unread.json()["count"] == 1
    admin_list = await client.get("/api/v1/notifications", headers=admin_headers)
    assert "requested overtime" in admin_list.json()[0]["message"]
    assert "New overtime request to review" in caplog.text
    assert "To: admin@acme-corp.com" in caplog.text

    caplog.clear()
    with caplog.at_level(logging.INFO, logger="app.email"):
        await client.patch(f"/api/v1/overtime-requests/{request_id}/reject", headers=admin_headers)

    worker_unread = await client.get("/api/v1/notifications/unread-count", headers=worker_headers)
    assert worker_unread.json()["count"] == 1
    worker_list = await client.get("/api/v1/notifications", headers=worker_headers)
    assert "rejected" in worker_list.json()[0]["message"]
    assert "Your overtime request was rejected" in caplog.text
    assert "To: worker@acme-corp.com" in caplog.text


async def test_mark_read_and_mark_all_read(client, caplog):
    tokens = await bootstrap_org(client)
    admin_headers = _auth_header(tokens["access_token"])

    worker = await _create_linked_worker(client, admin_headers, caplog)
    worker_headers = _auth_header(worker["tokens"]["access_token"])
    vacation_id = await get_leave_type_id(client, admin_headers, "Vacation")

    await client.post(
        "/api/v1/leave-requests",
        headers=worker_headers,
        json={
            "leave_type_id": vacation_id,
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Trip",
        },
    )
    await client.post(
        "/api/v1/overtime-requests",
        headers=worker_headers,
        json={"date": "2026-10-01", "expected_hours": 2, "reason": "Deploy"},
    )

    unread = await client.get("/api/v1/notifications/unread-count", headers=admin_headers)
    assert unread.json()["count"] == 2

    notifications = (await client.get("/api/v1/notifications", headers=admin_headers)).json()
    first_id = notifications[0]["id"]

    read_resp = await client.post(f"/api/v1/notifications/{first_id}/read", headers=admin_headers)
    assert read_resp.status_code == 200, read_resp.text
    assert read_resp.json()["read_at"] is not None

    after_one_read = await client.get("/api/v1/notifications/unread-count", headers=admin_headers)
    assert after_one_read.json()["count"] == 1

    mark_all_resp = await client.post("/api/v1/notifications/read-all", headers=admin_headers)
    assert mark_all_resp.status_code == 204

    after_all_read = await client.get("/api/v1/notifications/unread-count", headers=admin_headers)
    assert after_all_read.json()["count"] == 0


async def test_cannot_mark_someone_elses_notification_as_read(client, caplog):
    tokens = await bootstrap_org(client)
    admin_headers = _auth_header(tokens["access_token"])

    worker = await _create_linked_worker(client, admin_headers, caplog)
    worker_headers = _auth_header(worker["tokens"]["access_token"])
    vacation_id = await get_leave_type_id(client, admin_headers, "Vacation")

    await client.post(
        "/api/v1/leave-requests",
        headers=worker_headers,
        json={
            "leave_type_id": vacation_id,
            "start_date": "2026-10-05",
            "end_date": "2026-10-09",
            "reason": "Trip",
        },
    )

    admin_notifications = (await client.get("/api/v1/notifications", headers=admin_headers)).json()
    notification_id = admin_notifications[0]["id"]

    resp = await client.post(
        f"/api/v1/notifications/{notification_id}/read", headers=worker_headers
    )
    assert resp.status_code == 404
