from fastapi import APIRouter, HTTPException
from api.config import get_db_path
from netwatch.persistence import monitor_and_save
from ..schemas.monitoring import ICMPMonitoringRequest, ICMPMonitoringResponse
router = APIRouter(
    prefix="/monitoring",
    tags=["Monitoring"]
)


@router.post("/icmp", response_model=ICMPMonitoringResponse,status_code=200)
def monitor_icmp(request: ICMPMonitoringRequest) -> dict:
    res = monitor_and_save(get_db_path(), request.hostname)
    if res is None:
        raise HTTPException(status_code=422, detail="Unable to resolve hostname")
    return res