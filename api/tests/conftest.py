from collections.abc import Callable
from time import monotonic, sleep

import pytest

from byterex.control.controller import RobotController
from fakes import FakeDriver


@pytest.fixture
def make_controller():
    instances: list[tuple[RobotController, FakeDriver]] = []

    def make(driver: FakeDriver) -> RobotController:
        controller = RobotController(driver, poll_interval_seconds=0.01, stale_after_seconds=2.0)
        instances.append((controller, driver))
        return controller

    yield make

    for controller, driver in instances:
        driver.release_connect.set()
        driver.release_read.set()
        controller.stop()


@pytest.fixture
def wait_until():
    def wait(predicate: Callable[[], bool]) -> None:
        deadline = monotonic() + 3
        while not predicate():
            if monotonic() >= deadline:
                pytest.fail("timed out waiting for controller state")
            sleep(0.005)

    return wait
