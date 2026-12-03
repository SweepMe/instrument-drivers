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

# Contribution: We like to thank GRIP Molecular Technologies, Inc/John Myers-Bangsund, Ph.D. for providing the initial
# version of this driver.

# SweepMe! driver
# * Module: Switch
# * Instrument: Keysight 34980A

"""SweepMe! driver for the Keysight 34980A multifunction switch/measure unit."""

from __future__ import annotations

import re
import time
from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

ALLOWED_CHARACTERS = re.compile(r"[^a-zA-Z0-9\,\;\:\ ]")
"""Matches a character that is not allowed in a channel list."""

CHANNEL_SEPARATORS = re.compile("; |, |,|;|:")
"""Separators between the channels of a channel list."""

CHANNEL_LENGTH = 4
"""A channel has four digits: slot, row (or bank) and column (or relay)."""

# Closing function -> whether all other channels of the system are opened
CLOSING_FUNCTIONS: dict[str, bool] = {
    "route:close:exclusive": True,
    "route:close": False,
}


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the Keysight 34980A multifunction switch/measure unit."""

    def __init__(self) -> None:
        """Set up device parameters."""
        super().__init__()

        self.shortname = "34980A"

        self.port_manager = True
        self.port_types = ["GPIB", "USB", "TCPIP"]
        self.port_properties = {
            "timeout": 10,
        }
        self.port_identifications = ["Agilent Technologies,34980A", "Keysight Technologies,34980A"]

        self.variables = ["Channels"]
        self.units = ["#"]
        self.plottype = [False]
        self.savetype = [True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.device: str = ""
        self.sweepmode: str = "Channels"
        self.switch_settling_time_s: float = 0.004
        self.closed_backplane_relays: str = ""
        self.close_exclusive: bool = True

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": ["Channels"],
            "Switch settling time in ms": 4,  # 4 ms switching time for the 3730 latching electromechanical relays
            "Closed backplane relays": "",  # Comma-separated list of backplane relays to always close, e.g. 1911
            # route:close:exclusive opens all other channels in the system, route:close only closes the given ones
            "Closing function": list(CLOSING_FUNCTIONS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.device = parameters.get("Device", "")
        self.sweepmode = parameters.get("SweepMode", "Channels")

    def initialize(self) -> None:
        """Open all channels."""
        self.open_all()

    def configure(self) -> None:
        """Convert the switch settling time, the backplane relays and the closing function."""
        settling_time = self.gui_parameters.get("Switch settling time in ms", 4)
        try:
            self.switch_settling_time_s = float(settling_time) / 1000
        except (TypeError, ValueError):
            msg = f"Switch settling time must be a number in ms, not '{settling_time}'."
            raise ValueError(msg) from None
        if self.switch_settling_time_s < 0:
            msg = f"Switch settling time must not be negative, not {settling_time} ms."
            raise ValueError(msg)

        self.closed_backplane_relays = str(self.gui_parameters.get("Closed backplane relays", ""))
        closing_function = self.gui_parameters.get("Closing function", "route:close:exclusive")
        self.close_exclusive = lookup(CLOSING_FUNCTIONS, "Closing function", closing_function)

    def unconfigure(self) -> None:
        """Open all channels."""
        self.open_all()

    def apply(self) -> None:
        """Close the channels of the sweep value and the backplane relays."""
        self.value = str(self.value)
        self.check_channel_list(self.value)

        # Close the channel(s) of interest, as well as the specified backplane relays
        channels_to_close = self.value
        if self.closed_backplane_relays != "":
            channels_to_close += ", " + self.closed_backplane_relays

        self.close_channels(channels_to_close, exclusive=self.close_exclusive)

    def reach(self) -> None:
        """Wait for the relays to settle."""
        time.sleep(self.switch_settling_time_s)

    def call(self) -> str:
        """Return the channels that were closed."""
        return self.value

    # --- Helpers ---

    @staticmethod
    def check_channel_list(channels: str) -> None:
        """Raise a ValueError if the channel list has characters that are not allowed or a channel is not 4 digits."""
        # Only digits, commas, semicolons, colons, spaces, or letters (used with some cards)
        if ALLOWED_CHARACTERS.search(channels):
            msg = (
                f"Channel list '{channels}' contains characters that are not allowed. Only digits, commas, "
                "semicolons, colons, or spaces are allowed. Some cards use letters."
            )
            raise ValueError(msg)

        if any(separator in channels for separator in [",", ";", ":"]):
            if not all(len(channel) == CHANNEL_LENGTH for channel in CHANNEL_SEPARATORS.split(channels)):
                msg = f"All channels of the channel list '{channels}' must have four digits."
                raise ValueError(msg)
        elif len(channels.strip(" ")) != CHANNEL_LENGTH:
            msg = f"Channel '{channels}' must have four digits."
            raise ValueError(msg)

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument."""
        return self.port.query("*IDN?")

    @command
    def open_all(self) -> None:
        """Open all channels of all slots."""
        self.port.write("ROUTE:OPEN:ALL ALL")

    @command
    def close_channels(self, channels_to_close: str, exclusive: bool) -> None:
        """Close the given channels, e.g. '1101, 1201'; exclusive opens all other channels of the system."""
        closing_function = "route:close:exclusive" if exclusive else "route:close"
        self.port.write(f"{closing_function} (@{channels_to_close})")
