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
# * Module: Switch
# * Instrument: Arduino Servo

from __future__ import annotations

import math
import time
from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Degrees = Annotated[int, Unit("deg")]

# Position at power on of the firmware, used to estimate the first move time
START_POSITION = 90


class Device(EmptyDevice):
    """Driver for a servo motor driven by an Arduino with the firmware Switch-Arduino_Servo.ino."""

    def __init__(self) -> None:
        """Define the returned variable and the port."""
        super().__init__()

        self.shortname = "Arduino Servo"

        self.variables = ["Position"]
        self.units = ["deg"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 0.1,
            "EOL": "",
        }

        self.oldvalue: int = START_POSITION

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {"SweepMode": ["Motor position"]}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """The driver has no further parameters."""

    def apply(self) -> None:
        """Move to the sweep value and wait for the estimated move time."""
        self.value = int(self.value)
        self.set_position(self.value)

        # The move time grows with the angle and saturates at about 0.7 s
        time.sleep(0.7 * (1.0 - math.exp(-abs(self.oldvalue - self.value) / 30.0)) + 0.015)

        self.oldvalue = self.value

    def call(self) -> list[int]:
        """Return the position that was set."""
        return [self.value]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def set_position(self, position: Degrees) -> None:
        """Move the servo to the position, 0 to 180 degrees; the firmware hands larger values to Servo.write."""
        self.port.write(f"{position}")
