# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.

# MIT License

# Copyright (c) 2023-2026 SweepMe! GmbH (sweep-me.net)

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

# SweepMe! driver
# * Module: Switch
# * Instrument: Keysight B2200A

"""SweepMe! driver for the Keysight B2200A switching matrix."""

from __future__ import annotations

import re
import time
from typing import Any

from pysweepme import EmptyDevice, debug
from pysweepme.commands import command

# the characters that separate the channels of a sweep value such as "11011; 12011"
CHANNEL_DELIMITERS = [";", ":", ","]


class Device(EmptyDevice):
    """Driver for the Keysight B2200A switching matrix: closes the channels given as the sweep value."""

    def __init__(self) -> None:
        """Define the returned variable and the port."""
        super().__init__()

        self.shortname = "B2200"

        self.variables = ["Channels"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "timeout": 5,
            "EOL": "\r",
        }

        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "Channels"
        self.switch_settling_time: float = 0.02  # in s

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["Channels"],
            "Switch settling time in ms": 20,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", "Channels")

    def initialize(self) -> None:
        """Identify the instrument and reset it, which opens all relays."""
        debug(f"Keysight B2200A identification: {self.get_identification()}")
        self.reset_channels()

    def configure(self) -> None:
        """Convert and check the settling time."""
        settling_time = self.gui_parameters.get("Switch settling time in ms", 20)
        try:
            self.switch_settling_time = float(settling_time) / 1000.0
        except ValueError:
            msg = f"The switch settling time must be a number in ms, not '{settling_time}'."
            raise ValueError(msg) from None
        if self.switch_settling_time < 0:
            msg = f"The switch settling time must be 0 ms or more, not {settling_time} ms."
            raise ValueError(msg)

    def unconfigure(self) -> None:
        """Open all relays at the end."""
        self.open_all()

    def apply(self) -> None:
        """Close the channels of the sweep value."""
        channel_list = self._parse_channel_list(str(self.value))
        debug(f"Keysight B2200A closes the channels {channel_list}")
        self.close_channel(channel_list)

    def reach(self) -> None:
        """Wait for the relays to settle."""
        time.sleep(self.switch_settling_time)

    def call(self) -> Any:  # noqa: ANN401 - the sweep value as it was set
        """Return the applied sweep value."""
        return self.value

    # ----------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset_channels(self) -> None:
        """Reset the instrument (*RST), which opens all relays and sets the power-on configuration."""
        self.port.write("*RST")

    @command
    def open_all(self) -> None:
        """Open all relays of all cards."""
        self.port.write(":OPEN:CARD ALL")

    @command(kind="run")
    def close_channel(self, channel_list: str) -> None:
        """Close the channels of a comma-separated channel list such as "10101,10202"."""
        self.port.write(f":CLOS (@{channel_list})")

    @command(kind="run")
    def open_channel(self, channel_list: str) -> None:
        """Open the channels of a comma-separated channel list such as "10101,10202"."""
        self.port.write(f":OPEN (@{channel_list})")

    @command(returns=("closed_channels",), reads="state")
    def get_closed_channels(self) -> str:
        """Return the channel list of all closed channels in Auto Config mode (card 0), e.g. "@10101,10202"."""
        return self.port.query(":CLOS:CARD? 0")

    @command(returns=("closed_states",), reads="state")
    def check_channels(self, channel_list: str) -> str:
        """Return 1 for each closed and 0 for each open channel of the channel list, e.g. "1,0" for "10101,10102"."""
        return self.port.query(f":CLOS? (@{channel_list})")

    # ----------------------------------------------------------------------------------------------------------------
    # Helpers

    @staticmethod
    def _parse_channel_list(channels: str) -> str:
        """Turn a sweep value such as "11011; 12011" into the channel list "11011,12011" of the instrument."""
        channel_list = [channel.strip() for channel in re.split("|".join(CHANNEL_DELIMITERS), channels)]
        if not all(channel.isnumeric() for channel in channel_list):
            msg = (
                f"The channels '{channels}' may contain only channel numbers separated by commas, semicolons or "
                "colons, e.g. '11011; 12011'."
            )
            raise ValueError(msg)
        return ",".join(channel_list)
