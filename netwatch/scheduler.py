from apscheduler.schedulers.background import BackgroundScheduler
from .persistence import monitor_and_save
from collections.abc import Callable
def create_scheduler() -> BackgroundScheduler:
    job_defaults={
        "max_instances" : 1,
        "coalesce" : True,
        "misfire_grace_time" : 30
    }
    scheduler = BackgroundScheduler(job_defaults=job_defaults, timezone="UTC")
    return scheduler

def add_monitoring_job(
    scheduler: BackgroundScheduler,
    db_path: str,
    hostname: str,
    interval: int = 60,
    event_callback: Callable[[dict], None] | None = None
) -> None:
    if interval <= 0:
        raise ValueError("Interval must be greater than zero")
    scheduler.add_job(
        func=monitor_and_save,
        trigger="interval",
        seconds=interval,
        args=[db_path, hostname, event_callback],
        id=f"monitoring_{hostname}",
        replace_existing=True
    )

def remove_monitoring_job(
    scheduler: BackgroundScheduler,
    hostname: str
) -> bool:
    if scheduler.get_job(f"monitoring_{hostname}") is None:
        return False
    scheduler.remove_job(f"monitoring_{hostname}")
    return True

def get_monitoring_jobs(
    scheduler: BackgroundScheduler
) -> list[dict]:
    jobs = []
    for job in scheduler.get_jobs():
        if not job.id.startswith("monitoring_"):
            continue
        next_run_time = getattr(job, "next_run_time", None)
        jobs.append({
            "id": job.id,
            "hostname": job.args[1],
            "interval": int(job.trigger.interval.total_seconds()),
            "next_run_time": next_run_time.isoformat() if next_run_time is not None else None
        })
    return jobs

