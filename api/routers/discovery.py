from fastapi import APIRouter

from api.config import get_db_path
from netwatch.persistence import (
    discover_advanced_local_and_save,
    discover_local_and_save,
)

from ..schemas.discovery import (
    AdvancedDiscoveredHostResponse,
    AdvancedLocalDiscoveryRequest,
    DiscoveredHostResponse,
    LocalDiscoveryRequest,
)

router = APIRouter(prefix="/discovery", tags=["Discovery"])


@router.post("/local", response_model=list[DiscoveredHostResponse], status_code=200)
def discover_local(request: LocalDiscoveryRequest) -> list[dict]:
    discovery = discover_local_and_save(
        get_db_path(), request.timeout, request.max_workers
    )
    return discovery


@router.post(
    "/local/advanced",
    response_model=list[AdvancedDiscoveredHostResponse],
    status_code=200,
)
def discover_advanced_local(request: AdvancedLocalDiscoveryRequest) -> list[dict]:
    discovery = discover_advanced_local_and_save(
        get_db_path(), request.timeout, request.max_workers, request.tcp_ports
    )
    return discovery
