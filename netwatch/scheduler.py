import logging
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from ipaddress import IPv4Address
from threading import RLock

from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED, JobExecutionEvent
from apscheduler.schedulers.background import BackgroundScheduler

from netwatch.database import (
    get_connection,
    get_saved_monitoring_jobs,
    save_monitoring_job,
    upsert_host,
)

from .database import (
    delete_saved_monitoring_job,
    get_host_by_ip,
    get_utc_timestamp,
    update_monitoring_job_interval,
    update_monitoring_job_last_run,
    update_monitoring_job_paused,
)
from .dns import resolve_allowed_ipv4_addresses
from .persistence import monitor_and_save
from .validation import is_allowed_ipv4_target

logger = logging.getLogger(__name__)
_monitoring_lock = RLock()


def _snapshot_job(scheduler: BackgroundScheduler, job_id: str) -> dict | None:
    job = scheduler.get_job(job_id)
    if job is None:
        return None
    job_kwargs = dict(job.kwargs)
    job_args = tuple(job.args)
    return {
        "id": job.id,
        "func": job.func,
        "args": job_args,
        "kwargs": job_kwargs,
        "trigger": job.trigger,
        "next_run_time": job.next_run_time,
        "name": job.name,
        "executor": job.executor,
        "coalesce": job.coalesce,
        "max_instances": job.max_instances,
        "misfire_grace_time": job.misfire_grace_time,
    }


def _restore_job(
    scheduler: BackgroundScheduler, job_id: str, snapshot: dict | None
) -> None:
    job = scheduler.get_job(job_id)
    if snapshot is None:
        if job is None:
            return None
        scheduler.remove_job(job_id)
        return None
    scheduler.add_job(**snapshot, replace_existing=True)


@contextmanager
def _monitoring_transaction(
    scheduler: BackgroundScheduler, db_path: str, job_id: str
) -> Iterator[sqlite3.Connection]:
    with _monitoring_lock:
        snapshot = _snapshot_job(scheduler, job_id)
        connection = get_connection(db_path)
        try:
            yield connection
            connection.commit()
        except Exception:
            try:
                connection.rollback()
            except Exception:
                logger.exception("Database rollback failed")

            try:
                _restore_job(scheduler, job_id, snapshot)
            except Exception:
                logger.exception("Scheduler compensation failed")

            raise
        finally:
            connection.close()


def _record_job_execution(event: JobExecutionEvent, db_path: str) -> None:
    if not event.job_id.startswith("monitoring_"):
        return
    ip_address = event.job_id.removeprefix("monitoring_")
    with _monitoring_lock:
        connection = get_connection(db_path)
        try:
            host = get_host_by_ip(connection, ip_address)
            if host is None:
                return
            timestamp = get_utc_timestamp()
            update_monitoring_job_last_run(connection, host["id"], timestamp)
            connection.commit()
        except Exception:
            connection.rollback()
            logger.exception("Failed to record job execution")
        finally:
            connection.close()


def create_scheduler(db_path: str) -> BackgroundScheduler:
    job_defaults = {"max_instances": 1, "coalesce": True, "misfire_grace_time": 30}
    scheduler = BackgroundScheduler(job_defaults=job_defaults, timezone="UTC")
    scheduler.add_listener(
        lambda event: _record_job_execution(event, db_path),
        EVENT_JOB_EXECUTED | EVENT_JOB_ERROR,
    )
    return scheduler


def add_monitoring_job(
    scheduler: BackgroundScheduler,
    db_path: str,
    hostname: str,
    interval: int = 60,
    event_callback: Callable[[dict], None] | None = None,
) -> str:
    if interval < 10 or interval > 86400:
        raise ValueError("Interval must be between 10 and 86400")
    ip_address = resolve_monitoring_target(hostname)
    if ip_address is None:
        raise ValueError("Unable to resolve an allowed target")
    job_id = f"monitoring_{ip_address}"

    with _monitoring_transaction(scheduler, db_path, job_id) as connection:
        host_id = upsert_host(connection, ip_address, hostname)
        save_monitoring_job(connection, host_id, interval)
        saved_jobs = get_saved_monitoring_jobs(connection)
        saved_job = next(job for job in saved_jobs if job["host_id"] == host_id)
        job_options: dict[str, None] = {}
        if saved_job["paused"]:
            job_options["next_run_time"] = None
        scheduler.add_job(
            func=monitor_and_save,
            trigger="interval",
            seconds=interval,
            args=[db_path, ip_address, event_callback],
            id=job_id,
            replace_existing=True,
            **job_options,
        )
    return job_id


