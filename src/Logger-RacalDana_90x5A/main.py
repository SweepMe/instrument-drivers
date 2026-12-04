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
# * Instrument: Racal-Dana 9015A/9035A Counter

from __future__ import annotations

import time
from typing import Annotated, Any

from pysweepme.commands import Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

AS_IS = "As is"
# GUI mode -> command
MODES = {
    "Frequency Channel A": "F0",
    "Frequency Channel C": "F1",
    "Period Channel A": "F2",
    "Period Average Channel A": "F3",
    "Time Interval": "F4",
    "Time Interval Average": "F5",
    "Totalizer": "F6",
    "Ratio Channel A & B": "F7",
    "Pulse Rise Time": "F4M0",
    "Pulse Fall Time": "F4M1",
    "Pulse Width": "F4M2",
    "Average Pulse Rise Time": "F5M0",
    "Average Pulse Fall Time": "F5M1",
    "Average Pulse Width": "F5M2",
}
MODE_UNITS = {
    "Frequency Channel A": "Hz",
    "Frequency Channel C": "Hz",
    "Period Channel A": "s",
    "Period Average Channel A": "s",
    "Time Interval": "s",
    "Time Interval Average": "s",
    "Totalizer": "",
    "Ratio Channel A & B": "A/B",
    "Pulse Rise Time": "s",
    "Pulse Fall Time": "s",
    "Pulse Width": "s",
    "Average Pulse Rise Time": "s",
    "Average Pulse Fall Time": "s",
    "Average Pulse Width": "s",
}
# units of each mode with the invert function selected
MODE_UNITS_INVERTED = {
    "Frequency Channel A": "s",
    "Frequency Channel C": "s",
    "Period Channel A": "Hz",
    "Period Average Channel A": "Hz",
    "Time Interval": "Hz",
    "Time Interval Average": "Hz",
    "Totalizer": "",
    "Ratio Channel A & B": "B/A",
    "Pulse Rise Time": "1/s",
    "Pulse Fall Time": "1/s",
    "Pulse Width": "Hz",
    "Average Pulse Rise Time": "1/s",
    "Average Pulse Fall Time": "1/s",
    "Average Pulse Width": "Hz",
}
# gate/time multiplier of the timebase
MULTIPLIERS = {
    AS_IS: AS_IS,
    "1e+08 (only for Ratio)": "G+8",
    "1e+07 (T.I.Av., P.Av., Ratio)": "G+7",
    "1e+06 (T.I.Av., P.Av., Ratio)": "G+6",
    "1e+05 (T.I.Av., P.Av., Ratio)": "G+5",
    "1e+04 (T.I.Av., P.Av., Ratio)": "G+4",
    "1e+03 (T.I.Av., P.Av., Ratio)": "G+3",
    "1e+02 (T.I.Av., P.Av., Ratio)": "G+2",
    "1e+01 (Freq., T.I.Av., P.Av., Ratio)": "G+1",
    "1e+00 (Freq., T.I.Av., P.Av.)": "G0",
    "1e-01 (Freq., T.I., P.)": "G-1",
    "1e-02 (Freq., T.I., P.)": "G-2",
    "1e-03 (Freq., T.I., P.)": "G-3",
    "1e-04 (Freq., T.I., P.)": "G-4",
    "1e-05 (Freq., T.I., P.)": "G-5",
    "1e-06 (Freq., T.I., P.)": "G-6",
    "1e-07 (T.I., P.)": "G-7",
    "1e-08 (T.I., P.)": "G-8",
}
INPUT_CONFIGS = {
    "Channel A & B separate": "C0",
    "Channel A & B common": "C1",
    "Test with internal 10 MHz clock": "C2",
}
SLOPES_A = {
    "Ch. A pos. slope, DC coupled": "A+D",
    "Ch. A neg. slope, DC coupled": "A-D",
    "Ch. A pos. slope, AC coupled": "A+A",
    "Ch. A neg. slope, AC coupled": "A-A",
}
SLOPES_B = {
    "Ch. B pos. slope, DC coupled": "B+D",
    "Ch. B neg. slope, DC coupled": "B-D",
    "Ch. B pos. slope, AC coupled": "B+A",
    "Ch. B neg. slope, AC coupled": "B-A",
}
# trigger level: automatic at the start ("auto"), automatic before each measurement ("each") or manual ("man")
TRIGGER_MODES_A = {
    "Ch. A, AUTO trigger level at start": "auto",
    "Ch. A, AUTO trigger level before each measurement": "each",
    "Ch. A, MANUAL trigger level": "man",
}
TRIGGER_MODES_B = {
    "Ch. B, AUTO trigger level at start": "auto",
    "Ch. B, AUTO trigger level before each measurement": "each",
    "Ch. B, MANUAL trigger level": "man",
}
TRIGGER_SPEEDS = {
    "Standard: 400 Hz Minimum": "T0",
    "Lower: 75 Hz Minimum": "T1",
    "Lowest: 40 Hz Minimum": "T2",
    "Highest: 2 kHz Minimum": "T3",
}
INPUT_IMPEDANCES_A = {
    "Ch. A 1 MOhm": "E0",
    "Ch. A 50 Ohm 5 V_max (Opt. 06PA only)": "E1",
}
INPUT_IMPEDANCES_B = {
    "Ch. B 1 MOhm": "E0",
    "Ch. B 50 Ohm 5 V_max (Opt. 06PA only)": "E1",
}
DISPLAY_STATES = {
    "No display (fastest reading rate)": "D0",
    "After successful transfer": "D1",
    "Immediately after measurement": "D2",
}
OVERFLOW_HANDLINGS = ["Set result to 1E+09", "Raise error message"]
# result in case of an overflow, outside the maximum frequency of the counter
OVERFLOW_RESULT = "1E+09"
# ranges of the trigger level in V and the format of each: x.xx, xx.x or xxx
TRIGGER_LEVEL_FORMATS = [
    ((-3.2, 3.19), "1.2f"),
    ((-32.0, 31.9), "2.1f"),
    ((-320, 319), "3.0f"),
]
DEFAULT_DISPLAY_STATE = "No display (fastest reading rate)"
# the trigger input, A or B
TriggerChannel = Annotated[str, Selector()]


