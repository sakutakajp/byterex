from datetime import timezone
from threading import get_ident
from time import monotonic

from byterex.models import ConnectionStatus
from fakes import POSITIONS, FakeDriver


def test_connect_and_read_run_on_one_worker_and_shutdown_closes_driver(make_controller, wait_until):
    driver = FakeDriver(pause_at_connect=True, pause_on_read=1)
    controller = make_controller(driver)

    initial = controller.snapshot()
    assert initial.connection is ConnectionStatus.DISCONNECTED
    assert initial.observation is None

    controller.start()
    assert driver.connect_started.wait(3)
    connecting = controller.snapshot()
    assert connecting.connection is ConnectionStatus.CONNECTING
    assert connecting.measurement_status(monotonic(), 2) == "unavailable"

    driver.release_connect.set()
    assert driver.read_paused.wait(3)
    unread = controller.snapshot()
    assert unread.connection is ConnectionStatus.CONNECTED
    assert unread.observation is None
    assert unread.measurement_status(monotonic(), 2) == "unavailable"

    driver.release_read.set()
    wait_until(lambda: controller.snapshot().observation is not None)
    state = controller.snapshot()
    assert state.observation.joints == POSITIONS
    assert state.observation.captured_at.tzinfo == timezone.utc
    assert state.measurement_status(monotonic(), 2) == "fresh"

    controller.stop()
    assert not driver.resource_open
    operations, thread_ids = zip(*driver.calls)
    assert operations[0] == "connect"
    assert operations.count("disconnect") == 1
    assert operations[-1] == "disconnect"
    assert len(set(thread_ids)) == 1
    assert thread_ids[0] != get_ident()
    stopped = controller.snapshot()
    assert stopped.connection is ConnectionStatus.DISCONNECTED
    assert stopped.measurement_status(monotonic(), 2) == "stale"


def test_failed_connect_closes_partially_opened_driver(make_controller):
    driver = FakeDriver(fail_connect=True)
    controller = make_controller(driver)
    controller.start()

    assert driver.disconnected.wait(3)
    controller.stop()
    assert not driver.resource_open
    assert [operation for operation, _ in driver.calls] == ["connect", "disconnect"]
    state = controller.snapshot()
    assert state.connection is ConnectionStatus.DISCONNECTED
    assert state.observation is None
    assert state.connection_error == "ConnectionError: handshake failed after opening port"
    assert state.read_error is None


def test_reconnect_after_read_failure_replaces_previous_observation(make_controller, wait_until):
    driver = FakeDriver(pause_on_read=2, fail_on_read=2)
    controller = make_controller(driver)
    controller.start()

    assert driver.read_paused.wait(3)
    original = controller.snapshot().observation
    assert original is not None

    driver.release_read.set()
    assert driver.disconnected.wait(3)
    failed = controller.snapshot()
    assert failed.connection is ConnectionStatus.DISCONNECTED
    assert failed.observation is original
    assert failed.read_error == "ConnectionError: read failed"
    assert failed.measurement_status(monotonic(), 2) == "stale"

    wait_until(lambda: controller.snapshot().observation is not original)
    recovered = controller.snapshot()
    assert recovered.observation.captured_at >= original.captured_at
    assert recovered.read_error is None
    assert recovered.measurement_status(monotonic(), 2) == "fresh"
