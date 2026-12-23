from fastapi import FastAPI

from api.config import get_db_path
from .routers import alerts, discovery, hosts, history, monitoring, tcp, scheduler, notifications, websocket, network, info
from contextlib import asynccontextmanager
from .schemas.health import HealthResponse
from netwatch.scheduler import (
    create_scheduler,
    restore_monitoring_jobs
)
from .websocket_manager import ConnectionManager
import asyncio
from .event_dispatcher import EventDispatcher
from netwatch.version import API_VERSION
description = """
# NetWatch — Network Monitoring and Discovery System

NetWatch is a Python-based network monitoring and discovery tool designed
to provide visibility into local networks, device availability,
network performance, and exposed TCP services.

## Core Features

- **Host Management:** Retrieve registered network hosts and device information.
- **ICMP Monitoring:** Measure latency, packet loss, and host availability.
- **Network Discovery:** Automatically identify devices within the local network
  using ICMP, ARP, and TCP discovery techniques.
- **TCP Port Scanning:** Identify open ports, network services, and service banners.
- **Historical Data:** Retrieve previous monitoring measurements and scan results.
- **Alert Management:** Track active alerts and access historical alert records.
- **Data Persistence:** Store monitoring results, network scans, and alerts
  in a SQLite database.
- **Scheduled Monitoring:** Automatically monitor registered hosts
  at configurable time intervals.
- **In-App Notifications:** Persistent notifications for alert events, with unread counters and read status management.
## Architecture

NetWatch follows a modular architecture that separates network operations,
data persistence, database management, and REST API endpoints.

## Technology Stack

- Python
- FastAPI
- Pydantic
- SQLite
- OpenAPI

## Project Status

NetWatch is currently under active development.

## Responsible Usage

NetWatch is intended for educational purposes, network administration,
and authorized network security assessments.
Only monitor and scan networks and devices you own or have permission to assess.
"""

tags_metadata = [
    {
        "name": "Hosts",
        "description": "Registered network hosts and device information"
    },
    {
        "name": "Monitoring",
        "description": "ICMP monitoring and network performance measurements"
    },
    {
        "name": "Discovery",
        "description": "Local network discovery and host identification"
    },
    {
        "name": "TCP",
        "description": "TCP port scanning and service identification"
    },
    {
        "name": "History",
        "description": "Historical monitoring and scanning data"
    },
    {
        "name": "Alerts",
        "description": "Active alerts and alert history"
    },
    {
        "name": "Scheduler",
        "description": "Scheduled host monitoring and periodic job management"
    },
    {
        "name": "Notifications",
        "description": "In-app notifications, unread counters and notification read management."
    },
    {
        "name": "Network",
        "description": "Local network interfaces and primary network information"
    },
    {
        "name": "Info",
        "description": "Backend version and runtime environment information"
    }
]

@asynccontextmanager
async def lifespan(app:FastAPI):
    db_path = get_db_path()
    scheduler = create_scheduler(db_path)
    app.state.scheduler = scheduler
    scheduler.start(paused=True)
    try:
        app.state.connection_manager = ConnectionManager()
        loop = asyncio.get_running_loop()
        event_dispatcher = EventDispatcher(app.state.connection_manager, loop)
        app.state.event_dispatcher = event_dispatcher
       
        restore_monitoring_jobs(
            scheduler, db_path, event_dispatcher.dispatch
        )
        scheduler.resume()
        yield
    finally:
        scheduler.shutdown(wait=True)

app = FastAPI(
    title="NetWatch API",
    summary="Network Monitoring and Discovery System",
    version=API_VERSION,
    description=description,
    openapi_tags=tags_metadata,
    lifespan=lifespan
)
app.include_router(alerts.router)
app.include_router(discovery.router)
app.include_router(hosts.router)
app.include_router(history.router)
app.include_router(monitoring.router)
app.include_router(tcp.router)
app.include_router(scheduler.router)
app.include_router(notifications.router)
app.include_router(websocket.router)
app.include_router(network.router)
app.include_router(info.router)

@app.get("/health", response_model=HealthResponse)
async def health_check() -> dict:
    return {
        "status" : "ok",
        "service" : "NetWatch"
    }