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

# Contribution: We like to thank GRIP Molecular Technologies, Inc/John Myers-Bangsund, Ph.D. for providing the initial
# version of this driver.

# SweepMe! driver
# * Module: Switch
# * Instrument: Keithley 7174A, 7071 and 7072 switch matrix through a Keithley 4200-SCS (KXCI)

"""SweepMe! driver for Keithley switch matrices controlled through the KXCI interface of a 4200-SCS."""

from __future__ import annotations

from typing import Any

from pysweepme.commands import CommandError, command
from pysweepme.EmptyDeviceClass import EmptyDevice


class Device(EmptyDevice):
    """Driver for a Keithley 7174A, 7071 or 7072 switch matrix through the Keithley 4200-SCS (KXCI).

    In a run, the driver only passes the sweep value on; the communication commands control the matrix.
    """

    def __init__(self) -> None:
        """Set up device parameters."""
        super().__init__()

        self.shortname = "7x7x"

        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP"]
        self.port_properties = {
            "timeout": 10,
        }

        self.variables = ["Channels"]
        self.units = ["#"]
        self.plottype = [True]
        self.savetype = [True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.device: str = ""
        self.sweepmode: str = "Channels"
        self.switch_settling_time_s: float = 0.02

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": ["Channels"],
            "Switch settling time in ms": 20,  # 4 ms switching time for the 3730 latching electromechanical relays
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.device = parameters.get("Device", "")
        self.sweepmode = parameters.get("SweepMode", "Channels")

    def configure(self) -> None:
        """Convert the switch settling time."""
        settling_time = self.gui_parameters.get("Switch settling time in ms", 20)
        try:
            self.switch_settling_time_s = float(settling_time) / 1000
        except (ValueError, TypeError) as e:
            msg = f"Switch settling time must be a number in ms, not '{settling_time}'."
            raise ValueError(msg) from e

    def apply(self) -> None:
        """Take the new sweep value; the matrix is not switched in a run yet."""
        self.value = str(self.value)

    def call(self) -> str:
        """Return the sweep value."""
        return str(self.value)

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def set_userlib_mode(self) -> None:
        """Set the KXCI to the user library (usrlib) mode, before any other command; undo with set_normal_mode."""
        self.port.write("UL")

    @command
    def set_normal_mode(self) -> None:
        """Set the KXCI back to its standard mode."""
        self.port.write("US")  # "DE" also works.

    @command
    def open_all(self) -> None:
        """Open all connections of the switch matrix (needs the user library mode)."""
        self.port.write("EX matrixulib ConnectPins(OpenAll, 1)")  # p. 1155/1510

    @command
    def connect_pin(self, dut_pin: int, instrument_id: str) -> None:
        """Connect a pin of the device under test to an instrument (needs the user library mode).

        The switch matrix answers 0 if the connection was made; any other answer raises a CommandError.
        """
        answer = self.port.query(f"EX matrixulib ConnectPins({dut_pin}, {instrument_id})")
        if answer.strip() != "0":
            msg = f"Connecting DUT pin {dut_pin} to instrument {instrument_id} failed, the matrix answered '{answer}'."
            raise CommandError(msg, code=answer.strip())
