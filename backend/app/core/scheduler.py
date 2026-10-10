import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.database import AsyncSessionLocal
from app.services import attendance_service

logger = logging.getLogger("app.scheduler")

scheduler = AsyncIOScheduler()


async def _run_forgotten_clockout_sweep() -> None:
    async with AsyncSessionLocal() as db:
        flagged = await attendance_service.sweep_forgotten_clockouts(db)
    if flagged:
        logger.info("Forgotten clock-out sweep flagged %d time entries", flagged)


def start() -> None:
    scheduler.add_job(
        _run_forgotten_clockout_sweep,
        trigger=IntervalTrigger(hours=6),
        id="forgotten_clockout_sweep",
    )
    scheduler.start()


def shutdown() -> None:
    scheduler.shutdown()
