from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

from netwatch.validation import validate_target


class ICMPMonitoringRequest(BaseModel):
    hostname: Annotated[
        str,
        Field(
            min_length=1,
            max_length=253,
            description="Hostname or IPv4 address to monitor",
        ),
        AfterValidator(validate_target),
    ]


class ICMPMonitoringResponse(BaseModel):
    packets_sent: int
    packets_received: int
    packets_lost: int
    packet_loss: float
    rtt_min: float | None
    rtt_max: float | None
    rtt_avg: float | None
