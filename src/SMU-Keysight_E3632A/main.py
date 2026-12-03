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
# * Module: SMU
# * Instrument: HP/Agilent/Keysight E3632A

from __future__ import annotations

import time  # needed for waiting until PSU has set the requested voltage
from typing import Annotated, Any, Literal

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
# the output range: P15V (15 V / 7 A) or P30V (30 V / 4 A)
VoltageRange = Literal["P15V", "P30V"]

# above this voltage, only the 30 V range is possible, which allows at most 4.12 A
MAX_VOLTAGE_15V_RANGE = 15.45
MAX_CURRENT_30V_RANGE = 4.12

# GUI label of the range: command and largest current limit in A
VOLTAGE_RANGES = {
    "15 V / 7 A": ("P15V", 7.21),
    "30 V / 4 A": ("P30V", MAX_CURRENT_30V_RANGE),
}


class Device(EmptyDevice):
    """Driver for the HP/Agilent/Keysight E3632A single output DC power supply."""

    def __init__(self) -> None:
        """Define the port and the default parameters."""
        super().__init__()

        self.shortname = "E3632A"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]  # True to plot data
        self.savetype = [True, True]  # True to save data

        self.port_manager = True
        self.port_types = ["COM", "GPIB"]

        self.port_properties = {
            "timeout": 1,
        }

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.source: str = "Voltage in V"
        self.route_out: str = "Front"
        self.currentlimit: float = 1.0
        self.voltage_range: str = "15 V / 7 A"
        self.average: int = 1
        self.v: float = float("nan")
        self.i: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["Voltage in V"],
            # no "Channel" as the E3632A is a single channel instrument; other E36xxA instruments will need it
            "RouteOut": ["Front"],
            "Compliance": 1,
            "RangeVoltage": list(VOLTAGE_RANGES),
            "Average": 1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and checks them."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.source = parameters.get("SweepMode", "Voltage in V")
        self.route_out = parameters.get("RouteOut", "Front")
        self.voltage_range = parameters.get("RangeVoltage", "15 V / 7 A")

    def initialize(self) -> None:
        """Check that the instrument answers, reset it and switch the display off."""
        self.get_identification()
        self.reset()
        self.set_display(False)

    def deinitialize(self) -> None:
        """Switch the display on again."""
        self.set_display(True)

    def configure(self) -> None:
        """Check the parameters, set protection levels, current limit and range, and set the voltage to minimum."""
        self.currentlimit = float(self.gui_parameters.get("Compliance", 1))
        self.average = int(self.gui_parameters.get("Average", 1))
        if self.average < 1:
            msg = "Average smaller 1 not possible. Disable average by setting it to 1."
            raise ValueError(msg)
        if self.voltage_range not in VOLTAGE_RANGES:
            msg = f"The voltage range '{self.voltage_range}' is not valid. Use one of {list(VOLTAGE_RANGES)}."
            raise ValueError(msg)
        range_command, max_current = VOLTAGE_RANGES[self.voltage_range]
        if self.currentlimit > max_current:
            msg = f"Lower compliance limit to max {max_current}A"
            raise ValueError(msg)

        # hardcoded overvoltage protection limit, causes switch-off of channel; set to PSU protection default value
        self.set_voltage_protection(32)
        # hardcoded overcurrent protection limit, causes switch-off of channel; set to PSU protection default value
        self.set_current_protection(7.5)

        self.set_current_limit(self.currentlimit)
        self.set_voltage_range(range_command)
        self.set_voltage_to_minimum()

    def unconfigure(self) -> None:
        """Set the voltage to minimum."""
        self.set_voltage_to_minimum()

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the voltage; above 15.45 V the current limit must be 4.12 A or lower."""
        self.value = float(self.value)
        if self.value > MAX_VOLTAGE_15V_RANGE and self.currentlimit > MAX_CURRENT_30V_RANGE:
            msg = (
                "The next requested step would exceed 15.45 V with current limit higher than 4.12 A.\n\n"
                "Please either stop at 15.45 V max or lower current compliance limit to 4.12 A max."
            )
            raise ValueError(msg)
        self.set_voltage(self.value)

    def measure(self) -> None:
        """Measure voltage and current and average them."""
        voltage = 0.0
        current = 0.0
        for _ in range(self.average):
            voltage += self.measure_voltage()
            current += self.measure_current()

        self.v = voltage / self.average
        self.i = current / self.average

    def call(self) -> list[float]:
        """Return the averaged voltage and current."""
        return [self.v, self.i]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command(kind="run")
    def reset(self) -> None:
        """Reset the instrument to its default settings."""
        self.port.write("*RST")

    @command
    def set_display(self, display: bool) -> None:
        """Switch the display on or off."""
        self.port.write(f"DISP:STAT {'ON' if display else 'OFF'}")

    @command
    def set_voltage_protection(self, voltage_protection: Volts) -> None:
        """Set the overvoltage protection level, which switches the output off."""
        self.port.write(f"VOLT:PROT:LEV {voltage_protection:g}")

    @command
    def set_current_protection(self, current_protection: Amperes) -> None:
        """Set the overcurrent protection level, which switches the output off."""
        self.port.write(f"CURR:PROT:LEV {current_protection:g}")

    @command
    def set_current_limit(self, current_limit: Amperes) -> None:
        """Set the current limit."""
        self.port.write(f"CURR:LEV:IMM {current_limit:1.4f}")

    @command
    def set_voltage_range(self, voltage_range: VoltageRange) -> None:
        """Set the output range: P15V (15 V / 7 A) or P30V (30 V / 4 A)."""
        self.port.write(f"SOUR:VOLT:RANG {voltage_range}")

    @command(kind="run")
    def set_voltage_to_minimum(self) -> None:
        """Set the output voltage to its minimum."""
        self.port.write("SOUR:VOLT MIN")

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output on or off."""
        self.port.write(f"OUTP:STAT {'ON' if output else 'OFF'}")
        if output:
            # the switch of the output terminal takes some time; without the delay, the timing is borderline and
            # can lead to an Error-113 as the instrument is not ready just yet to receive a new command
            time.sleep(0.1)

    @command
    def set_voltage(self, voltage: Volts) -> None:
        """Set the output voltage."""
        self.port.write(f"VOLT:LEV:IMM {voltage:1.4f}")
        # the adjustment of the output takes some time; without the delay, the timing is borderline and
        # can lead to an Error-113 as the instrument is not ready just yet to receive a new command
        time.sleep(0.1)

    @command(returns=("voltage",), reads="state")
    def measure_voltage(self) -> float:
        """Measure the output voltage."""
        return float(self.port.query("MEAS:VOLT?"))

    @command(returns=("current",), reads="state")
    def measure_current(self) -> float:
        """Measure the output current."""
        return float(self.port.query("MEAS:CURR?"))
