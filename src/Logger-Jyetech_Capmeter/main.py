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
#
# SweepMe! driver
# * Module: Logger
# * Instrument: Jyetech Capmeter

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Farads = Annotated[float, Unit("F")]
Seconds = Annotated[float, Unit("s")]

# Bytes of one line of the meter; while more are waiting, older lines are skipped
LINE_LENGTH = 22

# Prefix letter of the capacitance -> factor
PREFIXES: dict[str, float] = {
    "p": 1e-12,
    "n": 1e-9,
    "u": 1e-6,
}


class Device(EmptyDevice):
    """Driver that reads the capacitance from the lines a Jyetech capacitance meter sends on its own."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Capmeter"

        self.variables = ["Capacitance", "Reading", "Time stamp"]
        self.units = ["F", "", "s"]
        self.plottype = [True, True, True]
        self.savetype = [True, False, False]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 5,
            "EOL": "\n\r",
            "baudrate": 38400,
        }

        self.capacitance: float = float("nan")
        self.reading_number: int = 0
        self.time_stamp: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields; the driver has none besides the port."""
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Nothing to store; the driver has no GUI fields besides the port."""

    def measure(self) -> None:
        """Read the latest line of the meter."""
        self.capacitance, self.reading_number, self.time_stamp = self.get_latest_reading()

    def call(self) -> list[float | int]:
        """Return capacitance, reading number and time stamp."""
        return [self.capacitance, self.reading_number, self.time_stamp]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("capacitance", "reading_number", "time_stamp"), reads="measurement")
    def get_latest_reading(self) -> tuple[Farads, int, Seconds]:
        """Return the capacitance in F, the reading number and the time stamp in s of the latest line of the meter.

        The meter sends a line per reading without being asked; lines that are waiting are skipped first.
        """
        while self.port.in_waiting() > LINE_LENGTH:
            debug(f"Jyetech Capmeter: {self.port.in_waiting()} bytes waiting, skipping a line.")
            self.port.read()

        answer = self.port.read()
        debug(answer)

        number, time_stamp, capacitance = answer.replace("  ", " ").split(" ")
        return float(capacitance[:-1]) * PREFIXES[capacitance[-1]], int(number), float(time_stamp)