def lookup(options: dict[str, str], key: str, name: str) -> str:
    """Return the command of an option, or raise naming the supported options."""
    if key not in options:
        msg = f"{name} '{key}' is not supported. Use one of {list(options)}."
        raise ValueError(msg)
    return options[key]


def format_trigger_level(trigger_level: float) -> str:
    """Return a trigger level in V in the format the counter expects: x.xx, xx.x or xxx."""
    for (minimum, maximum), number_format in TRIGGER_LEVEL_FORMATS:
        if minimum <= trigger_level <= maximum:
            return format(trigger_level, number_format)
    msg = "Trigger level needs to be higher than or equal to -320 V and lower than or equal to +319 V maximum."
    raise ValueError(msg)


def check_trigger_channel(trigger_channel: str) -> str:
    """Return the trigger channel 'A' or 'B', or raise."""
    if trigger_channel not in ["A", "B"]:
        msg = f"Trigger channel '{trigger_channel}' is not supported. Use 'A' or 'B'."
        raise ValueError(msg)
    return trigger_channel


class Device(EmptyDevice):
    """Driver for the Racal-Dana 9015A and 9035A frequency counters."""

    def __init__(self) -> None:
        """Define the port and the default variable."""
        super().__init__()

        self.shortname = "RD90x5A"

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            # timeout slightly above the maximum gate time of 10 s
            "timeout": 13,
            # values are separated by carriage return and line feed
            "GPIB_EOLread": "\r\n",
        }

        self.variables = ["Frequency Channel A"]
        self.units = ["Hz"]
        self.plottype = [True]
        self.savetype = [True]

        # kept for compatibility with scripts that use the dictionaries of the driver
        self.modes = MODES
        self.mode_units = MODE_UNITS
        self.mode_units_inverted = MODE_UNITS_INVERTED
        self.multipliers = MULTIPLIERS
        self.inputconfigs = INPUT_CONFIGS
        self.slopes_a = SLOPES_A
        self.slopes_b = SLOPES_B
        self.triggermodes_a = TRIGGER_MODES_A
        self.triggermodes_b = TRIGGER_MODES_B
        self.triggerspeeds = TRIGGER_SPEEDS
        self.inputimps_a = INPUT_IMPEDANCES_A
        self.inputimps_b = INPUT_IMPEDANCES_B
        self.displaystates = DISPLAY_STATES

        self.mode: str = "Frequency Channel A"
        self.multiplier: str = AS_IS
        self.inputconfig: str = "Channel A & B separate"
        self.slope_a: str = "Ch. A pos. slope, DC coupled"
        self.slope_b: str = "Ch. B pos. slope, DC coupled"
        self.invert: str = "Off"
        self.totaltime_string: str = "1"
        self.totaltime: int = 1
        self.triggermode_a: str = "Ch. A, AUTO trigger level at start"
        self.triggermode_b: str = "Ch. B, AUTO trigger level at start"
        self.triggerlevel_a_string: str = "0"
        self.triggerlevel_b_string: str = "0"
        self.triggerspeed: str = "Standard: 400 Hz Minimum"
        self.displaystate: str = DEFAULT_DISPLAY_STATE
        self.overflowhandling: str = OVERFLOW_HANDLINGS[0]
        self.port_string: str = ""

        self.auto_level_a: bool = False
        self.auto_level_b: bool = False
        self.data: Any = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Mode": list(MODES),
            "Gate/Timer Multiplier": list(MULTIPLIERS),
            "Input Config": list(INPUT_CONFIGS),
            "Slope and Coupling Ch. A": list(SLOPES_A),
            "Slope and Coupling Ch. B": list(SLOPES_B),
            "Inverting result 1/x": ["Off", "On"],
            "Totalizer Time Period (s)": "1",
            "Trigger Mode Ch. A": list(TRIGGER_MODES_A),
            "Trigger Mode Ch. B": list(TRIGGER_MODES_B),
            "Trigger Level Ch. A Voltage (if MANUAL)": "0",
            "Trigger Level Ch. B Voltage (if MANUAL)": "0",
            "Minimum Trigger Speed": list(TRIGGER_SPEEDS),
            "Input Impedance Ch. A": list(INPUT_IMPEDANCES_A),
            "Input Impedance Ch. B": list(INPUT_IMPEDANCES_B),
            "Show results on instrument display": list(DISPLAY_STATES),
            "Overflow handling": OVERFLOW_HANDLINGS,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the variable of the selected mode."""
        self.mode = str(parameters.get("Mode", "Frequency Channel A"))
        self.multiplier = str(parameters.get("Gate/Timer Multiplier", AS_IS))
        self.inputconfig = str(parameters.get("Input Config", "Channel A & B separate"))
        self.slope_a = str(parameters.get("Slope and Coupling Ch. A", "Ch. A pos. slope, DC coupled"))
        self.slope_b = str(parameters.get("Slope and Coupling Ch. B", "Ch. B pos. slope, DC coupled"))
        self.invert = str(parameters.get("Inverting result 1/x", "Off"))
        self.totaltime_string = str(parameters.get("Totalizer Time Period (s)", "1"))
        self.triggermode_a = str(parameters.get("Trigger Mode Ch. A", "Ch. A, AUTO trigger level at start"))
        self.triggermode_b = str(parameters.get("Trigger Mode Ch. B", "Ch. B, AUTO trigger level at start"))
        self.triggerlevel_a_string = str(parameters.get("Trigger Level Ch. A Voltage (if MANUAL)", "0"))
        self.triggerlevel_b_string = str(parameters.get("Trigger Level Ch. B Voltage (if MANUAL)", "0"))
        self.triggerspeed = str(parameters.get("Minimum Trigger Speed", "Standard: 400 Hz Minimum"))
        self.displaystate = str(parameters.get("Show results on instrument display", DEFAULT_DISPLAY_STATE))
        self.overflowhandling = str(parameters.get("Overflow handling", OVERFLOW_HANDLINGS[0]))
        self.port_string = str(parameters.get("Port", ""))

        if self.invert == "On":
            self.variables = [f"{self.mode} (inverted)"]
            self.units = [MODE_UNITS_INVERTED.get(self.mode, "")]
        else:
            self.variables = [self.mode]
            self.units = [MODE_UNITS.get(self.mode, "")]
        self.plottype = [True]
        self.savetype = [True]

    def initialize(self) -> None:
        """Reset the counter."""
        self.reset()

    def configure(self) -> None:
        """Set mode, multiplier, inputs, trigger, invert function and display."""
        try:
            self.totaltime = int(self.totaltime_string)
            triggerlevel_a = float(self.triggerlevel_a_string)
            triggerlevel_b = float(self.triggerlevel_b_string)
        except ValueError as e:
            msg = f"Totalizer time period must be an integer and the trigger levels numbers ({e})."
            raise ValueError(msg) from e

        self.set_measurement_mode(self.mode)
        if self.multiplier != AS_IS:
            self.set_gate_multiplier(self.multiplier)
        self.set_input_config(self.inputconfig)
        self.set_slope_a(self.slope_a)
        self.set_slope_b(self.slope_b)
        self.set_trigger_speed(self.triggerspeed)

        trigger_mode_a = lookup(TRIGGER_MODES_A, self.triggermode_a, "Trigger Mode Ch. A")
        if trigger_mode_a == "man":
            self.set_trigger_level("A", triggerlevel_a)
        else:
            self.set_auto_trigger_level("A")

        trigger_mode_b = lookup(TRIGGER_MODES_B, self.triggermode_b, "Trigger Mode Ch. B")
        if trigger_mode_b == "man":
            self.set_trigger_level("B", triggerlevel_b)
        else:
            self.set_auto_trigger_level("B")

        if self.invert == "On":
            self.invert_result()

        self.set_display_state(self.displaystate)

        # "each": the automatic trigger level is found before each measurement
        self.auto_level_a = trigger_mode_a == "each"
        self.auto_level_b = trigger_mode_b == "each"

    def measure(self) -> None:
        """Run the measurement and read the result; the totalizer counts for the totalizer time period."""
        if self.mode == "Totalizer":
            self.start_totalizer()
            time.sleep(self.totaltime)
            self.stop_totalizer()
        else:
            self.trigger_measurement(self.auto_level_a, self.auto_level_b)

        self.data = self.read_answer()

        # an empty answer is a result of exactly 0 Hz; an answer starting with "O" is an overflow
        if self.data == "":
            self.data = 0
        elif self.data.startswith("O"):
            if not self.overflowhandling.startswith("Set result to"):
                msg = "Result Value Overflow recorded!"
                raise OverflowError(msg)
            self.data = OVERFLOW_RESULT

    def call(self) -> list[float]:
        """Return the measured value."""
        return [float(self.data)]

    # --- Commands ---

    @command(kind="run")
    def reset(self) -> None:
        """Reset the counter."""
        self.port.write("R")

    @command
    def set_measurement_mode(self, measurement_mode: str) -> None:
        """Set the measurement mode, e.g. 'Frequency Channel A' or 'Pulse Width'."""
        self.port.write(lookup(MODES, measurement_mode, "Mode"))

    @command
    def set_gate_multiplier(self, gate_multiplier: str) -> None:
        """Set the gate/timer multiplier of the timebase, e.g. '1e+00 (Freq., T.I.Av., P.Av.)'."""
        if gate_multiplier == AS_IS:
            return
        self.port.write(lookup(MULTIPLIERS, gate_multiplier, "Gate/Timer Multiplier"))

    @command
    def set_input_config(self, input_config: str) -> None:
        """Set the input configuration, e.g. 'Channel A & B separate'."""
        self.port.write(lookup(INPUT_CONFIGS, input_config, "Input Config"))

    @command
    def set_slope_a(self, slope_a: str) -> None:
        """Set slope and coupling of channel A, e.g. 'Ch. A pos. slope, DC coupled'."""
        self.port.write(lookup(SLOPES_A, slope_a, "Slope and Coupling Ch. A"))

    @command
    def set_slope_b(self, slope_b: str) -> None:
        """Set slope and coupling of channel B, e.g. 'Ch. B pos. slope, DC coupled'."""
        self.port.write(lookup(SLOPES_B, slope_b, "Slope and Coupling Ch. B"))

    @command
    def set_trigger_speed(self, trigger_speed: str) -> None:
        """Set the minimum frequency of the automatic trigger level, e.g. 'Standard: 400 Hz Minimum'."""
        self.port.write(lookup(TRIGGER_SPEEDS, trigger_speed, "Minimum Trigger Speed"))

    @command
    def set_trigger_level(self, trigger_channel: TriggerChannel, trigger_level: float) -> None:
        """Set the manual trigger level in V of channel A or B, -320 V to 319 V."""
        self.port.write(f"L{check_trigger_channel(trigger_channel)}{format_trigger_level(float(trigger_level))}")

    @command(kind="run")
    def set_auto_trigger_level(self, trigger_channel: TriggerChannel) -> None:
        """Find the trigger level of channel A or B automatically."""
        self.port.write(f"L{check_trigger_channel(trigger_channel)}A")

    @command(kind="run")
    def invert_result(self) -> None:
        """Return the reciprocal 1/x of the result; for frequencies below 10 kHz, measure the period and invert it."""
        self.port.write("I")

    @command
    def set_display_state(self, display_state: str) -> None:
        """Set when results are shown on the display, e.g. 'No display (fastest reading rate)'."""
        self.port.write(lookup(DISPLAY_STATES, display_state, "Show results on instrument display"))

    @command(kind="run")
    def trigger_measurement(self, auto_level_a: bool = False, auto_level_b: bool = False) -> None:
        """Start a measurement, finding the trigger level of channel A and/or B automatically before."""
        self.port.write(f"{'LAA' if auto_level_a else ''}{'LBA' if auto_level_b else ''}J2")

    @command(kind="run")
    def start_totalizer(self) -> None:
        """Start counting in totalizer mode."""
        self.port.write("J2S")

    @command(kind="run")
    def stop_totalizer(self) -> None:
        """Stop counting in totalizer mode."""
        self.port.write("S")

    @command(returns=("answer",), reads="last")
    def read_answer(self) -> str:
        """Read the answer of the last measurement: a number, an empty text for 0 Hz or 'O...' for an overflow."""
        return self.port.read()
