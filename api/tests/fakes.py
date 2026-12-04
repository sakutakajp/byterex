from threading import Event, get_ident

from byterex.models import JointPosition


POSITIONS = (
    JointPosition("shoulder_pan", -12.5, "deg"),
    JointPosition("shoulder_lift", 0.0, "deg"),
    JointPosition("elbow_flex", 10.0, "deg"),
    JointPosition("wrist_flex", -7.0, "deg"),
    JointPosition("wrist_roll", 13.5, "deg"),
    JointPosition("gripper", 40.0, "%"),
)


class FakeDriver:
    def __init__(
        self,
        *,
        pause_at_connect: bool = False,
        pause_on_read: int | None = None,
        fail_connect: bool = False,
        fail_on_read: int | None = None,
    ) -> None:
        self.connect_started = Event()
        self.release_connect = Event()
        self.read_paused = Event()
        self.release_read = Event()
        self.disconnected = Event()
        self.calls: list[tuple[str, int]] = []
        self.resource_open = False
        self._read_count = 0
        self._pause_at_connect = pause_at_connect
        self._pause_on_read = pause_on_read
        self._fail_connect = fail_connect
        self._fail_on_read = fail_on_read

    def connect(self) -> None:
        self.calls.append(("connect", get_ident()))
        assert not self.resource_open
        self.resource_open = True
        self.connect_started.set()
        if self._pause_at_connect and not self.release_connect.wait(5):
            raise TimeoutError("test did not unblock connect")
        if self._fail_connect:
            raise ConnectionError("handshake failed after opening port")

    def read_joints(self) -> tuple[JointPosition, ...]:
        self.calls.append(("read", get_ident()))
        assert self.resource_open
        self._read_count += 1
        if self._read_count == self._pause_on_read:
            self.read_paused.set()
            if not self.release_read.wait(5):
                raise TimeoutError("test did not unblock read")
        if self._read_count == self._fail_on_read:
            raise ConnectionError("read failed")
        return POSITIONS

    def disconnect(self) -> None:
        self.calls.append(("disconnect", get_ident()))
        self.resource_open = False
        self.disconnected.set()
