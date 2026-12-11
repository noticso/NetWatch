from fastapi import APIRouter, HTTPException
from ipaddress import IPv4Address
from netwatch.database import get_hosts_with_status
from ..schemas.hosts import HostResponse
from api.dependencies import DatabaseDependency
import sqlite3
from fastapi import Response
from netwatch.database import (
    create_host,
    update_host_hostname,
    delete_host,
    get_host_by_ip
)
from netwatch.scheduler import get_monitoring_jobs
from ..schemas.hosts import HostCreateRequest, HostUpdateRequest
from api.dependencies import SchedulerDependency
router = APIRouter(
    prefix="/hosts",
    tags=["Hosts"]
)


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
def add_host(
    request: HostCreateRequest,
    connection: DatabaseDependency
) -> dict:
   try:
      create_host(connection, str(request.ip_address), request.hostname)
      host = get_host_by_ip(connection, str(request.ip_address))
      connection.commit()
   except sqlite3.IntegrityError:
      connection.rollback()
      raise HTTPException(
         status_code=409,
         detail="Host already exists"
      )
   except Exception:
      connection.rollback()
      raise
   return host
   
@router.patch("/{ip_address}", response_model=HostResponse)
def update_host(
    ip_address: IPv4Address,
    request: HostUpdateRequest,
    connection: DatabaseDependency
) -> dict:
   try: 
      if not update_host_hostname(connection, str(ip_address), request.hostname):
         raise HTTPException(status_code=404, detail="Host not found")
      host = get_host(ip_address, connection)
      connection.commit()
   except Exception:

      connection.rollback()
      raise
   return host

@router.delete("/{ip_address}", status_code=204)
def remove_host(
    ip_address: IPv4Address,
    connection: DatabaseDependency,
    scheduler: SchedulerDependency
) -> Response:
   try:
      host = get_host(ip_address, connection)
      for job in get_monitoring_jobs(scheduler):
         if job["hostname"] in (str(ip_address), host["hostname"]):
            raise HTTPException(
               status_code=409,
               detail="Host has associated monitoring jobs"
            )
      if not delete_host(connection, str(ip_address)):
         raise HTTPException(status_code=404, detail="Host not found")
      connection.commit()
   except sqlite3.IntegrityError:
      connection.rollback()
      raise HTTPException(
        status_code=409,
        detail="Host has dependent records"
      )
   except Exception:
      connection.rollback()
      raise
   return Response(status_code=204)
