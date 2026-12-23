from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

from netwatch.validation import validate_target

from .discovery import Port


class TCPScanRequest(BaseModel):
    host: Annotated[
        str,
        Field(
            min_length=1, max_length=253, description="Hostname or IPv4 address to scan"
        ),
        AfterValidator(validate_target),
    ]
    ports: Annotated[
        list[Port],
        Field(min_length=1, max_length=100, description="List of TCP ports to scan"),
    ]
    timeout: Annotated[
        float, Field(gt=0, le=5, description="Connection timeout in seconds")
    ] = 2.0


class TCPPortResponse(BaseModel):
    port: int
    status: str
    service: str | None
    banner: str | None


class TCPScanResponse(BaseModel):
    host: str
    ports: list[TCPPortResponse]
    ip_address: str
