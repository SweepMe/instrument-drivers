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
# * Instrument: OWIS PS10-32

"""SweepMe! driver for the OWIS PS10-32 single-axis positioning controller, also as a slave on its CAN bus."""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

from pysweepme import EmptyDevice, debug
from pysweepme.commands import Range, Unit, command

Steps = Annotated[int, Unit("steps")]
# TERM: 0 = short answers, 1 = answers with plain text, 2 = plain text and "OK" after each command without answer
TerminalMode = Literal[0, 1, 2]
# COMEND: 0 = CR, 1 = CR+LF, 2 = LF
CommandEnd = Literal[0, 1, 2]
# REF: the reference modes 0 to 7 of the user manual; 2 = approach the reference switch, search the next index impulse
ReferenceMode = Annotated[int, Range(0, 7)]
# a bit mask of switches, one character "0" or "1" per bit, e.g. "1111"
SwitchMask = str

# the answers of ASTAT that end the wait in reach(): motor off, ready, motor off at a hardware limit switch
AXIS_STATES_AT_REST = ("O", "R", "L")


class Device(EmptyDevice):
    """Driver for the OWIS PS10-32: moves its axis to the sweep value and returns the position in steps."""

    def __init__(self) -> None:
        """Define the returned variable and the port."""
        super().__init__()

        self.shortname = "OWIS PS10-32"

        self.variables = ["Position"]
        self.units = ["steps"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "EOL": "\r",
            "timeout": 3,
            "baudrate": 9600,
            "delay": 0.04,  # the PS10-32 needs about 40 ms to process a command
        }

        self.time_max_moving: float = 200.0  # in s

        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "Position"
        self.slave_id: str = ""
        self.offset: int = 0
        self.home_position: bool = True
        self.limit_min: int = 0
        self.limit_max: int = 1950000
        self.home_found: bool = False
        self.current_position: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["Position"],
            "Mode": ["Translation", "Rotation"],
            "Motor type": ["1 - Step motor"],
            "Controller": ["Master"] + [f"Slave{slave:02d}" for slave in range(100)],
            "Home @ start": True,
            "Limit, min": 0,
            "Limit, max": 1950000,
            "offset": 0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections; connect, initialize and configure convert them."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", "Position")

    def connect(self) -> None:
        """Set the answer format and find the CAN-bus address of the controller."""
        controller = str(self.gui_parameters.get("Controller", "Master"))
        if controller != "Master" and not (controller.startswith("Slave") and controller[-2:].isdigit()):
            msg = f"The controller must be 'Master' or one of 'Slave00' to 'Slave99', not '{controller}'."
            raise ValueError(msg)

        self.slave_id = ""
        # answers with plain text, commands end with CR
        self.set_terminal_mode(1)
        self.set_command_end(0)

        if controller == "Master":
            self.slave_id = self.get_slave_id()
        else:
            self.slave_id = controller[-2:]

    def initialize(self) -> None:
        """Set up the switches and initialize the axis, with the motor off."""
        # configure() moves to the home position only once per run
        self.home_found = False

        motor_type = str(self.gui_parameters.get("Motor type", "1 - Step motor"))[:1]
        if not motor_type.isdigit():
            msg = "The motor type must start with its number, e.g. '1 - Step motor'."
            raise ValueError(msg)

        debug(f"OWIS PS10-32 version: {self.get_identification()}")
        self.set_motor_type(int(motor_type))
        self.set_reference_switch_mask("0001")
        self.set_reference_switch_polarity("1111")
        self.set_limit_switch_mask("1111")
        self.set_limit_switch_polarity("1111")
        self.set_absolute_mode()

        # the parameters could be saved to the EEPROM with SAVEPARA, but they are sent again at every run anyway
        self.initialize_axis()
        # moves back if the axis went into a hardware limit switch before
        self.release_limit_switch()
        self.set_motor(False)

    def deinitialize(self) -> None:
        """Switch the motor off."""
        self.set_motor(False)

    def configure(self) -> None:
        """Convert and check the GUI values, set the position limits and start the reference run if wanted."""
        try:
            self.offset = int(float(self.gui_parameters.get("offset", 0)))
            self.limit_min = int(float(self.gui_parameters.get("Limit, min", 0)))
            self.limit_max = int(float(self.gui_parameters.get("Limit, max", 1950000)))
        except ValueError:
            msg = "The offset and the limits must be numbers of steps."
            raise ValueError(msg) from None
        if self.limit_min > self.limit_max:
            msg = f"Limit, min ({self.limit_min} steps) must not be larger than Limit, max ({self.limit_max} steps)."
            raise ValueError(msg)
        self.home_position = bool(self.gui_parameters.get("Home @ start", True))

        # position limit monitoring on for the lower and the upper limit
        self.set_position_limit_mask("11")
        self.set_position_limit_min(self.limit_min)
        self.set_position_limit_max(self.limit_max)

        if self.home_position and not self.home_found:
            self.set_motor(True)
            self.start_reference_run(2)

    def poweron(self) -> None:
        """Wait for the reference run and set the position counter to 0 there."""
        if self.home_position and not self.home_found:
            self.reach()
            self.set_motor(False)
            self.set_position_counter(0)
            self.home_found = True

    def apply(self) -> None:
        """Move to the sweep value minus the offset; a target outside the limits moves to the nearest limit."""
        target_position = int(float(self.value)) - self.offset
        if not self.limit_min <= target_position <= self.limit_max:
            limit = self.limit_min if target_position < self.limit_min else self.limit_max
            debug(
                f"Target position {target_position} steps is outside the limits {self.limit_min} to "
                f"{self.limit_max} steps; moving to {limit}.",
            )
            target_position = limit

        self.set_motor(True)
        self.set_target_position(target_position)
        self.start_motion()

    def reach(self) -> None:
        """Wait until the axis is at rest, at most time_max_moving, then switch the motor off."""
        time_start = time.perf_counter()
        while True:
            status = self.get_axis_status()
            if status in AXIS_STATES_AT_REST:
                break
            if self.is_run_stopped():
                self.stop()
                break
            if time.perf_counter() - time_start > self.time_max_moving:
                debug(f"OWIS PS10-32: the axis did not come to rest within {self.time_max_moving} s and is stopped.")
                self.stop()
                break
        self.set_motor(False)

    def measure(self) -> None:
        """Read the position."""
        self.current_position = self.get_position()

    def call(self) -> float:
        """Return the position in steps."""
        return self.current_position

    # ----------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def set_terminal_mode(self, terminal_mode: TerminalMode) -> None:
        """Set the answer format: 0 short, 1 with plain text, 2 with plain text and "OK" after each command (TERM)."""
        self._write(f"TERM={terminal_mode}", check_message=False)

    @command
    def set_command_end(self, command_end: CommandEnd) -> None:
        """Set the end of commands and answers: 0 = CR, 1 = CR+LF, 2 = LF (COMEND)."""
        self._write(f"COMEND={command_end}", check_message=False)

    @command(returns=("slave_id",), reads="state")
    def get_slave_id(self) -> str:
        """Return the CAN-bus address of the controller connected to the PC (?SLAVEID)."""
        return self._query("SLAVEID")

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the firmware version of the controller (?VERSION)."""
        return self._query("VERSION")

    @command
    def set_motor_type(self, motor_type: int) -> None:
        """Set the motor type of the axis: 0 = DC brush, 1 = step motor (MOTYPE1)."""
        self._write(f"MOTYPE1={motor_type}")

    @command
    def set_reference_switch_mask(self, reference_switch_mask: SwitchMask) -> None:
        """Set which switch is the reference switch, bits <MAXSTOP, MAXDEC, MINDEC, MINSTOP>, e.g. "0001" (RMK1)."""
        self._write(f"RMK1={reference_switch_mask}")

    @command
    def set_reference_switch_polarity(self, reference_switch_polarity: SwitchMask) -> None:
        """Set the active level of the reference switch, bits <MAXSTOP, MAXDEC, MINDEC, MINSTOP> (RPL1)."""
        self._write(f"RPL1={reference_switch_polarity}")

    @command
    def set_limit_switch_mask(self, limit_switch_mask: SwitchMask) -> None:
        """Set which limit and brake switches are used, bits <MAXSTOP, MAXDEC, MINDEC, MINSTOP> (SMK1)."""
        self._write(f"SMK1={limit_switch_mask}")

    @command
    def set_limit_switch_polarity(self, limit_switch_polarity: SwitchMask) -> None:
        """Set the active level of the limit and brake switches, bits <MAXSTOP, MAXDEC, MINDEC, MINSTOP> (SPL1)."""
        self._write(f"SPL1={limit_switch_polarity}")

    @command
    def set_absolute_mode(self) -> None:
        """Interpret target positions as absolute positions (ABSOL1)."""
        self._write("ABSOL1")

    @command
    def initialize_axis(self) -> None:
        """Initialize the axis: power the motor and activate the position control loop (INIT1)."""
        self._write("INIT1")

    @command
    def release_limit_switch(self) -> None:
        """Move the axis out of a hardware limit switch it ran into (EFREE1)."""
        self._write("EFREE1")

    @command
    def set_motor(self, motor: bool) -> None:
        """Switch the motor power on (MON1) or off (MOFF1)."""
        self._write("MON1" if motor else "MOFF1")

    @command
    def set_position_limit_mask(self, position_limit_mask: SwitchMask) -> None:
        """Set the monitoring of the position limits, bits <MAXDEC, MINDEC>, e.g. "11" for both (LMK1)."""
        self._write(f"LMK1={position_limit_mask}")

    @command
    def set_position_limit_min(self, position_limit_min: Steps) -> None:
        """Set the lower position limit (SLMIN1)."""
        self._write(f"SLMIN1={position_limit_min}")

    @command
    def set_position_limit_max(self, position_limit_max: Steps) -> None:
        """Set the upper position limit (SLMAX1)."""
        self._write(f"SLMAX1={position_limit_max}")

    @command(kind="run")
    def start_reference_run(self, reference_mode: ReferenceMode) -> None:
        """Start the reference run in the given mode, e.g. 2: to the reference switch and the next index (REF1)."""
        self._write(f"REF1={reference_mode}")

    @command
    def set_position_counter(self, position: Steps) -> None:
        """Set the position counter of the axis to a value without moving (CNT1)."""
        self._write(f"CNT1={position}")

    @command
    def set_target_position(self, target_position: Steps) -> None:
        """Set the target position of the next move (PSET1)."""
        self._write(f"PSET1={target_position}")

    @command
    def start_motion(self) -> None:
        """Move the axis to the target position in a trapezoidal profile (PGO1)."""
        self._write("PGO1")

    @command
    def stop(self) -> None:
        """Stop the axis (STOP1)."""
        self._write("STOP1")

    @command(returns=("axis_status",), reads="state")
    def get_axis_status(self) -> str:
        """Return the state of the axis, e.g. R = ready, T = moving, P = reference run, O = motor off (?ASTAT1)."""
        return self._query("ASTAT1")

    @command(returns=("position",))
    def get_position(self) -> Steps:
        """Return the position counter of the axis (?CNT1)."""
        return int(self._query("CNT1"))

    # ----------------------------------------------------------------------------------------------------------------
    # Helpers

    def _address(self) -> str:
        """Return the CAN-bus address to put in front of a command, or "" for the controller at the PC."""
        return str(self.slave_id).zfill(2) if self.slave_id != "" else ""

    def _query(self, query: str) -> str:
        """Send a query ("?" in front) to the addressed controller and return its answer."""
        return self.port.query(f"{self._address()}?{query}")

    def _write(self, message: str, *, check_message: bool = True) -> None:
        """Send a command to the addressed controller and log the message buffer when it reports an error."""
        self.port.write(f"{self._address()}{message}")
        if not check_message:
            return
        try:
            answer = self._query("MSG")
        except Exception as e:  # a missing answer must not stop the command, as before
            debug(f"OWIS PS10-32: no answer to ?MSG after {message}: {e}")
            return
        if not answer.startswith("00"):
            debug(f"OWIS PS10-32: {message} -> {answer}")
