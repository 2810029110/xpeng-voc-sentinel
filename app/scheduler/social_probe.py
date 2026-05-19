from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.dependencies import get_demo_intake, get_pipeline


async def run_demo_probe(limit: int = 10) -> str:
    intake = get_demo_intake()
    pipeline = get_pipeline()
    batch = intake.hotboard_batch(limit=limit)
    report = await pipeline.process_batch(batch)
    return report.batch_id


def build_scheduler(interval_minutes: int = 30) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
    scheduler.add_job(run_demo_probe, "interval", minutes=interval_minutes, id="demo-social-probe", replace_existing=True)
    return scheduler
