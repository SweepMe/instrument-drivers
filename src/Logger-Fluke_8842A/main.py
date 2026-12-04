# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022 Gennaro Tortone (Istituto Nazionale di Fisica Nucleare - Sezione di Napoli - tortone@na.infn.it)
# Copyright (c) 2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Fluke 8842A

"""SweepMe! Logger driver for the Fluke 8842A digital multimeter."""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

from pysweepme.commands import Range, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Function = Literal["F1", "F2", "F3", "F4", "F5", "F6"]
MeasurementRange = Literal["R0", "R1", "R2", "R3", "R4", "R5", "R6", "R8"]
ReadingRate = Literal["S0", "S1", "S2"]
TriggerMode = Literal["T0", "T1", "T2", "T3", "T4"]
SrqMask = Annotated[int, Range(0, 63)]

# Measurement modes: function command, output variable and unit
MEASUREMENT_MODES: dict[str, dict[str, str]] = {
    "DC voltage": {
        "command": "F1",
        "variable": "DC voltage",
        "unit": "V",
    },
    "AC voltage": {
        "command": "F2",
        "variable": "AC voltage",
        "unit": "V",
    },
    "2-wire resistance": {
        "command": "F3",
        "variable": "Resistance",
        "unit": "Ohm",
    },
    "4-wire resistance": {
        "command": "F4",
        "variable": "Resistance",
        "unit": "Ohm",
    },
    "DC current": {
        "command": "F5",
        "variable": "DC current",
        "unit": "A",
    },
    "AC current": {
        "command": "F6",
        "variable": "AC current",
        "unit": "A",
    },
}

# Range commands
MEASUREMENT_RANGES: dict[str, str] = {
    "Autorange ON": "R0",
    "200 mV, 200 Ohm": "R1",
    "2 V, 2 kOhm": "R2",
    "20 V, 20 kOhm": "R3",
    "200 V, 200 kOhm, 200 mA": "R4",
    "1000 V DC, 700 V AC, 2 MOhm, 2000 mA": "R5",
    "20 MOhm": "R6",
    "20 mV, 20 Ohm": "R8",
}

# Reading rate commands
SAMPLING_RATES: dict[str, str] = {
    "Fast": "S2",
    "Medium": "S1",
    "Slow": "S0",
}

# Trigger mode commands: T1 with and T3 without the settling delay after an external trigger
TRIGGER_MODES: dict[str, str] = {
    "Auto": "T0",
    "External with settling delay": "T1",
    "External without settling delay": "T3",
}

OVERRANGE_BIT = 1 << 0
"""Bit of the serial poll register that is set when the reading is out of range."""

