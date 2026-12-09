# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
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
# * Instrument: Keithley 2182A

"""SweepMe! driver for the Keithley 2182A nanovoltmeter."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Annotated, Any, Literal

from pysweepme import debug
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]

# The measurement channel a command addresses; it is part of every such command (:SENS:VOLT:CHAN1:...)
Channel = Annotated[int, Selector(), Range(1, 2)]

# The measurement functions of the instrument
FunctionName = Literal["VOLT", "TEMP"]

# The function whose settings a command changes
Function = Annotated[FunctionName, Selector()]

TemperatureTransducer = Literal["TC", "INT"]
ThermocoupleType = Literal["J", "K", "T", "E", "N", "R", "S", "B"]
TemperatureUnit = Literal["C", "K", "F"]
DigitalFilterType = Literal["MOV", "REP"]

# Channel as shown in the GUI -> channel number
CHANNELS: dict[str, int] = {
    "Channel 1": 1,
    "Channel 2": 2,
}

# Mode -> SCPI function
MODES: dict[str, FunctionName] = {
    "Voltage": "VOLT",
    "Temperature": "TEMP",
}

# Voltage range as shown in the GUI -> expected reading in V, None selects auto range
VOLTAGE_RANGES: dict[str, dict[str, float | None]] = {
    "Channel 1": {
        "Auto": None,
        "10 mV": 0.01,
        "100 mV": 0.1,
        "1 V": 1.0,
        "10 V": 10.0,
        "100 V": 100.0,
    },
    "Channel 2": {
        "Auto": None,
        "100 mV": 0.1,
        "1 V": 1.0,
        "10 V": 10.0,
    },
}

# Largest expected reading per channel in V
MAX_VOLTAGE_RANGES: dict[int, float] = {1: 100.0, 2: 10.0}

# NPLC label -> integration time in number of power line cycles
NPLC_TYPES: dict[str, float] = {
    "Fastest (0.01)": 0.01,
    "Fast (0.1)": 0.1,
    "Medium (1)": 1.0,
    "Default (5)": 5.0,
    "Slow (10)": 10.0,
    "Slowest (50)": 50.0,
}

# Digital filter as shown in the GUI -> filter type, None switches the filter off
DIGITAL_FILTERS: dict[str, DigitalFilterType | None] = {
    "Off": None,
    "Moving": "MOV",
    "Repeat": "REP",
}

MAX_FILTER_COUNT = 100
"""Largest number of readings the digital filter averages."""

THERMOCOUPLE_TYPES: tuple[ThermocoupleType, ...] = ("J", "K", "T", "E", "N", "R", "S", "B")

# Temperature unit as shown in the GUI -> SCPI unit
TEMPERATURE_UNITS: dict[str, TemperatureUnit] = {
    "°C": "C",
    "K": "K",
    "°F": "F",
}

ERROR_QUEUE_SIZE = 10
"""The error queue of the 2182A holds up to 10 messages."""


class Device(EmptyDevice):
    """Driver for the Keithley 2182A nanovoltmeter to measure voltages or thermocouple temperatures."""

    def __init__(self) -> None:
        """Define the port; the variable depends on the mode and is set in apply_gui_parameters."""
        super().__init__()

        self.shortname = "Keithley 2182A"

        self.port_manager = True
        self.port_types = ["GPIB", "COM"]

        self.port_properties = {
            "timeout": 10,
            "baudrate": 19200,
            "EOL": "\r",
        }

        # GUI parameters, as given; configure() checks and converts them
        self.port_string: str = ""
        self.channel: str = "Channel 1"
        self.mode: str = "Voltage"
        self.voltage_range: str = "Auto"
        self.nplc_label: str = "Default (5)"
        self.digital_filter: str = "Off"
        self.filter_count_input: Any = 10
        self.analog_filter: bool = False
        self.thermocouple_type: str = "J"
        self.temperature_unit: str = "°C"
        self.display: str = "On"

        # converted values
        self.nplc: float = 5.0
        self.filter_count: int = 10

        # measured value
        self.measured_value: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI parameters and their options depending on the current selection."""
        channel = parameters.get("Channel", "Channel 1")
        mode = parameters.get("Mode", "Voltage")
        digital_filter = parameters.get("Digital filter", "Off")

        new_parameters: dict[str, Any] = {
            "Channel": list(CHANNELS),
            "Mode": list(MODES),
        }

        if mode == "Voltage":
            new_parameters["Range"] = list(VOLTAGE_RANGES.get(channel, VOLTAGE_RANGES["Channel 1"]))
        else:
            new_parameters["Thermocouple type"] = list(THERMOCOUPLE_TYPES)
            new_parameters["Temperature unit"] = list(TEMPERATURE_UNITS)

        new_parameters.update(
            {
                "NPLC": list(NPLC_TYPES),
                "Digital filter": list(DIGITAL_FILTERS),
            },
        )

        if digital_filter != "Off":
            new_parameters["Filter count"] = 10

        new_parameters.update(
            {
                "Analog filter": False,
                "Display": ["On", "Off"],
            },
        )

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters selected by the user, update the returned variable and the timeout."""
        self.port_string = parameters.get("Port", "")
        self.channel = parameters.get("Channel", "Channel 1")
        self.mode = parameters.get("Mode", "Voltage")
        self.nplc_label = parameters.get("NPLC", "Default (5)")
        self.analog_filter = bool(parameters.get("Analog filter", False))
        self.display = parameters.get("Display", "On")

        if self.mode == "Voltage":
            self.voltage_range = parameters.get("Range", "Auto")
        else:
            self.thermocouple_type = parameters.get("Thermocouple type", "J")
            self.temperature_unit = parameters.get("Temperature unit", "°C")

        self.digital_filter = parameters.get("Digital filter", "Off")
        if self.digital_filter != "Off":
            self.filter_count_input = parameters.get("Filter count", 10)

        if self.mode == "Voltage":
            self.variables = ["Voltage"]
            self.units = ["V"]
        else:
            self.variables = ["Temperature"]
            self.units = [self.temperature_unit]

        self.plottype = [True]
        self.savetype = [True]

        # The timeout must be known before the port opens, so it is estimated here and not in configure().
        # One conversion takes up to NPLC/50 s (50 Hz) and autozero roughly doubles it. The filter needs 'count'
        # conversions per reading and the analog filter adds 125 ms settling time to each conversion.
        nplc = NPLC_TYPES.get(self.nplc_label, 5.0)
        count = 1
        if self.digital_filter != "Off":
            try:
                count = int(self.filter_count_input)
            except (TypeError, ValueError):
                count = 10
        conversion_time = 2 * nplc / 50 + (0.125 if self.analog_filter else 0.0)
        self.port_properties["timeout"] = max(10.0, 2 * count * conversion_time + 5.0)

    def initialize(self) -> None:
        """Reset the instrument once at the beginning of the measurement."""
        self.reset()
        self.clear_status()
        self.set_beeper(False)

        # no instance has configured a channel and function yet
        self.device_communication[self.port_string] = {"setup": None}

    def deinitialize(self) -> None:
        """Restore the front panel settings at the end of the measurement."""
        if self.display == "Off":
            self.set_display(True)
        self.set_beeper(True)

    def configure(self) -> None:
        """Check the GUI values, then configure the channel, the measurement function, and the trigger."""
        self.check_gui_values()

        # needed to use the "READ?" command
        self.set_continuous_initiation(False)

        self.configure_measurement()

        if self.display == "Off":
            self.set_display(False)

        self.print_errors()

    def unconfigure(self) -> None:
        """Switch the display on again if it was switched off."""
        if self.display == "Off":
            self.set_display(True)

    def measure(self) -> None:
        """Trigger a measurement and read the result.

        Triggering and reading are done in the same phase, so that several driver instances sharing the same
        instrument, e.g. one for each channel, cannot interleave their requests.
        """
        # another driver instance on the same instrument might have changed the channel or function
        if self.device_communication[self.port_string]["setup"] != self.setup_key():
            self.configure_measurement()

        self.measured_value = self.read_value()

    def call(self) -> list[float]:
        """Return the measured value."""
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

    @command(returns=("error",), reads="state")
    def read_error(self) -> str:
        """Return the oldest message of the error queue."""
        return str(self.port.query(":SYST:ERR?"))

    @command
    def set_beeper(self, beeper: bool) -> None:
        """Switch the beeper on or off."""
        self.port.write(f":SYST:BEEP:STAT {'ON' if beeper else 'OFF'}")

    @command
    def set_display(self, display: bool) -> None:
        """Switch the front panel display on or off."""
        self.port.write(f":DISP:ENAB {'ON' if display else 'OFF'}")

    @command
    def set_continuous_initiation(self, continuous_initiation: bool) -> None:
        """Switch the continuous initiation of the trigger model on or off; READ? needs it off."""
        self.port.write(f":INIT:CONT {'ON' if continuous_initiation else 'OFF'}")

    @command
    def set_function(self, measurement_function: FunctionName) -> None:
        """Set the measurement function: VOLT or TEMP."""
        self.port.write(f':SENS:FUNC "{measurement_function}"')

    @command
    def set_channel(self, active_channel: Annotated[int, Range(1, 2)]) -> None:
        """Select the channel that is measured: 1 or 2."""
        self.port.write(f":SENS:CHAN {active_channel}")

    @command
    def set_nplc(self, function: Function, nplc: Annotated[float, Range(0.01, 60.0)]) -> None:
        """Set the integration time of a function in number of power line cycles; NPLC is shared by both channels."""
        self.port.write(f":SENS:{function}:NPLC {nplc}")

    @command
    def set_voltage_autorange(self, channel: Channel, voltage_autorange: bool) -> None:
        """Switch the voltage auto range of a channel on or off."""
        self.port.write(f":SENS:VOLT:CHAN{channel}:RANG:AUTO {'ON' if voltage_autorange else 'OFF'}")

    @command
    def set_voltage_range(self, channel: Channel, voltage_range: Annotated[Volts, Range(0.0, 100.0)]) -> None:
        """Set the voltage range of a channel by the expected reading, which switches auto range off.

        Channel 1 goes up to 100 V, channel 2 up to 10 V.
        """
        if voltage_range > MAX_VOLTAGE_RANGES[channel]:
            msg = (
                f"Voltage range of {voltage_range} V is too high for channel {channel}, "
                f"the largest range is {MAX_VOLTAGE_RANGES[channel]:g} V."
            )
            raise ValueError(msg)
        self.port.write(f":SENS:VOLT:CHAN{channel}:RANG {voltage_range}")

    @command
    def set_temperature_transducer(self, temperature_transducer: TemperatureTransducer) -> None:
        """Set the temperature transducer: TC (thermocouple) or INT (internal reference junction)."""
        self.port.write(f":SENS:TEMP:TRAN {temperature_transducer}")

    @command
    def set_thermocouple_type(self, thermocouple_type: ThermocoupleType) -> None:
        """Set the thermocouple type."""
        self.port.write(f":SENS:TEMP:TC {thermocouple_type}")

    @command
    def set_temperature_unit(self, temperature_unit: TemperatureUnit) -> None:
        """Set the unit of the temperature readings: C, K, or F."""
        self.port.write(f":UNIT:TEMP {temperature_unit}")

    @command
    def set_digital_filter(self, function: Function, channel: Channel, digital_filter: bool) -> None:
        """Switch the digital filter of a function and channel on or off."""
        self.port.write(f":SENS:{function}:CHAN{channel}:DFIL {'ON' if digital_filter else 'OFF'}")

    @command
    def set_digital_filter_type(self, function: Function, channel: Channel, filter_type: DigitalFilterType) -> None:
        """Set the type of the digital filter of a function and channel: moving (MOV) or repeating (REP)."""
        self.port.write(f":SENS:{function}:CHAN{channel}:DFIL:TCON {filter_type}")

    @command
    def set_digital_filter_count(
        self,
        function: Function,
        channel: Channel,
        filter_count: Annotated[int, Range(1, MAX_FILTER_COUNT)],
    ) -> None:
        """Set the number of readings averaged by the digital filter of a function and channel."""
        self.port.write(f":SENS:{function}:CHAN{channel}:DFIL:COUN {filter_count}")

    @command
    def set_analog_filter(self, function: Function, channel: Channel, analog_filter: bool) -> None:
        """Switch the analog low-pass filter of a function and channel on or off."""
        self.port.write(f":SENS:{function}:CHAN{channel}:LPAS {'ON' if analog_filter else 'OFF'}")

    @command(returns=("reading",))
    def read_value(self) -> float:
        """Trigger a single measurement and return the reading in V or in the temperature unit."""
        return float(self.port.query(":READ?"))

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def check_gui_values(self) -> None:
        """Convert the GUI values and raise a ValueError naming the allowed values if one is not supported."""
        check_option("Channel", self.channel, CHANNELS)
        check_option("Mode", self.mode, MODES)
        check_option("NPLC", self.nplc_label, NPLC_TYPES)
        self.nplc = NPLC_TYPES[self.nplc_label]

        if self.mode == "Voltage":
            check_option(f"Range of {self.channel}", self.voltage_range, VOLTAGE_RANGES[self.channel])
        else:
            check_option("Thermocouple type", self.thermocouple_type, THERMOCOUPLE_TYPES)
            check_option("Temperature unit", self.temperature_unit, TEMPERATURE_UNITS)

        check_option("Digital filter", self.digital_filter, DIGITAL_FILTERS)
        if self.digital_filter != "Off":
            self.filter_count = int(self.filter_count_input)
            if not 1 <= self.filter_count <= MAX_FILTER_COUNT:
                msg = f"Filter count must be between 1 and {MAX_FILTER_COUNT}, not {self.filter_count}."
                raise ValueError(msg)

    def setup_key(self) -> tuple[Any, ...]:
        """Return the settings of this instance that other instances on the same instrument might change."""
        return (
            self.channel,
            self.mode,
            self.nplc,
            self.voltage_range,
            self.digital_filter,
            self.filter_count,
            self.analog_filter,
            self.thermocouple_type,
            self.temperature_unit,
        )

    def configure_measurement(self) -> None:
        """Set channel, function, integration time, range, filters, and temperature settings."""
        function = MODES[self.mode]
        channel = CHANNELS[self.channel]

        self.set_function(function)
        self.set_channel(channel)
        self.set_nplc(function, self.nplc)

        if self.mode == "Voltage":
            voltage_range = VOLTAGE_RANGES[self.channel][self.voltage_range]
            if voltage_range is None:
                self.set_voltage_autorange(channel, True)
            else:
                self.set_voltage_range(channel, voltage_range)
        else:
            self.set_temperature_transducer("TC")
            self.set_thermocouple_type(self.thermocouple_type)
            self.set_temperature_unit(TEMPERATURE_UNITS[self.temperature_unit])

        filter_type = DIGITAL_FILTERS[self.digital_filter]
        if filter_type is None:
            self.set_digital_filter(function, channel, False)
        else:
            self.set_digital_filter_type(function, channel, filter_type)
            self.set_digital_filter_count(function, channel, self.filter_count)
            self.set_digital_filter(function, channel, True)

        self.set_analog_filter(function, channel, self.analog_filter)

        self.device_communication[self.port_string]["setup"] = self.setup_key()

    def print_errors(self) -> None:
        """Read the error queue and write all errors to the debug log."""
        for _ in range(ERROR_QUEUE_SIZE):
            error = self.read_error()
            if int(error.split(",")[0]) == 0:
                break
            debug(f"Keithley 2182A error: {error}")


def check_option(name: str, label: str, options: Iterable[str]) -> None:
    """Raise a ValueError naming the allowed options if the selected option is not one of them."""
    allowed = list(options)
    if label not in allowed:
        msg = f"{name} '{label}' is not supported. Choose one of {', '.join(allowed)}."
        raise ValueError(msg)
