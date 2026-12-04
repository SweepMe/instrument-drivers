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
# * Module: Logger
# * Instrument: Advantest R6552

from __future__ import annotations

from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

# GUI mode -> command, returned variable and unit; ACV(AC+DC) F7 and ACI(AC+DC) F8 are not supported yet
MEASUREMENT_MODES = {
    "DC voltage": {"command": "F1", "variable": "DC voltage", "unit": "V"},
    "AC voltage": {"command": "F2", "variable": "AC voltage", "unit": "V"},
    "DC current": {"command": "F5", "variable": "DC current", "unit": "A"},
    "AC current": {"command": "F6", "variable": "AC current", "unit": "A"},
    "2-wire resistance": {"command": "F3", "variable": "Resistance", "unit": "Ohm"},
    "Low power 2-wire resistance": {"command": "F20", "variable": "Resistance", "unit": "Ohm"},
    "4-wire resistance": {"command": "F4", "variable": "Resistance", "unit": "Ohm"},
    "Low power 4-wire resistance": {"command": "F21", "variable": "Resistance", "unit": "Ohm"},
    "Frequency": {"command": "F50", "variable": "Frequency", "unit": "Hz"},
    "Diode": {"command": "F13", "variable": "Diode voltage", "unit": "V"},
    "Ripple V": {"command": "F15", "variable": "Ripple", "unit": "V"},
}
SAMPLING_MODES = {
    "Freerun": "M0",
    "Hold": "M1",
}
SAMPLING_RATES = {
    "Fast": "PR1",
    "Medium": "PR2",
    "Slow": "PR3",
}
AUTO_ZERO_MODES = {
    "Off": "AZ0",
    "On": "AZ1",
    "Once": "AZ2",
}
INPUT_TERMINALS = {
    "Front": "IN0",
    "Rear": "IN1",
}
# the answer starts with a header of three letters, e.g. 'NDV+1.2345E+00' (H1 data format)
HEADER_LENGTH = 3


def lookup(options: dict[str, Any], key: str, name: str) -> Any:  # noqa: ANN401
    """Return the entry of an option, or raise naming the supported options."""
    if key not in options:
        msg = f"{name} '{key}' is not supported. Use one of {list(options)}."
        raise ValueError(msg)
    return options[key]


class Device(EmptyDevice):
    """Driver for the Advantest R6552 digital multimeter."""

    def __init__(self) -> None:
        """Define the port and the default variables."""
        super().__init__()

        self.shortname = "R6552"

        self.variables = ["DC voltage"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        self.measurement_modes = MEASUREMENT_MODES
        self.sampling_modes = SAMPLING_MODES
        self.sampling_rates = SAMPLING_RATES
        self.auto_zero_modes = AUTO_ZERO_MODES
        self.input_terminals = INPUT_TERMINALS

        self.port_manager = True
        self.port_types = ["GPIB", "COM"]
        self.port_properties = {
            "timeout": 5,
        }

        self.mode: str = "DC voltage"
        self.rate: str = "Fast"
        self.sampling: str = "Freerun"
        self.auto_zero: str = "Off"
        self.port_str: str = ""
        self.input_terminal: str = "Front"
        self.val: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Mode": list(MEASUREMENT_MODES),
            "Range": ["Auto"],
            "Sampling": list(SAMPLING_MODES),
            "Rate": list(SAMPLING_RATES),
            "Auto zero": list(AUTO_ZERO_MODES),
            "Input terminal": list(INPUT_TERMINALS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the variable of the selected mode."""
        self.mode = str(parameters.get("Mode", "DC voltage"))
        self.rate = str(parameters.get("Rate", "Fast"))
        self.sampling = str(parameters.get("Sampling", "Freerun"))
        self.auto_zero = str(parameters.get("Auto zero", "Off"))
        self.port_str = str(parameters.get("Port", ""))
        self.input_terminal = str(parameters.get("Input terminal", "Front"))

        mode = MEASUREMENT_MODES.get(self.mode, {"variable": "Value", "unit": ""})
        self.variables = [mode["variable"]]
        self.units = [mode["unit"]]
        self.plottype = [True]
        self.savetype = [True]

    def initialize(self) -> None:
        """Reset the multimeter and select the data format with header."""
        self.reset()
        # the header data format gives an additional error code; H0 is no header, H2 binary data
        self.set_data_header(True)

    def configure(self) -> None:
        """Set mode, auto range, sampling rate, sampling mode, auto zero and input terminal."""
        self.set_measurement_mode(self.mode)
        self.set_autorange()
        self.set_sampling_rate(self.rate)
        self.set_sampling_mode(self.sampling)
        self.set_auto_zero(self.auto_zero)
        self.set_input_terminal(self.input_terminal)

    def measure(self) -> None:
        """Trigger a measurement."""
        self.trigger_measurement()

    def read_result(self) -> None:
        """Read the measured value."""
        self.val = self.read_value()

    def call(self) -> list[float]:
        """Return the measured value."""
        return [self.val]

    # --- Communication commands ---

    @command(kind="run")
    def reset(self) -> None:
        """Reset all parameters."""
        self.port.write("Z")

    @command
    def set_data_header(self, data_header: bool) -> None:
        """Switch the header of the measured data on (H1, with error code) or off (H0)."""
        self.port.write("H1" if data_header else "H0")

    @command
    def set_measurement_mode(self, measurement_mode: str) -> None:
        """Set the measurement mode, e.g. 'DC voltage' or '4-wire resistance'."""
        self.port.write(lookup(MEASUREMENT_MODES, measurement_mode, "Mode")["command"])

    @command(kind="run")
    def set_autorange(self) -> None:
        """Switch to auto range."""
        self.port.write("R0")

    @command
    def set_sampling_rate(self, sampling_rate: str) -> None:
        """Set the sampling rate: Fast, Medium or Slow."""
        self.port.write(lookup(SAMPLING_RATES, sampling_rate, "Rate"))

    @command
    def set_sampling_mode(self, sampling_mode: str) -> None:
        """Set the sampling mode: Freerun or Hold."""
        self.port.write(lookup(SAMPLING_MODES, sampling_mode, "Sampling"))

    @command
    def set_auto_zero(self, auto_zero: str) -> None:
        """Set the auto zero mode: Off, On or Once."""
        self.port.write(lookup(AUTO_ZERO_MODES, auto_zero, "Auto zero"))

    @command
    def set_input_terminal(self, input_terminal: str) -> None:
        """Select the front or rear input terminals."""
        self.port.write(lookup(INPUT_TERMINALS, input_terminal, "Input terminal"))

    @command(kind="run")
    def trigger_measurement(self) -> None:
        """Trigger a measurement: MD? on COM, E on GPIB (like *TRG)."""
        self.port.write("MD?" if self.port_str.startswith("COM") else "E")

    @command(returns=("value",), reads="last")
    def read_value(self) -> float:
        """Read the triggered measurement; the three header letters are removed."""
        return float(self.port.read()[HEADER_LENGTH:])
