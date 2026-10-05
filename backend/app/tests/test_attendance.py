import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.organization import Organization
from app.models.time_entry import TimeEntry
from app.models.user import User
from app.tests.conftest import bootstrap_org
from app.tests.test_employees import _create_employee_role_user


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _create_employee_for_admin(client, headers) -> str:
    async with AsyncSessionLocal() as db:
        admin = (
            await db.execute(select(User).where(User.email == "admin@acme-corp.com"))
        ).scalar_one()

    resp = await client.post(
        "/api/v1/employees",
        headers=headers,
        json={
            "first_name": "Jordan",
            "last_name": "Diaz",
            "job_title": "Admin",
            "hire_date": "2024-01-01",
            "user_id": str(admin.id),
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def test_clock_in_then_clock_out(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)

    clock_in_resp = await client.post("/api/v1/attendance/clock-in", headers=headers)
    assert clock_in_resp.status_code == 201, clock_in_resp.text
    assert clock_in_resp.json()["clock_out"] is None

    clock_out_resp = await client.post("/api/v1/attendance/clock-out", headers=headers)
    assert clock_out_resp.status_code == 200, clock_out_resp.text
    assert clock_out_resp.json()["clock_out"] is not None


async def test_cannot_clock_in_twice(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)

    await client.post("/api/v1/attendance/clock-in", headers=headers)
    second = await client.post("/api/v1/attendance/clock-in", headers=headers)
    assert second.status_code == 409


async def test_cannot_clock_out_without_clocking_in(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)

    resp = await client.post("/api/v1/attendance/clock-out", headers=headers)
    assert resp.status_code == 409


async def test_attendance_requires_linked_employee(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    # no employee record created/linked for this admin

    resp = await client.post("/api/v1/attendance/clock-in", headers=headers)
    assert resp.status_code == 403


async def test_timesheet_computes_regular_and_overtime_hours(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    employee_id = await _create_employee_for_admin(client, headers)

    async with AsyncSessionLocal() as db:
        org = (
            await db.execute(select(Organization).where(Organization.slug == "acme"))
        ).scalar_one()
        org.overtime_threshold_hours = 5

        today = datetime.now(UTC).date()
        monday = today - timedelta(days=today.weekday())
        shift_start = datetime.combine(monday, datetime.min.time(), tzinfo=UTC)
        db.add(
            TimeEntry(
                org_id=org.id,
                employee_id=uuid.UUID(employee_id),
                clock_in=shift_start,
                clock_out=shift_start + timedelta(hours=8),
            )
        )
        await db.commit()

    resp = await client.get("/api/v1/attendance/me/timesheet", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total_hours"] == 8.0
    assert body["regular_hours"] == 5.0
    assert body["overtime_hours"] == 3.0


async def test_employee_role_cannot_view_others_entries(client):
    tokens = await bootstrap_org(client)
    admin_headers = _auth_header(tokens["access_token"])
    employee_id = await _create_employee_for_admin(client, admin_headers)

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

    resp = await client.get(f"/api/v1/attendance/employees/{employee_id}", headers=worker_headers)
    assert resp.status_code == 403


async def test_active_entries_lists_only_currently_clocked_in(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)

    not_clocked_in_yet = await client.get("/api/v1/attendance/active", headers=headers)
    assert not_clocked_in_yet.status_code == 200
    assert not_clocked_in_yet.json() == []

    await client.post("/api/v1/attendance/clock-in", headers=headers)
    while_clocked_in = await client.get("/api/v1/attendance/active", headers=headers)
    assert len(while_clocked_in.json()) == 1
    assert while_clocked_in.json()[0]["clock_out"] is None

    await client.post("/api/v1/attendance/clock-out", headers=headers)
    after_clock_out = await client.get("/api/v1/attendance/active", headers=headers)
    assert after_clock_out.json() == []


async def test_employee_role_cannot_view_active_entries(client):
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

    resp = await client.get("/api/v1/attendance/active", headers=worker_headers)
    assert resp.status_code == 403
