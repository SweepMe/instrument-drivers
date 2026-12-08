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
# * Module: Logger
# * Instrument: Keithley 740

"""SweepMe! Logger driver for the Keithley 740 system scanning thermometer."""

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Kelvin = Annotated[float, Unit("K")]


class Device(EmptyDevice):
    """Driver for the Keithley 740 system scanning thermometer."""

    def __init__(self) -> None:
        """Set up device parameters."""
        super().__init__()

        self.shortname = "Keithley740"

        self.variables = ["Temperature"]
        self.units = ["K"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB"]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.channel: int = 1

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Channel": "1",
            "Unit": ["K"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters

        channel = str(parameters.get("Channel", "1")).strip()
        # The variable carries the channel number; an invalid channel is refused in configure()
        if channel.isdigit():
            channel = str(int(channel))
        self.variables = [f"Temperature CH{channel}"]
        self.units = ["K"]
        self.plottype = [True]
        self.savetype = [True]

    def initialize(self) -> None:
        """Convert the channel and select it; the channel is needed here already, before configure()."""
        self.convert_channel()
        self.select_channel(self.channel)

    def measure(self) -> None:
        """Select the channel."""
        self.select_channel(self.channel)

    def call(self) -> float:
        """Return the temperature of the channel."""
        return self.get_temperature(self.channel)

    # --- Helpers ---

    def convert_channel(self) -> None:
        """Convert the channel of the GUI to a number."""
        channel = self.gui_parameters.get("Channel", "1")
        try:
            self.channel = int(channel)
        except (TypeError, ValueError):
            msg = f"Channel must be a whole number, not '{channel}'."
            raise ValueError(msg) from None

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def select_channel(self, channel: int) -> None:
        """Select the channel that is measured."""
        self.port.write(f"C{int(channel)}X")

    @command(returns=("temperature",), reads="last")
    def get_temperature(self, channel: int) -> Kelvin:
        """Select the channel and return its temperature in K."""
        self.port.write(f"C{int(channel)}X")
        return float(self.port.read()[4:14])
