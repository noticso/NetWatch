from typing import Annotated

from fastapi import APIRouter, Path, Query

from api.dependencies import DatabaseDependency
from netwatch.database import get_icmp_history as db_get_icmp_history
from netwatch.database import get_latest_icmp_summary as db_get_latest_icmp_summary
from netwatch.database import get_network_scan_hosts as db_get_network_scan_hosts
from netwatch.database import get_network_scans as db_get_network_scans
from netwatch.database import get_tcp_scan_results as db_get_tcp_scan_results
from netwatch.database import get_tcp_scans as db_get_tcp_scans

from ..schemas.history import (
    ICMPHistoryResponse,
    LatestICMPSummaryResponse,
    NetworkScanHistoryResponse,
    NetworkScanHostResponse,
    TCPScanHistoryResponse,
    TCPScanResultResponse,
)

router = APIRouter(prefix="/history", tags=["History"])


@router.get("/icmp", response_model=list[ICMPHistoryResponse])
def get_icmp_history(
    connection: DatabaseDependency,
    host_id: Annotated[int, Query(gt=0)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[dict]:
    return db_get_icmp_history(connection, host_id, limit)


@router.get(
    "/network", status_code=200, response_model=list[NetworkScanHistoryResponse]
)
def get_network_scans(
    connection: DatabaseDependency, limit: Annotated[int, Query(ge=1, le=500)] = 100
) -> list[dict]:
    return db_get_network_scans(connection, limit)


@router.get(
    "/network/{scan_id}", status_code=200, response_model=list[NetworkScanHostResponse]
)
def get_network_scan_hosts(
    connection: DatabaseDependency, scan_id: Annotated[int, Path(gt=0)]
) -> list[dict]:
    return db_get_network_scan_hosts(connection, scan_id)


@router.get("/tcp", status_code=200, response_model=list[TCPScanHistoryResponse])
def get_tcp_scans(
    connection: DatabaseDependency,
    host_id: Annotated[int, Query(gt=0)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[dict]:
    return db_get_tcp_scans(connection, host_id, limit)


@router.get(
    "/tcp/{scan_id}", status_code=200, response_model=list[TCPScanResultResponse]
)
def get_tcp_scan_results(
    connection: DatabaseDependency, scan_id: Annotated[int, Path(gt=0)]
) -> list[dict]:
    return db_get_tcp_scan_results(connection, scan_id)


@router.get(
    "/icmp/latest", response_model=list[LatestICMPSummaryResponse], status_code=200
)
def get_latest_icmp_summary(connection: DatabaseDependency) -> list[dict]:
    return db_get_latest_icmp_summary(connection)
