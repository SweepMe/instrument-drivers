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
# * Instrument: Ametek Signal Recovery 7280 DSP

from __future__ import annotations

import time
from typing import Any

from pysweepme import debug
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
    "Current B Normal, Front": "IMODE1; REF FRONT",
    "Current B Low noise, Front": "IMODE2; REF FRONT",
    "Current B High bandwidth, Front": "IMODE3; REF FRONT",
    "Voltage A, Front": "IMODE0; VMODE 1; REF FRONT",
    "Voltage -B, Front": "IMODE0; VMODE 2; REF FRONT",
    "Voltage A-B, Front": "IMODE0; VMODE 3; REF FRONT",
    "Current B Normal, Rear": "IMODE1; REF REAR",
    "Current B Low noise, Rear": "IMODE2; REF REAR",
    "Current B High bandwidth, Rear": "IMODE3; REF REAR",
    "Voltage A, Rear": "IMODE0; VMODE 1; REF REAR",
    "Voltage -B, Rear": "IMODE0; VMODE 2; REF REAR",
    "Voltage A-B, Rear": "IMODE0; VMODE 3; REF REAR",
}
GAIN_COMMANDS = {
    "Auto gain": "AUTOMATIC 1",
    "0 dB": "AUTOMATIC 0; ACGAIN 0",
    "6 dB": "AUTOMATIC 0; ACGAIN 1",
    "14 dB": "AUTOMATIC 0; ACGAIN 2",
    "20 dB": "AUTOMATIC 0; ACGAIN 3",
    "26 dB": "AUTOMATIC 0; ACGAIN 4",
    "34 dB": "AUTOMATIC 0; ACGAIN 5",
    "40 dB": "AUTOMATIC 0; ACGAIN 6",
    "46 dB": "AUTOMATIC 0; ACGAIN 7",
    "54 dB": "AUTOMATIC 0; ACGAIN 8",
    "60 dB": "AUTOMATIC 0; ACGAIN 9",
    "66 dB": "AUTOMATIC 0; ACGAIN 10",
}
# AC gain index as returned by ACGAIN -> gain in dB
GAINS_DB = {
    int(gain_command.split()[-1]): int(label.removesuffix(" dB"))
    for label, gain_command in GAIN_COMMANDS.items()
    if "ACGAIN" in gain_command
}
TIME_CONSTANT_COMMANDS = {
    "1 µs": "TC 0; FASTMODE 1",
    "2 µs": "TC 1; FASTMODE 1",
    "5 µs": "TC 2; FASTMODE 1",
    "10 µs": "TC 3; FASTMODE 1",
    "20 µs": "TC 4; FASTMODE 1",
    "50 µs": "TC 5; FASTMODE 1",
    "100 µs": "TC 6; FASTMODE 1",
    "200 µs": "TC 7; FASTMODE 1",
    "500 µs": "TC 8; FASTMODE 0",
    "1 ms": "TC 9; FASTMODE 0",
    "2 ms": "TC 10; FASTMODE 0",
    "5 ms": "TC 11; FASTMODE 0",
    "10 ms": "TC 12; FASTMODE 0",
    "20 ms": "TC 13; FASTMODE 0",
    "50 ms": "TC 14; FASTMODE 0",
    "100 ms": "TC 15; FASTMODE 0",
    "200 ms": "TC 16; FASTMODE 0",
    "500 ms": "TC 17; FASTMODE 0",
    "1 s": "TC 18; FASTMODE 0",
    "2 s": "TC 19; FASTMODE 0",
    "5 s": "TC 20; FASTMODE 0",
    "10 s": "TC 21; FASTMODE 0",
    "20 s": "TC 22; FASTMODE 0",
    "50 s": "TC 23; FASTMODE 0",
    "100 s": "TC 24; FASTMODE 0",
    "200 s": "TC 25; FASTMODE 0",
    "500 s": "TC 26; FASTMODE 0",
    "1 ks": "TC 27; FASTMODE 0",
    "2 ks": "TC 28; FASTMODE 0",
    "5 ks": "TC 29; FASTMODE 0",
    "10 ks": "TC 30; FASTMODE 0",
    "20 ks": "TC 31; FASTMODE 0",
    "50 ks": "TC 32; FASTMODE 0",
    "100 ks": "TC 33; FASTMODE 0",
}
AUTO_SENSITIVITY = "Auto sensitivity"
SENSITIVITY_COMMANDS = {
    AUTO_SENSITIVITY: "AS",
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
SLOPE_COMMANDS = {
    "6 dB/octave": "SLOPE 0",
    "12 dB/octave": "SLOPE 1",
    "18 dB/octave": "SLOPE 2",
    "24 dB/octave": "SLOPE 3",
}
# LF n1 n2: n1 0 off, 1 50/60 Hz, 2 100/120 Hz, 3 both filters; n2 0 for 60/120 Hz, 1 for 50/100 Hz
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
}
# amplitude of the oscillator in mV when the oscillator frequency is swept
SWEEP_OSCILLATOR_AMPLITUDE = 100
VOLTAGE_UNITS = ["V", "deg", "Hz", "V", "dB", "V/sqrt(Hz)"]
CURRENT_UNITS = ["A", "deg", "Hz", "V", "dB", "A/sqrt(Hz)"]


