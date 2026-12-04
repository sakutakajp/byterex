from time import monotonic

from fastapi import APIRouter, Request

from byterex.api.schemas import HealthResponse, JointResponse, StateResponse
from byterex.control.controller import RobotController

router = APIRouter(prefix="/v1")


@router.get("/health")
async def health() -> HealthResponse:
    return HealthResponse()


@router.get("/state")
async def state(request: Request) -> StateResponse:
    controller: RobotController = request.app.state.controller
    snapshot = controller.snapshot()
    observation = snapshot.observation
    joints = observation.joints if observation else ()
    return StateResponse(
        connection=snapshot.connection,
        measurement_status=snapshot.measurement_status(monotonic(), controller.stale_after_seconds),
        joints=[JointResponse(name=joint.name, value=joint.value, unit=joint.unit) for joint in joints],
        last_observed_at=observation.captured_at if observation else None,
        connection_error=snapshot.connection_error,
        read_error=snapshot.read_error,
    )
