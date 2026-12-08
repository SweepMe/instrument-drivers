# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# SweepMe! driver
# * Module: Robot
# * Instrument: Dobot Magician

from __future__ import annotations

import math
import time
from typing import Annotated, Any, ClassVar

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from pysweepme.Ports import Port

Millimetres = Annotated[float, Unit("mm")]
Degrees = Annotated[float, Unit("°")]
Percent = Annotated[float, Unit("%")]
Milliseconds = Annotated[int, Unit("ms")]

# Mode 2 of the point-to-point command (SetPTPCmd) is MOVL_XYZ: a linear move to Cartesian coordinates.
PTP_MODE_LINEAR_XYZ = 2


class _PortStream:
    """The file-like object the vendored library reads from and writes to, routed through the port manager.

    The library expects a pyserial object. Writing and reading through the port manager sends the same bytes, but
    lets the Port Terminal trace and the debug log see the traffic.
    """

    def __init__(self, port: Port) -> None:
        """Keep the port of the port manager."""
        self._port = port

    def write(self, data: bytes) -> None:
        """Send the bytes unchanged."""
        self._port.write_raw(data)

    def flush(self) -> None:
        """Do nothing: the port manager has no flush, and the library reads the answer right after each write.

        pyserial's flush only waits until the written bytes left the output buffer; the following read waits for the
        answer of the robot anyway.
        """

    def read(self, size: int = 1) -> bytes:
        """Read size bytes; like pyserial, return fewer bytes after a timeout instead of raising.

        The library holds a lock while it reads and releases it only after a successful read, so an exception here
        would block every later command of the run.
        """
        try:
            return self._port.read_bytes(size)
        except TimeoutError as exc:
            debug(f"Dobot Magician: {exc}")
            return getattr(exc, "received", b"")


