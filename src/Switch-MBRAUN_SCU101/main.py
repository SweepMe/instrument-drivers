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

# SweepMe! driver
# * Module: Switch
# * Instrument: MBRAUN SCU 101

"""SweepMe! Switch driver for the MBRAUN Shutter Control Unit SCU 101 (Modbus RTU)."""

from __future__ import annotations

import time
from typing import Annotated, Any, ClassVar, Literal

import minimalmodbus
from pysweepme.commands import Range, Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Shutter = Annotated[int, Selector(), Range(1, 2)]
ShutterCommand = Literal[1, 2]
"""Shutter command of the control register: 1 opens, 2 closes."""

COMMAND_OPEN = 0x0001
COMMAND_CLOSE = 0x0002

# GUI label of the shutter number -> shutter of the SCU 101
SHUTTER_NUMBERS: dict[str, int] = {"1": 1, "2": 2}

# GUI label of the state at start and at end -> shutter command, None keeps the state as it is
STATES: dict[str, int | None] = {"As is": None, "Open": COMMAND_OPEN, "Closed": COMMAND_CLOSE}

MAX_ADDRESS = 247
"""Highest Modbus address of a slave."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the MBRAUN Shutter Control Unit SCU 101, which opens and closes up to two shutters."""

    actions: ClassVar[list[str]] = ["close_shutter", "open_shutter"]

    def __init__(self) -> None:
        """Define the returned variables and the driver parameters."""
        super().__init__()

        self.shortname = "SCU101"  # short name will be shown in the sequencer
        self.variables = ["State", "Open"]
        self.units = ["", ""]
        self.plottype = [False, True]
        self.savetype = [True, True]

        self.port_types = ["COM"]

        # Device parameters
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.address: int = 1
        self.modbus: minimalmodbus.Instrument | None = None
        self.instance_key = None

        # Device states
        self.sweepmode: str = "State"
        self.shutter_number: int = 1
        self.shutter_state: int = 0
        self.target_shutter_state: int = COMMAND_OPEN
        self.shutter_state_dict = {
            0: "Unknown",
            1: "Open",
            2: "Closed",
            3: "Moving",
            4: "Not connected",
            5: "Blocked",
        }

        self.start_state: int | None = None
        self.end_state: int | None = None
        self.timeout_seconds = 10

        # communication commands
        self.command_open = COMMAND_OPEN
        self.command_close = COMMAND_CLOSE

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": ["State", "None"],
            "Modbus address": "1",
            "Shutter number": list(SHUTTER_NUMBERS),
            "State at start": list(STATES),
            "State at end": list(STATES),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the parameters set by the user in the GUI."""
        self.gui_parameters = parameters
        self.sweepmode = parameters.get("SweepMode", "State")
        self.port_string = parameters.get("Port", "")

    """ here, semantic standard functions start that are called by SweepMe! during a measurement """

    def connect(self) -> None:
        """Check the Modbus address and open the connection to the device."""
        address = self.gui_parameters.get("Modbus address", "1")
        try:
            self.address = int(address)
        except (ValueError, TypeError) as e:
            msg = f"The Modbus address must be a whole number between 1 and {MAX_ADDRESS}, not '{address}'."
            raise ValueError(msg) from e
        if self.address < 1 or self.address > MAX_ADDRESS:
            msg = f"The Modbus address must be between 1 and {MAX_ADDRESS}, not {self.address}."
            raise ValueError(msg)

        self.modbus = minimalmodbus.Instrument(
            self.port_string,
            self.address,
            close_port_after_each_call=False,
            debug=False,
        )

        self.modbus.serial.timeout = 1
        self.modbus.serial.baudrate = 19200
        self.modbus.serial.parity = "E"

    def disconnect(self) -> None:
        """Disconnect from the device."""
        if self.modbus is not None:
            self.modbus.serial.close()

    def configure(self) -> None:
        """Convert the GUI parameters and set the state at start."""
        self.shutter_number = lookup(
            SHUTTER_NUMBERS,
            "Shutter number",
            str(self.gui_parameters.get("Shutter number", "1")),
        )
        self.start_state = lookup(STATES, "State at start", str(self.gui_parameters.get("State at start", "As is")))
        self.end_state = lookup(STATES, "State at end", str(self.gui_parameters.get("State at end", "As is")))

        self.update_and_check_shutter_state()

        if self.start_state is not None:
            self.target_shutter_state = self.start_state
            if self.shutter_state != self.target_shutter_state:
                self.set_shutter_state(self.shutter_number, self.target_shutter_state)
                self.await_shutter_movement_completion()

    def unconfigure(self) -> None:
        """Set the state at end."""
        if self.modbus is None:
            return  # the connection failed, there is nothing to restore

        self.update_and_check_shutter_state()

        if self.end_state is not None:
            self.target_shutter_state = self.end_state
            if self.shutter_state != self.target_shutter_state:
                self.set_shutter_state(self.shutter_number, self.target_shutter_state)
                self.await_shutter_movement_completion()

    def apply(self) -> None:
        """Send the shutter command of the sweep value."""
        if self.sweepmode == "State":
            target_shutter_state = self.handle_set_state_input(self.value)
            self.set_shutter_state(self.shutter_number, target_shutter_state)

    def reach(self) -> None:
        """Wait for the shutter to reach the new position."""
        if self.sweepmode == "State":
            self.await_shutter_movement_completion()

    def measure(self) -> None:
        """Measure the current state of the shutter."""
        self.update_and_check_shutter_state()

    def call(self) -> tuple[str, bool]:
        """Return the state of the shutter as text and whether it is open."""
        return self.shutter_state_dict[self.shutter_state], self.shutter_state == 1

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("shutter_state",), reads="state")
    def get_shutter_state(self, shutter: Shutter) -> int:
        """Read the state code of the shutter: 0 unknown, 1 open, 2 closed, 3 moving, 4 not connected, 5 blocked."""
        register_address = 0x0000 if shutter == 1 else 0x0020
        mask = 0x000F

        response = self._get_connection().read_register(register_address, 0, functioncode=4)
        return response & mask

    @command(composite=True)
    def set_shutter_state(self, shutter: Shutter, target_shutter_state: ShutterCommand) -> None:
        """Send the shutter command 1 (open) or 2 (close) and execute it, without waiting for the movement."""
        register_address = 0x0001 if shutter == 1 else 0x0021
        shutter_set_mask = 0x0003
        execute_flag_mask = 0x0004

        self.target_shutter_state = target_shutter_state

        # Create a mask to keep the current register values and only change bytes according the commands mask
        current_value = self.read_register(register_address, shutter_set_mask)
        value_to_write = (current_value & ~(shutter_set_mask | execute_flag_mask)) | (
            target_shutter_state & shutter_set_mask
        )
        self.write_register(register_address, value_to_write)

        # Execute the new shutter position - needs to be done in a separate write_register call
        value_to_write |= execute_flag_mask
        self.write_register(register_address, value_to_write)

    @command(returns=("register_value",), reads="state")
    def read_register(self, address: int, mask: int) -> int:
        """Read an input register (Modbus function code 4) and return its value combined with mask by bitwise AND."""
        response = self._get_connection().read_register(address, 0, functioncode=4)
        return response & mask

    @command(kind="run")
    def write_register(self, address: int, register_value: int) -> None:
        """Write a holding register (Modbus function code 6)."""
        self._get_connection().write_register(address, register_value, functioncode=6)

    # --- Helpers ---

    def _get_connection(self) -> minimalmodbus.Instrument:
        """Return the Modbus connection, or raise if the device is not connected."""
        if self.modbus is None:
            msg = "The SCU 101 is not connected. Connect it before sending commands."
            raise RuntimeError(msg)
        return self.modbus

    def close_shutter(self) -> None:
        """Close the shutter selected in the GUI and wait until it is closed (an action)."""
        self.set_shutter_state(self.shutter_number, COMMAND_CLOSE)
        self.await_shutter_movement_completion()

    def open_shutter(self) -> None:
        """Open the shutter selected in the GUI and wait until it is open (an action)."""
        self.set_shutter_state(self.shutter_number, COMMAND_OPEN)
        self.await_shutter_movement_completion()

    def update_and_check_shutter_state(self) -> None:
        """Update the current state of the shutter and raise on a fault state."""
        self.shutter_state = self.get_shutter_state(self.shutter_number)
        self.check_for_fault_state()

    def handle_set_state_input(self, set_state_input: float | bool | str) -> int:
        """Return the shutter command for a sweep value: 1, True or 'open' open the shutter, anything else closes it."""
        if isinstance(set_state_input, (float, int)):  # bool is an int and handled here as well
            state_hex = COMMAND_OPEN if int(set_state_input) == 1 else COMMAND_CLOSE

        elif isinstance(set_state_input, str):
            state_hex = COMMAND_OPEN if set_state_input.lower() == "open" else COMMAND_CLOSE

        else:
            msg = (
                f"The sweep value {set_state_input!r} cannot be converted to a shutter state. Use a number "
                "(1 = open), a bool (True = open) or a text ('open')."
            )
            raise ValueError(msg)

        return state_hex

    def await_shutter_movement_completion(self) -> None:
        """Wait for the shutter to reach the target state."""
        start_time = time.time()
        wait_time = 0.1

        while self.shutter_state != self.target_shutter_state:
            self.update_and_check_shutter_state()

            elapsed_time = time.time() - start_time
            if elapsed_time > self.timeout_seconds:
                msg = f"The shutter did not reach the target state within {self.timeout_seconds} s."
                raise TimeoutError(msg)

            time.sleep(wait_time)

    def check_for_fault_state(self) -> None:
        """Raise if the current state reports a fault."""
        if self.shutter_state_dict[self.shutter_state] == "Not connected":
            msg = "Unable to move the shutter as the controller is unable to connect to it."
            raise RuntimeError(msg)

        if self.shutter_state_dict[self.shutter_state] == "Blocked":
            msg = "Unable to move the shutter as it is blocked."
            raise RuntimeError(msg)
