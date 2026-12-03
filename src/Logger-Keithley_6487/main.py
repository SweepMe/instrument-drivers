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


# SweepMe! driver
# * Module: Logger
# * Instrument: Keithley 6487

"""SweepMe! Logger driver for the Keithley 6487 picoammeter with voltage source."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
AverageControl = Literal["REP", "MOV"]

# Integration rates -> NPLC
RATES: dict[str, float] = {
    "Fast": 0.1,
    "Medium": 1.0,
    "Slow": 5.0,
}

# Current ranges in A; None stands for autorange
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

# Voltage source ranges in V
SOURCE_VOLTAGE_RANGES: dict[str, float] = {
    "10 V": 10.0,
    "50 V": 50.0,
    "500 V": 500.0,
}

# Current limits of the voltage source in A
SOURCE_CURRENT_LIMITS: dict[str, float] = {
    "25 µA": 2.5e-5,
    "250 µA": 2.5e-4,
    "2.5 mA": 2.5e-3,
    "25 mA": 2.5e-2,
}

# The 25 mA current limit is available only in the 10 V source range
HIGH_CURRENT_LIMIT = "25 mA"
HIGH_CURRENT_LIMIT_RANGE = "10 V"

# Range of the zero check
ZERO_CHECK_RANGE = 2e-9

MIN_AVERAGE = 1
MAX_AVERAGE = 100


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the Keithley 6487 picoammeter with voltage source."""

    def __init__(self) -> None:
        """Set up device parameters."""
        super().__init__()

        self.shortname = "Keithley 6487"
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

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.use_voltage_source: bool = True
        self.source_voltage: float = 0.0
        self.source_voltage_range: float = 10.0
        self.source_current_limit: float = 2.5e-5
        self.nplc: float = 0.1
        self.current_range: float | None = None
        self.average_count: int = 1
        self.use_autozero: bool = True
        self.perform_zero_check: bool = True
        self.use_zero_correction: bool = True

        self.current: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Use voltage source": True,
            "Source voltage in V": "0.0",
            "Source voltage range": list(SOURCE_VOLTAGE_RANGES),
            "Source current limit": list(SOURCE_CURRENT_LIMITS),
            "": None,
            "Rate": list(RATES),
            "Current range": list(CURRENT_RANGES),
            "Average": 1,
            " ": None,
            "Autozero": True,
            "Perform zero check": True,
            "Use zero correction": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters

    def initialize(self) -> None:
        """Reset the instrument."""
        self.reset()

    def configure(self) -> None:
        """Check the GUI parameters, then set filters, rate, zero correction, current range and voltage source."""
        self.convert_gui_parameters()

        # Filters
        self.set_median_filter(median_filter=False)
        self.set_advanced_filter(advanced_filter=False)

        if self.average_count == 1:
            self.set_average(average=False)
        else:
            self.set_average(average=True)
            self.set_average_control("REP")
            self.set_average_count(self.average_count)

        self.set_nplc(self.nplc)

        # Zero check on the 2 nA range, acquiring the value of the zero correction
        if self.perform_zero_check:
            self.set_autorange(autorange=False)
            self.set_current_range(ZERO_CHECK_RANGE)
            self.set_zero_check(zero_check=True)
            self.initiate()
            self.acquire_zero_correction()

        self.set_zero_check(zero_check=False)
        self.set_zero_correction(zero_correction=self.use_zero_correction)
        self.set_autozero(autozero=self.use_autozero)

        if self.current_range is None:
            self.set_autorange(autorange=True)
        else:
            self.set_current_range(self.current_range)

        if self.use_voltage_source:
            self.set_source_voltage_range(self.source_voltage_range)
            self.set_source_current_limit(self.source_current_limit)
            self.set_source_voltage(self.source_voltage)

    def reconfigure(self, parameters: dict[str, Any], keys: list[str]) -> None:
        """Change the source voltage during the run; the other parameters are not reconfigured."""
        if "Source voltage in V" in keys:
            self.set_source_voltage(self.to_voltage(parameters["Source voltage in V"]))

    def poweron(self) -> None:
        """Switch the voltage source on."""
        if self.use_voltage_source:
            self.set_source_output(source_output=True)

    def poweroff(self) -> None:
        """Switch the voltage source off."""
        if self.use_voltage_source:
            self.set_source_output(source_output=False)

    # check_driver: ignore DC014 - the READ? query is split over measure and read_result, so that other instruments
    # measure while the 6487 integrates; get_current sends it in one call
    def measure(self) -> None:
        """Trigger a reading."""
        self.port.write("READ?")

    def read_result(self) -> None:
        """Read the result of the triggered reading."""
        self.current = self.parse_current(self.port.read())

    def call(self) -> list[float]:
        """Return the measured current."""
        return [self.current]

    # --- Helpers ---

    def convert_gui_parameters(self) -> None:
        """Convert and check the GUI parameters."""
        parameters = self.gui_parameters

        self.use_voltage_source = bool(parameters.get("Use voltage source", True))
        self.nplc = lookup(RATES, "Rate", parameters.get("Rate", "Fast"))
        self.current_range = lookup(CURRENT_RANGES, "Current range", parameters.get("Current range", "Auto"))

        try:
            self.average_count = int(parameters.get("Average", 1))
        except (TypeError, ValueError):
            average = parameters.get("Average")
            msg = f"Average must be a whole number from {MIN_AVERAGE} to {MAX_AVERAGE}, not '{average}'."
            raise ValueError(msg) from None
        if not MIN_AVERAGE <= self.average_count <= MAX_AVERAGE:
            msg = f"Average must be from {MIN_AVERAGE} to {MAX_AVERAGE}, not {self.average_count}."
            raise ValueError(msg)

        self.use_autozero = bool(parameters.get("Autozero", True))
        self.perform_zero_check = bool(parameters.get("Perform zero check", True))
        self.use_zero_correction = bool(parameters.get("Use zero correction", True))

        if self.use_voltage_source:
            range_label = parameters.get("Source voltage range", "10 V")
            limit_label = parameters.get("Source current limit", "25 µA")
            self.source_voltage_range = lookup(SOURCE_VOLTAGE_RANGES, "Source voltage range", range_label)
            self.source_current_limit = lookup(SOURCE_CURRENT_LIMITS, "Source current limit", limit_label)
            if limit_label == HIGH_CURRENT_LIMIT and range_label != HIGH_CURRENT_LIMIT_RANGE:
                msg = (
                    f"The source current limit {HIGH_CURRENT_LIMIT} is available only in the "
                    f"{HIGH_CURRENT_LIMIT_RANGE} source voltage range, not in the {range_label} range."
                )
                raise ValueError(msg)
            self.source_voltage = self.to_voltage(parameters.get("Source voltage in V", "0.0"))

    @staticmethod
    def to_voltage(voltage: Any) -> float:  # noqa: ANN401 - a GUI value of any type
        """Convert the source voltage of the GUI to a float."""
        if str(voltage).strip() == "":
            msg = "No source voltage specified. Enter the source voltage in V."
            raise ValueError(msg)
        try:
            return float(voltage)
        except (TypeError, ValueError):
            msg = f"The source voltage must be a number in V, not '{voltage}'."
            raise ValueError(msg) from None

    @staticmethod
    def parse_current(reading: str) -> float:
        """Return the current of a reading like '+1.234567E-09A,+1.0E+00,+0.0E+00' (the unit 'A' is cut off)."""
        return float(reading[: reading.find(",") - 1])

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument to its default settings."""
        self.port.write("*RST")

    @command
    def set_median_filter(self, median_filter: bool) -> None:
        """Switch the median filter on or off."""
        self.port.write(f":SENS:MED:STAT {'ON' if median_filter else 'OFF'}")

    @command
    def set_advanced_filter(self, advanced_filter: bool) -> None:
        """Switch the advanced (noise window) filter of the averaging on or off."""
        self.port.write(f":SENS:AVER:ADV:STAT {'ON' if advanced_filter else 'OFF'}")

    @command
    def set_average(self, average: bool) -> None:
        """Switch the averaging filter on or off."""
        self.port.write(f":SENS:AVER:STAT {'ON' if average else 'OFF'}")

    @command
    def set_average_control(self, average_control: AverageControl) -> None:
        """Set the averaging filter to repeating (REP) or moving (MOV)."""
        self.port.write(f":SENS:AVER:TCON {average_control}")

    @command
    def set_average_count(self, average_count: int) -> None:
        """Set the number of readings that are averaged, from 1 to 100."""
        self.port.write(f":SENS:AVER:COUN {int(average_count)}")

    @command
    def set_nplc(self, nplc: float) -> None:
        """Set the integration time in number of power line cycles."""
        self.port.write(f"CURR:NPLC {nplc:g}")

    @command
    def set_autorange(self, autorange: bool) -> None:
        """Switch the autorange of the current measurement on or off."""
        self.port.write(f"CURR:RANG:AUTO {'ON' if autorange else 'OFF'}")

    @command
    def set_current_range(self, current_range: Amperes) -> None:
        """Set the current measurement range; the instrument picks the range that fits the given current."""
        self.port.write(f"CURR:RANG {current_range:g}")

    @command
    def set_zero_check(self, zero_check: bool) -> None:
        """Switch the zero check on or off."""
        self.port.write(f":SYST:ZCH:STAT {'ON' if zero_check else 'OFF'}")

    @command
    def initiate(self) -> None:
        """Start a measurement (INIT), e.g. to take the reading for the zero correction."""
        self.port.write("INIT")

    @command
    def acquire_zero_correction(self) -> None:
        """Acquire the value of the zero correction; the zero check must be on."""
        self.port.write(":SYST:ZCOR:ACQ")

    @command
    def set_zero_correction(self, zero_correction: bool) -> None:
        """Switch the zero correction on or off."""
        self.port.write(f":SYST:ZCOR {'ON' if zero_correction else 'OFF'}")

    @command
    def set_autozero(self, autozero: bool) -> None:
        """Switch the autozero on or off; autozero corrects temperature drifts but slows down the readings."""
        self.port.write(f"SYST:AZER {'ON' if autozero else 'OFF'}")

    @command
    def set_source_voltage_range(self, source_voltage_range: Volts) -> None:
        """Set the range of the voltage source: 10, 50 or 500 V."""
        self.port.write(f"SOUR:VOLT:RANG {source_voltage_range:g}")

    @command
    def set_source_current_limit(self, source_current_limit: Amperes) -> None:
        """Set the current limit of the voltage source: 25 µA, 250 µA, 2.5 mA, or 25 mA in the 10 V range."""
        self.port.write(f"SOUR:VOLT:ILIM {source_current_limit:g}")

    @command
    def set_source_voltage(self, source_voltage: Volts) -> None:
        """Set the voltage of the voltage source."""
        self.port.write(f"SOUR:VOLT {source_voltage:f}")

    @command
    def set_source_output(self, source_output: bool) -> None:
        """Switch the output of the voltage source on or off."""
        self.port.write(f"SOUR:VOLT:STAT {'ON' if source_output else 'OFF'}")

    @command(returns=("current",), reads="last")
    def get_current(self) -> Amperes:
        """Trigger a reading and return the measured current."""
        return self.parse_current(self.port.query("READ?"))
