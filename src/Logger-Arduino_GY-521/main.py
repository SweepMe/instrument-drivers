# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2020-2026 SweepMe! GmbH (sweep-me.net)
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

# The Arduino sketch (.ino file) has been created, based on a code snippet
# that was released by Michael Schoeffler with the following notice:
# (c) Michael Schoeffler 2017, http://www.mschoeffler.de
# We like to thank Michael Schoeffler for kindly providing his example.

# SweepMe! driver
# * Module: Logger
# * Instrument: Arduino GY-521

from __future__ import annotations

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice


class Device(EmptyDevice):
    """Driver for a GY-521 (MPU-6050) accelerometer and gyroscope read by an Arduino running the GY-521 sketch."""

    def __init__(self) -> None:
        """Define the port and the returned variables."""
        super().__init__()

        self.shortname = "Arduino GY-521"

        self.variables = ["Acc x", "Acc y", "Acc z", "Temperature", "Gyr x", "Gyr y", "Gyr z"]
        self.units = ["", "", "", "", "", "", ""]
        self.plottype = [True] * 7  # True to plot data
        self.savetype = [True] * 7  # True to save data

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
        """Return acceleration, temperature and rotation."""
        return list(self.read_reading())

    # --- Communication commands ---

    @command(returns=("startup_message",), reads="state")
    def read_startup_message(self) -> str:
        """Read the message the Arduino sends when its setup has finished."""
        return self.port.read()

    @command
    def request_reading(self) -> None:
        """Request acceleration, temperature and rotation."""
        self.port.write("Read?")

    @command(
        returns=(
            "acceleration_x",
            "acceleration_y",
            "acceleration_z",
            "temperature",
            "rotation_x",
            "rotation_y",
            "rotation_z",
        ),
        reads="last",
    )
    def read_reading(self) -> tuple[float, float, float, float, float, float, float]:
        """Read the raw accelerations, the temperature in °C and the raw rotation rates."""
        answer = self.port.read()
        acc_x, acc_y, acc_z, temperature, gyr_x, gyr_y, gyr_z = map(float, answer.split(","))
        return acc_x, acc_y, acc_z, temperature, gyr_x, gyr_y, gyr_z
