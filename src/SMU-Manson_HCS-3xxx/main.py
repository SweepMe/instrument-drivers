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
# * Module: SMU
# * Instrument: Manson HCS-3xxx

from __future__ import annotations

from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

SWEEP_MODES = ["Voltage in V", "Current in A"]
RETRY_ATTEMPTS = 5
# values are sent in units of 0.1 V or 0.1 A as three digits; the lowest voltage is 0.8 V
STEPS_PER_UNIT = 10
MINIMUM_VOLTAGE_STEPS = 8


def to_steps(value: float) -> int:
    """Return a voltage or current in units of 0.1 V or 0.1 A, rounded down."""
    return int(float(value) * STEPS_PER_UNIT)


class Device(EmptyDevice):
    """Driver for the Manson HCS-3xxx power supplies; a negative sweep value switches the output off."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "HCS-3xxx"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 2,
            "EOL": "\r",
            "baudrate": 9600,
            "Exception": False,
        }

        self.commands = {
            "Voltage [V]": "VOLT",  # remains for compatibility reasons
            "Current [A]": "CURR",  # remains for compatibility reasons
            "Voltage in V": "VOLT",
            "Current in A": "CURR",
        }

        self.retry_attempts = RETRY_ATTEMPTS
        self._is_output_on = False

        self.sweepmode: str = "Voltage in V"
        self.protection: Any = 100e-6

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "RouteOut": ["Front"],
            "Compliance": 100e-6,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode and compliance."""
        self.sweepmode = str(parameters.get("SweepMode", "Voltage in V"))
        self.protection = parameters.get("Compliance", 100e-6)

    def initialize(self) -> None:
        """Read the maximum values and the preset current limit."""
        self.get_maximum_values()
        self.get_current_limit_preset()

    def configure(self) -> None:
        """Set the lowest start value and the compliance as protection and limit."""
        if self.sweepmode.startswith("Voltage"):
            self.set_voltage(0.8)
            self.set_overcurrent_protection(float(self.protection))
            self.set_current(float(self.protection))

        elif self.sweepmode.startswith("Current"):
            self.set_current(0)
            self.set_overvoltage_protection(float(self.protection))
            self.set_voltage(float(self.protection))

    def unconfigure(self) -> None:
        """Set the lowest value again."""
        if self.sweepmode.startswith("Voltage"):
            self.set_voltage(0.8)

        elif self.sweepmode.startswith("Current"):
            self.set_current(0)

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output_on()

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output_off()

    def apply(self) -> None:
        """Set the sweep value; a negative value switches the output off, a value >= 0 switches it on again."""
        value = float(self.value)

        if value < 0 and self._is_output_on:
            self.set_output_off()
        else:
            self._set_value_with_retry(value)

        if value >= 0.0 and not self._is_output_on:
            self.set_output_on()

    def measure(self) -> None:
        """Request voltage and current if the output is on."""
        if self._is_output_on:
            self.request_data()

    def call(self) -> list[float]:
        """Return voltage and current, or NaN if the output is off."""
        if not self._is_output_on:
            return [float("nan"), float("nan")]
        voltage, current = self.read_data()
        return [voltage, current]

    # --- Internal helpers ---

    def _write_and_confirm(self, cmd: str) -> None:
        """Send a command and read the confirmation."""
        self.port.write(cmd)
        self.port.read()

    def _set_value_with_retry(self, value: float) -> None:
        """Set the value of the sweep mode; it is retried because the serial communication is rather unstable."""
        setter = self.set_voltage if self.sweepmode.startswith("Voltage") else self.set_current
        try:
            setter(value)
        except Exception:  # any failure of the serial communication is retried
            for _ in range(self.retry_attempts):
                try:
                    setter(value)
                    break
                except Exception:  # noqa: S112
                    continue

    # --- Commands ---

    @command(returns=("maximum_values",), reads="state")
    def get_maximum_values(self) -> str:
        """Return the maximum voltage and current of the power supply as answered."""
        self.port.write("GMAX")
        answer = self.port.read()
        self.port.read()  # confirmation
        return answer

    @command(returns=("current_limit_preset",), reads="state")
    def get_current_limit_preset(self) -> str:
        """Return the preset upper current limit as answered."""
        self.port.write("GOCP")
        answer = self.port.read()
        self.port.read()  # confirmation
        return answer

    @command
    def set_voltage(self, voltage: float) -> None:
        """Set the voltage in V, in steps of 0.1 V and at least 0.8 V; when sourcing current, this is the limit."""
        self._write_and_confirm(f"VOLT{max(to_steps(voltage), MINIMUM_VOLTAGE_STEPS):03d}")

    @command
    def set_current(self, current: float) -> None:
        """Set the current in A, in steps of 0.1 A; when sourcing voltage, this is the limit."""
        self._write_and_confirm(f"CURR{to_steps(current):03d}")

    @command
    def set_overvoltage_protection(self, overvoltage_protection: float) -> None:
        """Set the overvoltage protection in V, in steps of 0.1 V and at least 0.8 V."""
        self._write_and_confirm(f"SOVP{max(to_steps(overvoltage_protection), MINIMUM_VOLTAGE_STEPS):03d}")

    @command
    def set_overcurrent_protection(self, overcurrent_protection: float) -> None:
        """Set the overcurrent protection in A, in steps of 0.1 A."""
        self._write_and_confirm(f"SOCP{to_steps(overcurrent_protection):03d}")

    @command(kind="run")
    def set_output_on(self) -> None:
        """Switch the output on."""
        self._write_and_confirm("SOUT0")  # 0 switches the output on
        self._is_output_on = True

    @command(kind="run")
    def set_output_off(self) -> None:
        """Switch the output off."""
        self._write_and_confirm("SOUT1")  # 1 switches the output off
        self._is_output_on = False

    @command(kind="run")
    def request_data(self) -> None:
        """Request voltage, current and state; read them with read_data."""
        self.port.write("GETD")

    @command(returns=("voltage", "current"), reads="last")
    def read_data(self) -> tuple[float, float]:
        """Read voltage in V and current in A requested with request_data; the request is repeated on failure."""
        answer = ""
        try:
            answer = self.port.read()
        except Exception:  # the request sometimes does not succeed and is repeated
            for _ in range(self.retry_attempts):
                try:
                    self.port.write("GETD")
                    answer = self.port.read()
                    break
                except Exception:  # noqa: S112
                    continue
        self.port.read()  # confirmation
        return int(answer[0:4]) / 100.0, int(answer[4:8]) / 100.0
