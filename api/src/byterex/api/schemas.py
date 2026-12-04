from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from byterex.models import ConnectionStatus


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class JointResponse(BaseModel):
    name: str
    value: float
    unit: Literal["deg", "%"]


class StateResponse(BaseModel):
    connection: ConnectionStatus
    measurement_status: Literal["unavailable", "fresh", "stale"]
    joints: list[JointResponse]
    last_observed_at: datetime | None
    connection_error: str | None
    read_error: str | None
