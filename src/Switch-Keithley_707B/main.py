# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.

# MIT License

# Copyright (c) 2021-2026 SweepMe! GmbH (sweep-me.net)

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

# Contribution:
# We like to thank GRIP Molecular Technologies, Inc/John Myers-Bangsund, Ph.D.
# for providing the initial version of this driver.

# SweepMe! driver
# * Module: Switch
# * Instrument: Keithley 707B

"""SweepMe! driver for the Keithley 707B switching matrix."""

from __future__ import annotations

import re  # For regex / string validation
import time
from typing import Annotated, Any

from pysweepme.commands import Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

ChannelList = Annotated[str, Selector()]

ALLOWED_CHARACTERS = re.compile(r"[^a-zA-Z0-9\,\;\:\ ]")
"""Matches a character that is not allowed in a channel list."""


class Device(EmptyDevice):
    """Driver for the Keithley 707B switching matrix."""

    def __init__(self) -> None:
        """Set up device parameters."""
        super().__init__()

        self.shortname = "Keithley 707B"

        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP"]
        self.port_properties = {
            "timeout": 5,
            "EOL": "\r",
        }
        self.port_identifications = ["Keithley Instruments,707B", "Keithley Instruments Inc., Model 707B"]

        self.variables = ["Channels"]
        self.units = ["#"]
        self.plottype = [False]
        self.savetype = [True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.device: str = ""
        self.sweepmode: str = "Channels"
        self.switch_settling_time_s: float = 0.004

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": ["Channels"],
            "Switch settling time in ms": 20,  # 4 ms switching time for the 3730 latching electromechanical relays
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.device = parameters.get("Device", "")
        self.sweepmode = parameters.get("SweepMode", "Channels")

    def initialize(self) -> None:
        """Initialize the device."""
        self.open_all()
        self.clear_errorqueue()
        self.clear_dataqueue()
        self.reset_channels()

    def configure(self) -> None:
        """Convert and check the switch settling time."""
        settling_time = self.gui_parameters.get("Switch settling time in ms", 20)
        try:
            self.switch_settling_time_s = float(settling_time) / 1000
        except (ValueError, TypeError) as e:
            msg = f"Switch settling time must be a number in ms, not '{settling_time}'."
            raise ValueError(msg) from e
        if self.switch_settling_time_s < 0:
            msg = f"Switch settling time must not be negative, not {settling_time} ms."
            raise ValueError(msg)

    def unconfigure(self) -> None:
        """Restore the initial state of the device."""
        self.clear_errorqueue()
        self.clear_dataqueue()
        self.open_all()

    def apply(self) -> None:
        """Set new relay configuration."""
        self.open_all()

        channels = str(self.value)
        if ALLOWED_CHARACTERS.search(channels):
            msg = (
                f"Channel list '{channels}' contains characters that are not allowed. Only digits, commas, "
                "semicolons, colons, or spaces are allowed. Some cards use letters."
            )
            raise ValueError(msg)

        self.exclusiveclose_channel(channels)

    def reach(self) -> None:
        """Wait for the switch to settle. Could be done with OPC command instead."""
        time.sleep(self.switch_settling_time_s)

    def call(self) -> str:
        """Return the applied state of the matrix as string."""
        return str(self.value)

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Get the identification string of the device."""
        return self.port.query("*IDN?")

    @command(returns=("operation_complete",), reads="state")
    def get_operation_complete(self) -> str:
        """Return '1' when all pending operations are complete (*OPC?)."""
        return self.port.query("*OPC?")

    @command
    def open_all(self) -> None:
        """Open all relays."""
        self.port.write('channel.open("allslots")')

    @command
    def exclusiveclose_channel(self, channels_to_close: str) -> None:
        """Close the given channels, e.g. '1101, 1201', and open all others."""
        self.port.write(f'channel.close("{channels_to_close}")')

    @command
    def open_channel(self, channels_to_open: str) -> None:
        """Open the given channels, e.g. '1101, 1201'."""
        self.port.write(f'channel.open("{channels_to_open}")')

    @command(returns=("closed_channels",), reads="state")
    def get_closed_channels(self) -> str:
        """Return the closed channels."""
        return self.port.query('print(channel.getclose("allslots"))')

    @command(returns=("channel_state",), reads="state")
    def check_channels(self, channel: ChannelList) -> str:
        """Return the state of the given channels."""
        return self.port.query(f'print(channel.getstate("{channel}"))')

    @command
    def reset_channels(self) -> None:
        """Reset all channels to their default settings."""
        self.port.write('channel.reset("allslots")')

    @command
    def clear_errorqueue(self) -> None:
        """Clear the error queue."""
        self.port.write("errorqueue.clear()")

    @command
    def clear_dataqueue(self) -> None:
        """Clear the data queue."""
        self.port.write("dataqueue.clear()")

    # check_driver: ignore DC008 - switching the beeper on belongs to the beep, both are one action for the user
    @command(composite=True)
    def beep(self) -> None:
        """Switch the beeper on and beep for 2 s at 2400 Hz."""
        self.port.write("beeper.enable = beeper.ON")
        self.port.write("beeper.beep(2, 2400)")
