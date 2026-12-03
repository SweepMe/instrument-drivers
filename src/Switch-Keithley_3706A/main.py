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

# Contribution: We like to thank GRIP Molecular Technologies, Inc/John Myers-Bangsund, Ph.D. for providing the
# initial version of this driver.

# SweepMe! driver
# * Module: Switch
# * Instrument: Keithley 3706A

from __future__ import annotations

import re
import time
from typing import Annotated, Any

from pysweepme.commands import Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# GUI label -> TSP function: exclusiveclose opens all other channels of the system, exclusiveslotclose only the other
# channels of the slots used in the channel list
CLOSING_FUNCTIONS = {
    "exclusiveclose": "exclusiveclose",
    "exclusiveslotclose": "exclusiveslotclose",
}

CHANNEL_DIGITS = 4

# a channel or a channel list of the system, e.g. "1101" or "1101,1201" or "1101:1105"
ChannelList = Annotated[str, Selector()]


class Device(EmptyDevice):
    """Driver for the switch matrix of the Keithley 3706A: the sweep value is the channel list to close."""

    def __init__(self) -> None:
        """Define the port and the returned variable."""
        super().__init__()

        self.shortname = "K3706"

        self.port_manager = True
        self.port_types = ["GPIB", "USB", "TCPIP"]
        self.port_properties = {
            "timeout": 10,
        }
        self.port_identifications = ["Keithley Instruments,37", "Keithley Instruments Inc., Model 37"]

        self.variables = ["Channels"]
        self.units = ["#"]
        self.plottype = [True]
        self.savetype = [True]

        self.gui_parameters: dict[str, Any] = {}
        self.sweepmode: str = "Channels"
        self.switch_settling_time_s: float = 0.004
        self.closed_backplane_relays: str = ""
        self.closing_function: str = "exclusiveclose"

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["Channels"],
            # 4 ms switching time for the 3730 latching electromechanical relays
            "Switch settling time in ms": 20,
            # comma-separated list of backplane relays to always close, e.g. 1911
            "Closed backplane relays": "",
            "Closing function": list(CLOSING_FUNCTIONS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and validates them."""
        self.gui_parameters = parameters
        self.sweepmode = parameters.get("SweepMode", "Channels")

    def initialize(self) -> None:
        """Open all channels."""
        self.open_all_channels()

    def configure(self) -> None:
        """Convert and validate the GUI parameters."""
        settling_time_ms = float(self.gui_parameters.get("Switch settling time in ms", 20))
        if settling_time_ms < 0:
            msg = f"Switch settling time in ms must be 0 or more, not {settling_time_ms}."
            raise ValueError(msg)
        self.switch_settling_time_s = settling_time_ms / 1000

        self.closed_backplane_relays = str(self.gui_parameters.get("Closed backplane relays", ""))

        closing_function = self.gui_parameters.get("Closing function", "exclusiveclose")
        if closing_function not in CLOSING_FUNCTIONS:
            msg = f"Closing function '{closing_function}' is not supported. Use one of {list(CLOSING_FUNCTIONS)}."
            raise ValueError(msg)
        self.closing_function = CLOSING_FUNCTIONS[closing_function]

    def unconfigure(self) -> None:
        """Open all channels."""
        self.open_all_channels()

    def apply(self) -> None:
        """Close the channels given as sweep value, together with the backplane relays to close."""
        self.value = str(self.value)
        validate_channel_list(self.value)

        # If there are backplane relays to be closed, append them to the sweep value
        if self.closed_backplane_relays != "":
            channels_to_close = self.value + ", " + self.closed_backplane_relays
        else:
            channels_to_close = self.value

        if self.closing_function == "exclusiveslotclose":
            self.exclusive_slot_close(channels_to_close)
        else:
            self.exclusive_close(channels_to_close)

    def reach(self) -> None:
        """Wait the switch settling time."""
        time.sleep(self.switch_settling_time_s)

    def call(self) -> str:
        """Return the closed channels."""
        return self.value

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def open_all_channels(self) -> None:
        """Open all channels of the system (an exclusive close of an empty channel list)."""
        self.port.write('channel.exclusiveclose("")')

    @command
    def exclusive_close(self, channel_list: ChannelList) -> None:
        """Close the given channels and open all other channels of the system."""
        self.port.write('channel.exclusiveclose("' + channel_list + '")')

    @command
    def exclusive_slot_close(self, channel_list: ChannelList) -> None:
        """Close the given channels and open the other channels of the slots used in the channel list."""
        self.port.write('channel.exclusiveslotclose("' + channel_list + '")')


def validate_channel_list(channels: str) -> None:
    """Raise a ValueError if the channel list has other characters or channels without four digits."""
    # Only digits, commas, semicolons, colons, spaces, or letters (used with some cards) are allowed
    if re.search(r"[^a-zA-Z0-9,;: ]", channels):
        msg = (
            "Channel list contains unallowed characters. "
            "Only digits, commas, semicolons, colons, or spaces are allowed. Some cards use letters."
        )
        raise ValueError(msg)

    # In a comma-, semicolon- or colon-separated list, every element must have four digits
    if any(separator in channels for separator in ",;:"):
        if not all(len(x) == CHANNEL_DIGITS for x in re.split("; |, |,|;|:", channels)):
            msg = "All channels must have four digits"
            raise ValueError(msg)
    # Otherwise the single channel, without spaces in front or at the end, must have four digits
    elif len(channels.strip(" ")) != CHANNEL_DIGITS:
        msg = "Channel must have four digits"
        raise ValueError(msg)
