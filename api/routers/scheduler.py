from fastapi import APIRouter, HTTPException, Query, Path
from api.dependencies import SchedulerDependency
from netwatch.scheduler import get_monitoring_jobs as core_get_monitoring_jobs
from netwatch.scheduler import add_monitoring_job as core_add_monitoring_job
from netwatch.scheduler import remove_monitoring_job as core_remove_monitoring_job
from ..schemas.scheduler import MonitoringJobResponse, MonitoringJobRequest
from api.config import get_db_path
from api.dependencies import EventDispatcherDependency
from typing import Annotated
router = APIRouter(
    prefix="/scheduler",
    tags=["Scheduler"]
)

@router.get("/jobs", status_code=200, response_model=list[MonitoringJobResponse])
def get_monitoring_jobs(scheduler:SchedulerDependency ) -> list[dict]:
    return core_get_monitoring_jobs(scheduler)

@router.post("/jobs", status_code=200, response_model=MonitoringJobResponse)
def add_monitoring_job(dispatcher: EventDispatcherDependency, scheduler: SchedulerDependency, request: MonitoringJobRequest) -> dict:
    db_path = get_db_path()
    core_add_monitoring_job(scheduler, db_path, request.hostname, request.interval, event_callback=dispatcher.dispatch)
    jobs = core_get_monitoring_jobs(scheduler)
    for job in jobs:
        job_id = f"monitoring_{request.hostname}"
        if job["id"] == job_id:
            return job
    raise HTTPException(
        status_code=500,
        detail="Unable to retrieve monitoring job"
    )

@router.delete("/jobs/{hostname}", status_code=200)
def remove_monitoring_job(scheduler: SchedulerDependency, hostname: Annotated[str, Path(min_length=1, max_length=253)]) -> dict:
    if core_remove_monitoring_job(scheduler, hostname):
        return {
            "status" : "removed",
            "hostname" : hostname
        }
    raise HTTPException(
        status_code=404,
        detail="Monitoring job not found"
        )