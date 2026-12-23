from typing import Literal

from pydantic import BaseModel


class ICMPHistoryResponse(BaseModel):
    id: int
    host_id: int
    timestamp: str
    packets_sent: int
    packets_received: int
    packets_lost: int
    packet_loss: float
    rtt_min: float | None
    rtt_max: float | None
    rtt_avg: float | None


class NetworkScanHistoryResponse(BaseModel):
    id: int
    timestamp: str
    subnet: str
    max_workers: int
    timeout: float


class NetworkScanHostResponse(BaseModel):
    host_id: int
    ip_address: str
    hostname: str | None
    rtt: float | None
    mac: str | None
    discovery_method: Literal["ICMP", "ARP", "TCP"]


class TCPScanHistoryResponse(BaseModel):
    id: int
    host_id: int
    timestamp: str
    timeout: float


class TCPScanResultResponse(BaseModel):
    id: int
    tcp_scan_id: int
    port: int
    status: str
    banner: str | None
    service: str | None


class LatestICMPSummaryResponse(BaseModel):
    host_id: int
    ip_address: str
    timestamp: str | None
    rtt_min: float | None
    rtt_max: float | None
    rtt_avg: float | None
    packet_loss: float | None
