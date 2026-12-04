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

# Contribution: We like to thank Jakob Wolansky/TU Dresden for contributing
# to the improvement of the driver.


# SweepMe! driver
# * Module: LockIn
# * Instrument: SR830

"""SweepMe! LockIn driver for the Stanford Research Systems SR830 and SR810 lock-in amplifiers."""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Hertz = Annotated[float, Unit("Hz")]
Degrees = Annotated[float, Unit("deg")]
Seconds = Annotated[float, Unit("s")]
Channel = Annotated[int, Selector(), Range(1, 2)]
ReferenceSource = Literal["Internal", "External (Sine)", "External (TTL Rising)", "External (TTL Falling)"]
InputConfiguration = Literal["A", "A-B", "I@10^6", "I@10^8"]
InputCoupling = Literal["AC", "DC"]
InputGrounding = Literal["Float", "Ground"]
ReserveMode = Literal["Low Noise", "Normal", "High Reserve"]
LineFilter = Literal["No Filter", "Line", "2xLine", "Line + 2xLine"]
FilterSlope = Literal["6dB", "12dB", "18dB", "24dB"]

# SweepMode -> swept quantity; "Frequency [Hz]" is the label of earlier versions
SWEEP_MODES: dict[str, str] = {
    "None": "",
    "Frequency in Hz": "frequency",
    "Frequency [Hz]": "frequency",
    "Time constant in s": "time_constant",
    "Sensitivity in V": "sensitivity",
    "Sensitivity in A": "sensitivity",
}

# GUI option -> instrument command; the external sources set the reference trigger in the same message
REFERENCE_SOURCES: dict[str, str] = {
    "Internal": "FMOD 1",
    "External (Sine)": "FMOD 0; RSLP 0",
    "External (TTL Rising)": "FMOD 0; RSLP 1",
    "External (TTL Falling)": "FMOD 0; RSLP 2",
}

INPUT_CONFIGURATIONS: dict[str, str] = {
    "A": "ISRC 0",
    "A-B": "ISRC 1",
    "I@10^6": "ISRC 2",
    "I@10^8": "ISRC 3",
}

# Input configurations that measure a voltage; the others measure a current
VOLTAGE_INPUTS = ("A", "A-B")

RESERVE_MODES: dict[str, str] = {
    "Low Noise": "RMOD 2",
    "Normal": "RMOD 1",
    "High Reserve": "RMOD 0",
}

LINE_FILTERS: dict[str, str] = {
    "No Filter": "ILIN 0",
    "Line": "ILIN 1",
    "2xLine": "ILIN 2",
    "Line + 2xLine": "ILIN 3",
}

SYNC_FILTERS: dict[str, bool] = {
    "No Sync Filter": False,
    "Sync Filter": True,
}

FILTER_SLOPES: dict[str, str] = {
    "6dB": "OFSL 0",
    "12dB": "OFSL 1",
    "18dB": "OFSL 2",
    "24dB": "OFSL 3",
}

INPUT_COUPLINGS: dict[str, str] = {
    "AC": "ICPL 0",
    "DC": "ICPL 1",
}

INPUT_GROUNDINGS: dict[str, str] = {
    "Float": "IGND 0",
    "Ground": "IGND 1",
}

CHANNEL1_OPTIONS = ["None", "X", "R", "X noise", "AUX IN 1", "AUX IN 2"]
CHANNEL2_OPTIONS = ["None", "Y", "Phi", "Y noise", "AUX IN 3", "AUX IN 4"]

SENSITIVITIES_VOLTAGES: dict[str, str] = {
    "2 nV": "SENS 0",
    "5 nV": "SENS 1",
    "10 nV": "SENS 2",
    "20 nV": "SENS 3",
    "50 nV": "SENS 4",
    "100 nV": "SENS 5",
    "200 nV": "SENS 6",
    "500 nV": "SENS 7",
    "1 muV": "SENS 8",
    "2 muV": "SENS 9",
    "5 muV": "SENS 10",
    "10 muV": "SENS 11",
    "20 muV": "SENS 12",
    "50 muV": "SENS 13",
    "100 muV": "SENS 14",
    "200 muV": "SENS 15",
    "500 muV": "SENS 16",
    "1 mV": "SENS 17",
    "2 mV": "SENS 18",
    "5 mV": "SENS 19",
    "10 mV": "SENS 20",
    "20 mV": "SENS 21",
    "50 mV": "SENS 22",
    "100 mV": "SENS 23",
    "200 mV": "SENS 24",
    "500 mV": "SENS 25",
    "1 V": "SENS 26",
}

