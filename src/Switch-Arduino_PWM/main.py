# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022-2026 SweepMe! GmbH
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
# * Instrument: Arduino PWM

from __future__ import annotations

import time
from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]

# Output voltage range of the PWM, mapped to the PWM values 0 to 255
MAX_VOLTAGE = 5.0
MAX_PWM_VALUE = 255


class Device(EmptyDevice):
    """Driver for the PWM output of an Arduino with the firmware Switch-Arduino_PWM.ino."""

    def __init__(self) -> None:
        """Define the returned variable and the port."""
        super().__init__()

        self.shortname = "Arduino PWM"

        self.variables = ["PWM voltage"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 9600,
            "timeout": 2,
        }

        self.idle_voltage_text: Any = "0.0"
        self.idle_voltage: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["PWM voltage in V"],
            "Idle voltage in V": "0.0",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the idle voltage; it is converted in configure()."""
        self.idle_voltage_text = parameters.get("Idle voltage in V", "0.0")

    def initialize(self) -> None:
        """Read the message that the Arduino sends after startup."""
        self._read_startup_message()

    def configure(self) -> None:
        """Set the idle voltage when the branch is entered."""
        try:
            self.idle_voltage = float(self.idle_voltage_text)
        except (TypeError, ValueError) as e:
            msg = f"Idle voltage in V '{self.idle_voltage_text}' is not a number."
            raise ValueError(msg) from e

        self.set_voltage(self.idle_voltage)

    def unconfigure(self) -> None:
        """Set the idle voltage when the branch is left."""
        self.set_voltage(self.idle_voltage)

    def apply(self) -> None:
        """Set the sweep value."""
        self.value = float(self.value)
        self.set_voltage(self.value)

    def call(self) -> list[float]:
        """Return the voltage that was set."""
        return [self.value]

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _read_startup_message(self) -> None:
        """Read the first message, which the Arduino sends after startup."""
        self.port.read()

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def set_voltage(self, voltage: Volts) -> None:
        """Set the PWM voltage; it is limited to 0 to 5 V and sent as PWM value 0 to 255."""
        voltage = min(max(voltage, 0.0), MAX_VOLTAGE)
        self.port.write(f"{int(voltage / MAX_VOLTAGE * MAX_PWM_VALUE)}")
        time.sleep(0.015)
