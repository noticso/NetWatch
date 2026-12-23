from typing import Literal

from pydantic import BaseModel


class NotificationResponse(BaseModel):
    id: int
    alert_id: int
    event_type: Literal["TRIGGER", "RESOLVE"]
    message: str
    created_at: str
    read_at: str | None
    host_id: int
    ip_address: str


class UnreadCountResponse(BaseModel):
    count: int


class MarkNotificationReadResponse(BaseModel):
    notification_id: int
    read_at: str


class MarkAllNotificationsReadResponse(BaseModel):
    updated_count: int
