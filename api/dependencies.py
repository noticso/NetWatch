import sqlite3
from collections.abc import Iterator
from typing import Annotated

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import Depends, Request

from api.config import get_db_path
from api.event_dispatcher import EventDispatcher
from netwatch.database import get_connection


def get_db_connection() -> Iterator[sqlite3.Connection]:
    db_path = get_db_path()
    connection = get_connection(db_path, check_same_thread=False)
    try:
        yield connection
    finally:
        connection.close()


def get_scheduler(request: Request) -> BackgroundScheduler:
    return request.app.state.scheduler


def get_event_dispatcher(request: Request) -> EventDispatcher:
    return request.app.state.event_dispatcher


DatabaseDependency = Annotated[sqlite3.Connection, Depends(get_db_connection)]
SchedulerDependency = Annotated[BackgroundScheduler, Depends(get_scheduler)]
EventDispatcherDependency = Annotated[EventDispatcher, Depends(get_event_dispatcher)]
