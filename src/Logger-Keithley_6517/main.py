# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.

# MIT License

# Copyright (c) 2023-2026 SweepMe! GmbH (sweep-me.net)

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# Contribution: We like to thank TU Dresden/Jacob Hille for providing the initial version of this driver.

# SweepMe! driver
# * Module: Logger
# * Instrument: Keithley 6517B

"""SweepMe! driver for the Keithley 6517B electrometer."""

from __future__ import annotations

import math
from typing import Annotated, Any, Literal

from pysweepme import debug
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Amperes = Annotated[float, Unit("A")]
Volts = Annotated[float, Unit("V")]

# The measurement functions the driver uses, only currents are supported
Function = Literal["CURR"]

# The elements of the data string the driver uses: the reading only
DataElements = Literal["READ"]

AveragingControl = Literal["REP", "MOV"]

FUNCTION: Function = "CURR"

# Current range as shown in the GUI -> expected reading in A, None selects auto range
CURRENT_RANGES: dict[str, float | None] = {
    "Auto": None,
    "20 mA": 20e-3,
    "2 mA": 2e-3,
    "200 µA": 200e-6,
    "20 µA": 20e-6,
    "2 µA": 2e-6,
    "200 nA": 200e-9,
    "20 nA": 20e-9,
    "2 nA": 2e-9,
    "200 pA": 200e-12,
    "20 pA": 20e-12,
    "2 pA": 2e-12,
    "200 fA": 200e-15,
    "20 fA": 20e-15,
    "2 fA": 2e-15,
}

# The zero correct value is acquired on this range and is valid for all higher ranges
ZERO_CORRECTION_RANGE = 20e-12

# Rate -> integration time in number of power line cycles
RATES: dict[str, float] = {
    "Very Fast": 0.01,
    "Fast": 0.1,
    "Medium": 1.0,
    "Slow": 10.0,
}

# Source voltage range as shown in the GUI -> range in V
SOURCE_VOLTAGE_RANGES: dict[str, float] = {
    "100 V": 100.0,
    "1000 V": 1000.0,
}

# Wiring -> whether the voltage source LO is connected to the ammeter LO, needed to source voltage and measure current
SOURCE_VOLTAGE_CONNECTIONS: dict[str, bool] = {
    "V-SOURCE HI and INPUT HI": True,
    "V-SOURCE HI and V-SOURCE LO": False,
}

MAX_AVERAGE_COUNT = 100
"""Largest filter count of the 6517B."""

MAX_SOURCE_VOLTAGE = 1000.0
"""Largest voltage of the voltage source in V (1000 V range)."""

ERROR_QUEUE_SIZE = 10
"""The error queue of the 6517B holds up to 10 messages."""


