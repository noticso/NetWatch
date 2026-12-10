from fastapi import APIRouter, Query, Path
from typing import Annotated
from ..dependencies import DatabaseDependency
from ..schemas.alerts import ActiveAlertResponse, AlertHistoryResponse
from netwatch.database import get_active_alerts as db_get_active_alerts
from netwatch.database import get_alert_history as db_get_alert_history
router = APIRouter(
    prefix="/alerts",
    tags=["Alerts"]
)


@router.get("/active", status_code=200, response_model=list[ActiveAlertResponse])
def get_active_alerts(connection: DatabaseDependency) -> list[dict]:
    return db_get_active_alerts(connection)

@router.get("/history", status_code=200, response_model=list[AlertHistoryResponse])
def get_alert_history(connection: DatabaseDependency, host_id: Annotated[int, Query(gt=0)], limit: Annotated[int, Query(ge=1, le=500)] = 100) -> list[dict]:
    return db_get_alert_history(connection, host_id, limit)