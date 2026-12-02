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
# * Instrument: EXFO MXS-9100

"""SweepMe! driver for the EXFO MXS-9100 optical switch rackmount."""

from __future__ import annotations

import re
from typing import Annotated, Any

from pysweepme import EmptyDevice, debug
from pysweepme.commands import Label, Range, Selector, command

# an input channel of the rackmount: the part of the switch the ROUTe<i> commands address
InputChannel = Annotated[int, Selector(), Range(1, None), Label("Input channel")]
# an output channel; 0 is the park position (no optical continuity)
OutputChannel = Annotated[int, Range(0, None), Label("Output channel")]

# the characters that separate the input/output pairs of a sweep value such as "1 11;5 8"
CHANNEL_DELIMITERS = [";", ":", ","]


class Device(EmptyDevice):
    """Driver for the EXFO MXS-9100 optical switch, connected over its Ethernet device server."""

    def __init__(self) -> None:
        """Define the returned variable and the port."""
        super().__init__()

        self.shortname = "MXS-9100"

        self.variables = ["Channels"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [False]

        self.port_manager = True
        self.port_types = ["TCPIP"]
        self.port_properties = {
            "TCPIP_EOLwrite": "\n",
            "TCPIP_EOLread": "\n",
        }

        self.sweep_mode: str = "Channels"
        self.port_string: str = ""
        self.channel_pairs: list[tuple[int, int]] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["Channels"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections."""
        self.sweep_mode = parameters.get("SweepMode", "Channels")
        self.port_string = parameters.get("Port", "")

    def initialize(self) -> None:
        """Park all input channels at the start of the run."""
        self.reset()

    def apply(self) -> None:
        """Connect every input channel of the sweep value to its output channel."""
        self.channel_pairs = self._parse_channel_pairs(str(self.value))
        for input_channel, output_channel in self.channel_pairs:
            self.connect_channels(input_channel, output_channel)

        # the MXS-9100 has no display, so the connected channels go to the debug log
        debug(f"EXFO MXS-9100 connected channels: {self.get_state_channels()}")

    def call(self) -> Any:  # noqa: ANN401 - the sweep value as it was set
        """Return the applied sweep value."""
        return self.value

    # ----------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the switch (*IDN?)."""
        return self.port.query("*IDN?")

    @command(returns=("operation_complete",), reads="state")
    def get_operation_complete(self) -> str:
        """Wait until all pending operations are complete and return "1" (*OPC?)."""
        return self.port.query("*OPC?")

    @command
    def reset(self) -> None:
        """Set all input channels to output channel 0, the park position without optical continuity (*RST)."""
        self.port.write("*RST")

    @command
    def close_channel(self, input_channel: InputChannel) -> None:
        """Move the input channel to the park position, where there is no optical continuity."""
        self.port.write(f"ROUT{input_channel}:CLOS")

    @command
    def open_channel(self, input_channel: InputChannel) -> None:
        """Restore the input channel from the park position to the output channel it had before it was closed."""
        self.port.write(f"ROUT{input_channel}:OPEN")

    @command
    def connect_channels(self, input_channel: InputChannel, output_channel: OutputChannel) -> None:
        """Set the input channel to the output channel."""
        self.port.write(f"ROUT{input_channel}:SCAN {output_channel}")

    @command(returns=("output_channels",), reads="setpoint")
    def get_state_channels(self) -> list[str]:
        """Return the output channel of every input channel, in input order; 0 means parked."""
        return self.port.query("ROUT:SCAN:ALL?").split(" ")

    @command(returns=("output_channel",), reads="setpoint")
    def check_input_channel(self, input_channel: InputChannel) -> int:
        """Return the output channel the input channel is set to."""
        return int(self.port.query(f"ROUT{input_channel}:SCAN?"))

    @command(returns=("input_channel",), reads="state")
    def check_output_channel(self, output_channel: OutputChannel) -> int:
        """Return the input channel that is connected to the output channel."""
        return int(self.port.query(f"ROUT:SCAN:OUT? {output_channel}"))

    @command(returns=("switch_size",), reads="state")
    def get_switch_size(self) -> tuple[int, ...]:
        """Return the dimensions of the rackmount, e.g. (4, 1, 4) for four 1x4 switches or (16, 16) for a 3D matrix."""
        return tuple(int(size) for size in self.port.query("ROUT:PATH:CAT?").split("x"))

    # ----------------------------------------------------------------------------------------------------------------
    # Helpers

    @staticmethod
    def _parse_channel_pairs(channels: str) -> list[tuple[int, int]]:
        """Split a sweep value such as "1 11;5 8" into (input channel, output channel) pairs."""
        pairs = []
        for pair in re.split("|".join(CHANNEL_DELIMITERS), channels):
            numbers = pair.split()
            if not numbers:
                continue
            if len(numbers) != 2 or not all(number.isdigit() for number in numbers):  # noqa: PLR2004 - a pair
                msg = (
                    f"The channel configuration '{pair.strip()}' of the sweep value '{channels}' must be an input "
                    "and an output channel number separated by a space, e.g. '1 11'."
                )
                raise ValueError(msg)
            pairs.append((int(numbers[0]), int(numbers[1])))
        return pairs