class Device(EmptyDevice):
    """Driver for the Keithley 6517B electrometer to measure currents, optionally with the built-in voltage source."""

    def __init__(self) -> None:
        """Define the returned variable and the port."""
        super().__init__()

        self.shortname = "Keithley 6517B"

        self.variables = ["Current"]
        self.units = ["A"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB", "COM"]

        self.port_properties = {
            "timeout": 10.0,
            "baudrate": 9600,
            "EOL": "\r",
        }

        # GUI parameters, as given; configure() checks and converts them
        self.current_range_label: str = "Auto"
        self.rate: str = "Very Fast"
        self.average: Any = 1
        self.line_sync: bool = True
        self.perform_zero_check: bool = False
        self.use_zero_correction: bool = False

        self.use_voltage_source: bool = False
        self.source_voltage_input: Any = 0.0
        self.source_voltage_range_label: str = "100 V"
        self.source_voltage_limit_input: Any = 5.0
        self.source_voltage_connection: str = "V-SOURCE HI and INPUT HI"

        # converted values
        self.nplc: float = 0.01
        self.average_count: int = 1
        self.source_voltage: float = 0.0
        self.source_voltage_range: float = 100.0
        self.source_voltage_limit: float = 5.0
        self.meter_connect: bool = True

        # measured value
        self.measured_value: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI parameters and their options depending on the current selection."""
        use_voltage_source = parameters.get("Use voltage source", False)

        new_parameters: dict[str, Any] = {
            "Range": list(CURRENT_RANGES),
            "Rate": list(RATES),
            "Average": 1,
            "Line sync": True,
            "Perform zero check": False,
            "Use zero correction": False,
            "Use voltage source": False,
        }

        if use_voltage_source:
            new_parameters.update(
                {
                    "Source voltage in V": 0.0,
                    "Source voltage range": list(SOURCE_VOLTAGE_RANGES),
                    "Source voltage limit in V": 5.0,
                    "Source voltage connection": list(SOURCE_VOLTAGE_CONNECTIONS),
                },
            )

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters selected by the user."""
        self.current_range_label = parameters.get("Range", "Auto")
        self.rate = parameters.get("Rate", "Very Fast")
        self.average = parameters.get("Average", 1)
        self.line_sync = bool(parameters.get("Line sync", True))
        self.perform_zero_check = bool(parameters.get("Perform zero check", False))
        self.use_zero_correction = bool(parameters.get("Use zero correction", False))

        self.use_voltage_source = bool(parameters.get("Use voltage source", False))
        if self.use_voltage_source:
            self.source_voltage_input = parameters.get("Source voltage in V", 0.0)
            self.source_voltage_range_label = parameters.get("Source voltage range", "100 V")
            self.source_voltage_limit_input = parameters.get("Source voltage limit in V", 5.0)
            self.source_voltage_connection = parameters.get("Source voltage connection", "V-SOURCE HI and INPUT HI")

    def initialize(self) -> None:
        """Reset the instrument and set the line synchronization."""
        self.reset()
        self.clear_status()
        self.set_line_sync(self.line_sync)

    def configure(self) -> None:
        """Check the GUI values, then configure the current measurement and the voltage source."""
        self.check_gui_values()

        # the manual recommends to enable zero check before changing the function
        self.set_zero_check(True)

        self.set_function(FUNCTION)
        self.set_data_elements("READ")
        self.set_median_filter(False)

        # Averaging
        if self.average_count == 1:
            self.set_averaging(False)
        else:
            self.set_averaging(True)
            self.set_averaging_control("REP")
            self.set_average_count(self.average_count)

        self.set_nplc(self.nplc)

        # The zero correct value is acquired on the lowest range and is valid for all higher ranges
        if self.perform_zero_check:
            self.set_current_range(ZERO_CORRECTION_RANGE)
            self.acquire_zero_correction()

        self.set_zero_correction(self.use_zero_correction)

        # Range
        current_range = CURRENT_RANGES[self.current_range_label]
        if current_range is None:
            self.set_current_autorange(True)
        else:
            self.set_current_range(current_range)

        self.set_zero_check(False)

        if self.use_voltage_source:
            self.configure_voltage_source()

        self.print_errors()

    def reconfigure(self, parameters: dict[str, Any] | None = None, keys: list[str] | None = None) -> None:
        """Change the source voltage directly if it is the only changed parameter, otherwise configure again."""
        parameters = parameters or {}
        keys = keys or []

        if self.use_voltage_source and set(keys) == {"Source voltage in V"}:
            self.source_voltage_input = parameters.get("Source voltage in V", 0.0)
            self.source_voltage = self.parse_source_voltage(self.source_voltage_input)
            self.check_source_voltage()
            self.set_source_voltage(self.source_voltage)
        else:
            super().reconfigure(parameters, keys)

    def poweron(self) -> None:
        """Switch the voltage source output on."""
        if self.use_voltage_source:
            self.set_output(True)

    def poweroff(self) -> None:
        """Switch the voltage source output off."""
        if self.use_voltage_source:
            self.set_output(False)

    def measure(self) -> None:
        """Trigger a measurement and read the result.

        Triggering and reading are done in the same phase, so that several driver instances sharing the same
        instrument cannot interleave their requests.
        """
        self.measured_value = self.read_value()

    def call(self) -> list[float]:
        """Return the measured current."""
        return [self.measured_value]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument."""
        return str(self.port.query("*IDN?"))

    @command
    def reset(self) -> None:
        """Reset the instrument to its default settings (*RST)."""
        self.port.write("*RST")

    @command
    def clear_status(self) -> None:
        """Clear the status registers and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command
    def set_line_sync(self, line_sync: bool) -> None:
        """Switch the line synchronization on or off."""
        self.port.write(f":SYST:LSYN:STAT {'ON' if line_sync else 'OFF'}")

    @command(returns=("error",), reads="state")
    def read_error(self) -> str:
        """Return the oldest message of the error queue."""
        return str(self.port.query(":SYST:ERR?"))

    @command
    def set_function(self, function: Function) -> None:
        """Configure the instrument for one-shot measurements of the given function."""
        self.port.write(f":CONF:{function}")

    @command
    def set_data_elements(self, data_elements: DataElements) -> None:
        """Set the elements of the data string; READ returns only the reading."""
        self.port.write(f":FORM:ELEM {data_elements}")

    @command
    def set_median_filter(self, median_filter: bool) -> None:
        """Switch the median filter of the current measurement on or off."""
        self.port.write(f":SENS:{FUNCTION}:MED:STAT {'ON' if median_filter else 'OFF'}")

    @command
    def set_averaging(self, averaging: bool) -> None:
        """Switch the average filter of the current measurement on or off."""
        self.port.write(f":SENS:{FUNCTION}:AVER:STAT {'ON' if averaging else 'OFF'}")

    @command
    def set_averaging_control(self, averaging_control: AveragingControl) -> None:
        """Set the type of the average filter: repeating (REP) or moving (MOV)."""
        self.port.write(f":SENS:{FUNCTION}:AVER:TCON {averaging_control}")

    @command
    def set_average_count(self, average_count: Annotated[int, Range(1, MAX_AVERAGE_COUNT)]) -> None:
        """Set the number of readings the average filter averages."""
        self.port.write(f":SENS:{FUNCTION}:AVER:COUN {average_count}")

    @command
    def set_nplc(self, nplc: Annotated[float, Range(0.01, 10.0)]) -> None:
        """Set the integration time of the current measurement in number of power line cycles."""
        self.port.write(f":SENS:{FUNCTION}:NPLC {nplc}")

    @command
    def set_current_autorange(self, current_autorange: bool) -> None:
        """Switch the auto range of the current measurement on or off."""
        self.port.write(f":SENS:{FUNCTION}:RANG:AUTO {'ON' if current_autorange else 'OFF'}")

    @command
    def set_current_range(self, current_range: Annotated[Amperes, Range(0.0, 20e-3)]) -> None:
        """Set the current range by the expected reading, which also switches auto range off."""
        self.port.write(f":SENS:{FUNCTION}:RANG {format_engineering(current_range)}")

    @command
    def set_zero_check(self, zero_check: bool) -> None:
        """Switch zero check on or off."""
        self.port.write(f":SYST:ZCH {'ON' if zero_check else 'OFF'}")

    @command
    def acquire_zero_correction(self) -> None:
        """Acquire the zero correct value; zero check must be on."""
        self.port.write(":SYST:ZCOR:ACQ")

    @command
    def set_zero_correction(self, zero_correction: bool) -> None:
        """Switch zero correction on or off."""
        self.port.write(f":SYST:ZCOR {'ON' if zero_correction else 'OFF'}")

    @command
    def set_source_voltage_range(
        self,
        source_voltage_range: Annotated[Volts, Range(0.0, MAX_SOURCE_VOLTAGE)],
    ) -> None:
        """Set the range of the voltage source; the instrument has a 100 V and a 1000 V range."""
        self.port.write(f":SOUR:VOLT:RANG {source_voltage_range:g}")

    @command
    def set_source_voltage_limit(
        self,
        source_voltage_limit: Annotated[Volts, Range(0.0, MAX_SOURCE_VOLTAGE)],
    ) -> None:
        """Set the absolute voltage limit of the voltage source."""
        self.port.write(f":SOUR:VOLT:LIM {source_voltage_limit:f}")

    @command
    def set_source_voltage_limit_state(self, source_voltage_limit_state: bool) -> None:
        """Switch the voltage limit of the voltage source on or off."""
        self.port.write(f":SOUR:VOLT:LIM:STAT {'ON' if source_voltage_limit_state else 'OFF'}")

    @command
    def set_source_voltage(
        self,
        source_voltage: Annotated[Volts, Range(-MAX_SOURCE_VOLTAGE, MAX_SOURCE_VOLTAGE)],
    ) -> None:
        """Set the voltage of the voltage source."""
        self.port.write(f":SOUR:VOLT {source_voltage:f}")

    @command
    def set_meter_connect(self, meter_connect: bool) -> None:
        """Connect or disconnect the voltage source LO and the ammeter LO internally."""
        self.port.write(f":SOUR:VOLT:MCON {'ON' if meter_connect else 'OFF'}")

    @command
    def set_output(self, output: bool) -> None:
        """Switch the voltage source output on (operate) or off (standby)."""
        self.port.write(f":OUTP:STAT {'ON' if output else 'OFF'}")

    @command(returns=("current",))
    def read_value(self) -> Amperes:
        """Trigger a single measurement and return the reading."""
        return float(self.port.query(":READ?"))

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def check_gui_values(self) -> None:
        """Convert the GUI values and raise a ValueError naming the allowed values if one is not supported."""
        if self.current_range_label not in CURRENT_RANGES:
            msg = f"Range '{self.current_range_label}' is not supported. Choose one of {', '.join(CURRENT_RANGES)}."
            raise ValueError(msg)

        if self.rate not in RATES:
            msg = f"Rate '{self.rate}' is not supported. Choose one of {', '.join(RATES)}."
            raise ValueError(msg)
        self.nplc = RATES[self.rate]

        self.average_count = int(self.average)
        if not 1 <= self.average_count <= MAX_AVERAGE_COUNT:
            msg = f"Average must be between 1 and {MAX_AVERAGE_COUNT}, not {self.average_count}."
            raise ValueError(msg)

        if self.use_voltage_source:
            self.source_voltage = self.parse_source_voltage(self.source_voltage_input)

            if self.source_voltage_range_label not in SOURCE_VOLTAGE_RANGES:
                msg = (
                    f"Source voltage range '{self.source_voltage_range_label}' is not supported. "
                    f"Choose one of {', '.join(SOURCE_VOLTAGE_RANGES)}."
                )
                raise ValueError(msg)
            self.source_voltage_range = SOURCE_VOLTAGE_RANGES[self.source_voltage_range_label]

            self.source_voltage_limit = float(self.source_voltage_limit_input)

            if self.source_voltage_connection not in SOURCE_VOLTAGE_CONNECTIONS:
                msg = (
                    f"Source voltage connection '{self.source_voltage_connection}' is not supported. "
                    f"Choose one of {', '.join(SOURCE_VOLTAGE_CONNECTIONS)}."
                )
                raise ValueError(msg)
            self.meter_connect = SOURCE_VOLTAGE_CONNECTIONS[self.source_voltage_connection]

            self.check_source_voltage()

    def configure_voltage_source(self) -> None:
        """Set range, voltage, limit, and LO connection of the voltage source.

        The order avoids settings conflicts: an enabled limit would clamp a new voltage, and the 100 V range cannot be
        selected while a voltage above 100 V is set.
        """
        self.set_source_voltage_limit_state(False)

        if abs(self.source_voltage) > SOURCE_VOLTAGE_RANGES["100 V"]:
            self.set_source_voltage_range(self.source_voltage_range)
            self.set_source_voltage(self.source_voltage)
        else:
            self.set_source_voltage(self.source_voltage)
            self.set_source_voltage_range(self.source_voltage_range)

        self.set_source_voltage_limit(self.source_voltage_limit)
        self.set_source_voltage_limit_state(True)

        self.set_meter_connect(self.meter_connect)

    @staticmethod
    def parse_source_voltage(source_voltage: Any) -> float:  # noqa: ANN401 - the GUI value may be text or a number
        """Convert the source voltage GUI value to float, an empty field is interpreted as 0 V."""
        if source_voltage == "":
            return 0.0
        return float(source_voltage)

    def check_source_voltage(self) -> None:
        """Raise a ValueError if the source voltage exceeds the voltage limit or the selected range."""
        if abs(self.source_voltage) > self.source_voltage_limit:
            msg = (
                f"Source voltage of {self.source_voltage} V exceeds the source voltage limit of "
                f"±{self.source_voltage_limit} V."
            )
            raise ValueError(msg)

        if abs(self.source_voltage) > self.source_voltage_range:
            msg = (
                f"Source voltage of {self.source_voltage} V exceeds the source voltage range of "
                f"±{self.source_voltage_range:g} V."
            )
            raise ValueError(msg)

    def print_errors(self) -> None:
        """Read the error queue and write all errors to the debug log."""
        for _ in range(ERROR_QUEUE_SIZE):
            error = self.read_error()
            # messages look like '-109,"Missing parameter;1;2017/05/06 12:57:04.484"', an empty queue returns 0
            if int(error.split(",")[0]) == 0:
                break
            debug(f"Keithley 6517B error: {error}")


def format_engineering(number: float) -> str:
    """Return a number in engineering notation as the instrument receives the ranges, e.g. 2e-11 -> '20e-12'."""
    if number == 0:
        return "0"
    exponent = math.floor(math.log10(abs(number)) / 3) * 3
    mantissa = round(number / 10**exponent, 9)
    return f"{mantissa:g}e{exponent}"
