# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2021-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Nanotec SMCI

from __future__ import annotations

from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

CHANNELS = list(range(1, 256))
RAMP_MODES = {
    0: "Trapez",
    1: "Sinus",
    2: "Jerkfree",
}
# position modes: 1 relative, 2 absolute, 3 internal reference move, 4 external reference move
RELATIVE_MODE = 1
ABSOLUTE_MODE = 2
EXTERNAL_REFERENCE_MODE = 4
SPEED_MODE = 5


class Device(EmptyDevice):
    """Driver for the Nanotec SMCI stepper motor controllers; positions are given in steps in absolute mode."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "SMCI"
        self.variables = ["Position"]
        self.units = ["steps"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 115200,  # default
            "timeout": 10.0,
            "EOL": "\r",
        }

        self.ramp_modes = RAMP_MODES

        self.channel_string: str = "1"
        self.frequency_min_string: str = "400"
        self.frequency_max_string: str = "1000"
        self.channel: int = 1
        self.go_home_after_run: bool = True
        self.frequency_min: int = 400
        self.frequency_max: int = 1000

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["Absolute position in steps"],
            "Channel": CHANNELS,
            "Minimum frequency in Hz": 400,
            "Maximum frequency in Hz": 1000,
            "Go home after run": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store motor address, frequencies and whether to go home after the run."""
        self.channel_string = str(parameters.get("Channel", 1))
        self.go_home_after_run = bool(parameters.get("Go home after run", True))
        self.frequency_min_string = str(parameters.get("Minimum frequency in Hz", 400))
        self.frequency_max_string = str(parameters.get("Maximum frequency in Hz", 1000))

    def connect(self) -> None:
        """Check the motor address, read the configuration and reset a position error."""
        try:
            self.channel = int(self.channel_string)
        except ValueError:
            msg = f"Channel '{self.channel_string}' must be a motor address from 1 to 255."
            raise ValueError(msg) from None

        self.get_firmware()

        _ready, _at_zero, position_error = self.get_status()
        if position_error:
            self.set_position(0)  # if there is an error, we have to reset the position to also remove position error

        self.get_parameter_configuration()
        self.get_last_error()
        self.get_position_mode()
        self.get_direction()
        self.get_move_position()

    def initialize(self) -> None:
        """Set the frequencies, do the reference move and switch to absolute positions."""
        try:
            self.frequency_min = int(float(self.frequency_min_string))
            self.frequency_max = int(float(self.frequency_max_string))
        except ValueError:
            msg = "Minimum and maximum frequency in Hz must be numbers."
            raise ValueError(msg) from None

        # needed to get an automatic status update once the move of the motor has finished
        self.set_automatic_status(0)
        self.is_motor_referenced()  # needs latest firmware

        self.set_maximum_frequency(self.frequency_max)
        self.set_minimum_frequency(self.frequency_min)

        self.set_position_mode(EXTERNAL_REFERENCE_MODE)
        self.start_motor()
        self.reach()

        self.set_position_mode(ABSOLUTE_MODE)

    def deinitialize(self) -> None:
        """Move to position 0 and stop with deceleration, if selected."""
        if self.go_home_after_run:
            self.set_move_position(0)
            self.start_motor()
            self.reach()
            self.set_position_mode(ABSOLUTE_MODE)
            self.stop_motor_decel()

    def configure(self) -> None:
        """Set the frequencies."""
        self.set_maximum_frequency(self.frequency_max)
        self.set_minimum_frequency(self.frequency_min)

    def apply(self) -> None:
        """Start the move to the new position."""
        self.set_move_position(int(float(self.value)))
        self.start_motor()

    def reach(self) -> None:
        """Wait until the controller is ready, i.e. the move is finished."""
        while True:
            ready, _at_zero, position_error = self.get_status()
            if ready:
                break
            if position_error:
                msg = "Nanotec SMCI: error during reaching position"
                raise RuntimeError(msg)

    def call(self) -> list[int]:
        """Return the position."""
        return [self.get_position()]

    # --- Internal helpers ---

    def _write_command(self, cmd: str, val: str = "") -> None:
        """Send a command to the motor with the address of the channel."""
        self.port.write("#%i" % int(self.channel) + cmd + val)  # noqa: UP031

    def _query(self, cmd: str, val: str = "", offset: int = 0) -> str:
        """Send a command and return the answer after the echoed command, skipping offset more characters."""
        self._write_command(cmd + val)
        answer = self.port.read()
        debug(f"Nanotec SMCI {cmd}{val}: {answer}")
        index = answer.find(cmd)
        return answer[index + len(cmd) + offset :]

    # --- Commands ---

    @command(returns=("ready", "at_zero_position", "position_error"), reads="state")
    def get_status(self) -> tuple[bool, bool, bool]:
        """Return whether the controller is ready, the zero position is reached and a position error occurred.

        Bit 3 of the status byte is set if the controller was started via input 1 and became ready again before the
        input was reset. Bits 4 and 6 are always 0, bits 5 and 7 always 1.
        """
        bit_string = f"{int(self._query('$')):08b}"[::-1]
        return bit_string[0] == "1", bit_string[1] == "1", bit_string[2] == "1"

    @command
    def set_automatic_status(self, automatic_status: int = 1) -> None:
        """Set whether the status is sent automatically after the end of a move: 0 no, 1 yes."""
        self._query("J", str(int(automatic_status)))

    @command(returns=("firmware",), reads="state")
    def get_firmware(self) -> str:
        """Return the firmware version."""
        return self._query("v", offset=1)  # +1 to remove space after command v

    @command
    def set_position_mode(self, position_mode: int) -> None:
        """Set the position mode.

        1: relative; the move position 's' is relative to the current position, the direction is set with 'd'.
        2: absolute; the move position 's' is the target position relative to the reference position.
        3: internal reference move; the motor runs with the minimum frequency in the set direction until it reaches
           the index of the encoder. Only for motors with encoder.
        4: external reference move; the motor runs with the maximum frequency in the set direction until it reaches
           the end switch, then it moves free depending on the end switch behaviour 'l'.
        5: speed mode, not supported.
        """
        position_mode = int(position_mode)
        if position_mode == SPEED_MODE:
            msg = "Nanotec SMCI: engine speed mode (p=5) is not supported, yet."
            raise ValueError(msg)
        if position_mode < 0 or position_mode > EXTERNAL_REFERENCE_MODE:
            msg = "Nanotec SMCI: position mode index out of range."
            raise ValueError(msg)
        self._query("p", str(position_mode))

    @command(returns=("position_mode",), reads="setpoint")
    def get_position_mode(self) -> int:
        """Return the position mode, see set_position_mode."""
        return int(self._query("Zp"))

    @command
    def set_minimum_frequency(self, minimum_frequency: float) -> None:
        """Set the minimum frequency in Hz."""
        self._query("u", str(int(minimum_frequency)))

    @command(returns=("minimum_frequency",), reads="setpoint")
    def get_minimum_frequency(self) -> int:
        """Return the minimum frequency in Hz."""
        return int(self._query("Zu"))

    @command
    def set_maximum_frequency(self, maximum_frequency: float) -> None:
        """Set the maximum frequency in Hz."""
        self._query("o", str(int(maximum_frequency)))

    @command(returns=("maximum_frequency",), reads="setpoint")
    def get_maximum_frequency(self) -> int:
        """Return the maximum frequency in Hz."""
        return int(self._query("Zo"))

    @command
    def set_move_position(self, move_position: int) -> None:
        """Set the move position in steps, absolute or relative depending on the position mode, used by start_motor."""
        self._query("s", str(int(move_position)))

    @command(returns=("move_position",), reads="setpoint")
    def get_move_position(self) -> int:
        """Return the move position in steps that is used when the motor is started."""
        return int(self._query("Zs"))

    @command
    def set_direction(self, direction: int) -> None:
        """Set the rotation direction for relative mode: 0 left, 1 right."""
        self._query("d", str(int(direction)))

    @command(kind="run")
    def set_direction_left(self) -> None:
        """Set the rotation direction for relative mode to left."""
        self._query("d", "0")

    @command(kind="run")
    def set_direction_right(self) -> None:
        """Set the rotation direction for relative mode to right."""
        self._query("d", "1")

    @command(returns=("direction",), reads="setpoint")
    def get_direction(self) -> int:
        """Return the rotation direction for relative mode: 0 left, 1 right."""
        return int(self._query("Zd"))

    @command(kind="run")
    def start_motor(self) -> None:
        """Start the move with the current parameters."""
        self._query("A")

    @command
    def stop_motor(self, stop_mode: int = 0) -> None:
        """Stop the move: 0 quick stop, 1 stop with deceleration."""
        self._query("S", str(int(stop_mode)))

    @command(kind="run")
    def stop_motor_quick(self) -> None:
        """Stop the motor quickly."""
        self._query("S", "0")

    @command(kind="run")
    def stop_motor_decel(self) -> None:
        """Stop the motor with a deceleration phase."""
        self._query("S", "1")

    @command
    def set_ramp_mode(self, ramp_mode: int) -> None:
        """Set the ramp mode: 0 trapezoid, 1 sine, 2 jerk-free."""
        self._query(":ramp_mode=", str(int(ramp_mode)))

    @command(returns=("ramp_mode",), reads="setpoint")
    def get_ramp_mode(self) -> int:
        """Return the ramp mode: 0 trapezoid, 1 sine, 2 jerk-free."""
        return int(self._query(":ramp_mode"))

    @command
    def set_position(self, position: int) -> None:
        """Set the internal position counter in steps; this does not move the motor."""
        self._query("D", str(int(position)))

    @command(returns=("position",), reads="measurement")
    def get_position(self) -> int:
        """Return the position of the internal position counter in steps; it is zeroed after a reference move."""
        return int(self._query("C"))

    @command(returns=("referenced",), reads="state")
    def is_motor_referenced(self) -> bool:
        """Return whether the motor already did a reference move."""
        return self._query(":is_referenced") == "1"

    @command(returns=("parameter_configuration",), reads="state")
    def get_parameter_configuration(self) -> str:
        """Return the parameter configuration."""
        return self._query("Z|")

    @command(returns=("last_error",), reads="state")
    def get_last_error(self) -> str:
        """Return the last error, read with the index of the last error."""
        error_index = self._query("E")
        return self._query("Z", error_index + "E")
