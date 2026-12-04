from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version
from math import isfinite
from pathlib import Path
from typing import TYPE_CHECKING

from byterex.models import JointPosition
from byterex.settings import Settings

if TYPE_CHECKING:
    from lerobot.robots.so_follower import SO101Follower


class SO101Driver:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._robot: SO101Follower | None = None

    def connect(self) -> None:
        try:
            installed = version("lerobot"), version("feetech-servo-sdk")
        except PackageNotFoundError as exc:
            raise RuntimeError('Install the SO-101 dependencies with pip install -e "./api[so101]"') from exc
        if installed != ("0.4.4", "1.0.0"):
            raise RuntimeError("SO-101 requires LeRobot 0.4.4 and Feetech Servo SDK 1.0.0")

        from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig

        calibration_dir = self._settings.so101_calibration_dir
        assert self._settings.so101_port is not None
        config = SO101FollowerConfig(
            port=self._settings.so101_port,
            id=self._settings.so101_id,
            calibration_dir=calibration_dir.expanduser() if calibration_dir else None,
            use_degrees=True,
            disable_torque_on_disconnect=False,
        )
        try:
            robot = SO101Follower(config)
        except Exception as exc:
            raise RuntimeError(f"SO-101 initialization or calibration load failed: {exc}") from exc
        self._robot = robot
        self._validate_calibration(robot)

        # SO101Follower.connect() configures the servos even with calibrate=False.
        # Open the bus and verify existing calibration without writing motor settings.
        robot.bus.connect()
        if not robot.is_calibrated:
            raise ValueError(f"SO-101 motor calibration does not match {robot.calibration_fpath}")

    @staticmethod
    def _validate_calibration(robot: SO101Follower) -> None:
        path: Path = robot.calibration_fpath
        if not path.is_file():
            raise ValueError(f"SO-101 calibration file is missing: {path}")
        for name, motor in robot.bus.motors.items():
            calibration = robot.calibration.get(name)
            if (
                calibration is None
                or calibration.id != motor.id
                or not 0 <= calibration.range_min < calibration.range_max <= 4095
            ):
                raise ValueError(f"Invalid or missing SO-101 calibration for {name}: {path}")

    def read_joints(self) -> tuple[JointPosition, ...]:
        assert self._robot is not None
        bus = self._robot.bus
        values = bus.sync_read("Present_Position")
        reader = bus.sync_reader
        joints = []
        for name, motor in bus.motors.items():
            # SDK getData() returns zero for missing data; check the packet before publishing.
            if not reader.isAvailable(motor.id, reader.start_address, reader.data_length):
                raise ConnectionError(f"SO-101 position data is missing for {name}")
            value = float(values[name])
            if not isfinite(value):
                raise ValueError(f"Invalid SO-101 position for {name}: {value}")
            joints.append(JointPosition(name, value, "%" if name == "gripper" else "deg"))
        return tuple(joints)

    def disconnect(self) -> None:
        if self._robot is not None:
            # The port may already be open when the bus handshake raises.
            if self._robot.bus.is_connected:
                self._robot.bus.disconnect(disable_torque=False)
            self._robot = None
