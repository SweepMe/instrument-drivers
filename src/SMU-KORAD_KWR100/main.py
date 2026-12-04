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
# * Instrument: KORAD KWR100

from __future__ import annotations

from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

SWEEP_MODES = ["Voltage in V", "Current in A"]
# device address of a power supply on a bus; "None" for a single power supply
ADDRESSES = ["None"] + [str(address) for address in range(1, 100)]


class Device(EmptyDevice):
    """Driver for the KORAD KWR100 series power supplies."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "KWR100"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 2,
            "EOL": "\n",
            "baudrate": 115200,
        }

        self.channel: str = ""
        self.i: float = float("nan")
        self.v: float = float("nan")
        self.source: str = "Voltage in V"
        self.protection: Any = 0.1

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "Channel": ADDRESSES,
            "RouteOut": ["Front"],
            "Compliance": 0.1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode, compliance and the device address."""
        self.source = str(parameters.get("SweepMode", "Voltage in V"))
        self.protection = parameters.get("Compliance", 0.1)
        self._set_channel(parameters.get("Channel", "None"))

    def initialize(self) -> None:
        """Check that a KWR series power supply is connected."""
        identifier = self.get_identification()
        if "KWR" not in identifier:
            msg = "No KWR series power supply connected. Please check COM port."
            raise ConnectionError(msg)

    def configure(self) -> None:
        """Set the compliance: the current limit when sourcing voltage, the voltage limit when sourcing current."""
        if self.source.startswith("Voltage"):
            self.set_current(float(self.protection))
        if self.source.startswith("Current"):
            self.set_voltage(float(self.protection))

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the sweep value."""
        if self.source.startswith("Voltage"):
            self.set_voltage(float(self.value))
        if self.source.startswith("Current"):
            self.set_current(float(self.value))

    def measure(self) -> None:
        """Read current and voltage."""
        self.i = self.get_current()
        self.v = self.get_voltage()

    def call(self) -> list[float]:
        """Return voltage and current."""
        return [self.v, self.i]

    def _set_channel(self, channel: Any) -> None:  # noqa: ANN401
        """Set the device address that is added to every command; 'None' or None for a single power supply."""
        self.channel = "" if channel in ("None", None) else str(channel)

    # --- Commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification."""
        self.port.write(f"*IDN{self.channel}?")
        return self.port.read()

    @command(returns=("status",), reads="state")
    def get_status(self) -> str:
        """Return the status."""
        self.port.write(f"STATUS{self.channel}?")
        return self.port.read()

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output on or off."""
        self.port.write(f"OUT{self.channel}:{int(output)}")

    @command
    def set_voltage(self, voltage: float) -> None:
        """Set the voltage in V; when sourcing current, this is the voltage limit."""
        self.port.write(f"VSET{self.channel}:{float(voltage):1.2f}")

    @command(returns=("voltage_set",), reads="setpoint")
    def get_voltage_set(self) -> float:
        """Return the set voltage in V."""
        self.port.write(f"VSET{self.channel}?")
        return float(self.port.read())

    @command(returns=("voltage",), reads="measurement")
    def get_voltage(self) -> float:
        """Return the measured voltage in V."""
        self.port.write(f"VOUT{self.channel}?")
        return float(self.port.read())

    @command
    def set_current(self, current: float) -> None:
        """Set the current in A; when sourcing voltage, this is the current limit."""
        self.port.write(f"ISET{self.channel}:{float(current):1.3f}")

    @command(returns=("current_set",), reads="setpoint")
    def get_current_set(self) -> float:
        """Return the set current in A."""
        self.port.write(f"ISET{self.channel}?")
        return float(self.port.read())

    @command(returns=("current",), reads="measurement")
    def get_current(self) -> float:
        """Return the measured current in A."""
        self.port.write(f"IOUT{self.channel}?")
        return float(self.port.read())

    @command
    def set_overcurrent_protection(self, overcurrent_protection: float) -> None:
        """Set the overcurrent protection in A."""
        self.port.write(f"OCP{self.channel}:{float(overcurrent_protection):1.3f}")

    @command(returns=("overcurrent_protection",), reads="setpoint")
    def get_overcurrent_protection(self) -> float:
        """Return the overcurrent protection in A."""
        self.port.write(f"OCP{self.channel}?")
        return float(self.port.read())

    @command
    def set_overvoltage_protection(self, overvoltage_protection: float) -> None:
        """Set the overvoltage protection in V."""
        self.port.write(f"OVP{self.channel}:{float(overvoltage_protection):1.3f}")

    @command(returns=("overvoltage_protection",), reads="setpoint")
    def get_overvoltage_protection(self) -> float:
        """Return the overvoltage protection in V."""
        self.port.write(f"OVP{self.channel}?")
        return float(self.port.read())

    @command
    def set_overcurrent_protection_state(self, overcurrent_protection_on: bool) -> None:
        """Switch the overcurrent protection on or off."""
        self.port.write(f"OCP{self.channel}:{'ON' if overcurrent_protection_on else 'OFF'}")

    @command
    def set_overvoltage_protection_state(self, overvoltage_protection_on: bool) -> None:
        """Switch the overvoltage protection on or off; sends OCV as before, which might have to be OVP."""
        self.port.write(f"OCV{self.channel}:{'ON' if overvoltage_protection_on else 'OFF'}")
