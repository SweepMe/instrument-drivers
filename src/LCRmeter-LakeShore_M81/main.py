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
# * Module: LCRmeter
# * Instrument: LakeShore M81

"""SweepMe! LCRmeter driver for the VS-10 source and CM-10 measure modules of the LakeShore M81-SSM."""

from __future__ import annotations

import math
import time
from typing import Annotated, Any, Literal

from pysweepme.commands import Label, Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Hertz = Annotated[float, Unit("Hz")]
Seconds = Annotated[float, Unit("s")]
Nplc = Annotated[float, Label("Averaging time in NPLC"), Range(0.01, 600.0)]
ReferenceCycles = Annotated[int, Range(1, 1000000)]
WaveformShape = Literal["DC", "SINusoid", "TRIangle", "SQUAre"]
MeasurementMode = Literal["DC", "AC", "LIA"]
ReferenceSource = Literal["S1", "S2", "S3", "RIN"]

# Source and measure module pairs: S# is the VS-10 source slot, M# the CM-10 measure slot
CHANNELS: list[str] = [
    "S1 + M1",
    "S1 + M2",
    "S1 + M3",
    "S2 + M1",
    "S2 + M2",
    "S2 + M3",
    "S3 + M1",
    "S3 + M2",
    "S3 + M3",
]

# SweepMode and StepMode options -> the quantity set in apply(); "" for no sweep
SWEEP_QUANTITIES: dict[str, str] = {
    "None": "",
    "Frequency in Hz": "frequency",
    "Voltage bias in V": "bias",
    "AC Voltage level in V": "amplitude",
}

# Integration options -> averaging time of the CM-10 in NPLC
INTEGRATION_NPLCS: dict[str, float] = {
    "Fast (0.1 NPLC)": 0.1,
    "Medium (1.0 NPLC)": 1.0,
    "Slow (10.0 NPLC)": 10.0,
}

# Current ranges of the CM-10 in A; 0.0 stands for autorange
CURRENT_RANGES: dict[str, float] = {
    "Auto": 0.0,
    "100 mA": 100e-3,
    "10 mA": 10e-3,
    "1 mA": 1e-3,
    "100 µA": 100e-6,
    "10 µA": 10e-6,
    "1 µA": 1e-6,
    "100 nA": 100e-9,
    "10 nA": 10e-9,
    "1 nA": 1e-9,
}


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def to_number(key: str, text: Any, kind: type = float) -> Any:  # noqa: ANN401 - a float or an int
    """Convert a GUI value to a number of the given kind, or raise a ValueError naming the field."""
    try:
        return kind(text)
    except (ValueError, TypeError) as e:
        msg = f"{key} must be a number, not '{text}'."
        raise ValueError(msg) from e


