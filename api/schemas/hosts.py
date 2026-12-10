from pydantic import BaseModel


class HostResponse(BaseModel):
    id: int
    ip_address:str
    hostname: str | None = None