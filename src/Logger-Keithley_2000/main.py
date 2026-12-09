# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2021-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Keithley 2000

"""SweepMe! driver for the Keithley 2000 digital multimeter."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# SCPI measurement functions of the instrument
ScpiFunction = Literal["VOLT:DC", "VOLT:AC", "CURR:DC", "CURR:AC", "RES", "FRES", "FREQ", "PER", "TEMP", "DIOD", "CONT"]

# The functions whose integration time can be set
NplcFunction = Annotated[Literal["VOLT:DC", "VOLT:AC", "CURR:DC", "CURR:AC", "RES", "FRES", "TEMP"], Selector()]

# The functions with auto range
RangeFunction = Annotated[Literal["VOLT:DC", "VOLT:AC", "CURR:DC", "CURR:AC", "RES", "FRES"], Selector()]

TemperatureUnit = Literal["C", "K", "F"]

Nplc = Annotated[float, Range(0.01, 10.0)]

# Mode as shown in the GUI -> SCPI function
MODES: dict[str, ScpiFunction] = {
    "Voltage DC": "VOLT:DC",
    "Voltage AC": "VOLT:AC",
    "Current DC": "CURR:DC",
    "Current AC": "CURR:AC",
    "Resistance": "RES",
    "FResistance": "FRES",
    "Frequency": "FREQ",
    "Period": "PER",
    "Temperature": "TEMP",
    "Diode": "DIOD",
    "Continuity": "CONT",
}

# Mode -> unit of the reading; the temperature unit is chosen by the user
MODE_UNITS: dict[str, str] = {
    "Voltage DC": "V",
    "Voltage AC": "V",
    "Current DC": "A",
    "Current AC": "A",
    "Resistance": "Ohm",
    "FResistance": "Ohm",
    "Frequency": "Hz",
    "Period": "s",
    "Diode": "V",
    "Continuity": "Ohm",
}

# The integration time cannot be set for frequency, period, diode test, and continuity
NPLC_MODES = ("Voltage DC", "Voltage AC", "Current DC", "Current AC", "Resistance", "FResistance", "Temperature")

# Auto range is only available for voltage, current, and resistance
AUTORANGE_MODES = ("Voltage DC", "Voltage AC", "Current DC", "Current AC", "Resistance", "FResistance")

# NPLC label -> integration time in power line cycles
NPLC_TYPES: dict[str, float] = {
    "Fastest (0.01)": 0.01,
    "Fast (0.1)": 0.1,
    "Medium (1.0)": 1.0,
    "Slow (10.0)": 10.0,
}

# Temperature unit as shown in the GUI -> SCPI unit
TEMPERATURE_UNITS: dict[str, TemperatureUnit] = {
    "°C": "C",
    "K": "K",
    "°F": "F",
}


class Device(EmptyDevice):
    """Driver for the Keithley 2000 digital multimeter."""

    def __init__(self) -> None:
        """Define the port; the variable depends on the mode and is set in apply_gui_parameters."""
        super().__init__()

        self.shortname = "Keithley2000"

        self.port_manager = True
        self.port_types = ["COM", "GPIB"]

        self.port_properties = {
            # AC functions with slow rate need 1.2 s per reading, auto range can need several readings
            "timeout": 10,
            "EOL": "\r",
            "baudrate": 9600,  # factory default
        }

        # GUI parameters, as given; configure() checks and converts them
        self.port_string: str = ""
        self.mode: str = "Voltage DC"
        self.nplc_label: str = "Fastest (0.01)"
        self.display: str = "On"
        self.temperature_unit: str = "°C"

        self.nplc: float = 0.01

        # measured value
        self.value_measured: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI parameters and their options depending on the current selection."""
        mode = parameters.get("Mode", "Voltage DC")

        new_parameters: dict[str, Any] = {
            "Mode": list(MODES),
        }

        if mode in NPLC_MODES:
            new_parameters["NPLC"] = list(NPLC_TYPES)

        new_parameters.update(
            {
                "Range": ["Auto"],
                "Display": ["On", "Off"],
            },
        )

        if mode == "Temperature":
            new_parameters["Temperature unit"] = list(TEMPERATURE_UNITS)

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters selected by the user and update the returned variables."""
        self.port_string = parameters.get("Port", "")
        self.mode = parameters.get("Mode", "Voltage DC")
        self.nplc_label = parameters.get("NPLC", "Fastest (0.01)")
        self.display = parameters.get("Display", "On")
        self.temperature_unit = parameters.get("Temperature unit", "°C")

        self.variables = [self.mode]

        if self.mode == "Temperature":
            self.units = [self.temperature_unit]
        else:
            self.units = [MODE_UNITS.get(self.mode, "")]

        self.plottype = [True]
        self.savetype = [True]

    def initialize(self) -> None:
        """Reset the instrument once at the beginning of the measurement."""
        self.reset()
        self.clear_status()
        self.set_beeper(False)

        # no instance has configured a measurement function yet
        self.device_communication[self.port_string] = {"mode": None}

    def deinitialize(self) -> None:
        """Restore the front panel settings at the end of the measurement."""
        if self.display == "Off":
            self.set_display(True)
        self.set_beeper(True)

    def configure(self) -> None:
        """Check the GUI values, then configure the measurement function and the trigger."""
        if self.mode not in MODES:
            msg = f"Mode '{self.mode}' is not supported. Choose one of {', '.join(MODES)}."
            raise ValueError(msg)

        if self.mode in NPLC_MODES:
            if self.nplc_label not in NPLC_TYPES:
                msg = f"NPLC '{self.nplc_label}' is not supported. Choose one of {', '.join(NPLC_TYPES)}."
                raise ValueError(msg)
            self.nplc = NPLC_TYPES[self.nplc_label]

        if self.mode == "Temperature" and self.temperature_unit not in TEMPERATURE_UNITS:
            msg = (
                f"Temperature unit '{self.temperature_unit}' is not supported. "
                f"Choose one of {', '.join(TEMPERATURE_UNITS)}."
            )
            raise ValueError(msg)

        self.configure_mode()

        if self.display == "Off":
            self.set_display(False)

        # needed to use the "READ?" command
        self.set_continuous_initiation(False)

    def unconfigure(self) -> None:
        """Switch the display on again if it was switched off."""
        if self.display == "Off":
            self.set_display(True)

    def measure(self) -> None:
        """Trigger a measurement and read the result.

        Triggering and reading are done in the same phase, so that several driver instances sharing the same
        instrument cannot interleave their requests.
        """
        # another driver instance on the same instrument might have changed the measurement function
        if self.device_communication[self.port_string]["mode"] != self.mode:
            self.configure_mode()

        self.value_measured = self.read_value()

    def call(self) -> list[float]:
        """Return the measured value."""
        return [self.value_measured]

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
    def set_beeper(self, beeper: bool) -> None:
        """Switch the beeper on or off."""
        self.port.write(f"SYST:BEEP:STAT {'ON' if beeper else 'OFF'}")

    @command
    def set_display(self, display: bool) -> None:
        """Switch the front panel display on or off."""
        self.port.write(f":DISP:ENAB {'ON' if display else 'OFF'}")

    @command
    def set_function(self, function: ScpiFunction) -> None:
        """Set the measurement function."""
        self.port.write(f':SENS:FUNC "{function}"')

    @command
    def set_temperature_unit(self, temperature_unit: TemperatureUnit) -> None:
        """Set the unit of the temperature readings: C, K, or F."""
        self.port.write(f":UNIT:TEMP {temperature_unit}")

    @command
    def set_nplc(self, function: NplcFunction, nplc: Nplc) -> None:
        """Set the integration time of a function in number of power line cycles."""
        self.port.write(f":SENS:{function}:NPLC {nplc}")

    @command
    def set_autorange(self, function: RangeFunction, autorange: bool) -> None:
        """Switch the auto range of a function on or off."""
        self.port.write(f":SENS:{function}:RANG:AUTO {'ON' if autorange else 'OFF'}")

    @command
    def set_continuous_initiation(self, continuous_initiation: bool) -> None:
        """Switch the continuous initiation of the trigger model on or off; READ? needs it off."""
        self.port.write(f"INIT:CONT {'ON' if continuous_initiation else 'OFF'}")

    @command(returns=("reading",))
    def read_value(self) -> float:
        """Trigger a single measurement and return the reading in the unit of the selected function."""
        return float(self.port.query("READ?"))

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def configure_mode(self) -> None:
        """Set the measurement function including its temperature unit, integration time, and range."""
        function = MODES[self.mode]
        self.set_function(function)

        if self.mode == "Temperature":
            self.set_temperature_unit(TEMPERATURE_UNITS[self.temperature_unit])

        if self.mode in NPLC_MODES:
            self.set_nplc(function, self.nplc)

        if self.mode in AUTORANGE_MODES:
            self.set_autorange(function, True)

        self.device_communication[self.port_string]["mode"] = self.mode
