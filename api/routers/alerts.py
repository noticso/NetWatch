from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query

from netwatch.database import acknowledge_alert as db_acknowledge_alert
from netwatch.database import get_active_alerts as db_get_active_alerts
from netwatch.database import get_alert_by_id as db_get_alert_by_id
from netwatch.database import get_alert_config as db_get_alert_config
from netwatch.database import get_alert_history as db_get_alert_history
from netwatch.database import get_utc_timestamp
from netwatch.database import update_alert_config as db_update_alert_config

from ..dependencies import DatabaseDependency
from ..schemas.alerts import (
    AcknowledgeAlertResponse,
    ActiveAlertResponse,
    AlertConfig,
    AlertHistoryResponse,
)

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("/active", status_code=200, response_model=list[ActiveAlertResponse])
def get_active_alerts(connection: DatabaseDependency) -> list[dict]:
    return db_get_active_alerts(connection)


@router.get("/history", status_code=200, response_model=list[AlertHistoryResponse])
def get_alert_history(
    connection: DatabaseDependency,
    host_id: Annotated[int, Query(gt=0)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[dict]:
    return db_get_alert_history(connection, host_id, limit)


@router.get("/config", status_code=200, response_model=AlertConfig)
def get_alert_config(connection: DatabaseDependency) -> dict:
    return db_get_alert_config(connection)


@router.put("/config", status_code=200, response_model=AlertConfig)
def update_alert_config(connection: DatabaseDependency, request: AlertConfig) -> dict:
    with connection:
        db_update_alert_config(connection, **request.model_dump())
        config = db_get_alert_config(connection)
    return config


@router.post(
    "/{alert_id}/acknowledge", status_code=200, response_model=AcknowledgeAlertResponse
)
def acknowledge_alert(
    connection: DatabaseDependency, alert_id: Annotated[int, Path(gt=0)]
) -> dict:
    with connection:
        timestamp = get_utc_timestamp()
        is_ack = db_acknowledge_alert(connection, alert_id, timestamp)
        if not is_ack:
            raise HTTPException(
                status_code=404, detail="No acknowledgeable alert found"
            )
    return {
        "status": "acknowledged",
        "alert_id": alert_id,
        "acknowledged_at": timestamp,
    }


@router.get("/{alert_id}", status_code=200, response_model=AlertHistoryResponse)
def get_alert_by_id(
    connection: DatabaseDependency, alert_id: Annotated[int, Path(gt=0)]
) -> dict:
    res = db_get_alert_by_id(connection, alert_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return res
