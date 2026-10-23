import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.database import AsyncSessionLocal
from app.services import attendance_service

logger = logging.getLogger("app.scheduler")

# Explicit UTC, matching every other datetime in this app — also sidesteps
# apscheduler/tzlocal auto-detecting the local OS timezone, which crashes on
# Windows when the system's tzdata can't be resolved to an IANA zoneinfo key
# (hit this for real: ZoneInfoNotFoundError on 'British Columbia Standard Time').
scheduler = AsyncIOScheduler(timezone="UTC")


async def _run_forgotten_clockout_sweep() -> None:
    async with AsyncSessionLocal() as db:
        flagged = await attendance_service.sweep_forgotten_clockouts(db)
    if flagged:
        logger.info("Forgotten clock-out sweep flagged %d time entries", flagged)


def start() -> None:
    # IntervalTrigger does its own independent local-timezone lookup if not
    # given one explicitly, regardless of the scheduler's own timezone — hit
    # the same Windows tzlocal crash here too, so pin it here as well.
    scheduler.add_job(
        _run_forgotten_clockout_sweep,
        trigger=IntervalTrigger(hours=6, timezone="UTC"),
        id="forgotten_clockout_sweep",
    )
    scheduler.start()


def shutdown() -> None:
    scheduler.shutdown()
