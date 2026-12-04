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
# * Instrument: Arduino StepMotor

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

RoundsPerMinute = Annotated[int, Unit("rpm"), Range(1, None)]

# Sweep mode -> sweep value of one full round
ROUND_VALUES: dict[str, int] = {
    "Angle in deg": 360,
    "Motor position in steps": 200,
}

STEPS_PER_ROUND_OPTIONS = ["200", "100", "2048"]


class Device(EmptyDevice):
    """Driver for a stepper motor driven by an Arduino with the firmware Switch-Arduino_StepMotor.ino."""

    def __init__(self) -> None:
        """Define the port; the variable is set in apply_gui_parameters."""
        super().__init__()

        self.shortname = "Arduino StepMotor"

        # Variable of the default sweep mode; apply_gui_parameters sets the one of the selection
        self.variables = ["Angle in deg"]
        self.units = ["Angle in de"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "EOL": "\n",
            "timeout": 10,  # long timeout to ensure that even larger step procedures can be done
        }

        # GUI parameters, as given; configure() converts and checks them
        self.sweepmode: str = "Angle in deg"
        self.speed_text: Any = 100
        self.steps_per_round_text: Any = "200"

        # Converted values
        self.speed: int = 100
        self.steps_per_round: int = 200
        self.conversion_factor: int = 360

        self.actual_position: int = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": list(ROUND_VALUES),
            "Speed in RPMs": 100,
            "Steps per round": STEPS_PER_ROUND_OPTIONS,
            "Go to start afterwards": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI and set the variable of the sweep mode."""
        self.sweepmode = parameters.get("SweepMode", "Angle in deg")
        self.speed_text = parameters.get("Speed in RPMs", 100)
        self.steps_per_round_text = parameters.get("Steps per round", "200")

        # Name and unit are cut from the sweep mode as in earlier versions; the unit loses the last character
        self.variables = [self.sweepmode.split(" [")[0]]
        self.units = [self.sweepmode.split(" [")[-1][:-1]]
        self.plottype = [True]
        self.savetype = [True]

    def initialize(self) -> None:
        """Read the message that the Arduino sends after startup."""
        self._read_startup_message()

    def configure(self) -> None:
        """Convert and check the GUI values, then set speed and steps per round."""
        if self.sweepmode not in ROUND_VALUES:
            msg = f"SweepMode '{self.sweepmode}' is not supported. Choose one of {', '.join(ROUND_VALUES)}."
            raise ValueError(msg)
        try:
            self.speed = int(self.speed_text)
            self.steps_per_round = int(self.steps_per_round_text)
        except (TypeError, ValueError) as e:
            msg = "Speed in RPMs and Steps per round must be integers."
            raise ValueError(msg) from e

        # Angle: a round is 360 deg; motor position: a round is the steps per round
        self.conversion_factor = 360 if self.sweepmode == "Angle in deg" else self.steps_per_round

        self.set_speed(self.speed)
        self.set_steps_per_round(self.steps_per_round)

    def apply(self) -> None:
        """Move by the steps from the current position to the sweep value."""
        steps_to_go = int(float(self.value) / self.conversion_factor * self.steps_per_round) - self.actual_position

        if steps_to_go != 0:
            self.move_steps(steps_to_go)
            self.actual_position += steps_to_go

    def call(self) -> list[Any]:
        """Return the sweep value."""
        return [self.value]

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _read_startup_message(self) -> None:
        """Read the message "Ready to use" that the Arduino sends after startup."""
        debug(self.port.read())

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def set_speed(self, speed: RoundsPerMinute) -> None:
        """Set the speed in rounds per minute; the firmware echoes it."""
        self.port.query(f"Speed={speed}")

    @command
    def set_steps_per_round(self, steps_per_round: Annotated[int, Range(1, None)]) -> None:
        """Set the number of steps of one round of the motor; the firmware echoes it."""
        self.port.query(f"Type={steps_per_round}")

    @command
    def move_steps(self, steps: int) -> None:
        """Move by a number of steps, negative backwards; waits until the firmware reports the new position."""
        debug(self.port.query(f"Step={steps}"))  # the steps that the firmware detected
        debug(self.port.read())  # the new position
