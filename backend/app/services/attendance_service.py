import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization
from app.models.time_entry import TimeEntry
from app.schemas.attendance import TimesheetDay, TimesheetResponse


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

    regular_hours = min(total_hours, org.overtime_threshold_hours)
    overtime_hours = max(0.0, total_hours - org.overtime_threshold_hours)

    return TimesheetResponse(
        week_start=week_start,
        week_end=week_end,
        days=[TimesheetDay(date=d, hours=round(h, 2)) for d, h in sorted(hours_by_day.items())],
        regular_hours=round(regular_hours, 2),
        overtime_hours=round(overtime_hours, 2),
        total_hours=round(total_hours, 2),
    )