class Device(EmptyDevice):
    """Driver for the Dobot Magician tabletop robot arm."""

    axes: ClassVar[dict[str, dict[str, float]]] = {
        "x": {"Value": 0.0},
        "y": {"Value": 0.0},
        "z": {"Value": 0.0},
        "r": {"Value": 0.0},
    }

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Magician"  # short name will be shown in the sequencer

        self.variables = ["x", "y", "z", "r"]
        self.units = ["mm", "mm", "mm", "°"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 115200,
            "timeout": 1,
            "EOL": "\r\n",
        }

        self.reach_position_timeout = 30  # seconds
        self.home_position = (320.0, 0.0, 0.0, 0.0)

        # GUI parameters as they come from SweepMe!
        self.gui_parameters: dict[str, Any] = {}
        self.length_unit: str = "mm"
        self.reach_position: Any = True
        self.is_jump_mode: Any = False
        self.movement_height: Any = 0
        self.go_home_start: Any = False
        self.go_home_end: Any = False
        self.global_acceleration_factor: Any = 10
        self.global_speed_factor: Any = 10

        # values converted in configure()
        self.speed_factor: float = 10.0
        self.acceleration_factor: float = 10.0
        self.jump_height: float = 0.0

        self.dobot: Any = None  # the Interface of the vendored library, created in connect()
        self._last_xyzr: tuple[float, ...] | None = None

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Unit": ["mm"],
            "Reach position": True,
            "Global acceleration factor": 10,
            "Global speed factor": 10,
            "": None,
            "Jump": None,
            "Use jump mode": False,
            "Movement height": 0,
            "GoHomeStart": False,  # Attention: Homing does not work as expected yet
            "GoHomeEnd": False,  # Attention: Homing does not work as expected yet
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections."""
        self.gui_parameters = parameters

        self.length_unit = parameters.get("Unit", "mm")
        self.reach_position = parameters.get("Reach position", True)

        self.is_jump_mode = parameters.get("Use jump mode", False)
        self.movement_height = parameters.get("Movement height", 0)

        self.go_home_start = parameters.get("GoHomeStart", False)
        self.go_home_end = parameters.get("GoHomeEnd", False)

        self.global_acceleration_factor = parameters.get("Global acceleration factor", 10)
        self.global_speed_factor = parameters.get("Global speed factor", 10)

        self.variables = ["x", "y", "z", "r"]
        self.units = [self.length_unit] * 3 + ["°"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def connect(self) -> None:
        """Create the interface of the vendored library on the port opened by the port manager."""
        try:
            # dobot-python, vendored as "lib" in the libs folder of this driver; it needs pyserial
            from lib.interface import Interface  # noqa: PLC0415 - so that the driver loads without the library
        except ImportError as exc:
            msg = (
                "Dobot Magician: cannot import the library dobot-python ('lib' in the libs folder of the driver), "
                f"which needs pyserial: {exc}"
            )
            raise ImportError(msg) from exc

        self.dobot = Interface(port=None)  # no port will be opened or created

        # The library reads and writes through the port of the port manager instead of a serial port of its own.
        self.dobot.serial = _PortStream(self.port)

    def disconnect(self) -> None:
        """Nothing to do, the port manager closes the port."""

    def initialize(self) -> None:
        """Clear the alarms, set the home position and restart the command queue."""
        self.clear_alarms()

        self.set_home_position(*self.home_position)

        self.stop_queue()
        self.clear_queue()
        self.start_queue()

        if self.go_home_start:
            self.start_homing()
            self.wait_for_queue()

    def deinitialize(self) -> None:
        """Go home if selected and stop the command queue."""
        if self.dobot is None:
            return

        if self.go_home_end:
            self.start_homing()
            self.wait_for_queue()

        self.stop_queue()

    def configure(self) -> None:
        """Convert the GUI parameters and set the motion parameters."""
        self.speed_factor = self._to_float(self.global_speed_factor, "Global speed factor")
        self.acceleration_factor = self._to_float(self.global_acceleration_factor, "Global acceleration factor")
        self.jump_height = self._to_float(self.movement_height, "Movement height")

        self.set_ptp_common_parameters(self.speed_factor, self.acceleration_factor)

        # The full pose (x, y, z, r and four joint angles), so that the first apply() always moves.
        self._last_xyzr = self.get_pose()

        if self.is_jump_mode:
            # The z limit is set equal to the movement height.
            self.set_jump_parameters(self.jump_height, self.jump_height)
            self.move_to(self._last_xyzr[0], self._last_xyzr[1], self.jump_height, self._last_xyzr[3])
            self.wait_for_queue()

    def unconfigure(self) -> None:
        """In jump mode, move up to the movement height."""
        if self.is_jump_mode and self.dobot is not None and self._last_xyzr is not None:
            self.move_to(self._last_xyzr[0], self._last_xyzr[1], self.jump_height, self._last_xyzr[3])
            self.wait_for_queue()

    def apply(self) -> None:
        """Move to the new position; axes without a value keep their last position."""
        debug(f"Dobot Magician: applying {self.sweepvalues}")

        last = self._last_xyzr if self._last_xyzr is not None else self.get_pose()
        x = self._axis_value("x", last[0])
        y = self._axis_value("y", last[1])
        z = self._axis_value("z", last[2])
        r = self._axis_value("r", last[3])

        if last != (x, y, z, r):
            if self.is_jump_mode:
                # up to the movement height, across at that height, then down to the target
                self.move_to(last[0], last[1], self.jump_height, last[3])
                self.wait_for_queue()
                self.move_to(x, y, self.jump_height, r)
                self.wait_for_queue()
                self.move_to(x, y, z, r)
            else:
                self.move_to(x, y, z, r)

            self._last_xyzr = (x, y, z, r)

    def reach(self) -> None:
        """Wait until the queued moves are done, if 'Reach position' is selected."""
        if self.reach_position:
            self.wait_for_queue()

    def call(self) -> tuple[float, float, float, float]:
        """Return the current position x, y, z and the rotation r."""
        x, y, z, r, _j1, _j2, _j3, _j4 = self.get_pose()
        return x, y, z, r

    # ---------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the device name stored in the robot."""
        return self.dobot.get_device_name().rstrip("\x00")

    @command
    def clear_alarms(self) -> None:
        """Clear all alarms of the robot."""
        self.dobot.clear_alarms_state()

    @command
    def set_home_position(
        self,
        home_x: Millimetres,
        home_y: Millimetres,
        home_z: Millimetres,
        home_r: Degrees,
    ) -> None:
        """Set the position the robot moves to when homing (queued command)."""
        self.dobot.set_homing_parameters(home_x, home_y, home_z, home_r)

    @command
    def start_homing(self) -> None:
        """Queue the homing of the robot to the home position."""
        self.dobot.set_homing_command(0)

    @command
    def start_queue(self) -> None:
        """Start executing the command queue."""
        self.dobot.start_queue()

    @command
    def stop_queue(self) -> None:
        """Force-stop executing the command queue, including the command that is running."""
        self.dobot.stop_queue(True)

    @command
    def clear_queue(self) -> None:
        """Remove all commands from the command queue."""
        self.dobot.clear_queue()

    @command(returns=("queue_index",), reads="state")
    def get_current_queue_index(self) -> int:
        """Return the index of the command the queue executes."""
        return self.dobot.get_current_queue_index()

    @command(kind="run")
    def add_queue_wait(self, wait_time: Milliseconds) -> None:
        """Queue a wait of the given time, which lets the queue index advance after the last command."""
        self.dobot.wait(wait_time)

    @command
    def set_ptp_common_parameters(self, velocity_ratio: Percent, acceleration_ratio: Percent) -> None:
        """Set the global speed and acceleration factors of all point-to-point moves (queued command)."""
        self.dobot.set_point_to_point_common_params(velocity_ratio, acceleration_ratio)

    @command
    def set_jump_parameters(self, jump_height: Millimetres, z_limit: Millimetres) -> None:
        """Set the jump height and the z limit of jump moves (queued command)."""
        self.dobot.set_point_to_point_jump_params(jump_height, z_limit)

    @command
    def move_to(self, x: Millimetres, y: Millimetres, z: Millimetres, r: Degrees) -> None:
        """Queue a linear point-to-point move to x, y, z with the rotation r."""
        self.dobot.set_point_to_point_command(PTP_MODE_LINEAR_XYZ, x, y, z, r)

    @command(returns=("x", "y", "z", "r", "joint1_angle", "joint2_angle", "joint3_angle", "joint4_angle"))
    def get_pose(
        self,
    ) -> tuple[Millimetres, Millimetres, Millimetres, Degrees, Degrees, Degrees, Degrees, Degrees]:
        """Return the current position x, y, z, the rotation r and the four joint angles."""
        return self.dobot.get_pose()

    @command(composite=True)
    def wait_for_queue(self) -> None:
        """Wait until the queue has executed every command sent so far, at most reach_position_timeout seconds."""
        # The queue index stays at the last command once the queue has finished. A wait of 0 ms is queued, so that
        # the index moves past the commands that were queued before.
        queue_id = self.get_current_queue_index()
        debug(f"Dobot Magician: current queue index at start is {queue_id}")

        self.add_queue_wait(0)
        start_time = time.time()

        while True:
            current_queue_id = self.get_current_queue_index()
            if current_queue_id > queue_id:
                break
            if time.time() - start_time > self.reach_position_timeout:
                msg = (
                    f"Dobot Magician: the queue did not reach the next command within {self.reach_position_timeout} s "
                    f"(queue index {current_queue_id})."
                )
                raise TimeoutError(msg)

            time.sleep(0.05)

    # ---------------------------------------------------------------------------------------------------------------
    # Helpers

    @staticmethod
    def _to_float(value: str | float, name: str) -> float:
        """Convert a GUI value to float or raise a message naming the field."""
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"Dobot Magician: '{name}' must be a number, not {value!r}."
            raise ValueError(msg) from None

    def _axis_value(self, axis: str, last: float) -> float:
        """Return the new value of an axis, or its last value if the axis has none (missing, empty or nan)."""
        value = self.sweepvalues.get(axis) if isinstance(self.sweepvalues, dict) else None
        if value is None:
            return last
        text = str(value).strip()
        if text == "" or text.lower() == "nan":
            return last
        position = float(text)
        if math.isnan(position):
            return last
        return position
