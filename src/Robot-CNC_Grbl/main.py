# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2024-2026 SweepMe! GmbH (sweep-me.net)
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

# Author: Shayan Miri A. S.
# Contribution: We like to thank TU Dresden/Shayan Miri A. S. for contributing the initial version of this driver.

# SweepMe! driver
# * Module: Robot
# * Instrument: CNC Grbl

"""SweepMe! driver for CNC machines with the G-code parser and motion controller Grbl."""

from __future__ import annotations

import time
from typing import Annotated, Any, ClassVar

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Millimeters = Annotated[float, Unit("mm")]
MillimetersPerMinute = Annotated[float, Unit("mm/min")]

HOME_FEED_RATE = 2000
"""Feed rate in mm/min of the moves to the home position at the end of a run, and of the first move of a run."""

WRITE_PAUSE_S = 0.1
"""Pause after each written line, as Grbl needs it."""

POLL_INTERVAL_S = 0.2
"""Interval of the state queries while waiting for the end of a move."""

ANSWER_END_LINES = 2
"""Grbl answers the line and the empty line between CR and LF, each with 'ok' or 'error:...'."""


def to_bool(value: Any) -> bool:  # noqa: ANN401 - GUI values come as bool or str
    """Return a GUI check box value as bool; the strings 'False' and '0' are False."""
    if isinstance(value, str):
        return value.strip().lower() not in ("false", "0", "")
    return bool(value)


