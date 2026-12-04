from dataclasses import replace
from datetime import datetime, timezone
from threading import Event, Lock, Thread
from time import monotonic

from byterex.drivers.protocol import RobotDriver
from byterex.models import ConnectionStatus, Observation, RobotState


class RobotController:
    def __init__(
        self,
        driver: RobotDriver | None,
        poll_interval_seconds: float,
        stale_after_seconds: float,
    ) -> None:
        self._driver = driver
        self._poll_interval = poll_interval_seconds
        self.stale_after_seconds = stale_after_seconds
        self._stop = Event()
        self._lock = Lock()
        self._thread: Thread | None = None
        self._state = RobotState(
            ConnectionStatus.DISABLED if driver is None else ConnectionStatus.DISCONNECTED
        )

    def snapshot(self) -> RobotState:
        with self._lock:
            return self._state

    def start(self) -> None:
        if self._driver is None or self._thread is not None:
            return
        self._stop.clear()
        self._thread = Thread(target=self._run, args=(self._driver,), name="byterex-robot")
        self._thread.start()

    def stop(self) -> None:
        if self._thread is not None:
            self._stop.set()
            self._thread.join()
            self._thread = None

    def _publish(self, state: RobotState) -> None:
        with self._lock:
            self._state = state

    def _run(self, driver: RobotDriver) -> None:
        state = self.snapshot()
        while not self._stop.is_set():
            self._publish(replace(state, connection=ConnectionStatus.CONNECTING))
            cleanup_failed = False
            try:
                driver.connect()
            except Exception as exc:
                state = replace(
                    state,
                    connection=ConnectionStatus.DISCONNECTED,
                    connection_error=f"{type(exc).__name__}: {exc}",
                )
                self._publish(state)
            else:
                state = replace(state, connection=ConnectionStatus.CONNECTED, connection_error=None)
                self._publish(state)
                state = self._poll(driver, state)
            finally:
                state = replace(state, connection=ConnectionStatus.DISCONNECTED)
                try:
                    driver.disconnect()
                except Exception as exc:
                    cleanup_failed = True
                    cleanup_error = f"Disconnect failed ({type(exc).__name__}): {exc}"
                    if state.connection_error:
                        cleanup_error = f"{state.connection_error}; {cleanup_error}"
                    state = replace(state, connection_error=cleanup_error)
                self._publish(state)

            if cleanup_failed or self._stop.wait(max(1.0, self._poll_interval)):
                break

    def _poll(self, driver: RobotDriver, state: RobotState) -> RobotState:
        while not self._stop.is_set():
            try:
                joints = driver.read_joints()
            except Exception as exc:
                state = replace(
                    state,
                    connection=ConnectionStatus.DISCONNECTED,
                    read_error=f"{type(exc).__name__}: {exc}",
                )
                self._publish(state)
                break

            observation = Observation(joints, datetime.now(timezone.utc), monotonic())
            state = RobotState(ConnectionStatus.CONNECTED, observation)
            self._publish(state)
            self._stop.wait(self._poll_interval)
        return state
