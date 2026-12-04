# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2025-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Datron 10x1/10x2

"""SweepMe! driver for the Datron 1061/1062/1065 digital multimeters."""

from __future__ import annotations

from typing import Any, Literal

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

MeasurementFunction = Literal[
    "Voltage DC",
    "Voltage AC",
    "Voltage DC+AC",
    "Current DC",
    "Current AC",
    "Current DC+AC",
    "Resistance",
]
MeasurementRange = Literal[
    "Auto",
    "10 Ohm",
    "100 mV/uA/Ohm",
    "1 V/mA/kOhm",
    "10 V/mA/kOhm",
    "100 V/mA/kOhm",
    "1000 V/mA/kOhm",
    "10 MOhm",
]

# Mode label -> function command and unit. The switch between 2-wire and 4-wire resistance measurement happens on
# plugging in the cables (1065/1065A) or with the switch on the front panel.
MODES: dict[str, str] = {
    "Voltage DC": "F3",
    "Voltage AC": "F2",
    "Voltage DC+AC": "F6",
    "Current DC": "F5",
    "Current AC": "F4",
    "Current DC+AC": "F7",
    "Resistance": "F1",
}
MODE_UNITS: dict[str, str] = {
    "Voltage DC": "V",
    "Voltage AC": "V",
    "Voltage DC+AC": "V",
    "Current DC": "A",
    "Current AC": "A",
    "Current DC+AC": "A",
    "Resistance": "Ohm",
}

# Range label -> range command
RANGES: dict[str, str] = {
    "Auto": "R0",
    "10 Ohm": "R1",
    "100 mV/uA/Ohm": "R2",
    "1 V/mA/kOhm": "R3",
    "10 V/mA/kOhm": "R4",
    "100 V/mA/kOhm": "R5",
    "1000 V/mA/kOhm": "R6",
    "10 MOhm": "R7",
}
# Outside the resistance mode the instrument silently uses the next valid range instead of these
RESISTANCE_ONLY_RANGES: list[str] = ["10 Ohm", "10 MOhm"]

INPUTS: dict[str, bool] = {"Front": False, "Rear": True}
OFF_ON: dict[str, bool] = {"Off": False, "On": True}

# First characters of a result that mark the AC and DC-coupled AC modes instead of a sign
MODE_MARKERS = ("~", "#")


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the Datron 1061/1062/1065 digital multimeters."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "DATRON10x1"

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            # needed for long integration times, model dependent; adjust if required
            "timeout": 10,
            "delay": 0.1,
        }

        self.variables = ["Voltage DC"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.mode: str = "Voltage DC"
        self.measurement_range: str = "Auto"
        self.rear_input: bool = False
        self.high_resolution: bool = False
        self.ac_filter: bool = False
        self.result: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Input Select": list(INPUTS),
            "Mode": list(MODES),
            "Range": list(RANGES),
            "High-Resolution": list(OFF_ON),
            "Filter": list(OFF_ON),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")

        # One variable named after the mode, e.g. "Voltage DC"
        mode = parameters.get("Mode", "Voltage DC")
        self.variables = [mode]
        self.units = [MODE_UNITS.get(mode, "")]
        self.plottype = [True]
        self.savetype = [True]

    def initialize(self) -> None:
        """Keep the settings made on the instrument; a device clear (DCL) is not sent."""

    def configure(self) -> None:
        """Check the GUI parameters, set output format, input, mode, range, resolution, filter and trigger hold."""
        parameters = self.gui_parameters
        self.rear_input = lookup(INPUTS, "Input Select", parameters.get("Input Select", "Front"))
        self.mode = parameters.get("Mode", "Voltage DC")
        lookup(MODES, "Mode", self.mode)
        self.measurement_range = parameters.get("Range", "Auto")
        lookup(RANGES, "Range", self.measurement_range)
        if self.measurement_range in RESISTANCE_ONLY_RANGES and self.mode != "Resistance":
            msg = f"Range '{self.measurement_range}' is only available in the mode Resistance, not in '{self.mode}'."
            raise ValueError(msg)
        self.high_resolution = lookup(OFF_ON, "High-Resolution", parameters.get("High-Resolution", "Off"))
        self.ac_filter = lookup(OFF_ON, "Filter", parameters.get("Filter", "Off"))

        self.set_scientific_output()
        self.set_rear_input(self.rear_input)
        self.set_measurement_function(self.mode)  # type: ignore[arg-type] - checked by lookup above
        self.set_measurement_range(self.measurement_range)  # type: ignore[arg-type] - checked by lookup above
        self.set_high_resolution(self.high_resolution)
        self.set_ac_filter(self.ac_filter)
        # Wait for a trigger from the driver during the measurement
        self.set_trigger_hold(True)

    def unconfigure(self) -> None:
        """Return to internal trigger, so that the display shows self-triggered measurements again."""
        self.set_trigger_hold(False)

    def measure(self) -> None:
        """Trigger a single measurement."""
        self.trigger()

    def read_result(self) -> None:
        """Read the result of the measurement."""
        self.result = self.get_measurement()

    def call(self) -> list[float]:
        """Return the measured value."""
        return [self.result]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def set_scientific_output(self) -> None:
        """Set the data output to ASCII in scientific notation (O0)."""
        self.port.write("O0")

    @command
    def set_rear_input(self, rear_input: bool) -> None:
        """Select the rear (True) or the front (False) input."""
        self.port.write("I1" if rear_input else "I0")

    @command
    def set_measurement_function(self, measurement_function: MeasurementFunction) -> None:
        """Set the measurement function, e.g. Voltage DC."""
        self.port.write(MODES[measurement_function])

    @command
    def set_measurement_range(self, measurement_range: MeasurementRange) -> None:
        """Set the range; 10 Ohm and 10 MOhm exist only for resistance measurements."""
        self.port.write(RANGES[measurement_range])

    @command
    def set_high_resolution(self, high_resolution: bool) -> None:
        """Switch the high resolution on or off; via GPIB this is separate from the filter, unlike the front panel."""
        self.port.write("A2" if high_resolution else "A0")

    @command
    def set_ac_filter(self, ac_filter: bool) -> None:
        """Switch the AC filter on or off."""
        self.port.write("C1" if ac_filter else "C0")

    @command
    def set_trigger_hold(self, trigger_hold: bool) -> None:
        """Hold the trigger for single measurements (True) or trigger internally (False)."""
        self.port.write("T2" if trigger_hold else "T0")

    @command
    def trigger(self) -> None:
        """Trigger a single measurement; '@' is accepted as well."""
        self.port.write("J")

    @command(returns=("measurement",), reads="last")
    def get_measurement(self) -> float:
        """Read the result of the last measurement, without its unit character and mode marker."""
        # check_driver: ignore DC014 - the measurement is triggered with J in measure, the result read here
        answer = self.port.read()[:-1]
        if answer.startswith(MODE_MARKERS):
            answer = answer[1:]
        return float(answer)