DATA_AVAILABLE_BIT = 1 << 5
"""Bit of the serial poll register that is set when a reading is in the output buffer."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """SweepMe! Logger driver for the Fluke 8842A digital multimeter (GPIB)."""

    def __init__(self) -> None:
        """Initialize driver parameters."""
        super().__init__()

        self.shortname = "Fluke8842A"

        self.variables = ["DC voltage", "overrange"]
        self.units = ["V", "bool"]
        self.plottype = [True, False]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "timeout": 5,
        }

        # Time in s until an external trigger must happen
        self.trigger_timeout_s: float = 30.0

        # Measurement parameters set via the GUI
        self.gui_parameters: dict[str, Any] = {}
        self.function: str = "F1"
        self.measurement_range: str = "R0"
        self.reading_rate: str = "S2"
        self.trigger_mode: str = "T0"

        # Results
        self.reading: float = float("nan")
        self.overrange: int = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002 - fixed GUI
        """Return the GUI parameters of the driver."""
        return {
            "Mode": list(MEASUREMENT_MODES),
            "Rate": list(SAMPLING_RATES),
            "Range": list(MEASUREMENT_RANGES),
            "Trigger": list(TRIGGER_MODES),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters

        mode = MEASUREMENT_MODES.get(parameters.get("Mode", "DC voltage"), MEASUREMENT_MODES["DC voltage"])
        self.variables = [mode["variable"], "overrange"]
        self.units = [mode["unit"], "bool"]
        self.plottype = [True, False]
        self.savetype = [True, True]

    def initialize(self) -> None:
        """Reset the instrument, enable the reading suffix and the service requests used for the readout."""
        self.reset()
        self.clear_error_register()
        self.set_suffix(suffix=True)
        # SRQ on overrange (status byte bit 0) and data available (status byte bit 5)
        self.set_srq_mask(17)

    def configure(self) -> None:
        """Convert and check the GUI values, then write them to the instrument."""
        parameters = self.gui_parameters
        self.function = lookup(MEASUREMENT_MODES, "Mode", parameters.get("Mode", "DC voltage"))["command"]
        self.measurement_range = lookup(MEASUREMENT_RANGES, "Range", parameters.get("Range", "Autorange ON"))
        self.reading_rate = lookup(SAMPLING_RATES, "Rate", parameters.get("Rate", "Fast"))
        self.trigger_mode = lookup(TRIGGER_MODES, "Trigger", parameters.get("Trigger", "Auto"))

        self.set_function(self.function)
        self.set_range(self.measurement_range)
        self.set_reading_rate(self.reading_rate)
        self.set_trigger_mode(self.trigger_mode)

    def read_result(self) -> None:
        """Wait for a reading (with an external trigger up to the trigger timeout) and read it."""
        data_available = True
        status_byte = self.get_status_byte()
        if self.trigger_mode != "T0":
            elapsed_s = 0.0
            data_available = False
            while elapsed_s < self.trigger_timeout_s:
                status_byte = self.get_status_byte()
                if status_byte & DATA_AVAILABLE_BIT:
                    data_available = True
                    break
                if self.is_run_stopped():
                    self.reading = float("nan")
                    self.overrange = 0
                    return
                time.sleep(0.5)
                elapsed_s += 0.5

        if not data_available:
            msg = f"No external trigger within the trigger timeout of {self.trigger_timeout_s} s."
            raise TimeoutError(msg)

        self.reading = self.fetch_reading()
        self.overrange = status_byte & OVERRANGE_BIT

    def call(self) -> list[float]:
        """Return the reading and the overrange flag."""
        return [self.reading, self.overrange]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the instrument identification (G8), e.g. 'FLUKE,8842A,0,V4.0'."""
        return self.port.query("G8")

    @command
    def reset(self) -> None:
        """Reset the instrument to its power-up state (device clear command '*')."""
        self.port.write("*")

    @command
    def clear_error_register(self) -> None:
        """Clear the error register (X0)."""
        self.port.write("X0")

    @command
    def set_suffix(self, suffix: bool) -> None:
        """Switch the suffix after each reading on (Y1) or off (Y0)."""
        self.port.write("Y1" if suffix else "Y0")

    @command
    def set_srq_mask(self, srq_mask: SrqMask) -> None:
        """Set the mask of the conditions that raise a service request (N<mask> P1)."""
        self.port.write(f"N{srq_mask} P1")

    @command
    def set_function(self, function: Function) -> None:
        """Set the measurement function: F1 VDC, F2 VAC, F3 2-wire Ohm, F4 4-wire Ohm, F5 ADC, F6 AAC."""
        self.port.write(function)

    @command
    def set_range(self, measurement_range: MeasurementRange) -> None:
        """Set the range: R0 autorange, R1 200 mV ... R6 20 MOhm, R8 20 mV (see the manual for all functions)."""
        self.port.write(measurement_range)

    @command
    def set_reading_rate(self, reading_rate: ReadingRate) -> None:
        """Set the reading rate: S0 slow, S1 medium, S2 fast."""
        self.port.write(reading_rate)

    @command
    def set_trigger_mode(self, trigger_mode: TriggerMode) -> None:
        """Set the trigger mode: T0 continuous, T1 to T4 external with or without rear trigger and settling delay."""
        self.port.write(trigger_mode)

    # The serial poll has no wrapper in the port manager; it is an interface operation, not a data read.
    @command(returns=("status_byte",), reads="state")
    def get_status_byte(self) -> int:
        """Return the serial poll register: bit 0 overrange, bit 5 data available, bit 6 any error."""
        return int(self.port.port.read_stb())

    @command(returns=("reading",), reads="last")
    def fetch_reading(self) -> float:
        """Read the reading in the output buffer without the suffix."""
        answer = self.port.read()
        return float(answer.split(",")[0])
