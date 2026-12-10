from fastapi import APIRouter
from api.config import get_db_path
from netwatch.persistence import scan_and_save
from ..schemas.tcp import TCPScanRequest, TCPScanResponse

router = APIRouter(
    prefix="/tcp",
    tags=["TCP"]
)

@router.post("/scan", status_code=200, response_model=TCPScanResponse)
def scan_tcp(req: TCPScanRequest) -> dict:
    return scan_and_save(get_db_path(), req.host, req.ports, req.timeout)
