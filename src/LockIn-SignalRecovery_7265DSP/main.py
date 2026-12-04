# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: LockIn
# * Instrument: Ametek Signal Recovery 7265 DSP

from __future__ import annotations

import time
from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

SWEEP_MODES = ["None", "Oscillator frequency in Hz"]
GROUND_COMMANDS = {
    "Ground": "FLOAT 0",
    "Float": "FLOAT 1",
}
SOURCE_COMMANDS = {
    "Internal": "IE 0",
    "External TTL Rear": "IE 1",
    "External Analog Front": "IE 2",
}
INPUT_COMMANDS = {
    "Current B High bandwidth, Front": "IMODE1; REF FRONT",
    "Current B Low noise, Front": "IMODE2; REF FRONT",
    "Voltage A, Front": "IMODE0; VMODE 1; REF FRONT",
    "Voltage -B, Front": "IMODE0; VMODE 2; REF FRONT",
    "Voltage A-B, Front": "IMODE0; VMODE 3; REF FRONT",
    "Current B High bandwidth, Rear": "IMODE1; REF REAR",
    "Current B Low noise, Rear": "IMODE2; REF REAR",
    "Voltage A, Rear": "IMODE0; VMODE 1; REF REAR",
    "Voltage -B, Rear": "IMODE0; VMODE 2; REF REAR",
    "Voltage A-B, Rear": "IMODE0; VMODE 3; REF REAR",
}
GAIN_COMMANDS = {
    "Auto gain": "AUTOMATIC 1",
    "0 dB": "AUTOMATIC 0; ACGAIN 0",
    "10 dB": "AUTOMATIC 0; ACGAIN 1",
    "20 dB": "AUTOMATIC 0; ACGAIN 2",
    "30 dB": "AUTOMATIC 0; ACGAIN 3",
    "40 dB": "AUTOMATIC 0; ACGAIN 4",
    "50 dB": "AUTOMATIC 0; ACGAIN 5",
    "60 dB": "AUTOMATIC 0; ACGAIN 6",
    "70 dB": "AUTOMATIC 0; ACGAIN 7",
    "80 dB": "AUTOMATIC 0; ACGAIN 8",
    "90 dB": "AUTOMATIC 0; ACGAIN 9",
}
# AC gain index as returned by ACGAIN -> gain in dB
GAINS_DB = {
    int(gain_command.split()[-1]): int(label.removesuffix(" dB"))
    for label, gain_command in GAIN_COMMANDS.items()
    if "ACGAIN" in gain_command
}
TIME_CONSTANT_COMMANDS = {
    "10µ": "TC 0",
    "20µ": "TC 1",
    "40µ": "TC 2",
    "80µ": "TC 3",
    "160µ": "TC 4",
    "320µ": "TC 5",
    "640µ": "TC 6",
    "5m": "TC 7",
    "10m": "TC 8",
    "20m": "TC 9",
    "50m": "TC 10",
    "100m": "TC 11",
    "200m": "TC 12",
    "500m": "TC 13",
    "1": "TC 14",
    "2": "TC 15",
    "5": "TC 16",
    "10": "TC 17",
    "20": "TC 18",
    "50": "TC 19",
    "100": "TC 20",
    "200": "TC 21",
    "500": "TC 22",
    "1k": "TC 23",
    "2k": "TC 24",
    "5k": "TC 25",
    "10k": "TC 26",
    "20k": "TC 27",
    "50k": "TC 28",
    "100k": "TC 29",
}
AUTO_TIME_CONSTANT = "Auto time"
AUTO_SENSITIVITY = "Auto sensitivity"
SENSITIVITIES_VOLTAGES = {
    "2 nV": "SEN 1",
    "5 nV": "SEN 2",
    "10 nV": "SEN 3",
    "20 nV": "SEN 4",
    "50 nV": "SEN 5",
    "100 nV": "SEN 6",
    "200 nV": "SEN 7",
    "500 nV": "SEN 8",
    "1 µV": "SEN 9",
    "2 µV": "SEN 10",
    "5 µV": "SEN 11",
    "10 µV": "SEN 12",
    "20 µV": "SEN 13",
    "50 µV": "SEN 14",
    "100 µV": "SEN 15",
    "200 µV": "SEN 16",
    "500 µV": "SEN 17",
    "1 mV": "SEN 18",
    "2 mV": "SEN 19",
    "5 mV": "SEN 20",
    "10 mV": "SEN 21",
    "20 mV": "SEN 22",
    "50 mV": "SEN 23",
    "100 mV": "SEN 24",
    "200 mV": "SEN 25",
    "500 mV": "SEN 26",
    "1 V": "SEN 27",
}
SENSITIVITIES_CURRENTS_HIGH_BANDWIDTH = {
    "2 fA": "SEN 1",
    "5 fA": "SEN 2",
    "10 fA": "SEN 3",
    "20 fA": "SEN 4",
    "50 fA": "SEN 5",
    "100 fA": "SEN 6",
    "200 fA": "SEN 7",
    "500 fA": "SEN 8",
    "1 pA": "SEN 9",
    "2 pA": "SEN 10",
    "5 pA": "SEN 11",
    "10 pA": "SEN 12",
    "20 pA": "SEN 13",
    "50 pA": "SEN 14",
    "100 pA": "SEN 15",
    "200 pA": "SEN 16",
    "500 pA": "SEN 17",
    "1 nA": "SEN 18",
    "2 nA": "SEN 19",
    "5 nA": "SEN 20",
    "10 nA": "SEN 21",
    "20 nA": "SEN 22",
    "50 nA": "SEN 23",
    "100 nA": "SEN 24",
    "200 nA": "SEN 25",
    "500 nA": "SEN 26",
    "1 µA": "SEN 27",
}
SENSITIVITIES_CURRENTS_LOW_NOISE = {
    "2 fA": "SEN 7",
    "5 fA": "SEN 8",
    "10 fA": "SEN 9",
    "20 fA": "SEN 10",
    "50 fA": "SEN 11",
    "100 fA": "SEN 12",
    "200 fA": "SEN 13",
    "500 fA": "SEN 14",
    "1 pA": "SEN 15",
    "2 pA": "SEN 16",
    "5 pA": "SEN 17",
    "10 pA": "SEN 18",
    "20 pA": "SEN 19",
    "50 pA": "SEN 20",
    "100 pA": "SEN 21",
    "200 pA": "SEN 22",
    "500 pA": "SEN 23",
    "1 nA": "SEN 24",
    "2 nA": "SEN 25",
    "5 nA": "SEN 26",
    "10 nA": "SEN 27",
}
SLOPE_COMMANDS = {
    "6 dB/octave": "SLOPE 0",
    "12 dB/octave": "SLOPE 1",
    "18 dB/octave": "SLOPE 2",
    "24 dB/octave": "SLOPE 3",
}
LINE_FILTER_COMMANDS = {
    "Off": "LF 0 0",
    "50 Hz notch filter": "LF 1 1",
    "60 Hz notch filter": "LF 1 0",
    "100 Hz notch filter": "LF 2 1",
    "120 Hz notch filter": "LF 2 0",
    "50 Hz and 100 Hz notch filter": "LF 3 1",
    "60 Hz and 120 Hz notch filter": "LF 3 0",
}
SYNC_FILTER_COMMANDS = {
    "Sync filter off": "SYNC 0",
    "Sync filter on": "SYNC 1",
}
COUPLING_COMMANDS = {
    "Fast": "CP 0",
    "Slow": "CP 1",
}
UNIT_PREFIXES = {
    "V": "",
    "s": "",
    " ": "",
    "n": "e-9",
    "µ": "e-6",
    "m": "e-3",
    "k": "e3",
    "M": "e6",
    "G": "e9",
}
# the noise density can only be measured until 60 kHz
MAXIMUM_NOISE_DENSITY_FREQUENCY = 60000
COMPLETION_TIMEOUT_S = 20
VOLTAGE_UNITS = ["V", "deg", "Hz", "V", "V/sqrt(Hz)", "dB", "s"]
CURRENT_UNITS = ["A", "deg", "Hz", "A", "A/sqrt(Hz)", "dB", "s"]


