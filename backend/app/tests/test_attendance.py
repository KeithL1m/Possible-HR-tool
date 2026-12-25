import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.leave_request import LeaveRequest, LeaveRequestStatus
from app.models.leave_type_config import LeaveTypeConfig
from app.models.organization import Organization
from app.models.overtime_request import OvertimeRequest, OvertimeRequestStatus
from app.models.time_entry import TimeEntry
from app.models.user import User
from app.services import attendance_service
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


async def test_approved_leave_reduces_weekly_overtime_threshold(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    employee_id = await _create_employee_for_admin(client, headers)

    today = datetime.now(UTC).date()
    monday = today - timedelta(days=today.weekday())
    leave_day = monday  # a weekday, guaranteed by construction
    work_day = monday + timedelta(days=1)

    async with AsyncSessionLocal() as db:
        org = (
            await db.execute(select(Organization).where(Organization.slug == "acme"))
        ).scalar_one()
        org.overtime_threshold_hours = 10  # 2 hours/weekday at a 5-day week

        vacation = (
            await db.execute(
                select(LeaveTypeConfig).where(
                    LeaveTypeConfig.org_id == org.id, LeaveTypeConfig.name == "Vacation"
                )
            )
        ).scalar_one()
        db.add(
            LeaveRequest(
                org_id=org.id,
                employee_id=uuid.UUID(employee_id),
                leave_type_id=vacation.id,
                start_date=leave_day,
                end_date=leave_day,
                reason="Approved day off",
                status=LeaveRequestStatus.APPROVED,
            )
        )

        shift_start = datetime.combine(work_day, datetime.min.time(), tzinfo=UTC)
        db.add(
            TimeEntry(
                org_id=org.id,
                employee_id=uuid.UUID(employee_id),
                clock_in=shift_start,
                clock_out=shift_start + timedelta(hours=9),
            )
        )
        await db.commit()

    resp = await client.get("/api/v1/attendance/me/timesheet", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    # threshold is 10 - (10/5 * 1 leave weekday) = 8, so 9 worked hours is 1h overtime
    assert body["total_hours"] == 9.0
    assert body["regular_hours"] == 8.0
    assert body["overtime_hours"] == 1.0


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


async def test_sweep_flags_entries_open_too_long_but_not_recent_ones(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    employee_id = await _create_employee_for_admin(client, headers)

    async with AsyncSessionLocal() as db:
        org = (
            await db.execute(select(Organization).where(Organization.slug == "acme"))
        ).scalar_one()

        stale = TimeEntry(
            org_id=org.id,
            employee_id=uuid.UUID(employee_id),
            clock_in=datetime.now(UTC) - timedelta(hours=20),
            clock_out=None,
        )
        recent = TimeEntry(
            org_id=org.id,
            employee_id=uuid.UUID(employee_id),
            clock_in=datetime.now(UTC) - timedelta(hours=2),
            clock_out=None,
        )
        old_but_closed = TimeEntry(
            org_id=org.id,
            employee_id=uuid.UUID(employee_id),
            clock_in=datetime.now(UTC) - timedelta(days=5),
            clock_out=datetime.now(UTC) - timedelta(days=5) + timedelta(hours=8),
        )
        db.add_all([stale, recent, old_but_closed])
        await db.commit()

        flagged_count = await attendance_service.sweep_forgotten_clockouts(db)
        assert flagged_count == 1

        await db.refresh(stale)
        await db.refresh(recent)
        await db.refresh(old_but_closed)
        assert stale.needs_review is True
        assert recent.needs_review is False
        assert old_but_closed.needs_review is False

        await db.refresh(org)
        assert org.last_swept_at is not None
        assert org.last_swept_flagged_count == 1


async def test_sweep_stamps_last_swept_at_even_when_nothing_flagged(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    await _create_employee_for_admin(client, headers)

    async with AsyncSessionLocal() as db:
        org = (
            await db.execute(select(Organization).where(Organization.slug == "acme"))
        ).scalar_one()
        assert org.last_swept_at is None

        flagged_count = await attendance_service.sweep_forgotten_clockouts(db)
        assert flagged_count == 0

        await db.refresh(org)
        assert org.last_swept_at is not None
        assert org.last_swept_flagged_count == 0


async def test_admin_can_trigger_sweep_now(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    employee_id = await _create_employee_for_admin(client, headers)

    async with AsyncSessionLocal() as db:
        org = (
            await db.execute(select(Organization).where(Organization.slug == "acme"))
        ).scalar_one()
        db.add(
            TimeEntry(
                org_id=org.id,
                employee_id=uuid.UUID(employee_id),
                clock_in=datetime.now(UTC) - timedelta(hours=20),
                clock_out=None,
            )
        )
        await db.commit()

    resp = await client.post("/api/v1/attendance/sweep", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["flagged_count"] == 1
    assert body["last_swept_at"] is not None

    org_resp = await client.get("/api/v1/organizations/me", headers=headers)
    assert org_resp.json()["last_swept_flagged_count"] == 1


async def test_manual_sweep_does_not_touch_other_orgs(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    employee_id = await _create_employee_for_admin(client, headers)

    other_bootstrap = {
        "setup_token": "test-bootstrap-token",
        "org_name": "Other Co",
        "org_slug": "other-co",
        "admin_email": "admin@other-co.com",
        "admin_password": "a-different-password-123",
    }
    await client.post("/api/v1/auth/bootstrap", json=other_bootstrap)

    async with AsyncSessionLocal() as db:
        acme = (
            await db.execute(select(Organization).where(Organization.slug == "acme"))
        ).scalar_one()
        other = (
            await db.execute(select(Organization).where(Organization.slug == "other-co"))
        ).scalar_one()
        db.add(
            TimeEntry(
                org_id=acme.id,
                employee_id=uuid.UUID(employee_id),
                clock_in=datetime.now(UTC) - timedelta(hours=20),
                clock_out=None,
            )
        )
        await db.commit()

    await client.post("/api/v1/attendance/sweep", headers=headers)

    async with AsyncSessionLocal() as db:
        other = (
            await db.execute(select(Organization).where(Organization.slug == "other-co"))
        ).scalar_one()
        assert other.last_swept_at is None


async def test_non_admin_cannot_trigger_sweep(client):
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

    resp = await client.post("/api/v1/attendance/sweep", headers=worker_headers)
    assert resp.status_code == 403


async def test_needs_review_lists_only_flagged_entries(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    employee_id = await _create_employee_for_admin(client, headers)

    async with AsyncSessionLocal() as db:
        org = (
            await db.execute(select(Organization).where(Organization.slug == "acme"))
        ).scalar_one()
        db.add_all(
            [
                TimeEntry(
                    org_id=org.id,
                    employee_id=uuid.UUID(employee_id),
                    clock_in=datetime.now(UTC) - timedelta(hours=20),
                    clock_out=None,
                ),
                TimeEntry(
                    org_id=org.id,
                    employee_id=uuid.UUID(employee_id),
                    clock_in=datetime.now(UTC) - timedelta(hours=2),
                    clock_out=None,
                ),
            ]
        )
        await db.commit()
        await attendance_service.sweep_forgotten_clockouts(db)

    resp = await client.get("/api/v1/attendance/needs-review", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body) == 1
    assert body[0]["needs_review"] is True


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


async def test_overtime_reconciliation_flags_mismatch(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    employee_id = await _create_employee_for_admin(client, headers)

    today = datetime.now(UTC).date()
    monday = today - timedelta(days=today.weekday())

    async with AsyncSessionLocal() as db:
        org = (
            await db.execute(select(Organization).where(Organization.slug == "acme"))
        ).scalar_one()
        org.overtime_threshold_hours = 5

        db.add(
            OvertimeRequest(
                org_id=org.id,
                employee_id=uuid.UUID(employee_id),
                date=monday,
                expected_hours=3,
                reason="Approved overtime",
                status=OvertimeRequestStatus.APPROVED,
            )
        )
        shift_start = datetime.combine(monday, datetime.min.time(), tzinfo=UTC)
        db.add(
            TimeEntry(
                org_id=org.id,
                employee_id=uuid.UUID(employee_id),
                clock_in=shift_start,
                clock_out=shift_start + timedelta(hours=10),  # 5h over the 5h threshold
            )
        )
        await db.commit()

    resp = await client.get(
        "/api/v1/attendance/overtime-reconciliation",
        headers=headers,
        params={"week_start": monday.isoformat()},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body) == 1
    row = body[0]
    assert row["requested_hours"] == 3.0
    assert row["worked_hours"] == 5.0
    assert row["difference"] == 2.0
    assert row["is_mismatch"] is True


async def test_overtime_reconciliation_not_flagged_when_matching(client):
    tokens = await bootstrap_org(client)
    headers = _auth_header(tokens["access_token"])
    employee_id = await _create_employee_for_admin(client, headers)

    today = datetime.now(UTC).date()
    monday = today - timedelta(days=today.weekday())

    async with AsyncSessionLocal() as db:
        org = (
            await db.execute(select(Organization).where(Organization.slug == "acme"))
        ).scalar_one()
        org.overtime_threshold_hours = 5

        db.add(
            OvertimeRequest(
                org_id=org.id,
                employee_id=uuid.UUID(employee_id),
                date=monday,
                expected_hours=3,
                reason="Approved overtime",
                status=OvertimeRequestStatus.APPROVED,
            )
        )
        shift_start = datetime.combine(monday, datetime.min.time(), tzinfo=UTC)
        db.add(
            TimeEntry(
                org_id=org.id,
                employee_id=uuid.UUID(employee_id),
                clock_in=shift_start,
                clock_out=shift_start + timedelta(hours=8),  # exactly 3h over threshold
            )
        )
        await db.commit()

    resp = await client.get(
        "/api/v1/attendance/overtime-reconciliation",
        headers=headers,
        params={"week_start": monday.isoformat()},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body) == 1
    assert body[0]["difference"] == 0.0
    assert body[0]["is_mismatch"] is False


async def test_non_admin_cannot_view_overtime_reconciliation(client):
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

    resp = await client.get("/api/v1/attendance/overtime-reconciliation", headers=worker_headers)
    assert resp.status_code == 403
