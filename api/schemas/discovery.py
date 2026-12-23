from typing import Annotated, Literal

from pydantic import BaseModel, Field


class LocalDiscoveryRequest(BaseModel):
    timeout: Annotated[
        float,
        Field(
            gt=0, le=5, description="Timeout in seconds for each host discovery attempt"
        ),
    ] = 1.0
    max_workers: Annotated[
        int, Field(ge=1, le=50, description="Maximum number of concurrent workers")
    ] = 20


class DiscoveredHostResponse(BaseModel):
    ip: str
    rtt: float
    hostname: str | None = None


Port = Annotated[int, Field(ge=1, le=65535)]


class AdvancedLocalDiscoveryRequest(LocalDiscoveryRequest):
    tcp_ports: Annotated[list[Port], Field(max_length=20)] | None = None


class AdvancedDiscoveredHostResponse(BaseModel):
    ip: str
    mac: str | None
    rtt: float | None
    hostname: str | None = None
    vendor: str | None = None
    discovery_method: Literal["ICMP", "ARP", "TCP"]