def lookup(options: dict[str, str], key: str, name: str) -> str:
    """Return the command of an option, or raise naming the supported options."""
    if key not in options:
        msg = f"{name} '{key}' is not supported. Use one of {list(options)}."
        raise ValueError(msg)
    return options[key]


def value_to_float(value: str | float) -> float:
    """Convert a value with prefix and unit, e.g. '10 ms' or '5m', to a number."""
    if isinstance(value, str):
        for character, replacement in UNIT_PREFIXES.items():
            value = value.replace(character, replacement)
    return float(value)


TIME_CONSTANT_NUMBERS = [value_to_float(label) for label in TIME_CONSTANT_COMMANDS]


def find_best_time_constant_key(time_constant: str | float) -> str:
    """Return the label of the shortest time constant that is at least the given time constant."""
    time_constant = value_to_float(time_constant)

    # the number of shorter time constants is the index of the new time constant
    tc_index = sum(number < time_constant for number in TIME_CONSTANT_NUMBERS)

    if tc_index < len(TIME_CONSTANT_COMMANDS):
        return list(TIME_CONSTANT_COMMANDS)[tc_index]

    # the requested time constant is longer than any possible time constant
    return "100k"


class Device(EmptyDevice):
    """Driver for the Ametek Signal Recovery 7265 DSP lock-in amplifier."""

    def __init__(self) -> None:
        """Define the port and the default variables."""
        super().__init__()

        self.shortname = "7265DSP"

        self.port_manager = True
        self.port_types = ["COM", "GPIB"]
        self.port_properties = {
            "EOL": "\r\n",
            "timeout": 2,
            "baudrate": 9600,
        }

        self.variables = ["Magnitude", "Phase", "Frequency", "Sensitivity", "Noise density", "AC Gain", "Time constant"]
        self.units = list(VOLTAGE_UNITS)
        self.plottype = [True, True, True, True, True, True, True]
        self.savetype = [True, True, True, True, True, True, True]

        # kept for compatibility with scripts that use the dictionaries of the driver
        self.commands = GROUND_COMMANDS
        self.source_commands = SOURCE_COMMANDS
        self.input_commands = INPUT_COMMANDS
        self.gains = GAIN_COMMANDS
        self.inv_gains = GAINS_DB
        self.timeconstants = TIME_CONSTANT_COMMANDS
        self.timeconstants_numbers = TIME_CONSTANT_NUMBERS
        self.sensitivities_voltages = SENSITIVITIES_VOLTAGES
        self.sensitivities_currents_high_bandwidth = SENSITIVITIES_CURRENTS_HIGH_BANDWIDTH
        self.sensitivities_currents_low_noise = SENSITIVITIES_CURRENTS_LOW_NOISE
        self.slopes = SLOPE_COMMANDS
        self.filter1_commands = LINE_FILTER_COMMANDS
        self.filter2_commands = SYNC_FILTER_COMMANDS
        self.coupling_commands = COUPLING_COMMANDS

        self.sweepmode: str = "None"
        self.source: str = "Internal"
        self.oscillator_frequency: Any = 1000
        self.oscillator_amplitude: Any = 0.1
        self.input: str = "Current B High bandwidth, Front"
        self.coupling: str = "Fast"
        self.slope: str = "6 dB/octave"
        self.ground: str = "Ground"
        self.sensitivity: str = AUTO_SENSITIVITY
        self.filter1: str = "Off"
        self.filter2: str = "Sync filter off"
        self.gain: str = "Auto gain"
        self.time_constant: str = "10µ"
        self.factor_auto_time_constant: float = 10.0
        self.wait_time_constants_string: str = "4.0"
        self.wait_time_constants: float = 4.0
        self.time_ref: float = 0.0

        self.frq: float = float("nan")
        self.r: float = float("nan")
        self.phi: float = float("nan")
        self.sen: float = float("nan")
        self.nhz: float = float("nan")
        self.acg: int = 0
        self.acg_dB: float = float("nan")  # existing attribute name
        self.tc: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "Source": list(SOURCE_COMMANDS),
            "OscillatorFrequency": 1000,
            "OscillatorAmplitude": 0.1,
            "Input": list(INPUT_COMMANDS),
            "Sensitivity": [AUTO_SENSITIVITY, *SENSITIVITIES_VOLTAGES, *SENSITIVITIES_CURRENTS_HIGH_BANDWIDTH],
            "Filter1": list(LINE_FILTER_COMMANDS),
            "Filter2": list(SYNC_FILTER_COMMANDS),
            "TimeConstant": [*TIME_CONSTANT_COMMANDS, f"{AUTO_TIME_CONSTANT} - 10 periods"],
            "Gain": list(GAIN_COMMANDS),
            "Slope": list(SLOPE_COMMANDS),
            "Coupling": list(COUPLING_COMMANDS),
            "Ground": ["Ground", "Float"],
            "WaitTimeConstants": 4.0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the units of the selected input."""
        self.sweepmode = str(parameters.get("SweepMode", "None"))
        self.source = str(parameters.get("Source", "Internal"))
        self.oscillator_frequency = parameters.get("OscillatorFrequency", 1000)
        self.oscillator_amplitude = parameters.get("OscillatorAmplitude", 0.1)
        self.input = str(parameters.get("Input", "Current B High bandwidth, Front"))
        self.coupling = str(parameters.get("Coupling", "Fast"))
        self.slope = str(parameters.get("Slope", "6 dB/octave"))
        self.ground = str(parameters.get("Ground", "Ground"))
        self.sensitivity = str(parameters.get("Sensitivity", AUTO_SENSITIVITY))
        self.filter1 = str(parameters.get("Filter1", "Off"))
        self.filter2 = str(parameters.get("Filter2", "Sync filter off"))
        self.gain = str(parameters.get("Gain", "Auto gain"))
        self.time_constant = str(parameters.get("TimeConstant", "10µ"))
        self.wait_time_constants_string = str(parameters.get("WaitTimeConstants", 4.0))

        self.variables = ["Magnitude", "Phase", "Frequency", "Sensitivity", "Noise density", "AC Gain", "Time constant"]
        self.units = list(CURRENT_UNITS if self.input.startswith("Current") else VOLTAGE_UNITS)
        self.plottype = [True, True, True, True, True, True, True]
        self.savetype = [True, True, True, True, True, True, True]

    def initialize(self) -> None:
        """Check the GUI parameters, take over the remote control and restore the default settings."""
        if self.source != "Internal" and self.sweepmode == "Oscillator frequency in Hz":
            msg = "To sweep the oscillator frequency, the reference must be 'Internal'. Please change and try again."
            raise ValueError(msg)

        try:
            self.wait_time_constants = float(self.wait_time_constants_string)
        except ValueError:
            msg = f"WaitTimeConstants '{self.wait_time_constants_string}' must be a number."
            raise ValueError(msg) from None

        self.set_remote(True)
        self.set_display_light(True)
        self.restore_defaults()

    def deinitialize(self) -> None:
        """Enable the front panel control."""
        self.set_remote(False)

    def configure(self) -> None:
        """Set source, input, filters, gain, sensitivity, time constant and oscillator, then adjust the phase."""
        self.set_reference_source(self.source)
        self.set_input_mode(self.input)
        self.set_slope(self.slope)
        self.set_ground(self.ground)
        self.set_coupling(self.coupling)

        n1, n2 = lookup(LINE_FILTER_COMMANDS, self.filter1, "Filter1").split()[1:]
        self.set_line_frequency_filter(int(n1), int(n2))
        self.set_sync_filter(lookup(SYNC_FILTER_COMMANDS, self.filter2, "Filter2") == "SYNC 1")
        self.set_ac_gain(self.gain)

        if self.sensitivity != AUTO_SENSITIVITY:
            if "Voltage" in self.input:
                sensitivities = SENSITIVITIES_VOLTAGES
            elif "Current B High bandwidth" in self.input:
                sensitivities = SENSITIVITIES_CURRENTS_HIGH_BANDWIDTH
            else:
                sensitivities = SENSITIVITIES_CURRENTS_LOW_NOISE
            self.set_sensitivity(int(lookup(sensitivities, self.sensitivity, "Sensitivity").split()[-1]))

        self._apply_time_constant_option(self.time_constant)

        if self.source == "Internal":
            if self.sweepmode != "Oscillator frequency in Hz":
                self.set_oscillator_frequency(self.oscillator_frequency)
            self.set_oscillator_amplitude(self.oscillator_amplitude)

        self.adjust_phase()

    def reconfigure(self, parameters: dict[str, Any], keys: list[str]) -> None:
        """Take over a new time constant set with the {...} parameter syntax."""
        if "TimeConstant" in keys:
            self.time_constant = str(parameters.get("TimeConstant", self.time_constant))
            self._apply_time_constant_option(self.time_constant)

    def apply(self) -> None:
        """Set the oscillator frequency if it is swept."""
        if self.sweepmode == "Oscillator frequency in Hz":
            self.set_oscillator_frequency(self.value)

    def adapt(self) -> None:
        """Adapt the time constant to the frequency and start the auto sensitivity if selected."""
        if AUTO_TIME_CONSTANT in self.time_constant:
            self.auto_time_constant(self.factor_auto_time_constant)

        if self.sensitivity == AUTO_SENSITIVITY:
            self.start_autosensitivity()

    def adapt_ready(self) -> None:
        """Wait for the auto sensitivity and start the waiting time."""
        if self.sensitivity == AUTO_SENSITIVITY:
            self._wait_for_complete()

        self.time_ref = time.time()

    def trigger_ready(self) -> None:
        """Wait until several time constants have passed since the new state was reached."""
        self.tc = self.get_time_constant()

        delta_time = self.wait_time_constants * self.tc - (time.time() - self.time_ref)
        if delta_time > 0.0:
            time.sleep(delta_time)

    def read_result(self) -> None:
        """Read frequency, magnitude, phase, sensitivity, noise density and AC gain."""
        self.frq = self.get_frequency()
        self.r = self.get_magnitude()
        self.phi = self.get_phase()
        self.sen = self.get_sensitivity()

        # Model 7265 can only measure noise density until 60 kHz
        if self.frq <= MAXIMUM_NOISE_DENSITY_FREQUENCY:
            self.nhz = self.get_noise_density()
        else:
            self.nhz = float("nan")

        self.acg = self.get_acgain()
        self.acg_dB = GAINS_DB[self.acg]

    def call(self) -> list[float]:
        """Return magnitude, phase, frequency, sensitivity, noise density, AC gain in dB and time constant."""
        return [self.r, self.phi, self.frq, self.sen, self.nhz, self.acg_dB, self.tc]

    # --- Internal helpers ---

    def _apply_time_constant_option(self, time_constant: str) -> None:
        """Set a time constant label, or take the number of periods of an 'Auto time - <n> periods' option."""
        if time_constant.startswith(AUTO_TIME_CONSTANT):
            factor_periods_str = time_constant.split("-")[1]
            self.factor_auto_time_constant = float(
                factor_periods_str.replace("period", "").replace("s", "").replace(" ", ""),
            )
            return

        if time_constant not in TIME_CONSTANT_COMMANDS:
            time_constant = find_best_time_constant_key(time_constant)
        self.set_timeconstant(int(TIME_CONSTANT_COMMANDS[time_constant].split()[-1]))

    def _wait_for_complete(self) -> None:
        """Wait until the lock-in has processed the last command."""
        start_time = time.time()
        while True:
            # only the direct GPIB status byte call works as it can be acquired even when the lock-in is
            # busy with auto sensitivity operation; the port wrapper has no read_stb
            stb = self.port.port.read_stb()
            if stb & 1 == 1:  # first bit indicates whether the command is processed or not
                break
            time.sleep(0.01)
            if time.time() - start_time > COMPLETION_TIMEOUT_S:
                msg = "Timeout during wait for completion."
                raise TimeoutError(msg)

    # --- Settings ---

    @command
    def set_remote(self, remote: bool) -> None:
        """Disable (True) or enable (False) the front panel control."""
        self.port.write(f"REMOTE {int(remote)}")
        self._wait_for_complete()

    @command
    def set_display_light(self, display_light: bool) -> None:
        """Switch the front panel display light on or off."""
        self.port.write(f"LTS {int(display_light)}")
        self._wait_for_complete()

    @command(kind="run")
    def restore_defaults(self) -> None:
        """Restore the default settings."""
        self.port.write("ADF 1")

    @command
    def set_delimiter(self, delimiter: int) -> None:
        """Set the delimiter character by its ASCII code."""
        self.port.write(f"DD {int(delimiter)}")
        self._wait_for_complete()

    @command
    def set_reference_source(self, reference_source: str) -> None:
        """Set the reference: 'Internal', 'External TTL Rear' or 'External Analog Front'."""
        self.port.write(lookup(SOURCE_COMMANDS, reference_source, "Source"))
        self._wait_for_complete()

    @command
    def set_input_mode(self, input_mode: str) -> None:
        """Set the input, e.g. 'Voltage A, Front' or 'Current B Low noise, Rear'."""
        self.port.write(lookup(INPUT_COMMANDS, input_mode, "Input"))
        self._wait_for_complete()

    @command
    def set_slope(self, slope: str) -> None:
        """Set the slope of the output filter, e.g. '12 dB/octave'."""
        self.port.write(lookup(SLOPE_COMMANDS, slope, "Slope"))
        self._wait_for_complete()

    @command
    def set_ground(self, ground: str) -> None:
        """Connect the input shield to ground ('Ground') or let it float ('Float')."""
        self.port.write(lookup(GROUND_COMMANDS, ground, "Ground"))
        self._wait_for_complete()

    @command
    def set_coupling(self, coupling: str) -> None:
        """Set the input coupling: 'Fast' or 'Slow'."""
        self.port.write(lookup(COUPLING_COMMANDS, coupling, "Coupling"))
        self._wait_for_complete()

    @command
    def set_line_frequency_filter(self, n1: int, n2: int) -> None:
        """Set the line frequency rejection (notch) filter.

        Args:
            n1: 0 off, 1 the 50 or 60 Hz notch filter, 2 the 100 or 120 Hz notch filter, 3 both filters.
            n2: center frequencies, 0 for 60 Hz (and/or 120 Hz), 1 for 50 Hz (and/or 100 Hz).
        """
        self.port.write(f"LF {int(n1)} {int(n2)}")
        self._wait_for_complete()

    @command
    def set_sync_filter(self, sync_filter: bool) -> None:
        """Switch the synchronous filter on or off."""
        self.port.write(f"SYNC {int(sync_filter)}")
        self._wait_for_complete()

    @command
    def set_ac_gain(self, ac_gain: str) -> None:
        """Set the AC gain, e.g. 'Auto gain' or '20 dB'."""
        self.port.write(lookup(GAIN_COMMANDS, ac_gain, "Gain"))
        self._wait_for_complete()

    @command(returns=("acgain",), reads="state")
    def get_acgain(self) -> int:
        """Return the index of the AC gain, 0 to 9."""
        self.port.write("ACGAIN")
        return int(self.port.read())

    @command
    def set_sensitivity(self, sensitivity: int) -> None:
        """Set the sensitivity by its index, 1 to 27."""
        self.port.write(f"SEN {int(sensitivity)}")
        self._wait_for_complete()

    @command(returns=("sensitivity",), reads="state")
    def get_sensitivity(self) -> float:
        """Return the sensitivity in V or A."""
        self.port.write("SEN.")
        return float(self.port.read())

    @command(kind="run")
    def start_autosensitivity(self) -> None:
        """Start the auto sensitivity; it is finished when the next command is processed."""
        self.port.write("AS")

    @command
    def set_timeconstant(self, timeconstant: int) -> None:
        """Set the time constant by its index, 0 (10 µs) to 29 (100 ks)."""
        self.port.write(f"TC {int(timeconstant)}")
        self._wait_for_complete()

    @command(returns=("timeconstant",), reads="state")
    def get_timeconstant(self) -> str:
        """Return the time constant in s as text."""
        self.port.write("TC.")
        return self.port.read()

    @command(returns=("time_constant",), reads="state")
    def get_time_constant(self) -> float:
        """Return the time constant in s."""
        self.port.write("TC.")
        return float(self.port.read())

    @command(composite=True)
    def auto_time_constant(self, factor: float = 10.0) -> None:
        """Set the shortest time constant that is at least factor times the period of the signal."""
        new_tc_key = find_best_time_constant_key(factor / self.get_frequency())
        self.set_timeconstant(int(TIME_CONSTANT_COMMANDS[new_tc_key].split()[-1]))

    @command(kind="run")
    def adjust_phase(self) -> None:
        """Adjust the reference phase so that the signal is in phase."""
        self.port.write("AQN")
        self._wait_for_complete()

    @command
    def set_oscillator_frequency(self, oscillator_frequency: float) -> None:
        """Set the oscillator frequency in Hz."""
        self.port.write(f"OF. {float(oscillator_frequency):1.6E}")
        self._wait_for_complete()

    @command
    def set_oscillator_amplitude(self, oscillator_amplitude: float) -> None:
        """Set the oscillator amplitude in V; it is sent multiplied by 1000 with the OA. command."""
        self.port.write(f"OA. {int(float(oscillator_amplitude) * 1000)}")
        self._wait_for_complete()

    # --- Status and measurement ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the model number."""
        self.port.write("ID")
        return self.port.read()

    @command(returns=("version",), reads="state")
    def get_version(self) -> str:
        """Return the firmware version."""
        self.port.write("VER")
        return self.port.read()

    @command(returns=("status_byte",), reads="state")
    def get_status_byte(self) -> int:
        """Return the status byte."""
        self.port.write("ST")
        return int(self.port.read())

    @command(returns=("overload_byte",), reads="state")
    def get_overload_byte(self) -> int:
        """Return the overload byte."""
        self.port.write("N")
        return int(self.port.read())

    @command(returns=("magnitude",), reads="measurement")
    def get_magnitude(self) -> float:
        """Return the magnitude in V or A."""
        self.port.write("MAG.")
        return float(self.port.read())

    @command(returns=("phase",), reads="measurement")
    def get_phase(self) -> float:
        """Return the phase in deg."""
        self.port.write("PHA.")
        return float(self.port.read())

    @command(returns=("frequency",), reads="measurement")
    def get_frequency(self) -> float:
        """Return the reference frequency in Hz."""
        self.port.write("FRQ.")
        return float(self.port.read())

    @command(returns=("noise_density",), reads="measurement")
    def get_noise_density(self) -> float:
        """Return the noise density in V/sqrt(Hz) or A/sqrt(Hz).

        The noise density can only be measured until 60 kHz according to the manual. At higher frequencies this
        function does not work and will lead to an error or a timeout.
        """
        self.port.write("NHZ.")
        return float(self.port.read())
