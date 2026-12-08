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
# * Module: LockIn
# * Instrument: Stanford Research Systems SR86x (SR860, SR865)

"""SweepMe! LockIn driver for the Stanford Research Systems SR86x lock-in amplifiers (SR860, SR865)."""

from __future__ import annotations

import math
import time
from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Hertz = Annotated[float, Unit("Hz")]
Degrees = Annotated[float, Unit("°")]

# Output channel of the front panel (CH1 or CH2) and what it shows (X/Y or R/Theta)
OutputChannel = Annotated[Literal["OCH1", "OCH2", 0, 1], Selector()]
OutputSignal = Literal["XY", "RTHETA", 0, 1]
# Output whose expansion is set (X, Y or R) and the expansion (off, x10, x100)
ExpandedSignal = Annotated[Literal["X", "Y", "R", 0, 1, 2], Selector()]
Expansion = Literal["X10", "X100", 0, 1, 2]
ReferenceSource = Literal["INT", "EXT", "DUAL", "CHOP", 0, 1, 2, 3]
ReferenceImpedance = Literal["50", "50OHMS", 0, "1M", "1MEG", 1]
ReferenceTrigger = Literal["SIN", "POSTTL", "POS", "NEGTTL", "NEG", 0, 1, 2]
# "Voltage" and "Current" are the spellings configure() sends
SignalInput = Literal["Voltage", "Current", "VOLTAGE", "VOL", "CURRENT", "CUR", 0, 1]
CurrentInputRange = Literal["1MEG", "100MEG", 0, 1]
VoltageInputRange = Literal["1VOLT", "300MVOLT", "100MVOLT", "30MVOLT", "10MVOLT", 0, 1, 2, 3, 4]
VoltageInput = Literal["A", "A-B", 0, 1]
Coupling = Literal["AC", "DC", 0, 1]
FilterSlope = Literal[0, 1, 2, 3]
# "Float" and "Ground" are the spellings configure() sends
InputShield = Literal["Float", "Ground", "FLO", "FLOAT", "GRO", "GROUND", 0, 1]
SensitivityId = Annotated[int, Range(0, 27)]
TimeConstantId = Annotated[int, Range(0, 21)]
FrequencySource = Literal["Internal", "External"]

# Highest internal oscillator frequency in Hz per model; the lowest is 1 mHz for all of them
MAX_FREQUENCIES: dict[str, float] = {"SR860": 500e3, "SR865": 4e6, "SR865A": 4e6}

# Reference source -> (external reference input impedance, external reference trigger); None for internal
SOURCES: dict[str, tuple[int, int] | None] = {
    "Internal": None,
    "External (Sine) @ 50 Ohms": (0, 0),
    "External (Positive TTL) @ 50 Ohms": (0, 1),
    "External (Negative TTL) @ 50 Ohms": (0, 2),
    "External (Sine) @ 1 MOhms": (1, 0),
    "External (Positive TTL) @ 1 MOhms": (1, 1),
    "External (Negative TTL) @ 1 MOhms": (1, 2),
}

# Voltage input -> (voltage input mode, voltage input range id)
VOLTAGE_INPUTS: dict[str, tuple[str, int]] = {
    "A @ 1 V": ("A", 0),
    "A @ 300 mV": ("A", 1),
    "A @ 100 mV": ("A", 2),
    "A @ 30 mV": ("A", 3),
    "A @ 10 mV": ("A", 4),
    "A-B @ 1 V": ("A-B", 0),
    "A-B @ 300 mV": ("A-B", 1),
    "A-B @ 100 mV": ("A-B", 2),
    "A-B @ 30 mV": ("A-B", 3),
    "A-B @ 10 mV": ("A-B", 4),
}

# Current input -> current input range id
CURRENT_INPUTS: dict[str, int] = {
    "I @ 1 µA": 0,
    "I @ 10 nA": 1,
}

ADVANCED_FILTERS: dict[str, bool] = {"Advanced filter on": True, "Advanced filter off": False}
SYNC_FILTERS: dict[str, bool] = {"Sync filter on": True, "Sync filter off": False}

