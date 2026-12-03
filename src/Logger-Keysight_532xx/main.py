# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.

# MIT License

# Copyright (c) 2020-2026 SweepMe! GmbH (sweep-me.net)

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# Contribution: We like to thank Peter Andrew Hegarty for providing the initial version of this driver.

# SweepMe! driver
# * Module: Logger
# * Instrument: Keysight 532xxA Frequency Counter

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# the input channel of the counter, "1" or "2"
Channel = Annotated[str, Selector()]
Volts = Annotated[float, Unit("V")]
Seconds = Annotated[float, Unit("s")]


class Device(EmptyDevice):
    """Driver for the Keysight 532xxA frequency counters: counts events during an integration time."""

    def __init__(self) -> None:
        """Define the port and the returned variables."""
        super().__init__()

        self.shortname = "Keysight 532xxA"
        self.variables = ["Counts", "Integration time"]
        self.units = ["#", "s"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["USB", "GPIB", "TCPIP"]
        self.port_properties = {}

        self.gui_parameters: dict[str, Any] = {}
        self.integration_time: float = 0.05
        self.thresh: float = 2.5
        self.channel: str = "1"

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Channel": ["1", "2"],
            "Integration time in s": "0.05",
            "Voltage threshhold in V": "2.5",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts them."""
        self.gui_parameters = parameters
        self.channel = str(parameters.get("Channel", "1"))

    def configure(self) -> None:
        """Convert the parameters and set the threshold level to count as a valid event."""
        self.integration_time = float(self.gui_parameters.get("Integration time in s", "0.05"))
        self.thresh = float(self.gui_parameters.get("Voltage threshhold in V", "2.5"))
        if self.integration_time <= 0:
            msg = f"Integration time in s must be larger than 0, not {self.integration_time}."
            raise ValueError(msg)

        self.set_threshold(self.channel, self.thresh)

    def measure(self) -> None:
        """Start counting for the integration time."""
        self.request_totalize(self.channel, self.integration_time)

    def call(self) -> list[float]:
        """Return the counts and the integration time."""
        return [self.read_counts(), self.integration_time]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def set_threshold(self, channel: Channel, threshold: Volts) -> None:
        """Set the absolute threshold level at which an event is counted."""
        self.port.write(f":INPut:LEV{channel}:ABS {threshold}")

    @command
    def request_totalize(self, channel: Channel, integration_time: Seconds) -> None:
        """Start counting the events of a channel for the integration time; read_counts returns the result."""
        self.port.write(f":MEASure:TOTalize:TIMed? {integration_time},(@{channel})")

    @command(returns=("counts",), reads="last")
    def read_counts(self) -> float:
        """Read the number of events counted during the integration time."""
        return float(self.port.read())
