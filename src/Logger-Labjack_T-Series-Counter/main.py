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
# * Module: Logger
# * Instrument: LabJack T-series (high speed counters)

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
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
    names = pins.replace(" ", "").split(",")
    return [name for name in names if name]


class Device(Labjack_T_Series_BaseClass.LabjackBaseClass):
    """Driver to count pulses with the high speed counters of a LabJack T4 or T7 with LJM."""

    def __init__(self) -> None:
        """Define the variables and the attributes that are set by the GUI or during the run."""
        super().__init__()

        self.shortname = "Labjack Tx Counter"  # short name will be shown in the sequencer
        self.variables: list[str] = []
        self.units: list[str] = []
        self.plottype: list[bool] = []
        self.savetype: list[bool] = []

        self.parameters: dict[str, Any] = {}
        self.gui_parameters: dict[str, Any] = {}
        self.count_time: float = 1.0
        self.bus_correction: float = 0.0
        self.override_clock: bool = True
        self.results = np.array([])

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Counter read pins": "CIO1, CIO2",
            "Count time s": 1.0,
            "": None,
            "Bus time correction in s": 30e-6,
            "Override clock": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI values and set the returned variables, which are named after the counter pins."""
        self.gui_parameters = parameters

        port_string: str = parameters.get("Port", "")  # "T7:SN123456789"
        try:
            serial_number = int(port_string.rsplit(":SN", maxsplit=1)[-1])
        except ValueError:
            serial_number = None
        self.parameters["serial number"] = serial_number

        # SweepMe! reads the variables right after a GUI change, so they are set here
        self.variables = split_pins(parameters.get("Counter read pins", ""))
        self.units = [""] * len(self.variables)
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def configure(self) -> None:
        """Convert and check the GUI values, then switch the pins to high speed counters."""
        parameters = self.gui_parameters

        pin_names = split_pins(parameters.get("Counter read pins", ""))
        if not pin_names:
            msg = "Please specify at least one counter pin, or disable the logger."
            raise ValueError(msg)

        self.count_time = float(parameters.get("Count time s", 1.0))
        self.bus_correction = float(parameters.get("Bus time correction in s", 30e-6))
        self.override_clock = bool(parameters.get("Override clock", True))

        # CIOxxx not accepted by counter & EF pin set commands. Translate
        translation = Labjack_T_Series_BaseClass.ljm_constants.EF_DIO_NAMES[self.dev_type]  # CIO-->DIO
        counter_pins = [translation.get(pin, pin) for pin in pin_names]
        self.set_pins_to_hs_counter(counter_pins, override_clock=self.override_clock)

    def measure(self) -> None:
        """Count the pulses of all counter pins during the count time."""
        self.results = self.read_counter_pins(count_time=self.count_time, bus_correction=self.bus_correction)

    def call(self) -> list:
        """Return the counts of the counter pins in the order of the variables."""
        return list(self.results)
