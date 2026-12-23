import sqlite3
from ipaddress import IPv4Address

from fastapi import APIRouter, HTTPException, Response

from api.config import get_db_path
from api.dependencies import DatabaseDependency, SchedulerDependency
from netwatch.database import (
    create_host,
    delete_host,
    get_host_by_ip,
    get_hosts_with_status,
    update_host_hostname,
)
from netwatch.scheduler import get_monitoring_jobs

from ..schemas.hosts import HostCreateRequest, HostResponse, HostUpdateRequest

router = APIRouter(prefix="/hosts", tags=["Hosts"])


@router.get("", response_model=list[HostResponse])
def get_hosts(connection: DatabaseDependency) -> list[dict]:
    return get_hosts_with_status(connection)


@router.get("/{ip_address}", response_model=HostResponse)
def get_host(ip_address: IPv4Address, connection: DatabaseDependency) -> dict:
    hosts = get_hosts_with_status(connection)
    for host in hosts:
        if host["ip_address"] == str(ip_address):
            return host
    raise HTTPException(status_code=404, detail="Host not found")


@router.post("", response_model=HostResponse, status_code=201)
def add_host(request: HostCreateRequest, connection: DatabaseDependency) -> dict:
    try:
        with connection:
            create_host(connection, str(request.ip_address), request.hostname)
            host = get_host_by_ip(connection, str(request.ip_address))
            if host is None:
                raise RuntimeError("Failed to retrieve host after creation")
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="Host already exists")
    return host


@router.patch("/{ip_address}", response_model=HostResponse)
def update_host(
    ip_address: IPv4Address, request: HostUpdateRequest, connection: DatabaseDependency
) -> dict:
    with connection:
        if not update_host_hostname(connection, str(ip_address), request.hostname):
            raise HTTPException(status_code=404, detail="Host not found")
        host = get_host(ip_address, connection)
    return host


@router.delete("/{ip_address}", status_code=204)
def remove_host(
    ip_address: IPv4Address,
    connection: DatabaseDependency,
    scheduler: SchedulerDependency,
) -> Response:
    try:
        with connection:
            host = get_host(ip_address, connection)
            for job in get_monitoring_jobs(scheduler, get_db_path()):
                if job["host_id"] == host["id"]:
                    raise HTTPException(
                        status_code=409, detail="Host has associated monitoring jobs"
                    )
            if not delete_host(connection, str(ip_address)):
                raise HTTPException(status_code=404, detail="Host not found")
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail="Host has dependent records"
        ) from exc
    return Response(status_code=204)
