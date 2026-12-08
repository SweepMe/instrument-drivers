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
# * Instrument: Keithley 194

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Seconds = Annotated[float, Unit("s"), Range(0, None)]
SamplesPerSecond = Annotated[float, Unit("S/s"), Range(0, None)]

FunctionMode = Literal[
    "Average",
    "True RMS",
    "Pos. Peak",
    "Neg. Peak",
    "Peak-to-Peak",
    "Standard Deviation",
    "Integral",
    "CH1 - CH2",
    "CH1 / CH2",
]
ChannelSelection = Literal["Channel 1", "Channel 2", "Composite CH1 and CH2"]
MeasureRange = Literal["Auto", "320 mV", "3.2 V", "32 V", "200 V"]
TriggerMode = Literal[
    "Continuous (int)",
    "Single (int)",
    "Continuous (ext)",
    "Single (ext)",
    "Continuous (pos. slope)",
    "Single (pos. slope)",
    "Continuous (neg. slope)",
    "Single (neg. slope)",
]
Filter = Literal["Off", "500kHz", "50kHz"]
Coupling = Literal["DC", "AC", "Ground"]

# Function mode -> function command F and the unit of the reading
MODES: dict[str, str] = {
    "Average": "F1",
    "True RMS": "F2",
    "Pos. Peak": "F3",
    "Neg. Peak": "F4",
    "Peak-to-Peak": "F5",
    "Standard Deviation": "F6",
    "Integral": "F7",
    "CH1 - CH2": "F20",
    "CH1 / CH2": "F21",
}
MODE_UNITS: dict[str, str] = {
    "Average": "V",
    "True RMS": "V",
    "Pos. Peak": "V",
    "Neg. Peak": "V",
    "Peak-to-Peak": "V",
    "Standard Deviation": "V",
    "Integral": "V^2",
    "CH1 - CH2": "V",
    "CH1 / CH2": "x",
}

# Channel -> channel command C
CHANNELS: dict[str, str] = {
    "Channel 1": "C1",
    "Channel 2": "C2",
    "Composite CH1 and CH2": "C3",
}

# Range -> range command R
RANGES: dict[str, str] = {
    "Auto": "R0",
    "320 mV": "R1",
    "3.2 V": "R2",
    "32 V": "R3",
    "200 V": "R4",
}

# Trigger -> trigger command T: T26 and T27 start on X, T6 and T7 on the external trigger, T20 to T23 on a slope of
# the signal at the trigger level
TRIGGERS: dict[str, str] = {
    "Continuous (int)": "T26",
    "Single (int)": "T27",
    "Continuous (ext)": "T6",
    "Single (ext)": "T7",
    "Continuous (pos. slope)": "T20",
    "Single (pos. slope)": "T21",
    "Continuous (neg. slope)": "T22",
    "Single (neg. slope)": "T23",
}

# Filter -> filter command P
FILTERS: dict[str, str] = {
    "Off": "P0",
    "500kHz": "P1",
    "50kHz": "P2",
}

# Coupling -> input coupling command I
COUPLINGS: dict[str, str] = {
    "DC": "I0",
    "AC": "I1",
    "Ground": "I2",
}


