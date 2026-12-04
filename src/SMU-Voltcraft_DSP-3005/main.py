# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2025-2026 SweepMe! GmbH (sweep-me.net)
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
#
# Contribution: We like to thank Tjorben Matthes for providing the initial version of this driver.
#
# SweepMe! driver
# * Module: SMU
# * Instrument: Voltcraft DSP 3005

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
VoltageStatement = Literal["VOLT", "VSET"]
CurrentStatement = Literal["CURR", "ISET"]

# SweepMode label -> header of the statement that sets the sweep value. The labels with brackets are kept for
# sequences saved with earlier versions, which sent VSET and ISET for them.
SET_VALUE_HEADERS: dict[str, str] = {
    "Voltage in V": "VOLT",
    "Current in A": "CURR",
    "Voltage [V]": "VSET",
    "Current [A]": "ISET",
}

DEFAULT_SWEEP_MODE = "Voltage in V"
DEFAULT_COMPLIANCE = 0.3


class Device(EmptyDevice):
    """Driver for the Voltcraft DSP 3005 power supply: sets voltage or current and measures both."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Voltcraft3005"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 0.5,
            "EOL": "\r\n",
            "baudrate": 115200,
        }

        self.source: str = DEFAULT_SWEEP_MODE
        self.compliance_text: Any = DEFAULT_COMPLIANCE
        self.protection: float = DEFAULT_COMPLIANCE
        self.voltage: float = 0.0
        self.current: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["Voltage in V", "Current in A"],
            "RouteOut": ["Front"],
            "Compliance": DEFAULT_COMPLIANCE,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the sweep mode and the compliance; configure converts them."""
        self.source = parameters.get("SweepMode", DEFAULT_SWEEP_MODE)
        self.compliance_text = parameters.get("Compliance", DEFAULT_COMPLIANCE)

    def initialize(self) -> None:
        """Reset the instrument."""
        self.reset()

    def configure(self) -> None:
        """Check the sweep mode and set the compliance: the current limit when sourcing voltage, and vice versa."""
        if self.source not in SET_VALUE_HEADERS:
            msg = f"Sweep mode '{self.source}' is not supported. Choose one of {', '.join(SET_VALUE_HEADERS)}."
            raise ValueError(msg)

        try:
            self.protection = float(self.compliance_text)
        except ValueError as e:
            msg = f"Compliance '{self.compliance_text}' is not a number."
            raise ValueError(msg) from e

        if self.source.startswith("Voltage"):
            self.set_current(self.protection)
        else:
            self.set_voltage(self.protection)

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the sweep value as voltage or current."""
        value = float(self.value)
        header = SET_VALUE_HEADERS[self.source]
        if header in ("VOLT", "VSET"):
            self.set_voltage(value, header)
        else:
            self.set_current(value, header)

    def measure(self) -> None:
        """Request voltage and current."""
        self.trigger_measurement()

    def read_result(self) -> None:
        """Read voltage and current requested in measure."""
        self.voltage, self.current = self.read_measurement()

    def call(self) -> list[float]:
        """Return voltage and current."""
        return [self.voltage, self.current]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument."""
        self.port.write("*IDN?")
        return self.port.read()

    @command
    def reset(self) -> None:
        """Reset the instrument to its default settings."""
        self.port.write("*RST")

    @command
    def set_voltage(self, voltage: Volts, voltage_statement: VoltageStatement = "VOLT") -> None:
        """Set the output voltage, sent with two decimals; when sourcing current it is the voltage limit.

        Args:
            voltage: The voltage in V.
            voltage_statement: VOLT, or VSET as earlier versions sent for the sweep mode 'Voltage [V]'.
        """
        self.port.write(f"{voltage_statement} {voltage:1.2f}")

    @command
    def set_current(self, current: Amperes, current_statement: CurrentStatement = "CURR") -> None:
        """Set the output current, sent with two decimals; when sourcing voltage it is the current limit.

        Args:
            current: The current in A.
            current_statement: CURR, or ISET as earlier versions sent for the sweep mode 'Current [A]'.
        """
        self.port.write(f"{current_statement} {current:1.2f}")

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output on or off."""
        self.port.write("OUTP ON" if output else "OUTP OFF")

    @command
    def trigger_measurement(self) -> None:
        """Request voltage and current; read_measurement reads the answer."""
        self.port.write("MEAS:ALL?")

    @command(returns=("voltage", "current"), reads="last")
    def read_measurement(self) -> tuple[Volts, Amperes]:
        """Return voltage in V and current in A requested by trigger_measurement."""
        voltage, current = self.port.read().split(",")
        return float(voltage), float(current)
