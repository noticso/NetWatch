from fastapi import APIRouter, HTTPException, Query, Path
from api.dependencies import SchedulerDependency
from netwatch.scheduler import get_monitoring_jobs as core_get_monitoring_jobs
from netwatch.scheduler import add_monitoring_job as core_add_monitoring_job
from netwatch.scheduler import remove_monitoring_job as core_remove_monitoring_job
from ..schemas.scheduler import MonitoringJobResponse, MonitoringJobRequest, RemoveMonitoringJobResponse
from api.config import get_db_path
from api.dependencies import EventDispatcherDependency
from typing import Annotated
from ipaddress import IPv4Address

from netwatch.scheduler import (
    update_monitoring_job as core_update_monitoring_job,
    pause_monitoring_job as core_pause_monitoring_job,
    resume_monitoring_job as core_resume_monitoring_job
)

from ..schemas.scheduler import MonitoringJobUpdateRequest

router = APIRouter(
    prefix="/scheduler",
    tags=["Scheduler"]
)
def _get_job_response(
    scheduler: SchedulerDependency,
    db_path: str,
    job_id: str
) -> dict:
    for job in core_get_monitoring_jobs(scheduler, db_path):
        if job["id"] == job_id:
            return job
    raise HTTPException(status_code=500, detail="Unable to retrieve monitoring job")
@router.get("/jobs", status_code=200, response_model=list[MonitoringJobResponse])
def get_monitoring_jobs(scheduler:SchedulerDependency ) -> list[dict]:
    return core_get_monitoring_jobs(scheduler, get_db_path())

@router.post("/jobs", status_code=200, response_model=MonitoringJobResponse)
def add_monitoring_job(dispatcher: EventDispatcherDependency, scheduler: SchedulerDependency, request: MonitoringJobRequest) -> dict:
    db_path = get_db_path()

    try:
        job_id = core_add_monitoring_job(
            scheduler,
            db_path,
            request.hostname,
            request.interval,
            event_callback=dispatcher.dispatch
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _get_job_response(scheduler, db_path, job_id)

@router.delete("/jobs/{ip_address}", status_code=200, response_model=RemoveMonitoringJobResponse)
def remove_monitoring_job(scheduler: SchedulerDependency, ip_address: IPv4Address) -> dict:
    if core_remove_monitoring_job(scheduler, get_db_path(), str(ip_address)):
        return {
            "status" : "removed",
            "ip_address" : str(ip_address)
        }
    raise HTTPException(
        status_code=404,
        detail="Monitoring job not found"
        )

@router.patch("/jobs/{ip_address}",response_model=MonitoringJobResponse)
def update_monitoring_job(scheduler: SchedulerDependency, request:  MonitoringJobUpdateRequest, ip_address: IPv4Address) -> dict:
    response = core_update_monitoring_job(scheduler, get_db_path(), str(ip_address), request.interval)
    if response is False:
        raise HTTPException(status_code=404, detail="Monitoring job not found")
    return _get_job_response(scheduler, get_db_path(), f"monitoring_{str(ip_address)}")

@router.post("/jobs/{ip_address}/pause", response_model=MonitoringJobResponse)
def pause_monitoring_job(scheduler: SchedulerDependency, ip_address: IPv4Address) -> dict:
    response = core_pause_monitoring_job(scheduler, get_db_path(), str(ip_address))
    if response is False:
        raise HTTPException(status_code=404, detail="Monitoring job not found")
    return _get_job_response(scheduler, get_db_path(), f"monitoring_{str(ip_address)}")

@router.post("/jobs/{ip_address}/resume", response_model=MonitoringJobResponse)
def resume_monitoring_job(scheduler: SchedulerDependency, ip_address: IPv4Address) -> dict:
    response = core_resume_monitoring_job(scheduler, get_db_path(), str(ip_address))
    if response is False:
        raise HTTPException(status_code=404, detail="Monitoring job not found")
    return _get_job_response(scheduler, get_db_path(), f"monitoring_{str(ip_address)}")