SENSITIVITIES_CURRENTS: dict[str, str] = {
    "2 fA": "SENS 0",
    "5 fA": "SENS 1",
    "10 fA": "SENS 2",
    "20 fA": "SENS 3",
    "50 fA": "SENS 4",
    "100 fA": "SENS 5",
    "200 fA": "SENS 6",
    "500 fA": "SENS 7",
    "1 pA": "SENS 8",
    "2 pA": "SENS 9",
    "5 pA": "SENS 10",
    "10 pA": "SENS 11",
    "20 pA": "SENS 12",
    "50 pA": "SENS 13",
    "100 pA": "SENS 14",
    "200 pA": "SENS 15",
    "500 pA": "SENS 16",
    "1 nA": "SENS 17",
    "2 nA": "SENS 18",
    "5 nA": "SENS 19",
    "10 nA": "SENS 20",
    "20 nA": "SENS 21",
    "50 nA": "SENS 22",
    "100 nA": "SENS 23",
    "200 nA": "SENS 24",
    "500 nA": "SENS 25",
    "1 muA": "SENS 26",
}

# Sensitivity labels of earlier versions, still accepted from saved sequences
SENSITIVITIES_OLD: dict[str, str] = {
    "2 nV or 2 fA": "SENS 0",
    "5 nV or 5 fA": "SENS 1",
    "10 nV or 10 fA": "SENS 2",
    "20 nV or 20 fA": "SENS 3",
    "50 nV or 50 fA": "SENS 4",
    "100 nV or 100 fA": "SENS 5",
    "200 nV or 200 fA": "SENS 6",
    "500 nV or 500 fA": "SENS 7",
    "1 muV or 1 pA": "SENS 8",
    "2 muV or 2 pA": "SENS 9",
    "5 muV or 5 pA": "SENS 10",
    "10 muV or 10 pA": "SENS 11",
    "20 muV or 20 pA": "SENS 12",
    "50 muV or 50 pA": "SENS 13",
    "100 muV or 100 pA": "SENS 14",
    "200 muV or 200 pA": "SENS 15",
    "500 muV or 500 pA": "SENS 16",
    "1 mV or 1 nA": "SENS 17",
    "2 mV or 2 nA": "SENS 18",
    "5 mV or 5 nA": "SENS 19",
    "10 mV or 10 nA": "SENS 20",
    "20 mV or 20 nA": "SENS 21",
    "50 mV or 50 nA": "SENS 22",
    "100 mV or 100 nA": "SENS 23",
    "200 mV or 200 nA": "SENS 24",
    "500 mV or 500 nA": "SENS 25",
    "1 V or 1 muA": "SENS 26",
}

# Gain labels of earlier versions (before 06.07.21), still accepted from saved sequences
GAINS_OLD: dict[str, str] = {
    "2 nV/fA": "SENS 0",
    "5 nV/fA": "SENS 1",
    "10 nV/fA": "SENS 2",
    "20 nV/fA": "SENS 3",
    "50 nV/fA": "SENS 4",
    "100 nV/fA": "SENS 5",
    "200 nV/fA": "SENS 6",
    "500 nV/fA": "SENS 7",
    "1 muV/pA": "SENS 8",
    "2 muV/pA": "SENS 9",
    "5 muV/pA": "SENS 10",
    "10 muV/pA": "SENS 11",
    "20 muV/pA": "SENS 12",
    "50 muV/pA": "SENS 13",
    "100 muV/pA": "SENS 14",
    "200 muV/pA": "SENS 15",
    "500 muV/pA": "SENS 16",
    "1 mV/nA": "SENS 17",
    "2 mV/nA": "SENS 18",
    "5 mV/nA": "SENS 19",
    "10 mV/nA": "SENS 20",
    "20 mV/nA": "SENS 21",
    "50 mV/nA": "SENS 22",
    "100 mV/nA": "SENS 23",
    "200 mV/nA": "SENS 24",
    "500 mV/nA": "SENS 25",
    "1 V/muA": "SENS 26",
}

