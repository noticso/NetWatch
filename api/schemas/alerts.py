from typing import Annotated, Literal

from pydantic import BaseModel, Field


class ActiveAlertResponse(BaseModel):
    id: int
    host_id: int
    alert_type: str
    severity: str
    triggered_at: str
    acknowledged_at: str | None


class AlertHistoryResponse(ActiveAlertResponse):
    resolved_at: str | None


class AlertConfig(BaseModel):
    latency_threshold: Annotated[float, Field(gt=0)]
    packet_loss_threshold: Annotated[float, Field(gt=0, le=100)]
    failure_threshold: Annotated[int, Field(gt=0)]
    recovery_threshold: Annotated[int, Field(gt=0)]


class AcknowledgeAlertResponse(BaseModel):
    status: Literal["acknowledged"]
    alert_id: int
    acknowledged_at: str
