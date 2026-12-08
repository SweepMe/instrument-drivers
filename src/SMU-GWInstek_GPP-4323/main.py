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
# * Instrument: GWInstek GPP-4323

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

SWEEP_MODES = ["Voltage in V", "Current in A"]
CHANNELS = ["1", "2", "3", "4"]
Channel = Annotated[int, Selector(), Range(1, 4)]


class Device(EmptyDevice):
    """Driver for the GW Instek GPP-4323 four channel power supply."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "GPP-4323"
        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 0.01,
            "EOL": "\n",
            "baudrate": 115200,
        }

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.commands = {
            "Voltage in V": "VOLT",
            "Current in A": "CURR",
        }

        self.source: str = "Voltage in V"
        self.channel: str = "1"
        self.protection_string: str = "0.3"
        self.protection: float = 0.3
        self.v: float = float("nan")
        self.i: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "Channel": CHANNELS,
            "RouteOut": ["Front"],
            "Compliance": 0.3,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode, channel and compliance."""
        self.source = str(parameters.get("SweepMode", "Voltage in V"))
        self.channel = str(parameters.get("Channel", "1"))
        self.protection_string = str(parameters.get("Compliance", 0.3))

    def initialize(self) -> None:
        """Check the parameters and reset the power supply."""
        if self.source not in SWEEP_MODES:
            msg = f"SweepMode '{self.source}' is not supported. Use one of {SWEEP_MODES}."
            raise ValueError(msg)
        if self.channel not in CHANNELS:
            msg = f"Channel '{self.channel}' is not supported. Use one of {CHANNELS}."
            raise ValueError(msg)
        try:
            self.protection = float(self.protection_string)
        except ValueError:
            msg = f"Compliance '{self.protection_string}' must be a number."
            raise ValueError(msg) from None

        self.reset()

    def configure(self) -> None:
        """Set the compliance: the current limit when sourcing voltage, the voltage limit when sourcing current."""
        if self.source.startswith("Voltage"):
            self.set_current(int(self.channel), self.protection)
        else:
            self.set_voltage(int(self.channel), self.protection)

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output(int(self.channel), True)

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output(int(self.channel), False)

    def apply(self) -> None:
        """Set the sweep value."""
        if self.source.startswith("Voltage"):
            self.set_voltage(int(self.channel), float(self.value))
        else:
            self.set_current(int(self.channel), float(self.value))

    def measure(self) -> None:
        """Request voltage, current and power."""
        self.request_measurement(int(self.channel))

    def read_result(self) -> None:
        """Read voltage and current; the power is not needed."""
        self.v, self.i = self.read_measurement()

    def call(self) -> list[float]:
        """Return voltage and current."""
        return [self.v, self.i]

    # --- Commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification."""
        return self.port.query("*IDN?")

    @command(kind="run")
    def reset(self) -> None:
        """Reset the power supply."""
        self.port.write("*RST")

    @command
    def set_voltage(self, channel: Channel, voltage: float) -> None:
        """Set the voltage in V of a channel; when sourcing current, this is the voltage limit."""
        self.port.write(f"SOURce{int(channel)}:VOLT {float(voltage):1.3f}")

    @command
    def set_current(self, channel: Channel, current: float) -> None:
        """Set the current in A of a channel; when sourcing voltage, this is the current limit."""
        self.port.write(f"SOURce{int(channel)}:CURR {float(current):1.3f}")

    @command
    def set_output(self, channel: Channel, output: bool) -> None:
        """Switch the output of a channel on or off."""
        self.port.write(f"OUTP{int(channel)}:STATe {'ON' if output else 'OFF'}")

    @command(kind="run")
    def request_measurement(self, channel: Channel) -> None:
        """Request voltage, current and power of a channel; read them with read_measurement."""
        self.port.write(f"MEAS{int(channel)}:ALL?")

    @command(returns=("voltage", "current"), reads="last")
    def read_measurement(self) -> tuple[float, float]:
        """Read voltage in V and current in A requested with request_measurement."""
        voltage, current, _power = (float(value) for value in self.port.read().split(","))
        return voltage, current