# Output channel 1 and 2 -> what the channel shows: 0 = X/Y, 1 = R/Theta
CHANNEL1_SIGNALS: dict[str, int] = {"X": 0, "R": 1}
CHANNEL2_SIGNALS: dict[str, int] = {"Y": 0, "Phase": 1}

SLOPES: dict[str, int] = {"6 dB": 0, "12 dB": 1, "18 dB": 2, "24 dB": 3}

COUPLINGS: dict[str, str] = {"AC": "AC", "DC": "DC"}
GROUNDS: dict[str, str] = {"Float": "Float", "Ground": "Ground"}

# Sensitivity -> sensitivity id of the SCAL command, for voltage and current inputs
VOLTAGE_SENSITIVITIES: dict[str, int] = {
    "1 V": 0,
    "500 mV": 1,
    "200 mV": 2,
    "100 mV": 3,
    "50 mV": 4,
    "20 mV": 5,
    "10 mV": 6,
    "5 mV": 7,
    "2 mV": 8,
    "1 mV": 9,
    "500 µV": 10,
    "200 µV": 11,
    "100 µV": 12,
    "50 µV": 13,
    "20 µV": 14,
    "10 µV": 15,
    "5 µV": 16,
    "2 µV": 17,
    "1 µV": 18,
    "500 nV": 19,
    "200 nV": 20,
    "100 nV": 21,
    "50 nV": 22,
    "20 nV": 23,
    "10 nV": 24,
    "5 nV": 25,
    "2 nV": 26,
    "1 nV": 27,
}

CURRENT_SENSITIVITIES: dict[str, int] = {
    "1 µA": 0,
    "500 nA": 1,
    "200 nA": 2,
    "100 nA": 3,
    "50 nA": 4,
    "20 nA": 5,
    "10 nA": 6,
    "5 nA": 7,
    "2 nA": 8,
    "1 nA": 9,
    "500 pA": 10,
    "200 pA": 11,
    "100 pA": 12,
    "50 pA": 13,
    "20 pA": 14,
    "10 pA": 15,
    "5 pA": 16,
    "2 pA": 17,
    "1 pA": 18,
    "500 fA": 19,
    "200 fA": 20,
    "100 fA": 21,
    "50 fA": 22,
    "20 fA": 23,
    "10 fA": 24,
    "5 fA": 25,
    "2 fA": 26,
    "1 fA": 27,
}

# Sensitivity options of the GUI that do not set a sensitivity
SENSITIVITY_MODES: list[str] = ["Auto", "As is"]

# Time constant in s -> time constant id of the OFLT command
TIME_CONSTANTS: dict[str, int] = {
    "1µ": 0,
    "3µ": 1,
    "10µ": 2,
    "30µ": 3,
    "100µ": 4,
    "300µ": 5,
    "1m": 6,
    "3m": 7,
    "10m": 8,
    "30m": 9,
    "100m": 10,
    "300m": 11,
    "1": 12,
    "3": 13,
    "10": 14,
    "30": 15,
    "100": 16,
    "300": 17,
    "1k": 18,
    "3k": 19,
    "10k": 20,
    "30k": 21,
}
TIME_CONSTANT_LABELS: dict[int, str] = {value: key for key, value in TIME_CONSTANTS.items()}

# Parameters of the SNAP? query: R, Theta and the internal (15) or external (16) reference frequency
SNAP_PARAMETERS: dict[str, str] = {"Internal": "2,3,15", "External": "2,3,16"}

# Decades of the time constant sweep with the prefix of their TIME_CONSTANTS label
TIME_CONSTANT_DECADES: dict[float, str] = {1e3: "k", 1e0: "", 1e-3: "m", 1e-6: "µ"}

