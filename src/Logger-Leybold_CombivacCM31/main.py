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
#
# SweepMe! driver
# * Module: Logger
# * Instrument: Leybold Combivac CM31

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Millibars = Annotated[float, Unit("mbar")]
Gauge = Annotated[Literal["PM1", "TM1", "TM2"], Selector()]

# The gauges read at each point, in the order of the returned variables
GAUGES = ["PM1", "TM1", "TM2"]

# Acknowledgement the controller sends before the answer
ACK = chr(6)

# Answers instead of a pressure if no sensor is connected or the sensor is switched off
NO_PRESSURE_ANSWERS = ("NO_SEN", "OFF")


class Device(EmptyDevice):
    """Driver that reads the pressures of the three gauges of a Leybold Combivac CM31."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "CM31"

        self.variables = ["Pressure PM1", "Pressure TM1", "Pressure TM2"]
        self.units = ["mbar", "mbar", "mbar"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 2400,
            "timeout": 1,
            "EOL": "\r",
        }

        self.pressures: list[float] = [float("nan")] * len(GAUGES)

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields; the driver has none besides the port."""
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Nothing to store; the driver has no GUI fields besides the port."""

    def measure(self) -> None:
        """Read the pressure of each gauge."""
        self.pressures = [self.get_pressure(gauge) for gauge in GAUGES]

    def call(self) -> list[float]:
        """Return the pressures of PM1, TM1 and TM2."""
        return self.pressures

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("pressure",), reads="measurement")
    def get_pressure(self, gauge: Gauge) -> Millibars:
        """Return the pressure of a gauge in mbar, NaN if no sensor is connected, it is off or the answer is wrong."""
        self.port.write(f"MES R {gauge}")

        if self.port.read() != ACK:
            return float("nan")

        # answer like "PM1:<state>:<pressure>"
        fields = self.port.read().split(":")
        if fields[0] != gauge or fields[2] in NO_PRESSURE_ANSWERS:
            return float("nan")
        return float(fields[2])
