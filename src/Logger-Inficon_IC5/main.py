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

# Contribution: We like to thank TU Dresden/Jörn Vahland for providing the initial version of this driver.

# SweepMe! driver
# * Module: Logger
# * Instrument: Inficon IC/5

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# the sensor channel of the controller, 1 or 2
Channel = Annotated[int, Selector()]
Nanometers = Annotated[float, Unit("nm")]
AngstromPerSecond = Annotated[float, Unit("A/s")]

CHANNELS = ["1", "2"]


class Device(EmptyDevice):
    """Driver for the Inficon IC/5 thin film deposition controller: thickness and rate of a quartz crystal sensor."""

    def __init__(self) -> None:
        """Define the port and the returned variables."""
        super().__init__()

        self.shortname = "IC/5"

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 1,
            "baudrate": 9600,
            "bytesize": 8,
            "stopbits": 1,
            "EOL": chr(6),
        }

        self.variables = ["Thickness", "Rate"]
        self.units = ["nm", "A/s"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_string: str = ""
        self.init_reset_thickness: bool = True
        self.channel: str = "1"

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Reset thickness": True,
            "Channel": CHANNELS,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters."""
        self.init_reset_thickness = bool(parameters.get("Reset thickness", True))
        self.port_string = parameters.get("Port", "")
        self.channel = str(parameters.get("Channel", "1"))

    def configure(self) -> None:
        """Check the channel and reset the thickness if selected."""
        if self.channel not in CHANNELS:
            msg = f"Channel '{self.channel}' is not supported. Use one of {CHANNELS}."
            raise ValueError(msg)

        # Without the reset, a running experiment can be observed without resetting the values
        if self.init_reset_thickness:
            self.reset_thickness()

    def call(self) -> list[float]:
        """Return thickness and rate of the selected channel."""
        return [self.get_thickness(int(self.channel)), self.get_rate(int(self.channel))]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the model of the controller (hello command H)."""
        return self.port.query("H")

    @command(returns=("system_messages",), reads="state")
    def get_system_messages(self) -> str:
        """Return the system messages."""
        return self.port.query("SG 5")

    @command(returns=("thickness",), reads="measurement")
    def get_thickness(self, channel: Channel) -> Nanometers:
        """Return the thickness of a channel in nm (the controller returns kÅ)."""
        return float(self.port.query(f"SL 3 {channel}")) * 100

    @command(returns=("rate",), reads="measurement")
    def get_rate(self, channel: Channel) -> AngstromPerSecond:
        """Return the deposition rate of a channel in Å/s."""
        return float(self.port.query(f"SL 1 {channel}"))

    @command(kind="run")
    def reset_thickness(self) -> None:
        """Reset the thickness of layers 1 and 2, as it is unclear which layer is active in idle mode."""
        self.port.query("RL 3 1")
        self.port.query("RL 3 2")