# Prefixes of the sensitivity and time constant labels -> exponent
UNIT_CHARACTERS: dict[str, str] = {
    "V": "",
    "A": "",
    "s": "",
    " ": "",
    "f": "e-15",
    "p": "e-12",
    "n": "e-9",
    "µ": "e-6",
    "u": "e-6",
    "m": "e-3",
    "k": "e3",
}


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the Stanford Research Systems SR86x lock-in amplifiers (SR860, SR865)."""

    def __init__(self) -> None:
        """Initialize the driver parameters."""
        super().__init__()

        self.shortname = "SR86x"

        self.variables = ["Magnitude", "Phase", "Frequency", "X", "Y", "Sensitivity", "Time constant"]
        self.units = ["V", "°", "Hz", "V", "V", "V", "s"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

        self.port_manager = True
        self.port_types = ["USB", "COM", "GPIB", "TCPIP"]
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
        self.input: str = "A @ 1 V"
        self.source: str = "Internal"
        self.sensitivity: str = "Auto"
        self.time_constant: float = 1e-6  # in s
        self.wait_time_constants: float = 4.0

        # Instrument
        self.identification: list[str] = []
        self.model: str = ""

        # Measurement
        self.time_ref: float = time.perf_counter()
        self.magnitude: float = float("nan")
        self.phase: float = float("nan")
        self.frequency: float = float("nan")
        self.x: float = float("nan")
        self.y: float = float("nan")
        self.sensitivity_value: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": ["None", "Frequency in Hz", "Time constant in s"],
            "Source": list(SOURCES),
            "Input": list(VOLTAGE_INPUTS) + list(CURRENT_INPUTS),
            "Filter1": list(ADVANCED_FILTERS),
            "Filter2": list(SYNC_FILTERS),
            "Channel1": list(CHANNEL1_SIGNALS),
            "Channel2": list(CHANNEL2_SIGNALS),
            "TimeConstant": list(TIME_CONSTANTS),
            "Sensitivity": SENSITIVITY_MODES + list(VOLTAGE_SENSITIVITIES) + list(CURRENT_SENSITIVITIES),
            "Slope": list(SLOPES),
            "Coupling": list(COUPLINGS),
            "Ground": list(GROUNDS),
            "WaitTimeConstants": 4.0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the units, which depend on the input; configure() converts the values."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.input = parameters.get("Input", "A @ 1 V")

        signal_unit = "A" if self.input in CURRENT_INPUTS else "V"
        self.variables = ["Magnitude", "Phase", "Frequency", "X", "Y", "Sensitivity", "Time constant"]
        self.units = [signal_unit, "°", "Hz", signal_unit, signal_unit, signal_unit, "s"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def initialize(self) -> None:
        """Read the identification; the model sets the frequency limit."""
        self.identification = self.get_identification().split(",")
        debug("Identification of the device:", self.identification)
        self.model = self.identification[1] if len(self.identification) > 1 else ""

    def configure(self) -> None:
        """Convert and check the GUI parameters, then send them to the instrument."""
        parameters = self.gui_parameters

        channel1_signal = lookup(CHANNEL1_SIGNALS, "Channel1", parameters.get("Channel1", "X"))
        channel2_signal = lookup(CHANNEL2_SIGNALS, "Channel2", parameters.get("Channel2", "Y"))
        self.source = parameters.get("Source", "Internal")
        source = lookup(SOURCES, "Source", self.source)
        if self.input not in VOLTAGE_INPUTS and self.input not in CURRENT_INPUTS:
            msg = f"Input '{self.input}' is not supported. Choose one of {list(VOLTAGE_INPUTS) + list(CURRENT_INPUTS)}."
            raise ValueError(msg)
        coupling = lookup(COUPLINGS, "Coupling", parameters.get("Coupling", "AC"))
        slope = lookup(SLOPES, "Slope", parameters.get("Slope", "6 dB"))
        ground = lookup(GROUNDS, "Ground", parameters.get("Ground", "Float"))
        sync_filter = lookup(SYNC_FILTERS, "Filter2", parameters.get("Filter2", "Sync filter on"))
        advanced_filter = lookup(ADVANCED_FILTERS, "Filter1", parameters.get("Filter1", "Advanced filter on"))

        self.sensitivity = parameters.get("Sensitivity", "Auto")
        sensitivity_id = self._sensitivity_id(self.sensitivity)

        time_constant_label = parameters.get("TimeConstant", "1µ")
        time_constant_id = lookup(TIME_CONSTANTS, "TimeConstant", time_constant_label)

        self.wait_time_constants = self._wait_time_constants(parameters.get("WaitTimeConstants", 4.0))

        self.set_output_channel(0, channel1_signal)
        self.set_output_channel(1, channel2_signal)

        # The Dual and Chop modes of the reference source are not offered in the GUI.
        if source is None:
            self.set_ref_source(0)
        else:
            reference_impedance, reference_trigger = source
            self.set_ref_source(1)
            self.set_external_ref_input_imp(reference_impedance)
            self.set_external_ref_trigger(reference_trigger)

        if self.input in CURRENT_INPUTS:
            self.set_input("Current")
            self.set_current_input_range(CURRENT_INPUTS[self.input])
        else:
            voltage_input, voltage_input_range = VOLTAGE_INPUTS[self.input]
            self.set_input("Voltage")
            self.set_voltage_input_mode(voltage_input)
            self.set_voltage_input_range(voltage_input_range)

        self.set_coupling(coupling)
        self.set_slope_filter(slope)
        self.set_input_shield(ground)
        self.set_sync_filter(sync_filter)
        self.set_advanced_filter(advanced_filter)

        if sensitivity_id is not None:
            self.set_sensitivity(sensitivity_id)
        self.set_time_constant(time_constant_id)

    def apply(self) -> None:
        """Set the frequency or the time constant to the sweep value."""
        if self.sweep_mode == "Frequency in Hz":
            self.set_frequency(float(self.value))

        elif self.sweep_mode == "Time constant in s":
            self.set_time_constant(TIME_CONSTANTS[self.time_constant_label(float(self.value))])

    # check_driver: ignore DC014 - the *OPC? query is split over adapt and adapt_ready, so that several instruments
    # adapt at the same time; operation_complete sends it in one call
    def adapt(self) -> None:
        """Start the auto scale if selected, and ask for the operation complete."""
        if self.sensitivity == "Auto":
            self.set_auto_scale()
        self.port.write("*OPC?")

    def adapt_ready(self) -> None:
        """Wait for the operation complete from adapt() and start the wait for several time constants."""
        self.port.read()
        self.time_ref = time.perf_counter()

    def trigger_ready(self) -> None:
        """Wait until the selected number of time constants has passed since the auto scale."""
        delta_time = self.wait_time_constants * self.time_constant - (time.perf_counter() - self.time_ref)
        if delta_time > 0.0:
            time.sleep(delta_time)

    # check_driver: ignore DC014 - the SNAP? query is split over measure and read_result, so that other instruments
    # measure meanwhile; get_magnitude_phase_and_frequency sends it in one call
    def measure(self) -> None:
        """Read the sensitivity and request magnitude, phase and reference frequency."""
        sensitivity_id = self.get_sensitivity()
        if self.input in CURRENT_INPUTS:
            labels = {value: key for key, value in CURRENT_SENSITIVITIES.items()}
        else:
            labels = {value: key for key, value in VOLTAGE_SENSITIVITIES.items()}
        self.sensitivity_value = self.unit_to_float(labels[sensitivity_id])

        frequency_source = "Internal" if self.source == "Internal" else "External"
        self.port.write(f"SNAP? {SNAP_PARAMETERS[frequency_source]}")

    def read_result(self) -> None:
        """Read magnitude, phase and reference frequency, and calculate X and Y."""
        self.magnitude, self.phase, self.frequency = self.parse_snap(self.port.read())
        self.x = self.magnitude * math.cos(math.radians(self.phase))
        self.y = self.magnitude * math.sin(math.radians(self.phase))

    def call(self) -> list[float]:
        """Return the measured values in the order of self.variables."""
        return [
            self.magnitude,
            self.phase,
            self.frequency,
            self.x,
            self.y,
            self.sensitivity_value,
            self.time_constant,
        ]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification, e.g. 'Stanford_Research_Systems,SR860,000111,v1.23' (*IDN?)."""
        return self.port.query("*IDN?")

    @command(returns=("operation_complete",), reads="state")
    def operation_complete(self) -> str:
        """Wait for all pending operations and return '1' (*OPC?)."""
        return self.port.query("*OPC?")

    @command
    def set_output_channel(self, channel: OutputChannel, output_signal: OutputSignal) -> None:
        """Set what output channel CH1 (OCH1 or 0) or CH2 (OCH2 or 1) shows: X/Y (XY or 0) or R/Theta (RTHETA or 1)."""
        self.port.write(f"COUT {channel}, {output_signal}")

    @command
    def set_output_expansion(self, signal: ExpandedSignal, expansion: Expansion) -> None:
        """Set the expansion of output X (0), Y (1) or R (2) to off (0), x10 (X10 or 1) or x100 (X100 or 2)."""
        self.port.write(f"CEXP {signal}, {expansion}")

    @command
    def set_frequency(self, frequency: Annotated[Hertz, Range(0.001, 4e6)]) -> None:
        """Set the internal oscillator frequency in Hz: 1 mHz to 500 kHz (SR860) or 4 MHz (SR865)."""
        if self.model:
            if self.model not in MAX_FREQUENCIES:
                msg = f"The frequency limit of the model '{self.model}' is unknown. Known are {list(MAX_FREQUENCIES)}."
                raise ValueError(msg)
            if frequency > MAX_FREQUENCIES[self.model]:
                msg = (
                    f"Frequency {frequency} Hz is out of range for the {self.model}: "
                    f"1 mHz to {MAX_FREQUENCIES[self.model]:g} Hz."
                )
                raise ValueError(msg)
        self.port.write(f"FREQ {frequency:f}")

    @command(returns=("frequency",), reads="setpoint")
    def get_frequency(self) -> Hertz:
        """Return the internal oscillator frequency, or the external reference frequency, in Hz."""
        return float(self.port.query("FREQ?"))

    @command
    def set_ref_source(self, reference_source: ReferenceSource) -> None:
        """Set the reference source: internal (INT or 0), external (EXT or 1), dual (DUAL or 2) or chop (CHOP or 3)."""
        self.port.write(f"RSRC {reference_source}")

    @command
    def set_external_ref_input_imp(self, reference_impedance: ReferenceImpedance) -> None:
        """Set the input impedance of the external reference: 50 Ohm (50, 50OHMS or 0) or 1 MOhm (1M, 1MEG or 1)."""
        self.port.write(f"REFZ {reference_impedance}")

    @command
    def set_external_ref_trigger(self, reference_trigger: ReferenceTrigger) -> None:
        """Set the trigger of the external reference: sine (SIN or 0), positive TTL (1) or negative TTL (2)."""
        self.port.write(f"RTRG {reference_trigger}")

    @command
    def set_input(self, signal_input: SignalInput) -> None:
        """Set the signal input to voltage (Voltage or 0) or current (Current or 1)."""
        self.port.write(f"IVMD {signal_input}")

    @command
    def set_current_input_range(self, current_input_range: CurrentInputRange) -> None:
        """Set the current input gain: 1 MOhm, 1 µA (1MEG or 0) or 100 MOhm, 10 nA (100MEG or 1)."""
        self.port.write(f"ICUR {current_input_range}")

    @command
    def set_voltage_input_range(self, voltage_input_range: VoltageInputRange) -> None:
        """Set the voltage input range: 1 V (0), 300 mV (1), 100 mV (2), 30 mV (3) or 10 mV (4)."""
        self.port.write(f"IRNG {voltage_input_range}")

    @command
    def set_voltage_input_mode(self, voltage_input: VoltageInput) -> None:
        """Set the voltage input to A (A or 0) or the difference A-B (A-B or 1)."""
        self.port.write(f"ISRC {voltage_input}")

    @command
    def set_coupling(self, coupling: Coupling) -> None:
        """Set the input coupling to AC (AC or 0) or DC (DC or 1)."""
        self.port.write(f"ICPL {coupling}")

    @command
    def set_slope_filter(self, filter_slope: FilterSlope) -> None:
        """Set the filter slope: 6 dB/oct (0), 12 dB/oct (1), 18 dB/oct (2) or 24 dB/oct (3)."""
        self.port.write(f"OFSL {filter_slope}")

    @command
    def set_input_shield(self, input_shield: InputShield) -> None:
        """Set the shields of the voltage input to float (Float, FLO or 0) or ground (Ground, GRO or 1)."""
        self.port.write(f"IGND {input_shield}")

    @command
    def set_advanced_filter(self, advanced_filter: bool) -> None:
        """Switch the advanced filter on or off."""
        self.port.write(f"ADVFILT {'on' if advanced_filter else 'off'}")

    @command
    def set_sync_filter(self, sync_filter: bool) -> None:
        """Switch the synchronous filter on or off."""
        self.port.write(f"SYNC {'on' if sync_filter else 'off'}")

    @command
    def set_sensitivity(self, sensitivity_id: SensitivityId) -> None:
        """Set the sensitivity by its id: 0 is 1 V (1 µA) and 27 is 1 nV (1 fA), in steps of 1-2-5."""
        self.port.write(f"SCAL {sensitivity_id}")

    @command(returns=("sensitivity_id",), reads="setpoint")
    def get_sensitivity(self) -> int:
        """Return the sensitivity id: 0 is 1 V (1 µA) and 27 is 1 nV (1 fA), in steps of 1-2-5."""
        return int(self.port.query("SCAL?"))

    @command
    def set_auto_scale(self) -> None:
        """Run the auto scale, which also sets the sensitivity."""
        self.port.write("ASCL")

    @command
    def set_time_constant(self, time_constant_id: TimeConstantId) -> None:
        """Set the time constant by its id: 0 is 1 µs and 21 is 30 ks, in steps of 1-3."""
        self.port.write(f"OFLT {time_constant_id}")
        # trigger_ready() waits a multiple of the time constant in use, and call() returns it
        self.time_constant = self.unit_to_float(TIME_CONSTANT_LABELS[time_constant_id])

    @command(returns=("magnitude", "phase", "frequency"))
    def get_magnitude_phase_and_frequency(self, frequency_source: FrequencySource) -> tuple[float, Degrees, Hertz]:
        """Return magnitude R, phase in degrees and the internal or external reference frequency in Hz (SNAP?)."""
        return self.parse_snap(self.port.query(f"SNAP? {SNAP_PARAMETERS[frequency_source]}"))

    # --- helpers ---

    def _sensitivity_id(self, sensitivity: str) -> int | None:
        """Return the sensitivity id of a GUI sensitivity, None for Auto and As is, or raise if it fits no input."""
        if sensitivity in SENSITIVITY_MODES:
            return None
        sensitivities = CURRENT_SENSITIVITIES if self.input in CURRENT_INPUTS else VOLTAGE_SENSITIVITIES
        if sensitivity not in sensitivities:
            msg = (
                f"Sensitivity '{sensitivity}' does not match the input '{self.input}'. "
                f"Choose one of {SENSITIVITY_MODES + list(sensitivities)}."
            )
            raise ValueError(msg)
        return sensitivities[sensitivity]

    @staticmethod
    def _wait_time_constants(wait_time_constants: str | float) -> float:
        """Return the GUI number of time constants to wait as float, or raise if it is not finite or negative."""
        try:
            number = float(wait_time_constants)
        except (ValueError, TypeError) as e:
            msg = f"WaitTimeConstants must be a number of time constants, not '{wait_time_constants}'."
            raise ValueError(msg) from e
        if not math.isfinite(number) or number < 0:
            msg = f"WaitTimeConstants must be a finite number of at least 0, not {number}."
            raise ValueError(msg)
        return number

    @staticmethod
    def parse_snap(answer: str) -> tuple[float, float, float]:
        """Return magnitude, phase and frequency from the answer to SNAP?."""
        magnitude, phase, frequency = map(float, answer.split(","))
        return magnitude, phase, frequency

    @staticmethod
    def time_constant_label(time_constant: float) -> str:
        """Return the TIME_CONSTANTS label nearest to a time constant in s, or raise a ValueError outside the range."""
        for decade, prefix in TIME_CONSTANT_DECADES.items():
            if time_constant >= 0.65 * decade:
                number = time_constant / decade
                for multiplicator in [1, 10, 100]:
                    if number <= 2 * multiplicator:
                        number = 1 * multiplicator
                        break
                    if number <= 6.5 * multiplicator:
                        number = 3 * multiplicator
                        break
                label = f"{number}{prefix}"
                if label in TIME_CONSTANTS:
                    return label
                break
        msg = f"Time constant {time_constant} s is out of range: 1 µs to 30 ks."
        raise ValueError(msg)

    @staticmethod
    def unit_to_float(unit: str) -> float:
        """Return the value of a sensitivity or time constant label, e.g. 1e-6 for '1 µV'."""
        for char, replacement in UNIT_CHARACTERS.items():
            unit = unit.replace(char, replacement)
        return float(unit)
