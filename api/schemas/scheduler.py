from typing import Annotated, Literal

from pydantic import BaseModel, Field


class MonitoringJobRequest(BaseModel):
    hostname: Annotated[str, Field(min_length=1, max_length=253)]
    interval: Annotated[int, Field(ge=10, le=86400)] = 60


class MonitoringJobResponse(BaseModel):
    id: str
    host_id: int
    ip_address: str
    hostname: str | None
    interval: int
    paused: bool
    last_run_time: str | None
    next_run_time: str | None


class MonitoringJobUpdateRequest(BaseModel):
    interval: Annotated[int, Field(ge=10, le=86400)]


class RemoveMonitoringJobResponse(BaseModel):
    status: Literal["removed"]
    ip_address: str
