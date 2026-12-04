# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2023-2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: Switch
# * Instrument: Keysight E5250A

"""SweepMe! driver for the Keysight E5250A low-leakage switch mainframe."""

from __future__ import annotations

import re
import time
from typing import Annotated, Any

from pysweepme.commands import Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

ChannelList = Annotated[str, Selector()]

ALLOWED_CHARACTERS = re.compile(r"[^a-zA-Z0-9\,\;\:\ ]")
"""Matches a character that is not allowed in a channel list."""

CHANNEL_SEPARATORS = re.compile("; |, |,|;|:")
"""Separators between the channels of a channel list."""

CHANNEL_LENGTH = 5
"""A channel 'niioo' has five digits: card n, input port ii and output port oo."""


class Device(EmptyDevice):
    """Driver for the Keysight E5250A low-leakage switch mainframe."""

    def __init__(self) -> None:
        """Set up device parameters."""
        super().__init__()

        self.shortname = "Keysight E5250A"

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "timeout": 5,
            "EOL": "\n",
        }

        self.variables = ["Channels"]
        self.units = ["#"]
        self.plottype = [False]
        self.savetype = [True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.device: str = ""
        self.sweepmode: str = "Channels"
        self.switch_settling_time_s: float = 0.02

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": ["Channels"],
            "Switch settling time in ms": 20,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.device = parameters.get("Device", "")
        self.sweepmode = parameters.get("SweepMode", "Channels")

    def initialize(self) -> None:
        """Reset the instrument and open all relays."""
        debug(self.get_identification())
        self.reset()
        self.open_all()

    def configure(self) -> None:
        """Convert the switch settling time."""
        settling_time = self.gui_parameters.get("Switch settling time in ms", 20)
        try:
            self.switch_settling_time_s = float(settling_time) / 1000
        except (TypeError, ValueError):
            msg = f"Switch settling time must be a number in ms, not '{settling_time}'."
            raise ValueError(msg) from None
        if self.switch_settling_time_s < 0:
            msg = f"Switch settling time must not be negative, not {settling_time} ms."
            raise ValueError(msg)

    def unconfigure(self) -> None:
        """Open all relays."""
        self.open_all()

    def apply(self) -> None:
        """Open all relays and close the channels of the sweep value."""
        self.open_all()
        self.value = str(self.value)
        self.check_channel_list(self.value)

        if ";" in self.value:
            self.value = self.value.replace(";", ",")
        self.close_channel(self.value)

    def reach(self) -> None:
        """Wait for the relays to settle."""
        time.sleep(self.switch_settling_time_s)

    def call(self) -> str:
        """Return the channels that were closed."""
        return self.value

    # --- Helpers ---

    @staticmethod
    def check_channel_list(channels: str) -> None:
        """Raise a ValueError if the channel list has characters that are not allowed or a channel is not 5 digits."""
        # Only digits, commas, semicolons, colons, spaces, or letters (used with some cards)
        if ALLOWED_CHARACTERS.search(channels):
            msg = (
                f"Channel list '{channels}' contains characters that are not allowed. Only digits, commas, "
                "semicolons, colons, or spaces are allowed. Some cards use letters."
            )
            raise ValueError(msg)

        if any(separator in channels for separator in [",", ";", ":"]):
            if not all(len(channel) == CHANNEL_LENGTH for channel in CHANNEL_SEPARATORS.split(channels)):
                msg = f"All channels of the channel list '{channels}' must have five digits."
                raise ValueError(msg)
        elif len(channels.strip(" ")) != CHANNEL_LENGTH:
            msg = f"Channel '{channels}' must have five digits."
            raise ValueError(msg)

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument."""
        return self.port.query("*IDN?")

    @command(returns=("operation_complete",), reads="state")
    def get_operation_complete(self) -> str:
        """Return '1' when all pending operations are complete (*OPC?)."""
        return self.port.query("*OPC?")

    @command
    def reset(self) -> None:
        """Reset the instrument to its default settings."""
        self.port.write("*RST")

    @command
    def open_all(self) -> None:
        """Open all relays of all cards."""
        self.port.write(":OPEN:CARD ALL")

    @command
    def close_channel(self, channels_to_close: str) -> None:
        """Close the given channels, e.g. '10102, 10203'; the other channels stay as they are."""
        self.port.write(f":CLOS (@{channels_to_close})")

    @command
    def open_channel(self, channels_to_open: str) -> None:
        """Open the given channels, e.g. '10102, 10203'."""
        self.port.write(f":OPEN (@{channels_to_open})")

    @command(returns=("closed_channels",), reads="state")
    def get_closed_channels(self) -> str:
        """Return the closed channels of card 1."""
        return self.port.query(":CLOS:CARD? 1")

    @command(returns=("channel_closed",), reads="state")
    def check_channels(self, channel: ChannelList) -> str:
        """Return for each of the given channels whether it is closed (1) or open (0)."""
        return self.port.query(f":CLOS? (@{channel})")