class Device(EmptyDevice):
    """SweepMe! LCRmeter driver for the VS-10 source and CM-10 measure modules of the LakeShore M81-SSM.

    The VS-10 applies a sine voltage, the CM-10 measures the current with its lock-in amplifier, and the driver returns
    the complex impedance Z = V / (X + jY). The LCRmeter module derives all other quantities from it.
    """

    def __init__(self) -> None:
        """Initialize driver parameters."""
        super().__init__()

        self.shortname = "LCR @ S + M"

        self.variables = ["R", "X", "Frequency", "Voltage bias"]
        self.units = ["Ohm", "Ohm", "Hz", "V"]
        self.plottype = [True] * 4
        self.savetype = [True] * 4

        self.port_manager = True
        self.port_types = ["COM", "GPIB", "TCPIP", "SOCKET"]

        self.port_properties = {
            "baudrate": 921600,
            "EOL": "\n",
            "timeout": 15,
            "TCPIP_EOLwrite": "\n",
            "TCPIP_EOLread": "\n",
            "SOCKET_EOLwrite": "\n",
            "SOCKET_EOLread": "\n",
        }

        # Measurement parameters set via the GUI
        self.gui_parameters: dict[str, Any] = {}
        self.channel: str = ""  # full channel string, e.g. "S1 + M2"
        self.src_slot: str = ""  # VS-10 source slot
        self.meas_slot: str = ""  # CM-10 measure slot
        self.sweep_quantity: str = ""  # quantity set by the sweep value, "" for none
        self.step_quantity: str = ""  # quantity set by the step value, "" for none

        self.amplitude: float = 0.02  # sine amplitude (RMS) in V
        self.frequency: float = 1000.0
        self.offset: float = 0.0
        self.measure_range: float = 0.0  # in A, 0.0 = autorange
        self.nplc: float = 0.1
        self.number_of_cycles: int = 1  # lock-in reference cycles to average

        # Result parameters
        self.x: float = float("nan")
        self.y: float = float("nan")
        self.freq_read: float = float("nan")
        self.impedance: complex = complex(float("nan"), float("nan"))

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002 - fixed fields
        """Return a dictionary with keys and values to generate GUI elements in the SweepMe! GUI."""
        return {
            "Channel": CHANNELS,
            "SweepMode": list(SWEEP_QUANTITIES),
            "StepMode": list(SWEEP_QUANTITIES),
            "ValueTypeRMS": ["Voltage RMS in V"],
            "ValueTypeBias": ["Voltage bias in V"],
            "ValueRMS": 0.02,
            "ValueBias": 0.0,
            "Frequency": 1000.0,
            "Integration": list(INTEGRATION_NPLCS),
            "Range": list(CURRENT_RANGES),
            "Trigger": ["Internal Sync"],
            "Average": list(range(1, 33)),  # maximum of 32 cycles
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and the slots; configure() converts and checks the values."""
        self.gui_parameters = parameters

        self.channel = str(parameters.get("Channel", ""))
        # Extract source and measure slot numbers, e.g. "1" and "2" from "S1 + M2"
        parts = [p.strip() for p in self.channel.split("+")]
        if len(parts) == 2 and parts[0].startswith("S") and parts[1].startswith("M"):  # noqa: PLR2004 - S# and M#
            self.src_slot = parts[0][1]
            self.meas_slot = parts[1][1]
        else:
            self.src_slot = ""
            self.meas_slot = ""

        self.shortname = f"LCR @ S{self.src_slot} + M{self.meas_slot}"

    # --- semantic standard functions called by SweepMe! during a measurement ---

    def initialize(self) -> None:
        """Check channel selection and connected modules, then load the module defaults."""
        self.check_device()
        self.preset_source()
        self.preset()

    def configure(self) -> None:
        """Convert and check the GUI values, then write them to the instrument."""
        parameters = self.gui_parameters
        self.sweep_quantity = lookup(SWEEP_QUANTITIES, "SweepMode", parameters.get("SweepMode", "None"))
        self.step_quantity = lookup(SWEEP_QUANTITIES, "StepMode", parameters.get("StepMode", "None"))
        self.amplitude = to_number("ValueRMS", parameters.get("ValueRMS", 0.02))
        self.offset = to_number("ValueBias", parameters.get("ValueBias", 0.0))
        self.frequency = to_number("Frequency", parameters.get("Frequency", 1000.0))
        self.nplc = lookup(INTEGRATION_NPLCS, "Integration", parameters.get("Integration", "Fast (0.1 NPLC)"))
        self.measure_range = lookup(CURRENT_RANGES, "Range", parameters.get("Range", "Auto"))
        self.number_of_cycles = to_number("Average", parameters.get("Average", 1), int)
        swept = (self.sweep_quantity, self.step_quantity)

        # --- VS-10: sine excitation ---
        self.set_waveform_shape("SINusoid")  # the LCRmeter always uses a sine
        # A swept quantity starts from a safe 0; the sweep value is set in apply()
        self.set_amplitude(0.0 if "amplitude" in swept else self.amplitude)
        self.set_offset(0.0 if "bias" in swept else self.offset)
        if "frequency" not in swept:
            self.set_frequency(self.frequency)

        # --- CM-10: lock-in configuration ---
        self.set_mode("LIA")  # the LCRmeter always uses the lock-in
        self.set_reference_source(f"S{self.src_slot}")  # the source module is always the reference
        self.auto_phase()
        self.set_nplc(self.nplc)
        self.set_range(self.measure_range)
        self.set_average(self.number_of_cycles)

        time.sleep(1)  # wait to stabilize

    def poweron(self) -> None:
        """Switch the source output on."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the source output off."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the sweep and step values."""
        if self.sweep_quantity:
            self.handle_set_value(self.sweep_quantity, float(self.value))

        if self.step_quantity:
            self.handle_set_value(self.step_quantity, float(self.stepvalue))

    def adapt(self) -> None:
        """Wait for the lock-in to settle to 0.1 % (same as auto-settle in the LockIn module)."""
        time.sleep(self.get_settling_time())

    def measure(self) -> None:
        """Nothing to trigger: the lock-in runs continuously."""

    def read_result(self) -> None:
        """Fetch X, Y and the reference frequency, and compute the complex impedance."""
        self.x, self.y = self.fetch_xy()
        self.freq_read = self.fetch_frequency()
        self.impedance = self.calculate_impedance(voltage=self.amplitude, x=self.x, y=self.y)

    def call(self) -> list[float]:
        """Return R, X, the frequency and the voltage bias, or NaN for all if the impedance is invalid."""
        if math.isnan(self.impedance.real):
            return [float("nan")] * 4

        return [
            self.impedance.real,
            self.impedance.imag,
            self.freq_read,
            self.offset,
        ]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # The commands act on the modules selected in the GUI field 'Channel': commands with 'source' in their name and
    # the excitation commands (amplitude, offset, frequency, shape, output) on the VS-10 source module S#, all others
    # on the CM-10 measure module M#.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the M81 (*IDN?)."""
        return self.port.query("*IDN?")

    @command(returns=("source_module_model",), reads="state")
    def get_source_module_model(self) -> str:
        """Return the model of the module connected to the selected source channel."""
        return self.port.query(f"SOURce{self.src_slot}:MODel?")

    @command(returns=("module_model",), reads="state")
    def get_module_model(self) -> str:
        """Return the model of the module connected to the selected measure channel."""
        return self.port.query(f"SENSe{self.meas_slot}:MODel?")

    @command
    def preset_source(self) -> None:
        """Reset all settings of the source module to their power-on defaults."""
        self.port.write(f"SOURce{self.src_slot}:PRESet")

    @command
    def preset(self) -> None:
        """Reset all settings of the measure module to their power-on defaults."""
        self.port.write(f"SENSe{self.meas_slot}:PRESet")

    @command
    def set_waveform_shape(self, waveform_shape: WaveformShape) -> None:
        """Set the waveform shape of the source module."""
        self.port.write(f"SOURce{self.src_slot}:FUNCtion:SHAPe {waveform_shape}")

    @command
    def set_amplitude(self, amplitude: Volts) -> None:
        """Set the RMS amplitude in V of the source voltage."""
        self.port.write(f"SOURce{self.src_slot}:VOLTage:LEVel:AMPLitude:RMS {amplitude}")

    @command
    def set_offset(self, offset: Volts) -> None:
        """Set the DC offset (voltage bias) in V of the source voltage."""
        self.port.write(f"SOURce{self.src_slot}:VOLTage:LEVel:OFFSet {offset}")

    @command
    def set_frequency(self, frequency: Annotated[Hertz, Range(0.0001, 100000.0)]) -> None:
        """Set the frequency in Hz of the source voltage (0.1 mHz to 100 kHz for sine waves)."""
        self.port.write(f"SOURce{self.src_slot}:FREQuency:FIXed {frequency}")

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output of the source module on (True) or off (False)."""
        self.port.write(f"SOURce{self.src_slot}:STATe {1 if output else 0}")

    @command
    def set_mode(self, measurement_mode: MeasurementMode) -> None:
        """Set the measurement mode of the measure module (DC, AC or LIA for the lock-in)."""
        self.port.write(f"SENSe{self.meas_slot}:MODE {measurement_mode}")

    @command
    def set_reference_source(self, reference_source: ReferenceSource) -> None:
        """Set the lock-in reference source: a source module (S1 to S3) or the reference input (RIN)."""
        self.port.write(f"SENSe{self.meas_slot}:LIA:RSOurce {reference_source}")

    @command
    def auto_phase(self) -> None:
        """Adjust the lock-in reference phase shift once so that the current signal is in phase."""
        self.port.write(f"SENSe{self.meas_slot}:LIA:DPHase:AUTO")

    @command
    def set_nplc(self, nplc: Nplc) -> None:
        """Set the averaging time in number of power line cycles (0.01 to 600)."""
        self.port.write(f"SENSe{self.meas_slot}:NPLCycles {nplc}")

    @command
    def set_range(self, current_range: Amperes) -> None:
        """Set the current range in A, or switch on autorange with 0."""
        if current_range == 0:
            self.port.write(f"SENSe{self.meas_slot}:CURRent:RANGe:AUTO 1")
        else:
            self.port.write(f"SENSe{self.meas_slot}:CURRent:RANGe {current_range}")

    @command
    def set_average(self, reference_cycles: ReferenceCycles) -> None:
        """Set the number of lock-in reference cycles to average (1 to 1,000,000)."""
        self.port.write(f"SENSe{self.meas_slot}:LIA:REFerence:CYCLes {reference_cycles}")

    @command(returns=("settling_time",), reads="state")
    def get_settling_time(self) -> Seconds:
        """Return the time in s the lock-in needs to settle to 0.1 % with the present settings."""
        return float(self.port.query(f"SENSe{self.meas_slot}:LIA:STIMe?"))

    @command(returns=("x", "y"), reads="last")
    def fetch_xy(self) -> tuple[Amperes, Amperes]:
        """Return the latest in-phase (X) and quadrature (Y) lock-in current in A."""
        response = self.port.query(f"FETCh:MULTiple? MX,{self.meas_slot},MY,{self.meas_slot}").split(",")
        return float(response[0]), float(response[1])

    @command(returns=("frequency",), reads="last")
    def fetch_frequency(self) -> Hertz:
        """Return the latest lock-in reference frequency in Hz."""
        return float(self.port.query(f"FETCh:SENSe{self.meas_slot}:LIA:FREQuency?"))

    # --- helpers ---

    # check_driver: ignore DC004 - a helper of apply(), not a command
    def handle_set_value(self, quantity: str, sweep_value: float) -> None:
        """Set the swept quantity ("frequency", "bias" or "amplitude") to the sweep value."""
        if quantity == "bias":
            self.offset = sweep_value
            self.set_offset(sweep_value)

        elif quantity == "amplitude":
            self.amplitude = sweep_value
            self.set_amplitude(sweep_value)

        elif quantity == "frequency":
            self.frequency = sweep_value
            self.set_frequency(sweep_value)

    # check_driver: ignore DC004 - a check of initialize(), not a command
    def check_device(self) -> None:
        """Verify that the channel is valid and that a VS-10 and a CM-10 are connected to the selected slots."""
        if not self.src_slot or not self.meas_slot:
            msg = f"Invalid channel format: '{self.channel}'. Expected format 'S# + M#'."
            raise ValueError(msg)
        model_s = self.get_source_module_model()
        model_m = self.get_module_model()
        if "VS-10" not in model_s:
            msg = f"Source module on channel S{self.src_slot} is not a VS-10. Found: '{model_s}'"
            raise ValueError(msg)
        if "CM-10" not in model_m:
            msg = f"Measure module on channel M{self.meas_slot} is not a CM-10. Found: '{model_m}'"
            raise ValueError(msg)

    @staticmethod
    def calculate_impedance(voltage: float, x: float, y: float) -> complex:
        """Calculate the complex impedance Z = V / (X + jY).

        This function intentionally does NOT apply any equivalent circuit model. Post-processing (R, C, L extraction)
        is done in the SweepMe! LCRmeter module.
        """
        current = complex(x, y)

        if abs(current) == 0:
            return complex(float("nan"), float("nan"))

        return voltage / current
