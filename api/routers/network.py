from fastapi import APIRouter, HTTPException
from ..schemas.network import NetworkInterfaceResponse
from netwatch.interfaces import get_primary_network as core_get_primary_network
from netwatch.interfaces import get_local_networks as core_get_local_networks
router = APIRouter(
    prefix="/network",
    tags=["Network"]
)



@router.get("/interfaces", status_code=200, response_model=list[NetworkInterfaceResponse])
def get_local_networks():
    return core_get_local_networks()


@router.get("/primary", status_code=200, response_model=NetworkInterfaceResponse)
def get_primary_network():
    res = core_get_primary_network()
    if res is None:
        raise HTTPException(status_code=404, detail="Primary network not found")
    return res