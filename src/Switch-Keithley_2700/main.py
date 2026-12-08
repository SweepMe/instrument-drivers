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

# Contribution: We like to thank GRIP Molecular Technologies, Inc/John Myers-Bangsund, Ph.D. for providing the
# initial version of this driver.

# SweepMe! driver
# * Module: Switch
# * Instrument: Keithley 2700

from __future__ import annotations

import time
from typing import Annotated, Any

from pysweepme.commands import Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# a channel or a channel list of the scanner cards, e.g. "101" or "101,102" or "101:105"
ChannelList = Annotated[str, Selector()]


class Device(EmptyDevice):
    """Driver for the scanner cards of the Keithley 2700 (and 2701): the sweep value is the channel to close."""

    def __init__(self) -> None:
        """Define the port and the returned variable."""
        super().__init__()

        self.shortname = "Keithley2700"
        self.port_manager = True
        self.port_types = ["COM", "GPIB", "TCPIP"]  # Keithley 2701 has Ethernet connection
        self.port_properties = {
            "timeout": 10,
            "EOL": "\r",
            "baudrate": 9600,  # factory default
        }

        self.variables = ["Channels"]
        self.units = ["#"]
        self.plottype = [True]
        self.savetype = [True]

        self.gui_parameters: dict[str, Any] = {}
        self.sweepmode: str = "Channels"
        self.switch_settling_time_s: float = 0.02

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["Channels"],
            "Switch settling time in ms": 20,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts them."""
        self.gui_parameters = parameters
        self.sweepmode = parameters.get("SweepMode", "Channels")

    def initialize(self) -> None:
        """Reset the instrument, switch the beeper off and open all channels."""
        self.reset()
        self.clear_status()
        self.set_beep(False)
        self.open_all_channels()

    def deinitialize(self) -> None:
        """Switch the beeper on again."""
        self.set_beep(True)

    def configure(self) -> None:
        """Convert the switch settling time."""
        settling_time_ms = float(self.gui_parameters.get("Switch settling time in ms", 20))
        if settling_time_ms < 0:
            msg = f"Switch settling time in ms must be 0 or more, not {settling_time_ms}."
            raise ValueError(msg)
        self.switch_settling_time_s = settling_time_ms / 1000

    def apply(self) -> None:
        """Close the channel given as sweep value."""
        self.close_channels(str(self.value))

    def reach(self) -> None:
        """Wait the switch settling time."""
        time.sleep(self.switch_settling_time_s)

    def call(self) -> int:
        """Return the closed channel."""
        return int(self.value)

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST)."""
        self.port.write("*RST")

    @command
    def clear_status(self) -> None:
        """Clear the status registers and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command
    def set_beep(self, beep: bool) -> None:
        """Switch the beeper on or off."""
        self.port.write("SYST:BEEP:STAT ON" if beep else "SYST:BEEP:STAT OFF")

    @command
    def open_all_channels(self) -> None:
        """Open all channels of the scanner cards."""
        self.port.write("route:open:all")

    @command
    def close_channels(self, channel_list: ChannelList) -> None:
        """Close the given channel or channel list, e.g. '101' or '101,105'."""
        self.port.write("route:close (@" + str(channel_list) + ")")
