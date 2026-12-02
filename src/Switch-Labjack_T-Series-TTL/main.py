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
# * Instrument: LabJack T-series (digital outputs)

from __future__ import annotations

from pathlib import Path
from typing import Any

from pysweepme import load_source

main_path = Path(__file__).resolve().parent
driver_name = main_path.name

# Each driver gets a module name that depends on the driver name, so that every LabJack driver imports its own copy
# of the base class, which reduces friction when the drivers carry different versions of it.
Labjack_T_Series_BaseClass = load_source(
    driver_name + ".BaseClass",
    str(main_path / "Labjack_T_Series_BaseClass.py"),
)


def split_pins(pins: str) -> list[str]:
    """Return the pin names of a comma separated text, without spaces and empty entries."""
    return pins.replace(" ", "").split(",") if pins.replace(" ", "") else []


class Device(Labjack_T_Series_BaseClass.LabjackBaseClass):
    """Driver to set the digital pins of a LabJack T4 or T7 to high or low with LJM."""

    def __init__(self) -> None:
        """Define the variables and the attributes that are set by the GUI or during the run."""
        super().__init__()

        self.shortname = "Labjack TTL"  # short name will be shown in the sequencer
        self.variables: list[str] = []
        self.units: list[str] = []
        self.plottype: list[bool] = []
        self.savetype: list[bool] = []

        self.parameters: dict[str, Any] = {}
        self.gui_parameters: dict[str, Any] = {}
        self.output_pins: list[str] = []
        self.initial_state: int = 0
        self.final_state: int = 0
        self.sweepmode: str = "None"

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Output pins": "EIO0, CIO1",
            "State (start)": ["High", "Low"],
            "State (end)": ["High", "Low"],
            "SweepMode": ["None", "Output"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI values and set the returned variables, which are named after the output pins."""
        self.gui_parameters = parameters

        port_string = parameters.get("Port", "")  # "T7:SN123456789"
        try:
            serial_number = int(port_string.rsplit(":SN", maxsplit=1)[-1])
        except ValueError:
            serial_number = None
        self.parameters["serial number"] = serial_number

        self.sweepmode = parameters.get("SweepMode", "None")

        # SweepMe! reads the variables right after a GUI change, so they are set here
        self.variables = split_pins(parameters.get("Output pins", ""))
        self.units = [""] * len(self.variables)
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def configure(self) -> None:
        """Convert the GUI values and set the output pins to the state at the start."""
        parameters = self.gui_parameters

        self.output_pins = split_pins(parameters.get("Output pins", ""))
        self.initial_state = 1 if parameters.get("State (start)", "High") == "High" else 0
        self.final_state = 1 if parameters.get("State (end)", "High") == "High" else 0

        self._set_output_pins(self.initial_state)

    def unconfigure(self) -> None:
        """Set the output pins to the state at the end."""
        self._set_output_pins(self.final_state)

    def apply(self) -> None:
        """Set the output pins to the value of the sweep if the sweep mode is 'Output'."""
        allowed = [1, 0, "High", "Low", "1", "0"]

        if self.sweepmode == "Output":
            output_state = self.value
            if output_state in [1, "High", "1"]:
                self._set_output_pins(1)
            elif output_state in [0, "Low", "0"]:
                self._set_output_pins(0)
            else:
                msg = f"Invalid output state {output_state}, please use one of {allowed}."
                raise ValueError(msg)

    def call(self) -> list:
        """Return the states of the output pins, 1 for high, 0 for low, in the order of the variables."""
        pin_states = self.read_DIO_states()
        return [pin_states[pin_name] for pin_name in self.output_pins]

    def _set_output_pins(self, state: int) -> None:
        """Set all output pins to high (1) or low (0)."""
        pins_high = self.output_pins if state else []
        pins_low = [] if state else self.output_pins
        self.set_digital_IO(pin_names_high=pins_high, pin_names_low=pins_low, pins_names_inputs=[])
