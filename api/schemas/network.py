from pydantic import BaseModel


class NetworkInterfaceResponse(BaseModel):
    name: str
    ip_address: str
    netmask: str
    subnet: str
    mac_address: str | None
    speed: int
    mtu: int
