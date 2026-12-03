# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2024-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: HP 3456A

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# This dictionary connects modes to commands. The modes will be displayed to the user in the field 'Mode'.
# 'S0' Makes sure than the SHIFT button is not pressed before requesting the function of choice whereas 'S1' virtually
# presses the SHIFT button
MODES = {
    "Voltage DC": "S0 F1 Z0",
    "Voltage AC": "S0 F2 Z0",
    "Voltage AC+DC": "S0 F3 Z0",
    "2W-Resistance": "S0 F4 Z0",
    "4W-Resistance": "S0 F5 Z0",
    "O.C. 2W-Res.": "S1 F4 Z0",
    "O.C. 4W-Res.": "S1 F5 Z0",
}

# this dictionary sets the unit of each mode
MODE_UNITS = {
    "Voltage DC": "V",
    "Voltage AC": "V",
    "Voltage AC+DC": "V",
    "2W-Resistance": "Ohm",
    "4W-Resistance": "Ohm",
    "O.C. 2W-Res.": "Ohm",
    "O.C. 4W-Res.": "Ohm",
}

VOLTAGE_MODES = ["Voltage DC", "Voltage AC", "Voltage AC+DC"]
RESISTANCE_ONLY_RANGES = ["10 MOhm", "100 MOhm", "1 GOhm"]

# measuring range as dictionary
RANGES = {
    "Auto": "R1",
    "100 mV or 0.1 kOhm": "R2",
    "1 V or 1 kOhm": "R3",
    "10 V or 10 kOhm": "R4",
    "100 V or 100 kOhm": "R5",
    "1000 V or 1 MOhm": "R6",
    "10 MOhm": "R7",
    "100 MOhm": "R8",
    "1 GOhm": "R9",
}

# number of displayed digits as dictionary; the values are the program codes, as scripts read them from the attribute
# 'resolutions'
RESOLUTIONS = {
    "6 Digits (Standard)": "6STG",
    "5 Digits": "5STG",
    "4 Digits": "4STG",
    "3 Digits": "3STG",
}
_DIGITS = {
    "6 Digits (Standard)": 6,
    "5 Digits": 5,
    "4 Digits": 4,
    "3 Digits": 3,
}

# number of power line cycles for measurement (integration time); the values are the program codes, as scripts read
# them from the attribute 'nplc_types'
NPLC_TYPES = {
    "Very Fast (0.01)": ".01STI",
    "Fast (0.1)": ".1STI",
    "Medium (1)": "1STI",
    "Slow (10)": "10STI",
    "Very Slow (100)": "100STI",
}
_NPLC_VALUES = {
    "Very Fast (0.01)": 0.01,
    "Fast (0.1)": 0.1,
    "Medium (1)": 1.0,
    "Slow (10)": 10.0,
    "Very Slow (100)": 100.0,
}

# the function program code, e.g. "S0 F1 Z0" for DC voltage (shift off, function 1, auto-zero off)
FunctionCode = Literal["S0 F1 Z0", "S0 F2 Z0", "S0 F3 Z0", "S0 F4 Z0", "S0 F5 Z0", "S1 F4 Z0", "S1 F5 Z0"]
# R1 = autorange, R2 to R9 = 0.1 to 1e9 (V or Ohm)
RangeCode = Literal["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9"]
Digits = Literal[3, 4, 5, 6]
Nplc = Annotated[float, Range(0.01, 100)]
# 1 = internal, 2 = external, 4 = hold; 3 (single) is sent by trigger()
TriggerMode = Literal[1, 2, 4]


