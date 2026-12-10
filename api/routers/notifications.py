from fastapi import APIRouter, HTTPException, Query, Path
from typing import Annotated
from ..schemas.notifications import MarkAllNotificationsReadResponse, MarkNotificationReadResponse, UnreadCountResponse, NotificationResponse
from netwatch.database import get_notifications as db_get_notifications
from netwatch.database import count_unread_notifications as db_count_unread_notifications
from netwatch.database import mark_notification_as_read as db_mark_notification_as_read
from netwatch.database import mark_all_notifications_as_read as db_mark_all_notifications_as_read
from netwatch.database import get_utc_timestamp
from api.dependencies import DatabaseDependency

router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"]
)

@router.get("", status_code=200, response_model=list[NotificationResponse])
def get_notifications(connection: DatabaseDependency, unread_only: bool = False, limit: Annotated[int, Query(ge=1, le=500)] = 100) -> list[dict]:
    return db_get_notifications(connection, unread_only, limit)

@router.get("/unread/count", status_code=200, response_model=UnreadCountResponse)
def count_unread_notifications(connection: DatabaseDependency) -> dict:
    return {
        "count": db_count_unread_notifications(connection)
    }

@router.post("/{notification_id}/read", status_code=200, response_model=MarkNotificationReadResponse)
def mark_notification_as_read(connection:DatabaseDependency, notification_id: Annotated[int, Path(gt=0)]) -> dict:
    try:
        timestamp = get_utc_timestamp()
        res = db_mark_notification_as_read(connection, notification_id, timestamp)
        if res is False:
            raise HTTPException(status_code=404, detail="No unread notification found")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return { 
            "notification_id": notification_id,
            "read_at": timestamp
    }

@router.post("/read-all", status_code=200, response_model=MarkAllNotificationsReadResponse)
def mark_all_notifications_as_read(
    connection: DatabaseDependency
) -> dict:
    try:
        timestamp = get_utc_timestamp()
        res = db_mark_all_notifications_as_read(connection, timestamp)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return {
        "updated_count" : res
    }