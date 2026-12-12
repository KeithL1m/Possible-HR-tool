import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.leave_request import LeaveRequest, LeaveRequestStatus
from app.models.organization import Organization
from app.models.time_entry import TimeEntry
from app.schemas.attendance import TimesheetDay, TimesheetResponse

# Duration-based, not calendar-day-based: a continuously open entry this long
# is implausible as a real shift, regardless of timezone or whether it spans
# midnight (a legitimate overnight shift would otherwise be misflagged by a
# calendar-midnight rule).
FORGOTTEN_CLOCKOUT_THRESHOLD = timedelta(hours=16)


async def sweep_forgotten_clockouts(db: AsyncSession, *, org_id: uuid.UUID | None = None) -> int:
    """Flags time entries that have been open too long to be a real shift.
    With org_id=None (the scheduled job), this runs for every tenant, not on
    behalf of a logged-in user; passed an org_id (the manual "run now"
    trigger), it's scoped to just that org, since one org's admin shouldn't
    be able to kick off a sweep of every other tenant's data.

    Also stamps last_swept_at/last_swept_flagged_count on every org this
    pass covers, even ones with nothing flagged — that's the "proof of
    life" signal shown on the Settings page, deliberately not audit-logged
    since this runs every 6 hours and would drown out real activity there.
    """
    cutoff = datetime.now(UTC) - FORGOTTEN_CLOCKOUT_THRESHOLD
    entries_query = select(TimeEntry).where(
        TimeEntry.clock_out.is_(None), TimeEntry.clock_in < cutoff
    )
    if org_id is not None:
        entries_query = entries_query.where(TimeEntry.org_id == org_id)
    entries = list((await db.execute(entries_query)).scalars().all())

    flagged_counts: dict[uuid.UUID, int] = {}
    for entry in entries:
        entry.needs_review = True
        flagged_counts[entry.org_id] = flagged_counts.get(entry.org_id, 0) + 1

    orgs_query = select(Organization)
    if org_id is not None:
        orgs_query = orgs_query.where(Organization.id == org_id)
    now = datetime.now(UTC)
    for org in (await db.execute(orgs_query)).scalars().all():
        org.last_swept_at = now
        org.last_swept_flagged_count = flagged_counts.get(org.id, 0)

    await db.commit()
    return len(entries)


async def _get_open_entry(
    db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID
) -> TimeEntry | None:
    result = await db.execute(
        select(TimeEntry).where(
            TimeEntry.org_id == org_id,
            TimeEntry.employee_id == employee_id,
            TimeEntry.clock_out.is_(None),
        )
    )
    return result.scalar_one_or_none()


async def clock_in(db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID) -> TimeEntry:
    if await _get_open_entry(db, org_id=org_id, employee_id=employee_id) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Already clocked in")

    entry = TimeEntry(org_id=org_id, employee_id=employee_id, clock_in=datetime.now(UTC))
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


async def clock_out(db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID) -> TimeEntry:
    entry = await _get_open_entry(db, org_id=org_id, employee_id=employee_id)
    if entry is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Not currently clocked in")

    entry.clock_out = datetime.now(UTC)
    await db.commit()
    await db.refresh(entry)
    return entry


async def list_active_entries(db: AsyncSession, *, org_id: uuid.UUID) -> list[TimeEntry]:
    """Org-wide — every employee currently clocked in (no clock_out yet), for
    the "who's working right now" manager/admin view."""
    result = await db.execute(
        select(TimeEntry).where(TimeEntry.org_id == org_id, TimeEntry.clock_out.is_(None))
    )
    return list(result.scalars().all())


async def list_needs_review_entries(db: AsyncSession, *, org_id: uuid.UUID) -> list[TimeEntry]:
    """Org-wide — every entry the sweep (or a future manual flag) has marked
    needs_review, regardless of when that happened, so a manager can see
    what's actually outstanding rather than just the count from the most
    recent sweep run."""
    result = await db.execute(
        select(TimeEntry)
        .where(TimeEntry.org_id == org_id, TimeEntry.needs_review.is_(True))
        .order_by(TimeEntry.clock_in)
    )
    return list(result.scalars().all())