def lookup(options: dict[str, str], key: str, name: str) -> str:
    """Return the command of an option, or raise naming the supported options."""
    if key not in options:
        msg = f"{name} '{key}' is not supported. Use one of {list(options)}."
        raise ValueError(msg)
    return options[key]


def unit_to_float(value: str) -> float:
    """Convert a value with prefix and unit, e.g. '10 ms', to a number."""
    for character, replacement in UNIT_PREFIXES.items():
        value = value.replace(character, replacement)
    return float(value)


class Device(EmptyDevice):
    """Driver for the Ametek Signal Recovery 7280 DSP lock-in amplifier."""

    def __init__(self) -> None:
        """Define the port and the default variables."""
        super().__init__()

        self.shortname = "7280DSP"

        self.port_manager = True
        self.port_types = ["COM", "GPIB"]
        self.port_properties = {
            "timeout": 10,
            "baudrate": 9600,
        }

        self.variables = ["Magnitude", "Phase", "Frequency", "Sensitivity", "AC Gain", "Noise density"]
        self.units = list(VOLTAGE_UNITS)
        self.plottype = [True, True, True, True, True, True]
        self.savetype = [True, True, True, True, True, True]

        # kept for compatibility with scripts that use the dictionaries of the driver
        self.commands = GROUND_COMMANDS
        self.source_commands = SOURCE_COMMANDS
        self.input_commands = INPUT_COMMANDS
        self.gains = GAIN_COMMANDS
        self.inv_gains = GAINS_DB
        self.timeconstants = TIME_CONSTANT_COMMANDS
        self.sensitivities = SENSITIVITY_COMMANDS
        self.slopes = SLOPE_COMMANDS
        self.filter1_commands = LINE_FILTER_COMMANDS
        self.filter2_commands = SYNC_FILTER_COMMANDS
        self.coupling_commands = COUPLING_COMMANDS

        self.sweepmode: str = "None"
        self.source: str = "Internal"
        self.input: str = "Current B Normal, Front"
        self.coupling: str = "Fast"
        self.slope: str = "6 dB/octave"
        self.ground: str = "Ground"
        self.sensitivity: str = AUTO_SENSITIVITY
        self.filter1: str = "Off"
        self.filter2: str = "Sync filter off"
        self.gain: str = "Auto gain"
        self.timeconstant: str = "1 µs"
        self.waittimeconstants_string: str = "4.0"
        self.waittimeconstants: float = 4.0
        self.time_ref: float = 0.0

        self.frq: float = float("nan")
        self.r: float = float("nan")
        self.phi: float = float("nan")
        self.sen: float = float("nan")
        self.nhz: float = float("nan")
        self.acg: int = 0
        self.acg_dB: float = float("nan")  # existing attribute name

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "Source": list(SOURCE_COMMANDS),
            "Input": list(INPUT_COMMANDS),
            "Sensitivity": list(SENSITIVITY_COMMANDS),
            "Filter1": list(LINE_FILTER_COMMANDS),
            "Filter2": list(SYNC_FILTER_COMMANDS),
            "TimeConstant": list(TIME_CONSTANT_COMMANDS),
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
        self.input = str(parameters.get("Input", "Current B Normal, Front"))
        self.coupling = str(parameters.get("Coupling", "Fast"))
        self.slope = str(parameters.get("Slope", "6 dB/octave"))
        self.ground = str(parameters.get("Ground", "Ground"))
        self.sensitivity = str(parameters.get("Sensitivity", AUTO_SENSITIVITY))
        self.filter1 = str(parameters.get("Filter1", "Off"))
        self.filter2 = str(parameters.get("Filter2", "Sync filter off"))
        self.gain = str(parameters.get("Gain", "Auto gain"))
        self.timeconstant = str(parameters.get("TimeConstant", "1 µs"))
        self.waittimeconstants_string = str(parameters.get("WaitTimeConstants", 4.0))

        self.variables = ["Magnitude", "Phase", "Frequency", "Sensitivity", "AC Gain", "Noise density"]
        self.units = list(CURRENT_UNITS if self.input.startswith("Current") else VOLTAGE_UNITS)
        self.plottype = [True, True, True, True, True, True]
        self.savetype = [True, True, True, True, True, True]

    def initialize(self) -> None:
        """Check the GUI parameters, take over the remote control and restore the default settings."""
        # backward compatibility with an older version that had a typo
        if "bandwith" in self.input:
            debug(
                "You are using a new version of the SignalRecovery_7280DSP driver that fixed a typo in the Input "
                "options. Please reselect the option with 'bandwidth' to remove this message",
            )
            self.input = self.input.replace("bandwith", "bandwidth")

        try:
            self.waittimeconstants = float(self.waittimeconstants_string)
        except ValueError:
            msg = f"WaitTimeConstants '{self.waittimeconstants_string}' must be a number."
            raise ValueError(msg) from None

        self.get_status_byte()

        self.set_remote(True)  # stop front panel control
        self.set_display_light(True)  # controls front panel display
        self.restore_defaults()

    def deinitialize(self) -> None:
        """Enable the front panel control."""
        self.set_remote(False)

    def configure(self) -> None:
        """Set source, input, slope, ground, coupling, filters, gain, sensitivity and time constant."""
        self.set_reference_source(self.source)
        self.set_input_mode(self.input)
        self.set_slope(self.slope)
        self.set_ground(self.ground)
        self.set_coupling(self.coupling)
        self.set_line_filter(self.filter1)
        self.set_sync_filter(lookup(SYNC_FILTER_COMMANDS, self.filter2, "Filter2") == "SYNC 1")
        self.set_ac_gain(self.gain)

        if self.sensitivity != AUTO_SENSITIVITY:
            self.set_sensitivity(int(lookup(SENSITIVITY_COMMANDS, self.sensitivity, "Sensitivity").split()[-1]))

        self.set_time_constant(self.timeconstant)
        self.adjust_phase()

        if self.sweepmode == "Oscillator frequency in Hz":
            self.set_oscillator_amplitude(SWEEP_OSCILLATOR_AMPLITUDE)

    def apply(self) -> None:
        """Set the oscillator frequency if it is swept."""
        if self.sweepmode == "Oscillator frequency in Hz":
            self.set_oscillator_frequency(self.value)

    def adapt(self) -> None:
        """Start the auto sensitivity if selected."""
        if self.sensitivity == AUTO_SENSITIVITY:
            self.set_autosensitivity()

    def adapt_ready(self) -> None:
        """Start the waiting time."""
        self.time_ref = time.time()

    def trigger_ready(self) -> None:
        """Wait until several time constants have passed since adapt, e.g. since the auto sensitivity started."""
        delta_time = self.waittimeconstants * unit_to_float(self.timeconstant) - (time.time() - self.time_ref)
        if delta_time > 0.0:
            time.sleep(delta_time)

    def read_result(self) -> None:
        """Read frequency, magnitude, phase, sensitivity, noise density and AC gain."""
        self.frq = self.get_frequency()
        self.r = self.get_magnitude()
        self.phi = self.get_phase()
        self.sen = self.get_sensitivity()
        self.nhz = self.get_noise_density()
        self.acg = self.get_acgain()
        self.acg_dB = GAINS_DB[self.acg]

    def call(self) -> list[float]:
        """Return magnitude, phase, frequency, sensitivity, AC gain in dB and noise density."""
        return [self.r, self.phi, self.frq, self.sen, self.acg_dB, self.nhz]

    # --- Settings ---

    @command
    def set_remote(self, remote: bool) -> None:
        """Disable (True) or enable (False) the front panel control."""
        self.port.write(f"REMOTE {int(remote)}")

    @command
    def set_display_light(self, display_light: bool) -> None:
        """Switch the front panel display light on or off."""
        self.port.write(f"LTS {int(display_light)}")

    @command(kind="run")
    def restore_defaults(self) -> None:
        """Restore the default settings."""
        self.port.write("ADF 1")

    @command
    def set_reference_source(self, reference_source: str) -> None:
        """Set the reference: 'Internal', 'External TTL Rear' or 'External Analog Front'."""
        self.port.write(lookup(SOURCE_COMMANDS, reference_source, "Source"))

    @command
    def set_input_mode(self, input_mode: str) -> None:
        """Set the input, e.g. 'Voltage A, Front' or 'Current B Low noise, Rear'."""
        self.port.write(lookup(INPUT_COMMANDS, input_mode, "Input"))

    @command
    def set_slope(self, slope: str) -> None:
        """Set the slope of the output filter, e.g. '12 dB/octave'."""
        self.port.write(lookup(SLOPE_COMMANDS, slope, "Slope"))

    @command
    def set_ground(self, ground: str) -> None:
        """Connect the input shield to ground ('Ground') or let it float ('Float')."""
        self.port.write(lookup(GROUND_COMMANDS, ground, "Ground"))

    @command
    def set_coupling(self, coupling: str) -> None:
        """Set the input coupling: 'Fast' or 'Slow'."""
        self.port.write(lookup(COUPLING_COMMANDS, coupling, "Coupling"))

    @command
    def set_line_filter(self, line_filter: str) -> None:
        """Set the line frequency rejection filter, e.g. 'Off' or '50 Hz notch filter'."""
        self.port.write(lookup(LINE_FILTER_COMMANDS, line_filter, "Filter1"))

    @command
    def set_sync_filter(self, sync_filter: bool) -> None:
        """Switch the synchronous filter on or off."""
        self.port.write(f"SYNC {int(sync_filter)}")

    @command
    def set_ac_gain(self, ac_gain: str) -> None:
        """Set the AC gain, e.g. 'Auto gain' or '20 dB'."""
        self.port.write(lookup(GAIN_COMMANDS, ac_gain, "Gain"))

    @command(returns=("acgain",), reads="state")
    def get_acgain(self) -> int:
        """Return the index of the AC gain, 0 to 10."""
        self.port.write("ACGAIN")
        return int(self.port.read())

    @command
    def set_sensitivity(self, sensitivity: int) -> None:
        """Set the sensitivity by its index, 3 (10 nV) to 27 (1 V)."""
        self.port.write(f"SEN {int(sensitivity)}")

    @command(returns=("sensitivity",), reads="state")
    def get_sensitivity(self) -> float:
        """Return the sensitivity in V."""
        self.port.write("SEN.")
        return float(self.port.read())

    @command(kind="run")
    def set_autosensitivity(self) -> None:
        """Start the auto sensitivity."""
        self.port.write("AS")

    @command
    def set_time_constant(self, time_constant: str) -> None:
        """Set the time constant and the fast mode, e.g. '10 ms'."""
        self.port.write(lookup(TIME_CONSTANT_COMMANDS, time_constant, "TimeConstant"))

    @command
    def set_timeconstant(self, timeconstant: int) -> None:
        """Set the time constant by its index, 0 (1 µs) to 33 (100 ks)."""
        self.port.write(f"TC {int(timeconstant)}")

    @command(returns=("timeconstant",), reads="state")
    def get_timeconstant(self) -> str:
        """Return the time constant in s as text."""
        self.port.write("TC.")
        return self.port.read()

    @command(kind="run")
    def adjust_phase(self) -> None:
        """Adjust the reference phase so that the signal is in phase."""
        self.port.write("AQN")

    @command
    def set_oscillator_frequency(self, oscillator_frequency: float) -> None:
        """Set the oscillator frequency in Hz."""
        self.port.write(f"OF. {float(oscillator_frequency):1.9E}")

    @command
    def set_oscillator_amplitude(self, oscillator_amplitude: float) -> None:
        """Set the oscillator amplitude; the value is multiplied by 1000 and sent with the OA. command."""
        self.port.write(f"OA. {int(float(oscillator_amplitude) * 1000)}")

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
