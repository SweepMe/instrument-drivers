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
# * Instrument: Arduino Inputs

from __future__ import annotations

import inspect
import types
from typing import Annotated, Any

import pyfirmata.pyfirmata
from pyfirmata import ArduinoNano, util
from pysweepme.commands import Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

ANALOG_PINS = 8
DIGITAL_PINS = 14

# an analog pin of the board, 0 to 7
AnalogPin = Annotated[int, Selector()]
# a digital pin of the board, 0 to 13
DigitalPin = Annotated[int, Selector()]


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
    """Driver to read analog and digital inputs of an Arduino Nano running the StandardFirmata sketch."""

    def __init__(self) -> None:
        """Define the port type and the default parameters."""
        super().__init__()

        self.shortname = "Arduino Inputs"

        self.port_types = ["COM"]

        # a placeholder variable; apply_gui_parameters() sets one variable per selected pin
        self.variables = ["Analog0"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]

        self.port_string: str = ""
        self.analog_pins: list[int] = []
        self.digital_pins: list[int] = []
        self.board: ArduinoNano | None = None

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return one check box per analog and digital pin."""
        gui_parameters: dict[str, Any] = {}
        for i in range(ANALOG_PINS):
            gui_parameters[f"Analog{i}"] = False
        for i in range(DIGITAL_PINS):
            gui_parameters[f"Digital{i}"] = False
        return gui_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Set one variable per selected pin."""
        self.port_string = parameters.get("Port", "")

        self.analog_pins = [i for i in range(ANALOG_PINS) if parameters.get(f"Analog{i}", False)]
        self.digital_pins = [i for i in range(DIGITAL_PINS) if parameters.get(f"Digital{i}", False)]

        self.variables = [f"Analog{i}" for i in self.analog_pins] + [f"Digital{i}" for i in self.digital_pins]
        self.units = [""] * len(self.variables)
        self.plottype = [True] * len(self.variables)  # True to plot data
        self.savetype = [True] * len(self.variables)  # True to save data

    def connect(self) -> None:
        """Open the board, switch on the reporting of the analog pins and start reading the reports."""
        self.board = ArduinoNano(self.port_string)

        for i in self.analog_pins:
            self.enable_analog_reporting(i)

        it = util.Iterator(self.board)
        it.start()

    def disconnect(self) -> None:
        """Close the serial port of the board."""
        if self.board is not None:
            self.board.sp.close()

    def call(self) -> list[float | bool | None]:
        """Return the last reported values of the selected pins."""
        values: list[float | bool | None] = [self.get_analog(i) for i in self.analog_pins]
        values += [self.get_digital(i) for i in self.digital_pins]
        return values

    # --- Communication commands ---

    @command
    def enable_analog_reporting(self, pin: AnalogPin) -> None:
        """Switch on the reporting of an analog pin; its value is then updated continuously."""
        self.board.analog[pin].enable_reporting()

    @command(returns=("analog_value",), reads="last")
    def get_analog(self, pin: AnalogPin) -> float | None:
        """Return the last reported value of an analog pin between 0 and 1, None before the first report."""
        return self.board.analog[pin].read()

    @command(returns=("digital_value",), reads="last")
    def get_digital(self, pin: DigitalPin) -> bool | None:
        """Return the last value of a digital pin."""
        return self.board.digital[pin].read()