async def list_entries(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    employee_id: uuid.UUID,
    start: date | None = None,
    end: date | None = None,
) -> list[TimeEntry]:
    query = select(TimeEntry).where(
        TimeEntry.org_id == org_id, TimeEntry.employee_id == employee_id
    )
    if start is not None:
        query = query.where(
            TimeEntry.clock_in >= datetime.combine(start, datetime.min.time(), tzinfo=UTC)
        )
    if end is not None:
        query = query.where(
            TimeEntry.clock_in
            < datetime.combine(end + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
        )
    query = query.order_by(TimeEntry.clock_in.desc())
    result = await db.execute(query)
    return list(result.scalars().all())


async def _count_approved_leave_weekdays(
    db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID, week_start: date, week_end: date
) -> int:
    """How many Mon-Fri days in this week fall under an approved leave
    request — used to scale down the overtime threshold for the week, since
    a day off is a day the employee was never expected to work. Weekends
    aren't counted even if a leave request happens to span one — they
    weren't workdays to begin with, so leave on one doesn't reduce an
    already-zero expectation."""
    result = await db.execute(
        select(LeaveRequest).where(
            LeaveRequest.org_id == org_id,
            LeaveRequest.employee_id == employee_id,
            LeaveRequest.status == LeaveRequestStatus.APPROVED,
            LeaveRequest.start_date <= week_end,
            LeaveRequest.end_date >= week_start,
        )
    )
    requests = list(result.scalars().all())
    if not requests:
        return 0

    leave_weekdays = set()
    for i in range(7):
        day = week_start + timedelta(days=i)
        if day.weekday() >= 5:  # Saturday/Sunday
            continue
        if any(req.start_date <= day <= req.end_date for req in requests):
            leave_weekdays.add(day)
    return len(leave_weekdays)


async def compute_timesheet(
    db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID, week_start: date
) -> TimesheetResponse:
    week_end = week_start + timedelta(days=6)
    entries = await list_entries(
        db, org_id=org_id, employee_id=employee_id, start=week_start, end=week_end
    )

    hours_by_day: dict[date, float] = {week_start + timedelta(days=i): 0.0 for i in range(7)}
    for entry in entries:
        if entry.clock_out is None:
            continue  # still clocked in — excluded from totals until finalized
        day = entry.clock_in.date()
        duration_hours = (entry.clock_out - entry.clock_in).total_seconds() / 3600
        hours_by_day[day] = hours_by_day.get(day, 0.0) + duration_hours

    total_hours = sum(hours_by_day.values())

    org_result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = org_result.scalar_one()

    # Approved leave reduces the week's overtime threshold proportionally
    # (1/5th of the weekly threshold per weekday on leave) — otherwise someone
    # who takes a day off and then works long hours the rest of the week
    # could be doing real overtime that never gets flagged, since the
    # threshold would still assume every day was available to work.
    leave_weekdays = await _count_approved_leave_weekdays(
        db, org_id=org_id, employee_id=employee_id, week_start=week_start, week_end=week_end
    )
    daily_threshold = org.overtime_threshold_hours / 5
    effective_threshold = max(0.0, org.overtime_threshold_hours - daily_threshold * leave_weekdays)

    regular_hours = min(total_hours, effective_threshold)
    overtime_hours = max(0.0, total_hours - effective_threshold)

    return TimesheetResponse(
        week_start=week_start,
        week_end=week_end,
        days=[TimesheetDay(date=d, hours=round(h, 2)) for d, h in sorted(hours_by_day.items())],
        regular_hours=round(regular_hours, 2),
        overtime_hours=round(overtime_hours, 2),
        total_hours=round(total_hours, 2),
    )
