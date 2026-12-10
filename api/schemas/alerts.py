from pydantic import BaseModel


class ActiveAlertResponse(BaseModel):
    id: int
    host_id: int
    alert_type: str
    severity: str
    triggered_at: str

class AlertHistoryResponse(ActiveAlertResponse):
    resolved_at: str | None