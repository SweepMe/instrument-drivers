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
# * Instrument: GQ GMC-300E

"""SweepMe! driver for the GQ GMC-300E Geiger counter."""

from __future__ import annotations

from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# The counts per minute come as two bytes, most significant byte first
CPM_BYTES = 2


class Device(EmptyDevice):
    """Driver for the GQ GMC-300E Geiger counter."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "GMC-300"

        self.port_manager = True
        self.port_types = ["COM"]
        # The counter answers with raw bytes without a termination character
        self.port_properties = {
            "baudrate": 57600,
            "timeout": 1.0,
            "EOL": "",
        }

        self.variables = ["Counts"]
        self.units = ["1/min"]
        self.plottype = [True]
        self.savetype = [True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.counts_per_minute: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values; the driver has none."""
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters

    def read_result(self) -> None:
        """Read the counts per minute."""
        self.counts_per_minute = self.get_counts_per_minute()

    def call(self) -> list[float]:
        """Return the counts per minute."""
        return [self.counts_per_minute]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the model and firmware version of the counter, e.g. 'GMC-300Re 4.20'."""
        self.port.write("<GETVER>>")
        return self.port.read(14)

    @command(returns=("counts_per_minute",))
    def get_counts_per_minute(self) -> float:
        """Return the counts per minute, or NaN if the counter does not answer with two bytes."""
        self.port.write("<GETCPM>>")
        answer = self.port.read(CPM_BYTES)
        if len(answer) < CPM_BYTES:
            debug(f"GMC-300E: no valid answer to <GETCPM>>: {answer!r}")
            return float("nan")
        return 256 * ord(answer[0]) + ord(answer[1])
