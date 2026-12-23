from fastapi import APIRouter

from netwatch.info import get_backend_info as core_get_backend_info

from ..schemas.info import BackendInfoResponse

router = APIRouter(prefix="/info", tags=["Info"])


@router.get("", status_code=200, response_model=BackendInfoResponse)
def get_backend_info() -> dict:
    return core_get_backend_info()
