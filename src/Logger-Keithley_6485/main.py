# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2021-2026 SweepMe! GmbH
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
#
# Contribution: We like to thank Shayan Miri A. S. for providing the initial version of this driver.

# SweepMe! driver
# * Module: Logger
# * Instrument: Keithley 6485

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Amperes = Annotated[float, Unit("A")]
AverageCount = Annotated[int, Range(1, 100)]

# Rate -> integration time in power line cycles
RATES: dict[str, float] = {
    "Fast": 0.1,
    "Medium": 1,
    "Slow": 5,
}

# Range label -> current range in A; "Auto" switches auto range on
CURRENT_RANGES: dict[str, float | None] = {
    "Auto": None,
    "20 mA": 2e-2,
    "2 mA": 2e-3,
    "200 µA": 2e-4,
    "20 µA": 2e-5,
    "2 µA": 2e-6,
    "200 nA": 2e-7,
    "20 nA": 2e-8,
    "2 nA": 2e-9,
}

# The range in which the zero check acquires the offset correction
ZERO_CHECK_RANGE = 2e-9


class Device(EmptyDevice):
    """Driver for the Keithley 6485 picoammeter."""

    def __init__(self) -> None:
        """Define the returned variable and the port."""
        super().__init__()

        self.shortname = "Keithley 6485"
        self.variables = ["Current"]
        self.units = ["A"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM", "GPIB"]
        self.port_properties = {
            "timeout": 10.0,
            "baudrate": 9600,
            "EOL": "\r",
        }

        # GUI parameters, as given; they are converted and checked at run start
        self.rate: str = "Fast"
        self.range_label: str = "Auto"
        self.average: Any = 1
        self.use_autozero: bool = True
        self.perform_zero_check: bool = True
        self.use_zero_correction: bool = True

        # Converted values
        self.average_count: int = 1
        self.nplc: float = 0.1
        self.current_range: float | None = None

        self.current: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults; the empty key is a separator."""
        return {
            "Rate": list(RATES),
            "Range": list(CURRENT_RANGES),
            "Average": 1,
            "": None,
            "Autozero": True,
            "Perform zero check": True,
            "Use zero correction": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI; they are converted and checked at run start."""
        self.rate = parameters.get("Rate", "Fast")
        self.range_label = parameters.get("Range", "Auto")
        self.average = parameters.get("Average", 1)
        self.use_autozero = bool(parameters.get("Autozero", True))
        self.perform_zero_check = bool(parameters.get("Perform zero check", True))
        self.use_zero_correction = bool(parameters.get("Use zero correction", True))

    def initialize(self) -> None:
        """Check the GUI values, then reset the instrument."""
        self._convert_gui_parameters()
        self.reset()

    def configure(self) -> None:
        """Set filters, integration time, zero check and correction, autozero and range."""
        self._convert_gui_parameters()

        self.set_median_filter(False)
        self.set_advanced_filter(False)

        if self.average_count == 1:
            self.set_average_filter(False)
        else:
            self.set_average_filter(True)
            self.set_average_type("Repeat")
            self.set_average_count(self.average_count)

        self.set_nplc(self.nplc)

        # The zero check acquires the offset correction in the 2 nA range
        if self.perform_zero_check:
            self.set_auto_range(False)
            self.set_current_range(ZERO_CHECK_RANGE)
            self.set_zero_check(True)
            self.initiate()
            self.acquire_zero_correction()

        self.set_zero_check(False)
        self.set_zero_correction(self.use_zero_correction)
        self.set_autozero(self.use_autozero)

        if self.current_range is None:
            self.set_auto_range(True)
        else:
            self.set_current_range(self.current_range)

    def measure(self) -> None:
        """Trigger a measurement; the reading is read in read_result()."""
        self.trigger_reading()

    def read_result(self) -> None:
        """Read the current of the measurement triggered in measure()."""
        self.current = self.read_current()

    def call(self) -> list[float]:
        """Return the current."""
        return [self.current]

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _convert_gui_parameters(self) -> None:
        """Convert the GUI values and refuse invalid ones."""
        try:
            self.average_count = int(self.average)
        except (TypeError, ValueError) as e:
            msg = f"Average '{self.average}' is not an integer."
            raise ValueError(msg) from e
        if self.average_count > 100:  # noqa: PLR2004
            msg = "The number of averages must be equal or below 100."
            raise ValueError(msg)
        if self.average_count < 1:
            msg = "The number of averages must be above 0."
            raise ValueError(msg)

        if self.rate not in RATES:
            msg = f"Rate '{self.rate}' is not supported. Choose one of {', '.join(RATES)}."
            raise ValueError(msg)
        self.nplc = RATES[self.rate]

        # The range is matched without spaces, as in earlier versions
        ranges = {label.replace(" ", ""): value for label, value in CURRENT_RANGES.items()}
        range_key = str(self.range_label).replace(" ", "")
        if range_key not in ranges:
            msg = f"Range '{self.range_label}' is not supported. Choose one of {', '.join(CURRENT_RANGES)}."
            raise ValueError(msg)
        self.current_range = ranges[range_key]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST); this also clears a zero correction value acquired by hand."""
        self.port.write("*RST")

    @command
    def set_median_filter(self, median_filter: bool) -> None:
        """Switch the median filter on or off."""
        self.port.write(f":SENS:MED:STAT {'ON' if median_filter else 'OFF'}")

    @command
    def set_advanced_filter(self, advanced_filter: bool) -> None:
        """Switch the advanced filter of the averaging on or off."""
        self.port.write(f":SENS:AVER:ADV:STAT {'ON' if advanced_filter else 'OFF'}")

    @command
    def set_average_filter(self, average_filter: bool) -> None:
        """Switch the averaging filter on or off."""
        self.port.write(f":SENS:AVER:STAT {'ON' if average_filter else 'OFF'}")

    @command
    def set_average_type(self, average_type: Literal["Repeat"]) -> None:
        """Set the type of the averaging filter: repeating."""
        self.port.write(f":SENS:AVER:TCON {average_type[:3].upper()}")

    @command
    def set_average_count(self, average_count: AverageCount) -> None:
        """Set the number of readings that the averaging filter averages."""
        self.port.write(f":SENS:AVER:COUN {average_count}")

    @command
    def set_nplc(self, nplc: Annotated[float, Range(0.01, 60)]) -> None:
        """Set the integration time in power line cycles."""
        self.port.write(f"CURR:NPLC {nplc:g}")

    @command
    def set_auto_range(self, auto_range: bool) -> None:
        """Switch the auto range on or off."""
        self.port.write(f"CURR:RANG:AUTO {'ON' if auto_range else 'OFF'}")

    @command
    def set_current_range(self, current_range: Amperes) -> None:
        """Set the current range: 2 nA to 20 mA in decades."""
        self.port.write(f"CURR:RANG {current_range:g}")

    @command
    def set_zero_check(self, zero_check: bool) -> None:
        """Switch the zero check on or off."""
        self.port.write(f":SYST:ZCH:STAT {'ON' if zero_check else 'OFF'}")

    @command
    def initiate(self) -> None:
        """Initiate the trigger model (INIT)."""
        self.port.write("INIT")

    @command
    def acquire_zero_correction(self) -> None:
        """Acquire the zero correction value."""
        self.port.write(":SYST:ZCOR:ACQ")

    @command
    def set_zero_correction(self, zero_correction: bool) -> None:
        """Switch the zero correction on or off."""
        self.port.write(f":SYST:ZCOR {'ON' if zero_correction else 'OFF'}")

    @command
    def set_autozero(self, autozero: bool) -> None:
        """Switch autozero on or off; it corrects temperature drifts but slows down the readings."""
        self.port.write(f"SYST:AZER {'ON' if autozero else 'OFF'}")

    @command
    def trigger_reading(self) -> None:
        """Trigger a measurement with READ?; read_current() reads its reading."""
        self.port.write("READ?")

    @command(returns=("current",), reads="last")
    def read_current(self) -> Amperes:
        """Read the current of the measurement triggered by trigger_reading(); 9.91e37 is a range overflow."""
        result = self.port.read()
        # The reading is "<current>A,<timestamp>,<status>": the unit character before the first comma is cut off
        return float(result[: result.find(",") - 1])
