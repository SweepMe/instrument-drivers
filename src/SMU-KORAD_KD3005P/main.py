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
# * Module: SMU
# * Instrument: KORAD KD3005P

from __future__ import annotations

import time
from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import error

SWEEP_MODES = ["Voltage in V", "Current in A"]
# the answers have a fixed length and no terminator
ANSWER_LENGTH = 5
IDENTIFICATION_WAIT_S = 0.1


class Device(EmptyDevice):
    """Driver for the KORAD KD3005P power supply."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "KD3005P"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 0.2,
            "EOL": "",
            "baudrate": 9600,
            "delay": 0.05,
            "Exception": False,
        }

        self.commands = {
            "Voltage [V]": "VSET",  # remains for compatibility reasons
            "Current [A]": "ISET",  # remains for compatibility reasons
            "Voltage in V": "VSET",
            "Current in A": "ISET",
        }

        self.source: str = "Voltage in V"
        self.protection: Any = 0.1
        self.v: float = float("nan")
        self.i: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "RouteOut": ["Front"],
            "Compliance": 0.1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode and compliance."""
        self.source = str(parameters.get("SweepMode", "Voltage in V"))
        self.protection = parameters.get("Compliance", 0.1)

    def initialize(self) -> None:
        """Check the sweep mode and read the identification."""
        if self.source not in self.commands:
            msg = f"SweepMode '{self.source}' is not supported. Use one of {SWEEP_MODES}."
            raise ValueError(msg)
        self.get_identification()

    def configure(self) -> None:
        """Set the compliance: the current limit when sourcing voltage, the voltage limit when sourcing current."""
        if self.source.startswith("Voltage"):
            self.set_current(float(self.protection))
        else:
            self.set_voltage(float(self.protection))

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the sweep value."""
        if self.commands[self.source] == "VSET":
            self.set_voltage(float(self.value))
        else:
            self.set_current(float(self.value))

    def measure(self) -> None:
        """Read current and voltage."""
        self.i = self.get_current()
        self.v = self.get_voltage()

    def call(self) -> list[float]:
        """Return voltage and current."""
        return [self.v, self.i]

    def _query_float(self, query: str) -> float:
        """Send a query and return the number of its answer; it is retried once, then NaN is returned."""
        for _ in range(2):
            self.port.write(query)
            answer = self.port.read(ANSWER_LENGTH)
            try:
                return float(answer)
            except ValueError:
                error()
        return float("nan")

    # --- Commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification."""
        self.port.write("*IDN?")
        time.sleep(IDENTIFICATION_WAIT_S)
        # When using Virtual COM port, a \x00 character is at the end of the message that cannot be printed
        return self.port.read(self.port.in_waiting()).replace("\x00", "")

    @command
    def set_voltage(self, voltage: float) -> None:
        """Set the voltage in V; when sourcing current, this is the voltage limit."""
        self.port.write(f"VSET1:{float(voltage):1.2f}")

    @command
    def set_current(self, current: float) -> None:
        """Set the current in A; when sourcing voltage, this is the current limit."""
        self.port.write(f"ISET1:{float(current):1.2f}")

    @command(returns=("voltage_limit",), reads="setpoint")
    def get_voltage_limit(self) -> float:
        """Return the set voltage in V."""
        self.port.write("VSET1?")
        return float(self.port.read(ANSWER_LENGTH))

    @command(returns=("current_limit",), reads="setpoint")
    def get_current_limit(self) -> float:
        """Return the set current in A."""
        self.port.write("ISET1?")
        return float(self.port.read(ANSWER_LENGTH + 1)[:-1])

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output on (True or 1) or off (False or 0)."""
        if output not in [0, 1]:  # True and False compare equal to 1 and 0
            msg = "Argument 'output' must be 0 (off) or 1 (on)."
            raise ValueError(msg)
        self.port.write(f"OUT{int(output)}")

    @command(returns=("voltage",), reads="measurement")
    def get_voltage(self) -> float:
        """Return the measured voltage in V, or NaN if the answer is no number twice."""
        return self._query_float("VOUT1?")

    @command(returns=("current",), reads="measurement")
    def get_current(self) -> float:
        """Return the measured current in A, or NaN if the answer is no number twice."""
        return self._query_float("IOUT1?")