class Device(EmptyDevice):
    """Driver for the HP 3456A 6.5 digit voltmeter and ohmmeter."""

    def __init__(self) -> None:
        """Define the port and the default parameters."""
        super().__init__()

        self.shortname = "HP3456A"

        self.variables = ["Voltage DC"]
        self.units = ["V"]
        self.plottype = [True]  # True to plot data
        self.savetype = [True]  # True to save data

        self.port_manager = True
        self.port_types = ["GPIB"]

        self.port_properties = {
            # needed for 100 NPLC
            "timeout": 10,
        }

        # kept as attributes for scripts that read them
        self.modes = MODES
        self.mode_units = MODE_UNITS
        self.ranges = RANGES
        self.resolutions = RESOLUTIONS
        self.nplc_types = NPLC_TYPES

        self.mode: str = "Voltage DC"
        self.resolution: str = "6 Digits (Standard)"
        self.range: str = "Auto"
        self.nplc: str = "Very Fast (0.01)"
        self.autozero: str = "On"
        self.filter: str = "Off"
        self.trigsource: str = "INT"
        self.display: str = "On"
        self.data: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Mode": list(MODES),
            "Resolution": list(RESOLUTIONS),
            "Range": list(RANGES),
            "NPLC": list(NPLC_TYPES),
            "Auto-Zero": ["On", "Off"],
            "Filter": ["Off", "On"],
            "Trigger Source": ["INT", "EXT"],
            "Display": ["On", "Off"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the variable of the selected mode."""
        self.mode = parameters.get("Mode", "Voltage DC")
        self.resolution = parameters.get("Resolution", "6 Digits (Standard)")
        self.range = parameters.get("Range", "Auto")
        self.nplc = parameters.get("NPLC", "Very Fast (0.01)")
        self.autozero = parameters.get("Auto-Zero", "On")
        self.filter = parameters.get("Filter", "Off")
        self.trigsource = parameters.get("Trigger Source", "INT")
        self.display = parameters.get("Display", "On")

        self.variables = [self.mode]
        self.units = [MODE_UNITS.get(self.mode, "")]
        self.plottype = [True]
        self.savetype = [True]

    def initialize(self) -> None:
        """Reset the instrument."""
        self.home()

    def configure(self) -> None:
        """Check the parameters and set output format, function, range, digits, NPLC, auto-zero, filter and trigger."""
        for name, value, options in [
            ("Mode", self.mode, MODES),
            ("Resolution", self.resolution, RESOLUTIONS),
            ("Range", self.range, RANGES),
            ("NPLC", self.nplc, NPLC_TYPES),
            ("Trigger Source", self.trigsource, ["INT", "EXT"]),
        ]:
            if value not in options:
                msg = f"{name} '{value}' is not supported. Use one of {list(options)}."
                raise ValueError(msg)
        # check if a resistance-only range was selected in a non-resistance mode of operation
        if self.range in RESISTANCE_ONLY_RANGES and self.mode in VOLTAGE_MODES:
            msg = f"Range '{self.range}' can only be used for resistance measurements."
            raise ValueError(msg)
        if self.filter == "On" and self.mode not in VOLTAGE_MODES:
            msg = "The filter cannot be used in resistance modes."
            raise ValueError(msg)

        # makes sure the device is set to the standard, unpacked ASCII format for data output
        self.set_packed_format(False)
        # use the EOI mode for SCPI compatibility
        self.set_eoi(True)

        self.set_function(MODES[self.mode])
        self.set_range(RANGES[self.range])
        self.set_digits(_DIGITS[self.resolution])
        self.set_nplc(_NPLC_VALUES[self.nplc])
        # Auto-Zero between measuring cycles doubles the measurement time
        self.set_autozero(self.autozero == "On")
        # AC ripple filter for voltage measurements
        self.set_filter(self.filter == "On")

        # stops displaying the measurement results on the display but just slashes instead
        if self.display == "Off":
            self.set_display(False)

        # Puts the internal trigger on hold to wait for a single trigger in 'measure'. It is done ONLY with the internal
        # trigger: with the external trigger, holding the trigger and setting it to external in measure would leave an
        # invalid value in the output buffer that the first read returns instead of waiting for the external trigger.
        if self.trigsource == "INT":
            self.set_trigger_mode(4)
        else:
            # arm external trigger
            self.set_trigger_mode(2)

    def unconfigure(self) -> None:
        """Switch the display on again and let the instrument trigger itself."""
        if self.display == "Off":
            self.set_display(True)
        # sets the trigger back to INTERNAL to enable the self-triggered measurements on the display again
        self.set_trigger_mode(1)

    def measure(self) -> None:
        """Trigger a reading (internal trigger) and read it."""
        if self.trigsource == "INT":
            self.trigger()
        self.data = self.read_value()

    def call(self) -> list[float]:
        """Return the reading."""
        return [self.data]

    # --- Communication commands ---

    @command(kind="run")
    def home(self) -> None:
        """Reset the instrument with the home command (faster than CL1, same effect)."""
        self.port.write("H")

    @command
    def set_packed_format(self, packed_format: Literal[False]) -> None:
        """Set the output format of readings to unpacked ASCII (P0); P1 (packed) is left out: read_value needs text."""
        self.port.write(f"P{int(packed_format)}")

    @command
    def set_eoi(self, eoi: bool) -> None:
        """Set whether EOI is asserted with the last byte of a reading."""
        self.port.write(f"O{int(eoi)}")

    @command
    def set_function(self, function_code: FunctionCode) -> None:
        """Set the measurement function by its program code."""
        self.port.write(function_code)

    @command
    def set_range(self, range_code: RangeCode) -> None:
        """Set the range by its program code: R1 = autorange, R2 to R9 = 0.1 to 1e9 V or Ohm."""
        self.port.write(range_code)

    @command
    def set_digits(self, digits: Digits) -> None:
        """Set the number of displayed digits."""
        self.port.write(f"{digits}STG")

    @command
    def set_nplc(self, nplc: Nplc) -> None:
        """Set the integration time in number of power line cycles."""
        # the instrument manual writes values below 1 without a leading zero, e.g. .01STI
        self.port.write(f"{nplc:g}".removeprefix("0") + "STI")

    @command
    def set_autozero(self, autozero: bool) -> None:
        """Switch auto-zero on or off."""
        self.port.write(f"Z{int(autozero)}")

    @command
    def set_filter(self, ac_filter: bool) -> None:
        """Switch the AC ripple filter for voltage measurements on or off."""
        self.port.write(f"FL{int(ac_filter)}")

    @command
    def set_display(self, display: bool) -> None:
        """Switch the display of readings on or off."""
        self.port.write(f"D{int(display)}")

    @command
    def set_trigger_mode(self, trigger_mode: TriggerMode) -> None:
        """Set the trigger: 1 = internal, 2 = external, 4 = hold."""
        self.port.write(f"T{trigger_mode}")

    @command(kind="run")
    def trigger(self) -> None:
        """Trigger a single reading."""
        self.port.write("T3")

    @command(returns=("value",), reads="last")
    def read_value(self) -> float:
        """Read the last triggered reading."""
        return float(self.port.read())
