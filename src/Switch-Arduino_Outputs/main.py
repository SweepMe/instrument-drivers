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
# * Instrument: Arduino Outputs

from __future__ import annotations

import inspect
import types
from typing import Annotated, Any

import pyfirmata.pyfirmata
from pyfirmata import ArduinoNano
from pysweepme.commands import Range, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# Output value: 0 or 1 for a digital output, 0 to 1 as duty cycle for a PWM output
OutputValue = Annotated[float, Range(0, 1)]

PINS = [f"Digital{i}" for i in range(14)]


def _getargspec(func: object) -> inspect.FullArgSpec:
    """Return the argument specification of a function, as inspect.getargspec did before Python 3.11."""
    return inspect.getfullargspec(func)


# pyFirmata 1.1.0 calls inspect.getargspec, which was removed in Python 3.11. Only pyfirmata's own reference to the
# inspect module is replaced by a copy that has it; the inspect module of the interpreter is not changed.
if not hasattr(pyfirmata.pyfirmata.inspect, "getargspec"):
    _inspect_for_pyfirmata = types.ModuleType("inspect")
    _inspect_for_pyfirmata.__dict__.update(inspect.__dict__)
    _inspect_for_pyfirmata.getargspec = _getargspec
    pyfirmata.pyfirmata.inspect = _inspect_for_pyfirmata


class Device(EmptyDevice):
    """Driver for the digital outputs of an Arduino Nano with the StandardFirmata firmware, using pyFirmata."""

    def __init__(self) -> None:
        """Define the port; pyFirmata opens the COM port itself."""
        super().__init__()

        self.shortname = "Arduino Inputs"

        # Variable of the default pin; apply_gui_parameters sets the one of the selection
        self.variables = ["Digital0"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]

        self.port_types = ["COM"]

        # GUI parameters, as given; the pin is checked in connect()
        self.port_string: str = ""
        self.pin_label: str = "Digital0"
        self.pin_mode: str = "o"  # "o" digital output, "p" PWM output

        self.pin_number: int = 0
        self.board: Any = None
        self.pin: Any = None
        self.val: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["Output"],
            "Pin": PINS,
            "PWM": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI and set the variable named after the pin."""
        self.port_string = parameters.get("Port", "")
        self.pin_label = str(parameters.get("Pin", "Digital0"))
        self.pin_mode = "p" if parameters.get("PWM", False) else "o"

        self.variables = [self.pin_label]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]

    def connect(self) -> None:
        """Open the board and get the pin as digital or PWM output."""
        try:
            self.pin_number = int(self.pin_label.split(" ")[0][7:])
        except ValueError as e:
            msg = f"Pin '{self.pin_label}' is not supported. Choose one of Digital0 to Digital13."
            raise ValueError(msg) from e

        self.board = ArduinoNano(self.port_string)
        self.pin = self.board.get_pin(f"d:{self.pin_number}:{self.pin_mode}")

    def disconnect(self) -> None:
        """Close the COM port of the board, if it was opened."""
        if self.board is not None:
            self.board.sp.close()

    def apply(self) -> None:
        """Set the sweep value, limited to 0 to 1."""
        self.val = max(0, min(1, float(self.value)))
        self.set_output_value(self.val)

    def call(self) -> float:
        """Return the value that was set."""
        return self.val

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def set_output_value(self, output_value: OutputValue) -> None:
        """Set the output: 0 or 1 for a digital output, the duty cycle 0 to 1 for a PWM output."""
        self.pin.write(output_value)
