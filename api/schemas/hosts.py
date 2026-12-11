from pydantic import BaseModel
from typing import Literal

class HostResponse(BaseModel):
    id: int
    ip_address: str
    hostname: str | None = None
    reachability: Literal["ONLINE", "OFFLINE", "UNKNOWN"] = "UNKNOWN"
    severity: Literal["WARNING", "CRITICAL"] | None = None