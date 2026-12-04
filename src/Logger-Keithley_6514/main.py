# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.

# MIT License

# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)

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

# SweepMe! driver
# * Module: Logger
# * Instrument: Keithley 6514

"""SweepMe! Logger driver for the Keithley 6514 electrometer, reading currents."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Amperes = Annotated[float, Unit("A")]
Nplc = Annotated[float, Range(0.01, 10.0)]
AverageCount = Annotated[int, Range(1, 100)]
AverageFilterType = Literal["REP", "MOV"]
LineFrequency = Annotated[Literal[50, 60], Unit("Hz")]

MEASUREMENT_FUNCTION = "CURR"
"""The SCPI function the driver measures; only currents are supported so far."""

# Current ranges; only autorange is offered so far
CURRENT_RANGES: dict[str, str] = {"Auto": "AUTO"}

# Rate -> integration time in number of power line cycles (NPLC)
RATES: dict[str, float] = {"Fast": 0.1, "Medium": 1.0, "Slow": 10.0}

# Power line frequency in Hz
LINE_FREQUENCIES: dict[str, int] = {"50": 50, "60": 60}

MAX_AVERAGE_COUNT = 100
"""Largest filter count of the averaging filter."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the Keithley 6514 electrometer, using the SCPI command set to read currents."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Keithley 6514"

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

        # Measurement parameters set via the GUI, converted in configure()
        self.gui_parameters: dict[str, Any] = {}
        self.current_range: str = "AUTO"
        self.nplc: float = 1.0
        self.average_count: int = 1
        self.line_frequency: int = 50

        self.measured_value: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Range": list(CURRENT_RANGES),
            "Rate": list(RATES),
            "Average": 1,
            "Line frequency in Hz": list(LINE_FREQUENCIES),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and checks the values."""
        self.gui_parameters = parameters

    def initialize(self) -> None:
        """Read the identification and reset the instrument."""
        identification = self.get_identification()
        debug(f"Identification: {identification}")
        self.reset()

    def configure(self) -> None:
        """Convert and check the GUI values, then write them to the instrument."""
        parameters = self.gui_parameters
        self.line_frequency = lookup(
            LINE_FREQUENCIES,
            "Line frequency in Hz",
            str(parameters.get("Line frequency in Hz", "50")),
        )
        self.nplc = lookup(RATES, "Rate", parameters.get("Rate", "Fast"))
        self.current_range = lookup(CURRENT_RANGES, "Range", parameters.get("Range", "Auto"))

        average = parameters.get("Average", 1)
        try:
            self.average_count = int(average)
        except (ValueError, TypeError) as e:
            msg = f"Average must be a whole number from 1 to {MAX_AVERAGE_COUNT}, not '{average}'."
            raise ValueError(msg) from e
        if not 1 <= self.average_count <= MAX_AVERAGE_COUNT:
            msg = f"Average must be a whole number from 1 to {MAX_AVERAGE_COUNT}, not {self.average_count}."
            raise ValueError(msg)

        # sent first, right after the reset of initialize(), as the line frequency affects the integration time
        self.set_line_frequency(self.line_frequency)
        self.configure_current_measurement()

        self.set_median_filter(median_filter=False)
        if self.average_count == 1:
            self.set_average_filter(average_filter=False)
        else:
            self.set_average_filter(average_filter=True)
            self.set_average_filter_type("REP")
            self.set_average_count(self.average_count)

        self.set_nplc(self.nplc)

        if self.current_range == "AUTO":
            self.set_current_autorange(current_autorange=True)

    # check_driver: ignore DC014 - the READ? query is split over measure and read_result, so that other instruments
    # measure while the 6514 integrates; get_current sends it in one call
    def measure(self) -> None:
        """Trigger a new reading."""
        self.port.write("READ?")

    def read_result(self) -> None:
        """Read the answer of the READ? query: reading, timestamp, status."""
        result = self.port.read()
        self.measured_value = float(result.split(",")[0])

    def call(self) -> list[float]:
        """Return the measured current."""
        return [self.measured_value]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument to its default settings (*RST)."""
        self.port.write("*RST")

    @command
    def set_line_frequency(self, line_frequency: LineFrequency) -> None:
        """Set the power line frequency."""
        self.port.write(f":SYST:LFR {int(line_frequency)}")

    @command
    def configure_current_measurement(self) -> None:
        """Configure the instrument for current measurements (:CONF:CURR)."""
        self.port.write(f":CONF:{MEASUREMENT_FUNCTION}")

    @command
    def set_median_filter(self, median_filter: bool) -> None:
        """Switch the median filter on or off."""
        self.port.write(f":SENS:MED:STAT {'ON' if median_filter else 'OFF'}")

    @command
    def set_average_filter(self, average_filter: bool) -> None:
        """Switch the averaging filter on or off."""
        self.port.write(f":SENS:AVER:STAT {'ON' if average_filter else 'OFF'}")

    @command
    def set_average_filter_type(self, average_filter_type: AverageFilterType) -> None:
        """Set the type of the averaging filter: repeating (REP) or moving (MOV)."""
        self.port.write(f":SENS:AVER:TCON {average_filter_type}")

    @command
    def set_average_count(self, average_count: AverageCount) -> None:
        """Set the number of readings the averaging filter averages."""
        self.port.write(f":SENS:AVER:COUN {average_count}")

    @command
    def set_nplc(self, nplc: Nplc) -> None:
        """Set the integration time of current measurements in number of power line cycles."""
        self.port.write(f":SENS:{MEASUREMENT_FUNCTION}:NPLC {nplc:g}")

    @command
    def set_current_autorange(self, current_autorange: bool) -> None:
        """Switch the autorange of current measurements on or off."""
        self.port.write(f":SENS:{MEASUREMENT_FUNCTION}:RANG:AUTO {'ON' if current_autorange else 'OFF'}")

    @command(returns=("current",))
    def get_current(self) -> Amperes:
        """Trigger and return a current reading (READ?)."""
        return float(self.port.query("READ?").split(",")[0])

    @command(returns=("error",), reads="state")
    def read_error(self) -> str:
        """Return the oldest entry of the error queue."""
        return self.port.query("SYST:ERR?")

    @command(returns=("error_count",), reads="state")
    def read_error_count(self) -> int:
        """Return the number of entries in the error queue."""
        return int(self.port.query("SYST:ERR:COUN?"))

    @command(returns=("errors",), reads="state")
    def read_all_errors(self) -> str:
        """Return and clear all entries of the error queue."""
        return self.port.query("SYST:ERR:ALL?")