class Device(EmptyDevice):
    """Driver for CNC machines with the G-code parser and motion controller Grbl."""

    axes: ClassVar[dict[str, dict[str, float]]] = {
        "x": {"Value": 0.0},
        "y": {"Value": 0.0},
        "z": {"Value": 0.0},
        "feed rate": {"Value": 2000},
    }

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "Grbl"

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 115200,
            "timeout": 30,
            "EOL": "\r\n",
        }

        self.variables = ["x", "y", "z"]
        self.units = ["mm", "mm", "mm"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.reach_position: bool = True
        self.go_home_end: bool = True
        self.jump_mode: bool = False
        self.movement_height: float = -10.0
        self.offsets: tuple[float, float, float] = (0.0, 0.0, 0.0)

        # Last position and feed rate that were sent
        self.last_position: tuple[float, float, float] = (0.0, 0.0, 0.0)
        self.feed_rate: float = HOME_FEED_RATE

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Unit": ["mm"],
            "Reach position": True,
            "Jump": None,
            "Jump mode": False,
            "Movement height": -10.0,
            "Offsets": None,
            "x offset": 0.0,
            "y offset": 0.0,
            "z offset": 0.0,
            "GoHomeEnd": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        length_unit = parameters.get("Unit", "mm")
        self.variables = ["x", "y", "z"]
        self.units = [length_unit] * 3
        self.plottype = [True] * 3
        self.savetype = [True] * 3

    def initialize(self) -> None:
        """Clear the alarm state and home the machine; Grbl needs homing at the start."""
        self.clear_alarms()
        self.homing()

    def deinitialize(self) -> None:
        """Move to the home position if selected; in jump mode, lift to the movement height first."""
        if self.go_home_end:
            if self.jump_mode:
                x, y, _ = self.last_position
                self.move_xyz(HOME_FEED_RATE, x, y, self.movement_height)
                self.wait_reach_position()
            self.move_xyz(HOME_FEED_RATE, 0, 0, 0)

    def configure(self) -> None:
        """Convert and check the GUI parameters."""
        parameters = self.gui_parameters
        self.reach_position = to_bool(parameters.get("Reach position", True))
        self.go_home_end = to_bool(parameters.get("GoHomeEnd", True))
        self.jump_mode = to_bool(parameters.get("Jump mode", False))
        self.movement_height = self.convert_length("Movement height", -10.0)
        self.offsets = (
            self.convert_length("x offset", 0.0),
            self.convert_length("y offset", 0.0),
            self.convert_length("z offset", 0.0),
        )
        self.last_position = (0.0, 0.0, 0.0)
        self.feed_rate = HOME_FEED_RATE

    def apply(self) -> None:
        """Move to the swept position; an axis without sweep value keeps its last position."""
        last_x, last_y, last_z = self.last_position
        x = self.swept_value("x", last_x - self.offsets[0]) + self.offsets[0]
        y = self.swept_value("y", last_y - self.offsets[1]) + self.offsets[1]
        z = self.swept_value("z", last_z - self.offsets[2]) + self.offsets[2]
        feed_rate = self.swept_value("feed rate", self.feed_rate)

        if self.jump_mode:
            # Lift at the last position, move above the new one, and go down
            self.move_xyz(self.feed_rate, last_x, last_y, self.movement_height)
            self.wait_reach_position()
            self.move_xyz(feed_rate, x, y, self.movement_height)
            self.wait_reach_position()
            self.move_xyz(feed_rate, x, y, z)
            self.wait_reach_position()
        else:
            self.move_xyz(feed_rate, x, y, z)
            if self.reach_position:
                self.wait_reach_position()

        self.last_position = (x, y, z)
        self.feed_rate = feed_rate

    def call(self) -> list[float]:
        """Return the machine position."""
        return list(self.get_position())

    # --- Helpers ---

    def convert_length(self, key: str, default: float) -> float:
        """Return the GUI value of key as a float, or raise a ValueError naming the value."""
        value = self.gui_parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number in mm, not '{value}'."
            raise ValueError(msg) from None

    def swept_value(self, axis: str, default: float) -> float:
        """Return the sweep value of an axis, or default if the axis has none ('nan' or missing)."""
        value = self.sweepvalues.get(axis)
        if value is None or str(value) in ("nan", ""):
            return default
        return float(value)

    # check_driver: ignore DC004 - a helper that frames one line; the commands wrap the G-code
    def send_line(self, line: str) -> None:
        """Write one line and wait, as Grbl needs it."""
        self.port.write(line)
        time.sleep(WRITE_PAUSE_S)

    # check_driver: ignore DC004 - a helper that reads one answer; the commands parse it
    def read_answer(self) -> str:
        """Read the lines of an answer up to the second 'ok' or 'error:...', or until a read times out."""
        lines = []
        end_count = 0
        while end_count < ANSWER_END_LINES:
            line = self.port.read().strip()
            if not line:  # timeout
                break
            lines.append(line)
            if line == "ok" or line.startswith("error"):
                end_count += 1
        return "\n".join(line.strip() for line in lines if line.strip())

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("parameters",), reads="state")
    def get_robot_parameters(self) -> str:
        """Return the Grbl settings ($$)."""
        self.send_line("$$")
        return self.read_answer()

    @command
    def clear_alarms(self) -> None:
        """Clear the alarm lock ($X)."""
        self.send_line("$X")
        self.read_answer()

    @command
    def load_data_eeprom(self) -> None:
        """Restore all EEPROM data of Grbl to the defaults ($RST=*)."""
        self.send_line("$RST=*")
        self.read_answer()

    @command
    def reset_robot(self) -> None:
        """Restore the Grbl settings to the defaults ($RST=$)."""
        self.send_line("$RST=$")
        self.read_answer()

    @command
    def move_xyz(self, feed_rate: MillimetersPerMinute, x: Millimeters, y: Millimeters, z: Millimeters) -> None:
        """Move linearly to the absolute position x, y, z with the feed rate (G1 G90)."""
        self.send_line(f"G1 G90 F{int(float(feed_rate))} X{float(x):f} Y{float(y):f} Z{float(z):f}")
        self.read_answer()

    @command
    def homing(self) -> None:
        """Run the homing cycle ($H)."""
        self.send_line("$H")
        self.read_answer()

    @command(composite=True)
    def wait_reach_position(self) -> None:
        """Wait until the machine state is no longer 'Run', or the run is stopped."""
        time.sleep(POLL_INTERVAL_S)
        while self.get_state() == "Run" and not self.is_run_stopped():
            time.sleep(POLL_INTERVAL_S)

    @command(returns=("x", "y", "z"), reads="state")
    def get_position(self) -> tuple[float, float, float]:
        """Return the machine position (MPos) from the status report."""
        self.send_line("$?")
        fields = self.read_answer().split("|")
        x, y, z = (float(coordinate) for coordinate in fields[1][5:].split(",")[:3])
        return x, y, z

    @command(returns=("machine_state",), reads="state")
    def get_state(self) -> str:
        """Return the machine state of the status report, e.g. 'Idle' or 'Run'."""
        self.send_line("$?")
        return self.read_answer().split("|")[0][1:]
