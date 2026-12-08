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
# * Module: Switch
# * Instrument: Ocean Controls KTx-290
# * Authors: Shayan Miri (sweep-me.net), Axel Fischer (sweep-me.net)

from __future__ import annotations

import time
from typing import Annotated, Any

from pysweepme.commands import Range, Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Axis = Annotated[int, Selector(), Range(1, 16)]
AXES = range(1, 17)
POSITION_UNITS = ["Steps", "mm", "inch", "°"]
MOVE_TIMEOUT_S = 60.0
# the reply to a reset is the power-up message of several lines
RESET_ANSWER_LINES = 6
AXES_PER_CONTROLLER = 4


def check_axis(axis: int) -> None:
    """Raise if the axis is not in the range 1-16."""
    if axis not in AXES:
        msg = f"Axis must be in the range of 1-16, got {axis}."
        raise ValueError(msg)


class Device(EmptyDevice):
    """Driver for the Ocean Controls KTx-290 stepper motor controller with up to 16 axes on one bus."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "KTx-290"

        self.variables = ["Position"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 2,
            "baudrate": 57600,  # Default value: 57600   # 230400
            "EOL": "\r\n",
            "Exception": False,  # can be used to not throw an error in case of a timeout
        }

        self.move_timeout = MOVE_TIMEOUT_S

        self.device_name: str = ""
        self.port_string: str = ""
        self.device_identifier: str = ""
        self.parameters: dict[str, Any] = {}
        self.axis: int = 1
        self.position_unit: str = "Steps"
        self.conversion_factor: float = 1.0
        self.offset: float = 0.0
        self.use_start_position_as_zero: bool = True
        self.end_position: str = ""
        self.initial_freq: int = 10
        self.frequency_ramp: int = 1
        self.final_freq: int = 1000
        self.initial_position: int = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        # If the checksum mode is activated, the last byte of message has to be the checksum. It's not implemented and
        # the default settings is deactivated. It might be useful when more controllers are connected in series.
        return {
            "SweepMode": ["Position"],
            "Motor axis": list(AXES),
            "Position unit": POSITION_UNITS,
            "Conversion factor": "1.0",  # User input to motor steps
            "Offset": "0.0",  # must be in the position unit
            "Use start position as zero": True,
            "End position": "",
            "": None,
            "Initial frequency in Hz": 10,
            "Frequency ramp in Hz/steps": 1,
            "Final frequency in Hz": 1000,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the parameters and show the position unit."""
        self.parameters = parameters
        self.device_name = str(parameters.get("Device", ""))
        self.port_string = str(parameters.get("Port", ""))
        self.position_unit = str(parameters.get("Position unit", "Steps"))
        self.use_start_position_as_zero = bool(parameters.get("Use start position as zero", True))
        self.end_position = str(parameters.get("End position", ""))

        self.units[0] = self.position_unit if self.position_unit in ("mm", "°", "inch") else ""

    def connect(self) -> None:
        """Define the identifier shared by all axes on this port; it is needed in disconnect if initialize fails."""
        self.device_identifier = self.device_name + "_" + self.port_string

    def disconnect(self) -> None:
        """Save the position to the non-volatile memory, once for all axes."""
        if self.device_identifier in self.device_communication:
            # the saved position is not lost by the reset in 'initialize' of the next run
            self.save()
            # other driver instances do not save again
            del self.device_communication[self.device_identifier]

    def initialize(self) -> None:
        """Check the parameters, reset the controller once for all axes and read the start position."""
        try:
            self.axis = int(self.parameters.get("Motor axis", 1))
            self.conversion_factor = float(self.parameters.get("Conversion factor", "1.0"))
            self.offset = float(self.parameters.get("Offset", "0.0"))
            self.initial_freq = int(self.parameters.get("Initial frequency in Hz", 10))
            self.frequency_ramp = int(self.parameters.get("Frequency ramp in Hz/steps", 1))
            self.final_freq = int(self.parameters.get("Final frequency in Hz", 1000))
        except ValueError:
            msg = "Motor axis, conversion factor, offset and frequencies of the KTx-290 must be numbers."
            raise ValueError(msg) from None
        check_axis(self.axis)

        if self.device_identifier not in self.device_communication:
            # Sending reset only once to the controller in case of multiple axes
            answer = self.reset()
            if not answer.strip():
                msg = "Did not receive any response from the KTx-290 during initial reset. Please check baudrate "
                msg += "(default = 57600)."
                raise ConnectionError(msg)

            # Registering the key to inform other driver instances, value does not matter
            self.device_communication[self.device_identifier] = None

        self.initial_position = self.get_position(self.axis)

    def deinitialize(self) -> None:
        """Move to the end position, if given, and stop all axes."""
        if self.end_position != "":
            self.absolute_move(self.axis, self._to_steps(float(self.end_position)))

        self.stop()

    def configure(self) -> None:
        """Set the frequencies that apply to every move."""
        self.set_initial_frequency(self.axis, self.initial_freq)
        self.set_frequency_ramp(self.axis, self.frequency_ramp)
        self.set_final_frequency(self.axis, self.final_freq)

    def apply(self) -> None:
        """Move to the new position and wait until it is reached."""
        self.value = float(self.value)
        self.absolute_move(self.axis, self._to_steps(self.value))

    def call(self) -> list[float]:
        """Return the position."""
        return [self.value]

    # --- Internal helpers ---

    def _to_steps(self, position: float) -> int:
        """Convert a position in the position unit to motor steps, relative to the start position if selected."""
        steps = int(self.conversion_factor * (position + self.offset))
        if self.use_start_position_as_zero:
            steps += self.initial_position
        return steps

    def _wait_for_move(self, kind: str) -> None:
        """Read the axis address and wait for the message that the move is finished."""
        self.port.read()  # First reading is the axis address

        start_time = time.time()
        while "!" not in self.port.read():
            if time.time() - start_time > self.move_timeout:
                msg = f"Timeout during {kind} move of KTx-290"
                raise TimeoutError(msg)
            if self.is_run_stopped():
                msg = f"Measurement stopped while waiting to reach {kind} position"
                raise RuntimeError(msg)

    def _read_numbers(self, cmd: str) -> list[int]:
        """Send a query and return the numbers after the address of the answer."""
        self.port.write(cmd)
        return [int(x) for x in self.port.read().split(" ")[1:]]

    def _write_positions(self, axis: int, positions: list[int]) -> None:
        """Set the internal positions of the four axes of the controller of an axis."""
        check_axis(axis)
        self.port.write("@%d POSN %d %d %d %d" % (axis, *positions))  # noqa: UP031
        self.port.read()

    # --- Commands ---

    @command(kind="run")
    def stop(self) -> None:
        """Stop all axes immediately. The address of an axis (here @01) is not important."""
        self.port.write("@01 STOP")
        self.port.read()

    @command(kind="run")
    def save(self) -> None:
        """Record the configuration settings and positions to non-volatile memory, so they survive a power loss."""
        self.port.write("@01 SAVE")
        self.port.read()

    @command(returns=("reset_answer",), reads="state")
    def reset(self) -> str:
        """Reset the controller to the values saved in EEPROM; return the power-up message with firmware and address."""
        self.port.write("@01 RSET")
        # This instrument sends several lines of reply. All of them have to be read.
        answer = ""
        for _ in range(RESET_ANSWER_LINES):
            answer = answer + "\n" + self.port.read()
        return answer

    @command
    def set_initial_frequency(self, axis: Axis, initial_frequency: int) -> None:
        """Set the initial frequency of an axis in Hz, 10 to 9999; the default is 10."""
        if axis not in AXES or initial_frequency not in range(10, 10000):
            msg = f"Arguments of set_initial_frequency() are not correct: {axis}, {initial_frequency}"
            raise ValueError(msg)
        self.port.write("@%d ACCS %d" % (axis, initial_frequency))  # noqa: UP031
        self.port.read()

    @command
    def set_frequency_ramp(self, axis: Axis, frequency_ramp: int) -> None:
        """Set the frequency ramp of an axis in Hz/steps, 1 to 9999; the default is 1."""
        if axis not in AXES or frequency_ramp not in range(1, 10000):
            msg = f"Arguments of set_frequency_ramp() are not correct: {axis}, {frequency_ramp}"
            raise ValueError(msg)
        self.port.write("@%d ACCI %d" % (axis, frequency_ramp))  # noqa: UP031
        self.port.read()

    @command
    def set_final_frequency(self, axis: Axis, final_frequency: int) -> None:
        """Set the final frequency of an axis in Hz, 10 to 50000; the default is 1000."""
        if axis not in AXES or final_frequency not in range(10, 50001):
            msg = f"Arguments of set_final_frequency() are not correct: {axis}, {final_frequency}"
            raise ValueError(msg)
        self.port.write("@%d ACCF %d" % (axis, final_frequency))  # noqa: UP031
        self.port.read()

    @command
    def absolute_move(self, axis: Axis, absolute_position: int) -> None:
        """Move an axis to an absolute position in steps and wait until it is reached."""
        check_axis(axis)
        self.port.write("@%d AMOV %d" % (axis, absolute_position))  # noqa: UP031
        self._wait_for_move("absolute")

    @command
    def relative_move(self, axis: Axis, relative_position: int) -> None:
        """Move an axis by a number of steps and wait until the move is finished."""
        check_axis(axis)
        self.port.write("@%d RMOV %d" % (axis, relative_position))  # noqa: UP031
        self._wait_for_move("relative")

    @command
    def set_positions(self, axis: Axis, positions: list[int]) -> None:
        """Set the internal positions in steps of all four axes of the controller of an axis."""
        self._write_positions(axis, positions)

    @command
    def set_position(self, axis: Axis, position: int) -> None:
        """Set the internal position in steps of an axis, e.g. to zero it. This does not move the axis."""
        check_axis(axis)
        positions = self._read_numbers("@%d PSTT" % axis)  # noqa: UP031
        positions[(axis - 1) % AXES_PER_CONTROLLER] = position
        self._write_positions(axis, positions)

    @command(returns=("positions",), reads="measurement")
    def get_positions(self, axis: Axis) -> list[int]:
        """Return the positions in steps of the four axes of the controller of an axis."""
        check_axis(axis)
        return self._read_numbers("@%d PSTT" % axis)  # noqa: UP031

    @command(returns=("position",), reads="measurement")
    def get_position(self, axis: Axis) -> int:
        """Return the position of an axis in steps."""
        check_axis(axis)
        self.port.write("@%d POSN" % axis)  # noqa: UP031
        return int(self.port.read().split(" ")[1])

    @command(returns=("frequencies",), reads="setpoint")
    def get_frequencies(self, axis: Axis) -> list[int]:
        """Return the frequencies of an axis."""
        check_axis(axis)
        return self._read_numbers("@%d RACC" % axis)  # noqa: UP031

    @command(returns=("status",), reads="state")
    def get_status(self, axis: Axis) -> dict[str, bool]:
        """Return the flags for moving, direction and limit switches.

        The keys might not match the axis numbers; this is taken over unchanged from the earlier version.
        """
        check_axis(axis)
        self.port.write("@%d STAT" % axis)  # noqa: UP031
        flags = int(self.port.read().split(" ")[1])
        names = [
            "Axis1 moving",
            "Axis2 moving",
            "Axis3 moving",
            "Axis4 moving",
            "Axis1 forward",
            "Axis2 forward",
            "Axis3 forward",
            "Axis4 forward",
            "Limit switch 1",
            "Limit switch 2",
            "Limit switch 3",
            "Limit switch 4",
        ]
        masks = [0, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024]
        return {name: flags & mask != 0 for name, mask in zip(names, masks, strict=True)}
