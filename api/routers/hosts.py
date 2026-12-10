from fastapi import APIRouter, HTTPException
from ipaddress import IPv4Address
from netwatch.database import get_host_by_ip, get_hosts as db_get_hosts
from ..schemas.hosts import HostResponse
from api.dependencies import DatabaseDependency
router = APIRouter(
    prefix="/hosts",
    tags=["Hosts"]
)


@router.get("", response_model=list[HostResponse])
def get_hosts(connection: DatabaseDependency) -> list[dict]:
   return db_get_hosts(connection)

@router.get("/{ip_address}", response_model=HostResponse)
def get_host(ip_address: IPv4Address, connection: DatabaseDependency) -> dict:
   host = get_host_by_ip(connection, str(ip_address))
   if host is None:
      raise HTTPException(status_code=404, detail="Host not found")
   return host