def remove_monitoring_job(
    scheduler: BackgroundScheduler, db_path: str, ip_address: str
) -> bool:
    job_id = f"monitoring_{ip_address}"
    with _monitoring_transaction(scheduler, db_path, job_id) as connection:
        if scheduler.get_job(job_id) is None:
            return False
        host = get_host_by_ip(connection, ip_address)
        if host is None:
            raise RuntimeError("Host not found in database")

        if not delete_saved_monitoring_job(connection, host["id"]):
            raise RuntimeError("Monitoring job not found in database")

        scheduler.remove_job(job_id)
    return True


def get_monitoring_jobs(scheduler: BackgroundScheduler, db_path: str) -> list[dict]:
    with _monitoring_lock:
        connection = get_connection(db_path)
        try:
            jobs = []
            for job in get_saved_monitoring_jobs(connection):
                job_id = f"monitoring_{job['ip_address']}"
                job_aps = scheduler.get_job(job_id)
                if job_aps is None:
                    raise RuntimeError(
                        f"Monitoring job {job_id} not found in scheduler"
                    )
                next_run_time = getattr(job_aps, "next_run_time", None)
                jobs.append(
                    {
                        "id": job_aps.id,
                        "host_id": job["host_id"],
                        "ip_address": job["ip_address"],
                        "hostname": job["hostname"],
                        "interval": job["interval"],
                        "paused": job["paused"],
                        "last_run_time": job["last_run_time"],
                        "next_run_time": next_run_time.isoformat()
                        if next_run_time is not None
                        else None,
                    }
                )
            return jobs
        finally:
            connection.close()


def update_monitoring_job(
    scheduler: BackgroundScheduler, db_path: str, ip_address: str, interval: int
) -> bool:
    if not 10 <= interval <= 86400:
        raise ValueError("Interval must be between 10 and 86400")
    job_id = f"monitoring_{ip_address}"
    with _monitoring_transaction(scheduler, db_path, job_id) as connection:
        job = scheduler.get_job(job_id)
        if job is None:
            return False
        host = get_host_by_ip(connection, ip_address)
        if host is None:
            raise RuntimeError("Host not found in database")
        was_paused = hasattr(job, "next_run_time") and job.next_run_time is None

        if not update_monitoring_job_interval(connection, host["id"], interval):
            raise RuntimeError("Monitoring job not found in database")

        scheduler.reschedule_job(job_id, trigger="interval", seconds=interval)

        if was_paused:
            scheduler.pause_job(job_id)

    return True


def pause_monitoring_job(
    scheduler: BackgroundScheduler, db_path: str, ip_address: str
) -> bool:
    job_id = f"monitoring_{ip_address}"
    with _monitoring_transaction(scheduler, db_path, job_id) as connection:
        if scheduler.get_job(job_id) is None:
            return False
        host = get_host_by_ip(connection, ip_address)
        if host is None:
            raise RuntimeError("Host not found in database")

        if not update_monitoring_job_paused(connection, host["id"], True):
            raise RuntimeError("Monitoring job not found in database")

        scheduler.pause_job(job_id)
    return True


def resume_monitoring_job(
    scheduler: BackgroundScheduler, db_path: str, ip_address: str
) -> bool:
    job_id = f"monitoring_{ip_address}"
    with _monitoring_transaction(scheduler, db_path, job_id) as connection:
        if scheduler.get_job(job_id) is None:
            return False
        host = get_host_by_ip(connection, ip_address)
        if host is None:
            raise RuntimeError("Host not found in database")

        if not update_monitoring_job_paused(connection, host["id"], False):
            raise RuntimeError("Monitoring job not found in database")

        scheduler.resume_job(job_id)

    return True


def resolve_monitoring_target(hostname: str) -> str | None:
    try:
        ip_address = str(IPv4Address(hostname))
    except ValueError:
        pass
    else:
        if is_allowed_ipv4_target(ip_address):
            return ip_address

        return None

    host_list = resolve_allowed_ipv4_addresses(hostname)

    if not host_list:
        return None

    return sorted(host_list, key=IPv4Address)[0]


def restore_monitoring_jobs(
    scheduler: BackgroundScheduler,
    db_path: str,
    event_callback: Callable[[dict], None] | None = None,
) -> None:
    with _monitoring_lock:
        connection = get_connection(db_path)
        try:
            jobs = get_saved_monitoring_jobs(connection)
            for job in jobs:
                job_id = f"monitoring_{job['ip_address']}"
                args = [db_path, job["ip_address"], event_callback]
                job_options: dict[str, None] = {}
                if job["paused"]:
                    job_options["next_run_time"] = None
                scheduler.add_job(
                    monitor_and_save,
                    "interval",
                    args,
                    id=job_id,
                    seconds=job["interval"],
                    replace_existing=True,
                    **job_options,
                )
        finally:
            connection.close()
