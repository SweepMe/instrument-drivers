# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: PC Gamepad

from __future__ import annotations

from typing import Any

import XInput
from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

# Variable name -> button name of XInput
BUTTONS: dict[str, str] = {
    "A": "A",
    "B": "B",
    "X": "X",
    "Y": "Y",
    "LB": "LEFT_SHOULDER",
    "RB": "RIGHT_SHOULDER",
    "UP": "DPAD_UP",
    "DOWN": "DPAD_DOWN",
    "LEFT": "DPAD_LEFT",
    "RIGHT": "DPAD_RIGHT",
}
TRIGGERS = ["LT", "RT"]
STICKS = ["SL x", "SL y", "SR x", "SR y"]


class Device(EmptyDevice):
    """Driver that reads buttons, triggers and sticks of an XInput gamepad, e.g. an Xbox controller."""

    def __init__(self) -> None:
        """Define the returned variables; the gamepad is chosen by its index in the Port field."""
        super().__init__()

        self.shortname = "Gamepad"

        self.variables = [*BUTTONS, *TRIGGERS, *STICKS]
        self.units = ["" for _ in self.variables]
        self.plottype = [True for _ in self.variables]
        self.savetype = [True for _ in self.variables]

        # Index of the gamepad, 0 to 3, as listed by find_ports
        self.port_string: str = ""
        self.port_index: int = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields; the driver has none besides the port."""
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the gamepad index of the Port field."""
        self.port_string = parameters.get("Port", "")

    def find_ports(self) -> list[str]:
        """Return the indices of the connected gamepads."""
        return [str(index) for index, connected in enumerate(XInput.get_connected()) if connected]

    def connect(self) -> None:
        """Check the gamepad index."""
        try:
            self.port_index = int(self.port_string)
        except ValueError as e:
            msg = f"Port '{self.port_string}' is not a gamepad index. Press 'Find ports' and choose one."
            raise ValueError(msg) from e

    def call(self) -> list[Any]:
        """Return the buttons, the triggers and the sticks."""
        buttons, triggers, sticks = self.get_gamepad_state()
        return [*buttons, *triggers, *sticks]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("buttons", "triggers", "sticks"), reads="measurement")
    def get_gamepad_state(self) -> tuple[list[bool], tuple[float, float], tuple[float, float, float, float]]:
        """Return the gamepad state of one moment.

        Returns:
            The buttons A, B, X, Y, LB, RB, UP, DOWN, LEFT, RIGHT, True if pressed; the triggers LT and RT from 0 to 1;
            the sticks as left x, left y, right x, right y from -1 to 1.
        """
        state = XInput.get_state(self.port_index)
        button_values = XInput.get_button_values(state)
        buttons = [button_values[button_name] for button_name in BUTTONS.values()]
        left_trigger, right_trigger = XInput.get_trigger_values(state)
        (left_x, left_y), (right_x, right_y) = XInput.get_thumb_values(state)
        return buttons, (left_trigger, right_trigger), (left_x, left_y, right_x, right_y)
