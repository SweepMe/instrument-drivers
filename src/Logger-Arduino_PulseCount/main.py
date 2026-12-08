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
# * Module: Logger
# * Instrument: Arduino PulseCount

from __future__ import annotations

import time
from typing import Annotated

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Microseconds = Annotated[int, Unit("µs")]

# without a new pulse for this time in s, the frequency is 0; frequencies below 0.5 Hz cannot be measured correctly
PULSE_TIMEOUT_S = 2.0


class Device(EmptyDevice):
    """Driver for an Arduino running the PulseCount sketch: counts pulses and measures their frequency."""

    def __init__(self) -> None:
        """Define the port and the returned variables."""
        super().__init__()

        self.shortname = "Pulse count"

        self.variables = ["Count", "Frequency"]
        self.units = ["", "Hz"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 3,
            "EOL": "\n",
            "baudrate": 57600,
        }

        self.last_time: float = 0.0
        self.last_count: int = 0

    def initialize(self) -> None:
        """Read out the initialization string sent by the Arduino."""
        self.read_startup_message()

    def configure(self) -> None:
        """Reset the time and count of the last pulse."""
        self.last_time = time.time()
        self.last_count = 0

    def measure(self) -> None:
        """Request count and pulse duration."""
        self.request_reading()

    def call(self) -> list[float]:
        """Return the count and the frequency of the pulses."""
        count, duration_us = self.read_reading()
        duration = duration_us / 1e6  # transformation from µs to s

        frequency = self.convert_frequency(duration)

        # frequencies below 0.5 Hz cannot be correctly measured
        if time.time() - self.last_time > PULSE_TIMEOUT_S:
            frequency = 0.0

        if count != self.last_count:
            self.last_time = time.time()
            self.last_count = count

        # first readings are unreliable if there are not at least 2 counts
        if count <= 1:
            frequency = 0.0

        return [count, frequency]

    @staticmethod
    def convert_frequency(duration: float) -> float:
        """Return the frequency for a duration between two pulses in s, 0 for a duration of 0."""
        if duration > 0.0:
            return 1.0 / duration
        return 0.0

    # --- Communication commands ---

    @command(returns=("startup_message",), reads="state")
    def read_startup_message(self) -> str:
        """Read the message the Arduino sends when its setup has finished."""
        return self.port.read()

    @command
    def request_reading(self) -> None:
        """Request the count and the duration between the last two pulses."""
        self.port.write("R")

    @command(returns=("count", "pulse_duration"), reads="last")
    def read_reading(self) -> tuple[int, Microseconds]:
        """Read the number of pulses and the duration between the last two pulses in µs."""
        answer = self.port.read()  # reading duration between two pulses in µs
        count, duration_us = map(int, answer.split(","))
        return count, duration_us
