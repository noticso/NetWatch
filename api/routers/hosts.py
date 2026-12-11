from fastapi import APIRouter, HTTPException
from ipaddress import IPv4Address
from netwatch.database import get_hosts_with_status
from ..schemas.hosts import HostResponse
from api.dependencies import DatabaseDependency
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