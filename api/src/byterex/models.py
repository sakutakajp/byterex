from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Literal


class ConnectionStatus(str, Enum):
    DISABLED = "disabled"
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"


@dataclass(frozen=True)
class JointPosition:
    name: str
    value: float
    unit: Literal["deg", "%"]


@dataclass(frozen=True)
class Observation:
    joints: tuple[JointPosition, ...]
    captured_at: datetime
    captured_monotonic: float


@dataclass(frozen=True)
class RobotState:
    connection: ConnectionStatus
    observation: Observation | None = None
    connection_error: str | None = None
    read_error: str | None = None

    def measurement_status(
        self, now: float, stale_after_seconds: float
    ) -> Literal["unavailable", "fresh", "stale"]:
        if self.observation is None:
            return "unavailable"
        if (
            self.connection is ConnectionStatus.CONNECTED
            and self.read_error is None
            and now - self.observation.captured_monotonic < stale_after_seconds
        ):
            return "fresh"
        return "stale"
