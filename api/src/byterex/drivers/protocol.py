from typing import Protocol

from byterex.models import JointPosition


class RobotDriver(Protocol):
    """The controller calls every method on its single worker thread."""

    def connect(self) -> None: ...

    def read_joints(self) -> tuple[JointPosition, ...]: ...

    def disconnect(self) -> None:
        """Release any resources, including after a failed connect attempt."""
        ...