SENSITIVITIES_ALL: dict[str, str] = {
    **SENSITIVITIES_OLD,
    **GAINS_OLD,
    **SENSITIVITIES_VOLTAGES,
    **SENSITIVITIES_CURRENTS,
}

# Sensitivity options that send no sensitivity command; "Auto" runs the auto gain before every measurement
SENSITIVITY_KEEP = ("Auto", "As is")

# Decade -> unit of the sensitivity labels, used to round a sensitivity to the nearest one of the instrument
SENSITIVITY_DECADES_VOLTAGES: dict[float, str] = {1e0: "V", 1e-3: "mV", 1e-6: "muV", 1e-9: "nV"}
SENSITIVITY_DECADES_CURRENTS: dict[float, str] = {1e-6: "muA", 1e-9: "nA", 1e-12: "pA", 1e-15: "fA"}

TIME_CONSTANTS: dict[str, str] = {
    "10 µs": "OFLT 0",
    "30 µs": "OFLT 1",
    "100 µs": "OFLT 2",
    "300 µs": "OFLT 3",
    "1 ms": "OFLT 4",
    "3 ms": "OFLT 5",
    "10 ms": "OFLT 6",
    "30 ms": "OFLT 7",
    "100 ms": "OFLT 8",
    "300 ms": "OFLT 9",
    "1 s": "OFLT 10",
    "3 s": "OFLT 11",
    "10 s": "OFLT 12",
    "30 s": "OFLT 13",
    "100 s": "OFLT 14",
    "300 s": "OFLT 15",
    "1 ks": "OFLT 16",
    "3 ks": "OFLT 17",
    "10 ks": "OFLT 18",
    "30 ks": "OFLT 19",
}

TIME_CONSTANT_VALUES: dict[str, float] = {
    "10 µs": 1e-5,
    "30 µs": 3e-5,
    "100 µs": 1e-4,
    "300 µs": 3e-4,
    "1 ms": 1e-3,
    "3 ms": 3e-3,
    "10 ms": 1e-2,
    "30 ms": 3e-2,
    "100 ms": 1e-1,
    "300 ms": 3e-1,
    "1 s": 1,
    "3 s": 3,
    "10 s": 1e1,
    "30 s": 3e1,
    "100 s": 1e2,
    "300 s": 3e2,
    "1 ks": 1e3,
    "3 ks": 3e3,
    "10 ks": 1e4,
    "30 ks": 3e4,
}

# Decade -> unit of the time constant labels, used to round a time constant to the nearest one of the instrument
TIME_CONSTANT_DECADES: dict[float, str] = {1e3: "ks", 1e0: "s", 1e-3: "ms", 1e-6: "µs"}


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def unit_to_float(unit: str) -> float:
    """Convert a string representing a sensitivity or time constant, e.g. '10 muV', to a float."""
    chars = {
        "V": "",
        "A": "",
        "s": "",
        " ": "",
        "p": "e-12",
        "f": "e-15",
        "n": "e-9",
        "µ": "e-6",
        "mu": "e-6",
        "m": "e-3",
        "k": "e3",
    }
    for char, replacement in chars.items():
        unit = unit.replace(char, replacement)
    return float(unit)


# Sensitivity command -> sensitivity in V or A
SENSITIVITY_VALUES_VOLTAGES: dict[str, float] = {
    code: unit_to_float(label) for label, code in SENSITIVITIES_VOLTAGES.items()
}
SENSITIVITY_VALUES_CURRENTS: dict[str, float] = {
    code: unit_to_float(label) for label, code in SENSITIVITIES_CURRENTS.items()
}


