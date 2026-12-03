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
# * Instrument: Keithley 199

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Mode = Literal[
    "Voltage DC",
    "Voltage AC",
    "Voltage AC (db)",
    "Current DC",
    "Current AC",
    "Current AC (db)",
    "Resistance",
]
MeasureRange = Literal[
    "Auto",
    "300 mV|30 mA|300 Ohm",
    "3 V|3 A|3 kOhm",
    "30 V|3 A|30 kOhm",
    "300 V|3 A|300 kOhm",
    "300 V|3 A|3 MOhm",
    "300 V|3 A|30 MOhm",
    "300 V|3 A|300 MOhm",
]
Resolution = Literal["5.5 digits (default)", "4.5 digits"]
Filter = Literal["Off", "Internal Filter", "Front Panel Filter"]

# Mode -> function command F and the unit of the reading
MODES: dict[str, str] = {
    "Voltage DC": "F0",
    "Voltage AC": "F1",
    "Voltage AC (db)": "F5",
    "Current DC": "F3",
    "Current AC": "F4",
    "Current AC (db)": "F6",
    "Resistance": "F2",
}
MODE_UNITS: dict[str, str] = {
    "Voltage DC": "V",
    "Voltage AC": "V",
    "Voltage AC (db)": "dbV",
    "Current DC": "A",
    "Current AC": "A",
    "Current AC (db)": "dbA",
    "Resistance": "Ohm",
}

# Range label -> range command R
RANGES: dict[str, str] = {
    "Auto": "R0",
    "300 mV|30 mA|300 Ohm": "R1",
    "3 V|3 A|3 kOhm": "R2",
    "30 V|3 A|30 kOhm": "R3",
    "300 V|3 A|300 kOhm": "R4",
    "300 V|3 A|3 MOhm": "R5",
    "300 V|3 A|30 MOhm": "R6",
    "300 V|3 A|300 MOhm": "R7",
}

# Displayed digits -> resolution command S
RESOLUTIONS: dict[str, str] = {
    "5.5 digits (default)": "S1",
    "4.5 digits": "S0",
}

# Filter -> filter command P. The front panel filter averages a fixed number of samples, the internal filter uses
# settings that depend on range and mode (see the manual).
FILTERS: dict[str, str] = {
    "Off": "P0",
    "Internal Filter": "P1",
    "Front Panel Filter": "P2",
}


class Device(EmptyDevice):
    """Driver for the Keithley 199 digital multimeter."""

    def __init__(self) -> None:
        """Define the port; the variable depends on the mode and is set in apply_gui_parameters."""
        super().__init__()

        self.shortname = "Keithley_199"

        # Variable of the default mode; apply_gui_parameters sets the one of the selected mode
        self.variables = ["Voltage DC"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB"]

        self.port_properties = {
            # needed for long integration times
            "timeout": 10,
        }

        # GUI parameters, as given; configure() checks them
        self.mode: str = "Voltage DC"
        self.range: str = "Auto"
        self.resolution: str = "5.5 digits (default)"
        self.filter: str = "Off"
        self.port_string: str = ""

        self.data: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Mode": list(MODES),
            "Range": list(RANGES),
            "Resolution": list(RESOLUTIONS),
            "Filter": list(FILTERS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI and set the variable of the selected mode."""
        self.mode = parameters.get("Mode", "Voltage DC")
        self.range = parameters.get("Range", "Auto")
        self.resolution = parameters.get("Resolution", "5.5 digits (default)")
        self.filter = parameters.get("Filter", "Off")
        self.port_string = parameters.get("Port", "")

        # The variable is named after the mode
        self.variables = [self.mode]
        self.units = [MODE_UNITS.get(self.mode, "")]
        self.plottype = [True]
        self.savetype = [True]

    def initialize(self) -> None:
        """Set the GPIB end of line handling of the instrument."""
        self.set_eoi_bus_hold_off(2)
        self.set_terminator(0)

    def configure(self) -> None:
        """Check the GUI values, then set output format, mode, range, resolution, filter and the trigger."""
        for key, value, choices in (
            ("Mode", self.mode, MODES),
            ("Range", self.range, RANGES),
            ("Resolution", self.resolution, RESOLUTIONS),
            ("Filter", self.filter, FILTERS),
        ):
            if value not in choices:
                msg = f"{key} '{value}' is not supported. Choose one of {', '.join(choices)}."
                raise ValueError(msg)

        self.set_data_format(1)
        self.set_measurement_mode(self.mode)
        self.set_measure_range(self.range)
        self.set_resolution(self.resolution)
        self.set_filter(self.filter)
        self.prepare_single_trigger()

    def unconfigure(self) -> None:
        """Set the trigger back to continuous."""
        self.set_continuous_trigger()

    def measure(self) -> None:
        """Trigger a measurement and read the reading."""
        self.data = self.get_reading()

    def call(self) -> list[float]:
        """Return the reading."""
        return [self.data]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands. Each command ends with X, which makes the instrument execute the commands it received.

    @command
    def set_eoi_bus_hold_off(self, eoi_bus_hold_off: Annotated[int, Range(0, 3)]) -> None:
        """Set the EOI and bus hold-off mode (K0 to K3, see the manual); the driver uses K2."""
        self.port.write(f"K{eoi_bus_hold_off}X")

    @command
    def set_terminator(self, terminator: Annotated[int, Range(0, 3)]) -> None:
        """Set the terminator of the readings (Y0: CR LF)."""
        self.port.write(f"Y{terminator}X")

    @command
    def set_data_format(self, data_format: Annotated[int, Range(0, 1)]) -> None:
        """Set the data format of the readings (G1: the value without prefix)."""
        self.port.write(f"G{data_format}X")

    @command
    def set_measurement_mode(self, measurement_mode: Mode) -> None:
        """Set the measurement function."""
        self.port.write(f"{MODES[measurement_mode]}X")

    @command
    def set_measure_range(self, measure_range: MeasureRange) -> None:
        """Set the measurement range; each range is given for voltage, current and resistance."""
        self.port.write(f"{RANGES[measure_range]}X")

    @command
    def set_resolution(self, resolution: Resolution) -> None:
        """Set the displayed digits; the readings over GPIB always have 6.5 digits."""
        self.port.write(f"{RESOLUTIONS[resolution]}X")

    @command
    def set_filter(self, filter_mode: Filter) -> None:
        """Set the filter: off, the internal filter or the front panel filter."""
        self.port.write(f"{FILTERS[filter_mode]}X")

    @command
    def prepare_single_trigger(self) -> None:
        """Prepare the single trigger, sent as "T05" without X so that it does not trigger yet."""
        self.port.write("T05")

    @command
    def set_continuous_trigger(self) -> None:
        """Set the trigger to continuous (T0)."""
        self.port.write("T0X")

    @command(returns=("reading",))
    def get_reading(self) -> float:
        """Trigger a measurement with X and return the reading in the unit of the mode."""
        return float(self.port.query("X"))
