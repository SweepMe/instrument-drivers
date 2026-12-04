# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2018-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Arduino DHTxx

from __future__ import annotations

from typing import Annotated

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Percent = Annotated[float, Unit("%")]
Celsius = Annotated[float, Unit("°C")]


class Device(EmptyDevice):
    """Driver for a DHT22 or DHT11 humidity and temperature sensor read by an Arduino running the DHTxx sketch."""

    def __init__(self) -> None:
        """Define the port and the returned variables."""
        super().__init__()

        self.shortname = "Arduino DHTxx"

        self.variables = ["Humidity", "Temperature"]
        self.units = ["%", "C"]
        self.plottype = [True, True]  # True to plot data
        self.savetype = [True, True]  # True to save data

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 3,
            "EOL": "\n",
        }

    def initialize(self) -> None:
        """Read out the initialization string sent by the Arduino."""
        self.read_startup_message()

    def measure(self) -> None:
        """Request a reading."""
        self.request_reading()

    def call(self) -> list[float]:
        """Return humidity and temperature."""
        humidity, temperature = self.read_reading()
        return [humidity, temperature]

    # --- Communication commands ---

    @command(returns=("startup_message",), reads="state")
    def read_startup_message(self) -> str:
        """Read the message the Arduino sends when its setup has finished."""
        return self.port.read()

    @command
    def request_reading(self) -> None:
        """Request humidity and temperature."""
        self.port.write("Read?")

    @command(returns=("humidity", "temperature"), reads="last")
    def read_reading(self) -> tuple[Percent, Celsius]:
        """Read the echo of the request, then the humidity in % and the temperature in °C."""
        # the Arduino echoes the request first; if it answers anything else, it is skipped as well
        self.port.read()
        answer = self.port.read()
        humidity, temperature = map(float, answer.split(","))
        return humidity, temperature
