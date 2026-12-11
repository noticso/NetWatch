from pydantic import BaseModel
from typing import Literal
from ipaddress import IPv4Address

class HostResponse(BaseModel):
    id: int
    ip_address: str
    hostname: str | None = None
    reachability: Literal["ONLINE", "OFFLINE", "UNKNOWN"] = "UNKNOWN"
    severity: Literal["WARNING", "CRITICAL"] | None = None

class HostCreateRequest(BaseModel):
    ip_address: IPv4Address
    hostname : str | None = None

class HostUpdateRequest(BaseModel):
    hostname: str | None
    