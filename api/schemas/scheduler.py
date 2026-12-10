from pydantic import BaseModel, Field
from typing import Annotated


class MonitoringJobRequest(BaseModel):
    hostname: Annotated[str, Field(min_length=1, max_length=253)]
    interval: Annotated[int, Field(ge=10, le=86400)] = 60

class MonitoringJobResponse(BaseModel):
    id: str
    hostname: str
    interval: int
    next_run_time: str | None