class Device(EmptyDevice):
    """Driver for the Keithley 194 high speed voltmeter."""

    def __init__(self) -> None:
        """Define the port; the variable depends on the function mode and is set in apply_gui_parameters."""
        super().__init__()

        self.shortname = "Keithley194Logger"

        # Variable of the default mode; apply_gui_parameters sets the one of the selected mode
        self.variables = ["Average"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB"]

        self.port_properties = {
            "timeout": 3,
            "delay": 0.05,
        }

        # GUI parameters, as given; configure() converts and checks them
        self.trigger: str = "Continuous (int)"
        self.channel: str = "Channel 1"
        self.mode: str = "Average"
        self.rate: Any = "1E+04"
        self.samplingtime: Any = "1E-03"
        self.range: str = "Auto"
        self.triggerlevel: Any = 0.0
        self.filter: str = "Off"
        self.coupling: str = "DC"
        self.delay: Any = 0.0
        self.port_string: str = ""

        # Converted values
        self.sampling_rate: float = 1e4
        self.sampling_time: float = 1e-3
        self.trigger_delay: float = 0.0
        self.trigger_level: float | None = None

        self.data: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields; the trigger level is shown for the slope triggers only."""
        self.trigger = parameters.get("Trigger", "Single (int)")
        new_parameters = {
            "Function Mode": list(MODES),
            "Channel": list(CHANNELS),
            "Sampling Rate in S/s": "1E+04",
            "Sampling Time in s": "1E-03",
            "Range": list(RANGES),
            "Trigger": list(TRIGGERS),
            "Filter": list(FILTERS),
            "Coupling": list(COUPLINGS),
            "Delay in s": 0.000,
        }

        if "slope" in self.trigger:
            new_parameters["Trigger Level (V)"] = 0.000

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI and set the variable of the selected function mode."""
        self.channel = parameters.get("Channel", "Channel 1")
        self.mode = parameters.get("Function Mode", "Average")
        self.rate = parameters.get("Sampling Rate in S/s", "1E+04")
        self.samplingtime = parameters.get("Sampling Time in s", "1E-03")
        self.range = parameters.get("Range", "Auto")
        self.trigger = parameters.get("Trigger", "Continuous (int)")
        self.triggerlevel = parameters.get("Trigger Level (V)", 0.000)
        self.filter = parameters.get("Filter", "Off")
        self.coupling = parameters.get("Coupling", "DC")
        self.delay = parameters.get("Delay in s", 0.000)
        self.port_string = parameters.get("Port", "")

        # The variable is named after the function mode
        self.variables = [self.mode]
        self.units = [MODE_UNITS.get(self.mode, "")]
        self.plottype = [True]
        self.savetype = [True]

    def initialize(self) -> None:
        """Set the GPIB end of line handling and the output format: one ASCII reading without prefix and suffix."""
        self.set_eoi_bus_hold_off(2)
        self.set_data_format(1)

    def configure(self) -> None:
        """Convert and check the GUI values, then set channel, function, sampling, range, filter, coupling, delay."""
        self.convert_gui_parameters()

        # The channel that is not used gets the single external trigger, which disables it
        if self.channel.endswith("1"):
            self.set_external_trigger(2)
        elif self.channel.endswith("2"):
            self.set_external_trigger(1)

        self.set_channel(self.channel)
        self.set_function_mode(self.mode)
        self.set_sampling_rate(self.sampling_rate)
        self.set_sampling_time(self.sampling_time)
        self.set_measure_range(self.range)
        self.set_filter(self.filter)
        self.set_coupling(self.coupling)
        self.set_trigger_delay(self.trigger_delay)
        self.disable_reading_buffer()

    def unconfigure(self) -> None:
        """Set the trigger back to continuous."""
        self.set_trigger("Continuous (int)")

    def measure(self) -> None:
        """Send the trigger, which starts the measurement for the internal triggers."""
        self.set_trigger(self.trigger, self.trigger_level)

    def read_result(self) -> None:
        """Read the reading; with an external or slope trigger that did not happen yet, this waits until the timeout."""
        self.data = self.read_reading()

    def call(self) -> list[float]:
        """Return the reading."""
        return [self.data]

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def convert_gui_parameters(self) -> None:
        """Convert the GUI values and refuse unknown selections."""
        for key, value, choices in (
            ("Channel", self.channel, CHANNELS),
            ("Function Mode", self.mode, MODES),
            ("Range", self.range, RANGES),
            ("Trigger", self.trigger, TRIGGERS),
            ("Filter", self.filter, FILTERS),
            ("Coupling", self.coupling, COUPLINGS),
        ):
            if value not in choices:
                msg = f"{key} '{value}' is not supported. Choose one of {', '.join(choices)}."
                raise ValueError(msg)

        self.sampling_rate = self.to_float("Sampling Rate in S/s", self.rate)
        self.sampling_time = self.to_float("Sampling Time in s", self.samplingtime)
        self.trigger_delay = self.to_float("Delay in s", self.delay)
        self.trigger_level = self.to_float("Trigger Level (V)", self.triggerlevel) if "slope" in self.trigger else None

    @staticmethod
    def to_float(key: str, value: str | float) -> float:
        """Convert a GUI value to a float, with a message naming the field."""
        try:
            return float(value)
        except (TypeError, ValueError) as e:
            msg = f"{key} '{value}' is not a number."
            raise ValueError(msg) from e

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands. Each command ends with X, which makes the instrument execute the commands it received.

    @command
    def set_eoi_bus_hold_off(self, eoi_bus_hold_off: Annotated[int, Range(0, 3)]) -> None:
        """Set the EOI and bus hold-off mode (K0 to K3, see the manual); the driver uses K2."""
        self.port.write(f"K{eoi_bus_hold_off}X")

    @command
    def set_data_format(self, data_format: Annotated[int, Range(0, 9)]) -> None:
        """Set the data format (G1: one ASCII reading without prefix and suffix)."""
        self.port.write(f"G{data_format}X")

    @command
    def set_external_trigger(self, channel: Annotated[int, Range(1, 2)]) -> None:
        """Select the channel and set its trigger to single external (T7), which disables a channel not in use."""
        self.port.write(f"C{channel}T7X")

    @command
    def set_channel(self, channel_selection: ChannelSelection) -> None:
        """Select the active channel: channel 1, channel 2 or both."""
        self.port.write(f"{CHANNELS[channel_selection]}X")

    @command
    def set_function_mode(self, function_mode: FunctionMode) -> None:
        """Set the function that calculates the reading from the samples."""
        self.port.write(f"{MODES[function_mode]}X")

    @command
    def set_sampling_rate(self, sampling_rate: SamplesPerSecond) -> None:
        """Set the sampling rate, rounded to an integer."""
        self.port.write(f"S1,{round(sampling_rate):.5E}X")

    @command
    def set_sampling_time(self, sampling_time: Seconds) -> None:
        """Set the time over which samples are taken for one reading."""
        self.port.write(f"N1,{sampling_time:.5E}X")

    @command
    def set_measure_range(self, measure_range: MeasureRange) -> None:
        """Set the measurement range."""
        self.port.write(f"{RANGES[measure_range]}X")

    @command
    def set_filter(self, filter_frequency: Filter) -> None:
        """Set the input filter: off, 500 kHz or 50 kHz."""
        self.port.write(f"{FILTERS[filter_frequency]}X")

    @command
    def set_coupling(self, coupling: Coupling) -> None:
        """Set the input coupling: DC, AC or ground."""
        self.port.write(f"{COUPLINGS[coupling]}X")

    @command
    def set_trigger_delay(self, trigger_delay: Seconds) -> None:
        """Set the delay between trigger and sampling, in seconds."""
        self.port.write(f"W1,{trigger_delay}X")

    @command
    def disable_reading_buffer(self) -> None:
        """Disable the reading buffer (Q0)."""
        self.port.write("Q0X")

    @command
    def set_trigger(self, trigger_mode: TriggerMode, trigger_level: Volts | None = None) -> None:
        """Set the trigger, which starts the measurement for the internal triggers; slope triggers need a level."""
        if trigger_level is None:
            self.port.write(f"{TRIGGERS[trigger_mode]}X")
        else:
            self.port.write(f"{TRIGGERS[trigger_mode]},{trigger_level}X")

    @command(returns=("reading",), reads="last")
    def read_reading(self) -> float:
        """Read the reading of the last trigger."""
        return float(self.port.read())