class Device(EmptyDevice):
    """Driver for the Stanford Research Systems SR830 and SR810 lock-in amplifiers."""

    def __init__(self) -> None:
        """Define the port and the default parameters."""
        super().__init__()

        self.shortname = "SR830"

        self.variables = ["Magnitude", "Phase", "Frequency", "X", "Y", "TimeConstant", "Sensitivity"]
        self.units = ["V", "°", "Hz", "V", "V", "s", "V"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

        self.port_manager = True
        self.port_types = ["COM", "GPIB"]
        self.port_identifications = ["Stanford Research Instruments,SR8"]
        self.port_properties = {
            "EOL": "\r",
            "timeout": 60,
            "baudrate": 9600,
            "Exception": True,
        }

        # GUI parameters
        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "None"
        self.channel1: str = "None"
        self.channel2: str = "None"
        self.input_quantity: str = "Voltage"  # "Voltage" or "Current", by the input configuration

        # Values converted in configure()
        self.sweep_quantity: str = ""
        self.wait_time_constants: float = 4.0
        self.auto_gain_on: bool = False

        # Instrument state
        self.identification: str = ""
        self.time_constant: float = 0.0  # in s, the time constant set last
        self.is_auto_gain: bool = False
        self.time_ref: float = 0.0

        # Results
        self.x: float = float("nan")
        self.y: float = float("nan")
        self.magnitude: float = float("nan")
        self.phase: float = float("nan")
        self.frequency: float = float("nan")
        self.channel1_value: float = float("nan")
        self.channel2_value: float = float("nan")
        self.sensitivity_result: float = float("nan")
        self.time_constant_result: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["None", "Frequency in Hz", "Time constant in s", "Sensitivity in V", "Sensitivity in A"],
            "Source": list(REFERENCE_SOURCES),
            "Input": list(INPUT_CONFIGURATIONS),
            "Reserve": list(RESERVE_MODES),
            "Filter1": list(LINE_FILTERS),
            "Filter2": list(SYNC_FILTERS),
            "Channel1": CHANNEL1_OPTIONS,
            "Channel2": CHANNEL2_OPTIONS,
            "TimeConstant": list(TIME_CONSTANTS),
            "Sensitivity": [*SENSITIVITY_KEEP, *SENSITIVITIES_VOLTAGES, *SENSITIVITIES_CURRENTS],
            "Slope": list(FILTER_SLOPES),
            "Coupling": list(INPUT_COUPLINGS),
            "Ground": list(INPUT_GROUNDINGS),
            "WaitTimeConstants": 4.0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.channel1 = parameters.get("Channel1", "None")
        self.channel2 = parameters.get("Channel2", "None")
        self.input_quantity = "Voltage" if parameters.get("Input", "A") in VOLTAGE_INPUTS else "Current"

        unit = "V" if self.input_quantity == "Voltage" else "A"
        channel1_units = {"X": unit, "R": unit, "X noise": f"{unit}/sqrt(Hz)", "AUX IN 1": "V", "AUX IN 2": "V"}
        channel2_units = {"Y": unit, "Phi": "°", "Y noise": f"{unit}/sqrt(Hz)", "AUX IN 3": "V", "AUX IN 4": "V"}

        self.variables = ["Magnitude", "Phase", "Frequency", "X", "Y"]
        self.units = [unit, "°", "Hz", unit, unit]
        if self.channel1 != "None":
            # X at channel 1 needs another variable name than the default X variable
            self.variables.append(("Ch1-" if self.channel1 == "X" else "") + self.channel1)
            self.units.append(channel1_units.get(self.channel1, ""))
        if self.channel2 != "None":
            # Y at channel 2 needs another variable name than the default Y variable
            self.variables.append(("Ch2-" if self.channel2 == "Y" else "") + self.channel2)
            self.units.append(channel2_units.get(self.channel2, ""))
        self.variables += ["TimeConstant", "Sensitivity"]
        self.units += ["s", unit]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    # --- semantic standard functions called by SweepMe! during a measurement ---

    def initialize(self) -> None:
        """Identify the model and switch off the key click and the alarms."""
        self.identification = self.get_identification()

        if "SR810" in self.identification and self.channel2 != "None":
            msg = f"The SR810 has only one channel. Select 'None' for Channel2 instead of '{self.channel2}'."
            raise ValueError(msg)

        self.set_key_click(False)
        self.set_alarm(False)

    def configure(self) -> None:
        """Convert and check the GUI values, then write them to the instrument."""
        parameters = self.gui_parameters

        self.sweep_quantity = lookup(SWEEP_MODES, "SweepMode", parameters.get("SweepMode", "None"))
        lookup(dict.fromkeys(CHANNEL1_OPTIONS), "Channel1", self.channel1)
        lookup(dict.fromkeys(CHANNEL2_OPTIONS), "Channel2", self.channel2)

        reference_source = parameters.get("Source", "Internal")
        input_configuration = parameters.get("Input", "A")
        input_coupling = parameters.get("Coupling", "AC")
        filter_slope = parameters.get("Slope", "6dB")
        input_grounding = parameters.get("Ground", "Float")
        reserve_mode = parameters.get("Reserve", "Low Noise")
        line_filter = parameters.get("Filter1", "No Filter")
        sync_filter_label = parameters.get("Filter2", "No Sync Filter")
        sensitivity_label = parameters.get("Sensitivity", "Auto")
        time_constant_label = parameters.get("TimeConstant", "10 µs")

        # check every option before the first command is sent
        lookup(REFERENCE_SOURCES, "Source", reference_source)
        lookup(INPUT_CONFIGURATIONS, "Input", input_configuration)
        lookup(INPUT_COUPLINGS, "Coupling", input_coupling)
        lookup(FILTER_SLOPES, "Slope", filter_slope)
        lookup(INPUT_GROUNDINGS, "Ground", input_grounding)
        lookup(RESERVE_MODES, "Reserve", reserve_mode)
        lookup(LINE_FILTERS, "Filter1", line_filter)
        sync_filter = lookup(SYNC_FILTERS, "Filter2", sync_filter_label)
        time_constant = lookup(TIME_CONSTANT_VALUES, "TimeConstant", time_constant_label)

        self.input_quantity = "Voltage" if input_configuration in VOLTAGE_INPUTS else "Current"
        sensitivity = None
        if sensitivity_label not in SENSITIVITY_KEEP:
            sensitivity = self.sensitivity_from_label(sensitivity_label)

        try:
            self.wait_time_constants = float(parameters.get("WaitTimeConstants", 4.0))
        except (TypeError, ValueError) as e:
            msg = f"WaitTimeConstants must be a number, not '{parameters.get('WaitTimeConstants')}'."
            raise ValueError(msg) from e

        # in a sensitivity sweep, the swept value replaces the auto gain
        self.auto_gain_on = sensitivity_label == "Auto" and self.sweep_quantity != "sensitivity"

        self.set_reference_source(reference_source)
        self.set_input_configuration(input_configuration)
        self.set_input_coupling(input_coupling)
        self.set_filter_slope(filter_slope)
        self.set_input_grounding(input_grounding)
        self.set_reserve_mode(reserve_mode)
        self.set_line_filter(line_filter)
        self.set_sync_filter(sync_filter)
        if sensitivity is not None:
            self.set_sensitivity(sensitivity)
        self.set_timeconstant(time_constant)

    def reconfigure(self, parameters: dict[str, Any] | None = None, keys: list[str] | None = None) -> None:
        """Set a sensitivity that changed through a {...} parameter; the other parameters are not reconfigured."""
        parameters = parameters or {}
        keys = keys or []
        sensitivity_label = str(parameters.get("Sensitivity", "Auto"))
        self.auto_gain_on = sensitivity_label == "Auto"

        if "Sensitivity" in keys and sensitivity_label not in SENSITIVITY_KEEP:
            try:
                sensitivity = float(sensitivity_label)
            except ValueError:
                sensitivity = self.sensitivity_from_label(sensitivity_label)
            self.set_sensitivity(sensitivity)

    def apply(self) -> None:
        """Set the sweep value: frequency, time constant or sensitivity."""
        if self.sweep_quantity == "frequency":
            self.set_frequency(float(self.value))

        elif self.sweep_quantity == "time_constant":
            self.set_timeconstant(float(self.value))

        elif self.sweep_quantity == "sensitivity":
            self.set_sensitivity(float(self.value))
            self.auto_gain_on = False

    # check_driver: ignore DC014 - the *STB? 1 query is split over adapt and adapt_ready, so that other instruments
    # adapt while the auto gain runs; is_ready sends it in one call
    def adapt(self) -> None:
        """Start the auto gain if the sensitivity is 'Auto'."""
        self.is_auto_gain = False

        if self.auto_gain_on:
            self.auto_gain()
            # the answer comes after the auto gain has finished
            self.port.write("*STB? 1")
            self.is_auto_gain = True

    def adapt_ready(self) -> None:
        """Wait for the auto gain to finish and start the waiting time."""
        if self.is_auto_gain:
            self.port.read()  # answer of the status bit query, 1 when the auto gain has finished

        self.time_ref = time.perf_counter()

    def trigger_ready(self) -> None:
        """Wait the given number of time constants since adapt_ready, so that the result is renewed."""
        end_time = self.time_ref + self.wait_time_constants * self.time_constant
        while (remaining := end_time - time.perf_counter()) > 0.0:
            if self.is_run_stopped():
                break
            time.sleep(min(remaining, 0.1))

    # check_driver: ignore DC014 - all queries are sent before the answers are read in read_result, so that other
    # instruments measure meanwhile; get_snapshot, get_channel_value, get_sensitivity and get_timeconstant send
    # them in one call each
    def measure(self) -> None:
        """Request X, Y, R, phase, frequency, the channel displays, the sensitivity and the time constant."""
        self.port.write("SNAP?1,2,3,4,9")
        if self.channel1 != "None":
            self.port.write(self.channel_query(1))
        if self.channel2 != "None":
            self.port.write(self.channel_query(2))
        self.port.write("SENS?")
        self.port.write("OFLT?")

    def read_result(self) -> None:
        """Read the answers of the queries sent in measure()."""
        self.x, self.y, self.magnitude, self.phase, self.frequency = map(float, self.port.read().split(","))
        if self.channel1 != "None":
            self.channel1_value = float(self.port.read())
        if self.channel2 != "None":
            self.channel2_value = float(self.port.read())
        self.sensitivity_result = self.sensitivity_from_code(self.port.read())
        self.time_constant_result = self.time_constant_from_code(self.port.read())

    def call(self) -> list[float]:
        """Return the results in the order of self.variables."""
        results = [self.magnitude, self.phase, self.frequency, self.x, self.y]
        if self.channel1 != "None":
            results.append(self.channel1_value)
        if self.channel2 != "None":
            results.append(self.channel2_value)
        results += [self.time_constant_result, self.sensitivity_result]
        return results

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the lock-in amplifier (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def set_key_click(self, key_click: bool) -> None:
        """Switch the key click on or off."""
        self.port.write(f"KCLK {int(key_click)}")

    @command
    def set_alarm(self, alarm: bool) -> None:
        """Switch the alarms on or off."""
        self.port.write(f"ALRM {int(alarm)}")

    @command
    def set_reference_source(self, reference_source: ReferenceSource) -> None:
        """Set the reference source: internal, or external with the sine, TTL rising or TTL falling trigger."""
        self.port.write(REFERENCE_SOURCES[reference_source])

    @command
    def set_frequency(self, frequency: Annotated[Hertz, Range(0.001, 102000.0)]) -> None:
        """Set the frequency of the internal reference in Hz; only allowed with the internal reference source."""
        self.port.write(f"FREQ {frequency}")

    @command
    def set_input_configuration(self, input_configuration: InputConfiguration) -> None:
        """Set the input: voltage A or A-B, or current with the gain 10^6 or 10^8 V/A."""
        self.port.write(INPUT_CONFIGURATIONS[input_configuration])
        self.input_quantity = "Voltage" if input_configuration in VOLTAGE_INPUTS else "Current"

    @command
    def set_input_coupling(self, input_coupling: InputCoupling) -> None:
        """Set the input coupling to AC or DC."""
        self.port.write(INPUT_COUPLINGS[input_coupling])

    @command
    def set_input_grounding(self, input_grounding: InputGrounding) -> None:
        """Set the input shield grounding to Float or Ground."""
        self.port.write(INPUT_GROUNDINGS[input_grounding])

    @command
    def set_reserve_mode(self, reserve_mode: ReserveMode) -> None:
        """Set the dynamic reserve mode."""
        self.port.write(RESERVE_MODES[reserve_mode])

    @command
    def set_line_filter(self, line_filter: LineFilter) -> None:
        """Set the line notch filters of the input."""
        self.port.write(LINE_FILTERS[line_filter])

    @command
    def set_sync_filter(self, sync_filter: bool) -> None:
        """Switch the synchronous filter on (active below 200 Hz) or off."""
        self.port.write(f"SYNC {int(sync_filter)}")

    @command
    def set_filter_slope(self, filter_slope: FilterSlope) -> None:
        """Set the slope of the low pass output filter."""
        self.port.write(FILTER_SLOPES[filter_slope])

    @command
    def set_sensitivity(self, sensitivity: float) -> None:
        """Set the sensitivity in V (voltage input) or A (current input), rounded to the nearest one available.

        A sensitivity above the largest one (1 V or 1 µA) sets the largest one, as in earlier driver versions.
        """
        if self.input_quantity == "Voltage":
            decades, sensitivities, unit = SENSITIVITY_DECADES_VOLTAGES, SENSITIVITIES_VOLTAGES, "V"
            largest = max(SENSITIVITY_VALUES_VOLTAGES.values())
        else:
            decades, sensitivities, unit = SENSITIVITY_DECADES_CURRENTS, SENSITIVITIES_CURRENTS, "A"
            largest = max(SENSITIVITY_VALUES_CURRENTS.values())
        sensitivity = min(sensitivity, largest)

        label = ""
        for exp_step, prefixed_unit in decades.items():
            if sensitivity >= 0.75 * exp_step:
                number = round(sensitivity / exp_step, 0)
                for multiplicator in [1, 10, 100]:
                    if number <= 1.5 * multiplicator:
                        number = 1 * multiplicator
                        break
                    if number <= 3.5 * multiplicator:
                        number = 2 * multiplicator
                        break
                    if number <= 7.5 * multiplicator:
                        number = 5 * multiplicator
                        break
                label = f"{number} {prefixed_unit}"
                break

        if label not in sensitivities:
            labels = list(sensitivities)
            smallest, largest = labels[0], labels[-1]
            msg = f"Sensitivity {sensitivity} {unit} is outside the range {smallest} to {largest}."
            raise ValueError(msg)
        self.port.write(sensitivities[label])

    @command(returns=("sensitivity",), reads="setpoint")
    def get_sensitivity(self) -> float:
        """Return the sensitivity in V (voltage input) or A (current input), by the input read from the instrument."""
        # the input decides whether a code is a voltage or a current; on a bench, configure() has not set it
        input_configurations = {command_string: label for label, command_string in INPUT_CONFIGURATIONS.items()}
        answer = self.port.query("ISRC?")
        input_configuration = input_configurations.get("ISRC " + answer)
        if input_configuration is None:
            msg = f"Unexpected input configuration '{answer}' from the instrument."
            raise ValueError(msg)
        self.input_quantity = "Voltage" if input_configuration in VOLTAGE_INPUTS else "Current"
        return self.sensitivity_from_code(self.port.query("SENS?"))

    @command
    def set_timeconstant(self, time_constant: Seconds) -> None:
        """Set the time constant in s, rounded to the nearest one available (10 µs to 30 ks)."""
        label = ""
        for exp_step, unit in TIME_CONSTANT_DECADES.items():
            if time_constant >= 0.65 * exp_step:
                number = round(time_constant / exp_step, 0)
                for multiplicator in [1, 10, 100]:
                    if number <= 2 * multiplicator:
                        number = 1 * multiplicator
                        break
                    if number <= 6.5 * multiplicator:
                        number = 3 * multiplicator
                        break
                label = f"{number} {unit}"
                break

        if label not in TIME_CONSTANTS:
            msg = f"Time constant {time_constant} s is outside the range 10 µs to 30 ks."
            raise ValueError(msg)
        self.port.write(TIME_CONSTANTS[label])
        self.time_constant = TIME_CONSTANT_VALUES[label]

    @command(returns=("time_constant",), reads="setpoint")
    def get_timeconstant(self) -> Seconds:
        """Return the time constant in s."""
        return self.time_constant_from_code(self.port.query("OFLT?"))

    @command
    def auto_gain(self) -> None:
        """Run the auto gain; it does nothing with time constants above 1 s. is_ready tells when it has finished."""
        self.port.write("AGAN")

    @command(returns=("ready",), reads="state")
    def is_ready(self) -> bool:
        """Return True when no command execution, e.g. an auto gain, is in progress (status bit IFC)."""
        return self.port.query("*STB? 1") == "1"

    @command(returns=("x", "y", "magnitude", "phase", "frequency"))
    def get_snapshot(self) -> tuple[float, float, float, Degrees, Hertz]:
        """Measure X, Y, magnitude R (in V or A by the input), phase in deg and reference frequency in Hz at once."""
        x, y, magnitude, phase, frequency = map(float, self.port.query("SNAP?1,2,3,4,9").split(","))
        return x, y, magnitude, phase, frequency

    @command(returns=("channel_value",))
    def get_channel_value(self, channel: Channel) -> float:
        """Return the value of the CH1 or CH2 display in the unit of the display; the SR810 has only CH1."""
        if not self.identification:
            # a bench does not run initialize(), but the query and the channel check depend on the model
            self.identification = self.port.query("*IDN?")
        if channel == 2 and "SR810" in self.identification:  # noqa: PLR2004 - the second channel
            msg = "The SR810 has only one channel, channel 2 cannot be read."
            raise ValueError(msg)
        return float(self.port.query(self.channel_query(channel)))

    # --- helpers ---

    def channel_query(self, channel: int) -> str:
        """Return the query of a channel display; the SR810 has only one display and takes no channel number."""
        if channel == 1 and "SR810" in self.identification:
            return "OUTR?"
        return f"OUTR?{channel}"

    def sensitivity_from_label(self, sensitivity_label: str) -> float:
        """Return the sensitivity in V or A of a Sensitivity option, after checking that it matches the input."""
        code = lookup(SENSITIVITIES_ALL, "Sensitivity", sensitivity_label)
        # old labels such as '1 mV or 1 nA' and '1 mV/nA' match both inputs
        if self.input_quantity == "Current" and "A" not in sensitivity_label:
            msg = f"Sensitivity '{sensitivity_label}' is a voltage, but the input measures a current. Choose one in A."
            raise ValueError(msg)
        if self.input_quantity == "Voltage" and "V" not in sensitivity_label:
            msg = f"Sensitivity '{sensitivity_label}' is a current, but the input measures a voltage. Choose one in V."
            raise ValueError(msg)
        return self.sensitivity_from_code(code.split(" ")[1])

    def sensitivity_from_code(self, code: str) -> float:
        """Return the sensitivity in V or A of the answer to SENS?."""
        values = SENSITIVITY_VALUES_VOLTAGES if self.input_quantity == "Voltage" else SENSITIVITY_VALUES_CURRENTS
        command_string = "SENS " + code
        if command_string not in values:
            msg = f"Unexpected sensitivity '{code}' from the instrument."
            raise ValueError(msg)
        return values[command_string]

    @staticmethod
    def time_constant_from_code(code: str) -> float:
        """Return the time constant in s of the answer to OFLT?."""
        labels = {command_string: label for label, command_string in TIME_CONSTANTS.items()}
        command_string = "OFLT " + code
        if command_string not in labels:
            msg = f"Unexpected time constant '{code}' from the instrument."
            raise ValueError(msg)
        return TIME_CONSTANT_VALUES[labels[command_string]]
