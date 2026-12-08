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
# * Module: LockIn
# * Instrument: LakeShore M81 CM-10

"""SweepMe! LockIn driver for the CM-10 current measure module of the LakeShore M81-SSM."""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Amperes = Annotated[float, Unit("A")]
Volts = Annotated[float, Unit("V")]
Seconds = Annotated[float, Unit("s")]
Degrees = Annotated[float, Unit("°")]
Hertz = Annotated[float, Unit("Hz")]
MeasurementMode = Literal["DC", "AC", "LIA"]
ReferenceSource = Literal["S1", "S2", "S3", "RIN"]
OutputFilterRolloff = Literal[6, 12, 18, 24]
CornerFrequency = Literal["NONE", "F10", "F30", "F100", "F300", "F1000", "F3000", "F10000"]
Rolloff = Literal[6, 12]
FilterOptimization = Literal["NOISe", "REServe"]

SWEEP_MODES: list[str] = ["None", "Sensitivity in A", "Time constant in s"]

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

# Lock-in reference sources: the source modules or the external reference input
REFERENCE_SOURCES: dict[str, str] = {"S1": "S1", "S2": "S2", "S3": "S3", "Reference In": "RIN"}

# Time constant field: a number in s, or this label to switch off the traditional low pass output filter
TIME_CONSTANT_OFF = "Traditional low pass output filter OFF"

# Rolloffs of the traditional low pass output filter in dB/oct
SLOPES: dict[str, int] = {
    "6 dB/oct (output filter)": 6,
    "12 dB/oct (output filter)": 12,
    "18 dB/oct (output filter)": 18,
    "24 dB/oct (output filter)": 24,
}

# Corner frequency options for the analog input high/low pass filters
CUTOFF_FREQUENCIES: dict[str, str] = {
    "None": "NONE",
    "10 Hz": "F10",
    "30 Hz": "F30",
    "100 Hz": "F100",
    "300 Hz": "F300",
    "1 kHz": "F1000",
    "3 kHz": "F3000",
    "10 kHz": "F10000",
}

# Rolloff options for the analog input high/low pass filters
FILTER_ROLLOFFS: dict[str, int] = {"6 dB/oct": 6, "12 dB/oct": 12}

# Analog input high pass filter: "<corner>, <rolloff>" -> (corner frequency, rolloff in dB/oct)
HIGHPASS_FILTERS: dict[str, tuple[str, int]] = {"None": ("NONE", 6)} | {
    f"{corner}, {rolloff}": (CUTOFF_FREQUENCIES[corner], FILTER_ROLLOFFS[rolloff])
    for corner in list(CUTOFF_FREQUENCIES)[1:]
    for rolloff in FILTER_ROLLOFFS
}

# Analog input low pass filter, offered from the highest corner frequency down
LOWPASS_FILTERS: dict[str, tuple[str, int]] = {"None": ("NONE", 6)} | {
    f"{corner}, {rolloff}": (CUTOFF_FREQUENCIES[corner], FILTER_ROLLOFFS[rolloff])
    for corner in reversed(list(CUTOFF_FREQUENCIES)[1:])
    for rolloff in FILTER_ROLLOFFS
}

# Analog input filter optimization; an empty string switches the analog input filter off
FILTER_OPTIMIZATIONS: dict[str, str] = {
    "None (Low and high pass input filters off)": "",
    "Lowest noise": "NOISe",
    "Highest reserve": "REServe",
}

# Digital high pass filter, which removes the DC component before the lock-in
DIGITAL_FILTERS: dict[str, bool] = {"High pass digital filter ON": True, "High pass digital filter OFF": False}

INVALID = 9.91e37
"""Reading the M81 answers while the PLL is unlocked or a value is invalid; converted to NaN."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """SweepMe! LockIn driver for the CM-10 current measure module of the LakeShore M81-SSM.

    Measures the lock-in X, Y, magnitude, phase and frequency of an AC current, and the DC component.
    """

    def __init__(self) -> None:
        """Initialize driver parameters."""
        super().__init__()

        self.shortname = "M81 CM-10"

        self.variables = ["X", "Y", "Magnitude", "Phase", "Frequency", "Lock-In DC"]
        self.units = ["A", "A", "A", "°", "Hz", "A"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

        self.port_manager = True
        self.port_types = ["COM", "GPIB", "TCPIP", "SOCKET"]

        self.port_properties = {
            "baudrate": 921600,  # fixed baud rate of the M81 USB serial interface
            "EOL": "\n",
            "timeout": 15,
            "TCPIP_EOLwrite": "\n",
            "TCPIP_EOLread": "\n",
            "SOCKET_EOLwrite": "\n",
            "SOCKET_EOLread": "\n",
        }

        # Measurement parameters set via the GUI
        self.gui_parameters: dict[str, Any] = {}
        self.slot: str = ""  # measure channel number "1", "2", or "3"
        self.port_string: str = ""
        self.sweep_mode: str = "None"
        self.range: float = 0.0  # 0.0 = autorange
        self.use_bias: bool = False
        self.bias_voltage: float = 0.0
        self.lia_ref: str = "RIN"
        self.lia_lowpass: bool = False
        self.lia_harm: int = 1
        self.lia_tc: float = 0.1
        self.wait_time_factor: float | None = None  # wait time in time constants; None relies on the settling flag
        self.wait_time: float = 0.0
        self.lia_rolloff: int = 6
        self.lia_avg_ref_cycles: int = 0
        self.lia_ref_phase_shift: float | None = None  # None = automatic phase adjustment
        self.filter_on: bool = False
        self.filter_optimization: str = "NOISe"
        self.lowpass_corner: str = "NONE"
        self.lowpass_rolloff: int = 6
        self.highpass_corner: str = "NONE"
        self.highpass_rolloff: int = 6
        self.high_digital_filter: bool = True
        self.freq_range_threshold: float = 0.1
        self.darkmode: bool = False

        # Result parameters
        self.x_lia: float = 0.0
        self.y_lia: float = 0.0
        self.r_lia: float = 0.0
        self.th_lia: float = 0.0
        self.freq_lia: float = 0.0
        self.dc: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002 - fixed fields
        """Return a dictionary of GUI fields and defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "Channel": ["M1", "M2", "M3"],  # physical measure channels of the M81
            "Source": list(REFERENCE_SOURCES),
            "Sensitivity": list(CURRENT_RANGES),
            "TimeConstant": [TIME_CONSTANT_OFF, "0.0 (edit)"],
            "WaitTimeConstants": "Auto",
            "Slope": list(SLOPES),
            "Reserve": list(FILTER_OPTIMIZATIONS),
            "Averaging reference cycles": 0,
            "HighPassFilter": list(HIGHPASS_FILTERS),
            "LowPassFilter": list(LOWPASS_FILTERS),
            "Filter1": list(DIGITAL_FILTERS),
            "BiasVoltage": "",
            "Lock-In harmonic": 1,
            "Reference phase shift in degrees": ["Auto", "0.0 (edit)"],
            "Frequency range threshold factor of -3 dB": 0.1,
            "": None,  # empty line
            "Turn off LED": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and checks the values."""
        self.gui_parameters = parameters

        channel = str(parameters.get("Channel", ""))
        if channel.strip().lower() in ("m1", "m2", "m3"):
            self.slot = channel.strip()[1]  # e.g. "1" for "M1"
        else:
            self.slot = ""

        self.port_string = parameters.get("Port", "")
        self.sweep_mode = parameters.get("SweepMode", "None")

        self.shortname = f"CM-10 @ M{self.slot}"

    # --- semantic standard functions called by SweepMe! during a measurement ---

    def initialize(self) -> None:
        """Check channel selection and connected module, then load the module defaults."""
        if not self.slot:
            msg = "Please give a correct channel number (M1, M2 or M3)."
            raise ValueError(msg)
        self.check_device()
        self.preset()  # reset module to power-on defaults; configure() sets every setting the driver offers

    def configure(self) -> None:
        """Convert and check the GUI values, then write them to the instrument."""
        parameters = self.gui_parameters
        if self.sweep_mode not in SWEEP_MODES:
            msg = f"SweepMode '{self.sweep_mode}' is not supported. Choose one of {SWEEP_MODES}."
            raise ValueError(msg)
        self.range = lookup(CURRENT_RANGES, "Sensitivity", parameters.get("Sensitivity", "Auto"))
        self.convert_output_filter_parameters(parameters)
        self.convert_lockin_parameters(parameters)
        self.convert_input_parameters(parameters)
        self.darkmode = bool(parameters.get("Turn off LED", False))

        self.set_mode("LIA")
        if self.sweep_mode != "Sensitivity in A":
            self.set_range(self.range)
        if self.sweep_mode != "Time constant in s":
            self.apply_time_constant()

        # Lock-in settings
        self.set_reference_source(self.lia_ref)
        self.set_harmonic(self.lia_harm)
        if self.lia_avg_ref_cycles == 0:
            self.set_psd_averaging(False)
        else:
            self.set_psd_averaging(True)
            self.set_reference_cycles(self.lia_avg_ref_cycles)
        if self.lia_ref_phase_shift is None:
            self.auto_phase()
        else:
            self.set_phase_shift(self.lia_ref_phase_shift)

        # Analog input filters and further settings
        self.set_analog_filter(self.filter_on)
        if self.filter_on:
            self.set_filter_optimization(self.filter_optimization)
            self.set_lowpass_filter(self.lowpass_corner, self.lowpass_rolloff)
            self.set_highpass_filter(self.highpass_corner, self.highpass_rolloff)
        self.set_dark_mode(self.darkmode)
        self.set_digital_highpass_filter(self.high_digital_filter)
        self.set_frequency_range_threshold(self.freq_range_threshold)

        # Bias voltage must be set after the filter settings or a warning appears on the touch panel.
        self.set_bias(self.use_bias)
        if self.use_bias:
            self.set_bias_voltage(self.bias_voltage)

    def apply(self) -> None:
        """Apply a swept sensitivity (range label or number in A) or time constant (number in s or an 'OFF' label)."""
        if self.sweep_mode == "Sensitivity in A":
            sweep_value = self.value
            try:
                if isinstance(sweep_value, str) and sweep_value in CURRENT_RANGES:
                    self.range = CURRENT_RANGES[sweep_value]
                else:
                    self.range = float(sweep_value)
            except (ValueError, TypeError) as e:
                msg = f"Cannot parse sensitivity sweep value: {sweep_value}"
                raise ValueError(msg) from e
            self.set_range(self.range)
        elif self.sweep_mode == "Time constant in s":
            sweep_value = self.value
            if isinstance(sweep_value, str) and "off" in sweep_value.lower():
                # e.g. "Traditional low pass output filter OFF"
                self.lia_lowpass = False
            else:
                try:
                    self.lia_tc = float(sweep_value)
                except (ValueError, TypeError) as e:
                    msg = f"Cannot parse time constant sweep value: {sweep_value}"
                    raise ValueError(msg) from e
                self.lia_lowpass = True
            self.apply_time_constant()

    # check_driver: ignore DC014 - the FETCh query is split over measure and read_result, so that other instruments
    # measure while the lock-in settles; fetch_lockin_values sends it in one call
    def measure(self) -> None:
        """Request the latest lock-in values, then wait the additional wait time."""
        self.port.write(
            f"FETCh:MULTiple? "
            f"MX,{self.slot},"
            f"MY,{self.slot},"
            f"MR,{self.slot},"
            f"MTHeta,{self.slot},"
            f"MRFRequency,{self.slot},"
            f"MSETtling,{self.slot}",
        )
        if self.wait_time:
            start_time = time.time()
            while not self.is_run_stopped() and time.time() - start_time < self.wait_time:
                time.sleep(min(0.1, self.wait_time))

    def read_result(self) -> None:
        """Read the lock-in values, requesting them again until the settling flag is cleared, then the DC value."""
        t_start = time.time()
        while True:
            if time.time() - t_start > (self.port_properties.get("timeout", 0) + self.wait_time):
                msg = f"Lock-in did not settle within timeout of {self.port_properties.get('timeout')} seconds."
                raise RuntimeError(msg)
            response = self.port.read().split(",")
            if len(response) == 6:  # noqa: PLR2004 - skips answers of both queries that got mixed up
                if not bool(int(response[5])):  # settling flag cleared: the result is settled
                    # DC is fetched separately, because FETCh:MULTiple does not support it
                    self.dc = self.fetch_dc_current()
                    break
                # Result not settled, measure again
                time.sleep(0.05)
                self.measure()
        self.x_lia = self.convert_measurement(response[0])  # X
        self.y_lia = self.convert_measurement(response[1])  # Y
        self.r_lia = self.convert_measurement(response[2])  # Magnitude
        self.th_lia = self.convert_measurement(response[3])  # Phase
        self.freq_lia = self.convert_measurement(response[4])  # Frequency

    def call(self) -> list[float]:
        """Return the measurement results in the order of self.variables."""
        return [self.x_lia, self.y_lia, self.r_lia, self.th_lia, self.freq_lia, self.dc]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # The commands act on the measure channel selected in the GUI field 'Channel'.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the M81 (*IDN?)."""
        return self.port.query("*IDN?")

    @command(returns=("module_model",), reads="state")
    def get_module_model(self) -> str:
        """Return the model of the module connected to the selected measure channel."""
        return self.port.query(f"SENSe{self.slot}:MODel?")

    @command
    def preset(self) -> None:
        """Reset all settings of the module to their power-on defaults."""
        self.port.write(f"SENSe{self.slot}:PRESet")

    @command
    def set_mode(self, measurement_mode: MeasurementMode) -> None:
        """Set the measurement mode of the module (DC, AC or LIA for lock-in); this driver measures in LIA."""
        self.port.write(f"SENSe{self.slot}:MODE {measurement_mode}")

    @command
    def set_range(self, current_range: Annotated[Amperes, Range(0.0, 100e-3)]) -> None:
        """Set the current range in A (100 mA down to 1 nA in decades), or switch on autorange with 0."""
        if current_range:
            if self.filter_on and self.filter_optimization == "REServe" and current_range == CURRENT_RANGES["100 mA"]:
                # The CM-10 does not support this combination and would quietly reduce the range.
                msg = "100 mA range cannot be used with filter optimization 'highest reserve'."
                raise ValueError(msg)
            self.port.write(f"SENSe{self.slot}:CURRent:RANGe:AUTO 0")
            self.port.write(f"SENSe{self.slot}:CURRent:RANGe {current_range}")
        else:
            self.port.write(f"SENSe{self.slot}:CURRent:RANGe:AUTO 1")

    @command
    def set_output_filter(self, output_filter: bool) -> None:
        """Switch the traditional low pass output filter of the lock-in on or off."""
        self.port.write(f"SENSe{self.slot}:LIA:LPASs {'1' if output_filter else '0'}")

    @command
    def set_time_constant(self, time_constant: Annotated[Seconds, Range(0.0001, 10000.0)]) -> None:
        """Set the time constant in s of the traditional low pass output filter (0.0001 to 10000)."""
        self.port.write(f"SENSe{self.slot}:LIA:TIMEconstant {time_constant}")

    @command
    def set_output_filter_rolloff(self, output_filter_rolloff: OutputFilterRolloff) -> None:
        """Set the rolloff in dB/oct of the traditional low pass output filter."""
        self.port.write(f"SENSe{self.slot}:LIA:ROLLoff R{output_filter_rolloff}")

    @command
    def set_reference_source(self, reference_source: ReferenceSource) -> None:
        """Set the lock-in reference: a source module (S1, S2, S3) or the external reference input (RIN)."""
        self.port.write(f"SENSe{self.slot}:LIA:RSOurce {reference_source}")

    @command
    def set_harmonic(self, harmonic: Annotated[int, Range(1, None)]) -> None:
        """Set the harmonic of the reference frequency the lock-in detects."""
        self.port.write(f"SENSe{self.slot}:LIA:DHARmonic {harmonic}")

    @command
    def set_psd_averaging(self, psd_averaging: bool) -> None:
        """Switch the averaging filter of the PSD output over a number of reference cycles on or off."""
        self.port.write(f"SENSe{self.slot}:LIA:AVERage {'1' if psd_averaging else '0'}")

    @command
    def set_reference_cycles(self, reference_cycles: Annotated[int, Range(1, 1000000)]) -> None:
        """Set the number of reference cycles the PSD averaging filter averages over."""
        self.port.write(f"SENSe{self.slot}:LIA:REFerence:CYCLes {reference_cycles}")

    @command
    def auto_phase(self) -> None:
        """Adjust the reference phase shift once, so that the current signal lies in X."""
        self.port.write(f"SENSe{self.slot}:LIA:DPHase:AUTO")

    @command
    def set_phase_shift(self, phase_shift: Annotated[Degrees, Range(-360.0, 360.0)]) -> None:
        """Set the phase shift in ° of the lock-in reference."""
        self.port.write(f"SENSe{self.slot}:LIA:DPHase {phase_shift}")

    @command
    def set_analog_filter(self, analog_filter: bool) -> None:
        """Switch the analog input filter (hardware high and low pass) on or off."""
        self.port.write(f"SENSe{self.slot}:FILTer:STATe {1 if analog_filter else 0}")
        self.filter_on = analog_filter

    @command
    def set_filter_optimization(self, filter_optimization: FilterOptimization) -> None:
        """Optimize the analog input filter for the lowest noise (NOISe) or the highest reserve (REServe)."""
        self.port.write(f"SENSe{self.slot}:FILTer:OPTimization {filter_optimization}")
        self.filter_optimization = filter_optimization

    @command
    def set_lowpass_filter(self, lowpass_corner: CornerFrequency, lowpass_rolloff: Rolloff) -> None:
        """Set the corner frequency and the rolloff in dB/oct of the analog low pass filter."""
        self.port.write(f"SENSe{self.slot}:FILTer:LPASs:FREQuency {lowpass_corner}")
        self.port.write(f"SENSe{self.slot}:FILTer:LPASs:ATTenuation R{lowpass_rolloff}")

    @command
    def set_highpass_filter(self, highpass_corner: CornerFrequency, highpass_rolloff: Rolloff) -> None:
        """Set the corner frequency and the rolloff in dB/oct of the analog high pass filter."""
        self.port.write(f"SENSe{self.slot}:FILTer:HPASs:FREQuency {highpass_corner}")
        self.port.write(f"SENSe{self.slot}:FILTer:HPASs:ATTenuation R{highpass_rolloff}")

    @command
    def set_dark_mode(self, dark_mode: bool) -> None:
        """Switch the LEDs of the module off (True) or on (False)."""
        self.port.write(f"SENSe{self.slot}:DMODe {'1' if dark_mode else '0'}")

    @command
    def set_digital_highpass_filter(self, digital_highpass_filter: bool) -> None:
        """Switch the digital high pass filter on or off; the Lock-In DC value needs it on."""
        self.port.write(f"SENSe{self.slot}:DIGital:FILTer:HPASs {'1' if digital_highpass_filter else '0'}")

    @command
    def set_frequency_range_threshold(self, frequency_range_threshold: Annotated[float, Range(0.0, 3.0)]) -> None:
        """Set the frequency range threshold as a factor of the -3 dB bandwidth of the range (0.0 to 3.0)."""
        self.port.write(f"SENSe{self.slot}:FRTHreshold {frequency_range_threshold}")

    @command
    def set_bias(self, bias: bool) -> None:
        """Switch the voltage bias of the current input on or off."""
        self.port.write(f"SENSe{self.slot}:BIAS:STATe {'1' if bias else '0'}")

    @command
    def set_bias_voltage(self, bias_voltage: Volts) -> None:
        """Set the bias voltage in V; a voltage other than 0 is refused with filter optimization 'Lowest noise'."""
        if bias_voltage == 0:
            self.port.write(f"SENSe{self.slot}:BIAS:VOLTage 0")
        else:
            if self.filter_on and self.filter_optimization == "NOISe":
                msg = "Bias voltage > 0 cannot be used with 'Lowest noise' filter optimization."
                raise ValueError(msg)
            self.port.write(f"SENSe{self.slot}:BIAS:VOLTage {bias_voltage}")

    @command(returns=("x", "y", "magnitude", "phase", "frequency", "settling"), reads="last")
    def fetch_lockin_values(self) -> tuple[Amperes, Amperes, Amperes, Degrees, Hertz, bool]:
        """Return the latest (X, Y, magnitude in A, phase in °, frequency in Hz, settling) of the lock-in."""
        response = self.port.query(
            f"FETCh:MULTiple? "
            f"MX,{self.slot},"
            f"MY,{self.slot},"
            f"MR,{self.slot},"
            f"MTHeta,{self.slot},"
            f"MRFRequency,{self.slot},"
            f"MSETtling,{self.slot}",
        ).split(",")
        if len(response) != 6:  # noqa: PLR2004 - the six requested values
            msg = f"Unexpected response: expected 6 values, received '{','.join(response)}'."
            raise ValueError(msg)
        return (
            self.convert_measurement(response[0]),
            self.convert_measurement(response[1]),
            self.convert_measurement(response[2]),
            self.convert_measurement(response[3]),
            self.convert_measurement(response[4]),
            bool(int(response[5])),
        )

    @command(returns=("dc_current",), reads="last")
    def fetch_dc_current(self) -> Amperes:
        """Return the latest DC current in A of the lock-in (needs the digital high pass filter on); NaN if invalid."""
        response = self.port.query(f"FETCh:SENSe{self.slot}:LIA:DC?").split(",")
        if len(response) != 1:  # an answer of another query got mixed in
            return float("nan")
        return self.convert_measurement(response[0])

    # --- helpers ---

    def convert_output_filter_parameters(self, parameters: dict[str, Any]) -> None:
        """Convert and check the time constant, slope and wait time of the traditional low pass output filter."""
        # A time constant in s switches the output filter on, the 'OFF' label switches it off
        raw_time_constant = parameters.get("TimeConstant", TIME_CONSTANT_OFF)
        if isinstance(raw_time_constant, str) and "off" in raw_time_constant.lower():
            self.lia_lowpass = False
        else:
            try:
                if isinstance(raw_time_constant, str):
                    self.lia_tc = float(raw_time_constant.split(" ")[0])
                else:
                    self.lia_tc = float(raw_time_constant)
            except (ValueError, TypeError) as e:
                msg = f"TimeConstant must be a number in s or '{TIME_CONSTANT_OFF}', not '{raw_time_constant}'."
                raise ValueError(msg) from e
            self.lia_lowpass = True
        self.lia_rolloff = lookup(SLOPES, "Slope", parameters.get("Slope", "6 dB/oct (output filter)"))

        # Additional wait time per measurement point in units of the time constant
        raw_wait = str(parameters.get("WaitTimeConstants", "Auto")).strip()
        if raw_wait.lower() == "auto":
            self.wait_time_factor = None  # rely on the instrument's settling flag, no additional wait
        else:
            try:
                self.wait_time_factor = float(raw_wait)
            except ValueError as e:
                msg = f"'WaitTimeConstants' must be 'Auto' or a number, not '{raw_wait}'."
                raise ValueError(msg) from e

    def convert_lockin_parameters(self, parameters: dict[str, Any]) -> None:
        """Convert and check the reference source, harmonic, PSD averaging and phase shift of the lock-in."""
        self.lia_ref = lookup(REFERENCE_SOURCES, "Source", parameters.get("Source", "Reference In"))
        try:
            self.lia_harm = int(parameters.get("Lock-In harmonic", 1))
        except (ValueError, TypeError) as e:
            msg = "Please enter a valid positive integer value for the reference harmonic."
            raise ValueError(msg) from e
        try:
            self.lia_avg_ref_cycles = int(parameters.get("Averaging reference cycles", 0))
        except (ValueError, TypeError) as e:
            msg = "Please enter an integer number of averaging reference cycles. '0' disables the PSD output filter."
            raise ValueError(msg) from e
        if self.lia_avg_ref_cycles < 0:
            msg = (
                f"Averaging reference cycles must be 0 (PSD output filter off) or 1 to 1,000,000, "
                f"not {self.lia_avg_ref_cycles}."
            )
            raise ValueError(msg)

        raw_phase_shift = parameters.get("Reference phase shift in degrees", "Auto")
        if raw_phase_shift == "Auto":
            self.lia_ref_phase_shift = None
        else:
            try:
                self.lia_ref_phase_shift = float(raw_phase_shift)
            except (ValueError, TypeError) as e:
                msg = 'Reference phase shift must be a float between -360 and +360 degrees or "Auto".'
                raise ValueError(msg) from e

    def convert_input_parameters(self, parameters: dict[str, Any]) -> None:
        """Convert and check the analog and digital input filters, the frequency range threshold and the bias."""
        self.filter_optimization = lookup(
            FILTER_OPTIMIZATIONS,
            "Reserve",
            parameters.get("Reserve", "None (Low and high pass input filters off)"),
        )
        self.filter_on = bool(self.filter_optimization)
        if self.filter_on:
            self.lowpass_corner, self.lowpass_rolloff = lookup(
                LOWPASS_FILTERS,
                "LowPassFilter",
                parameters.get("LowPassFilter", "None"),
            )
            self.highpass_corner, self.highpass_rolloff = lookup(
                HIGHPASS_FILTERS,
                "HighPassFilter",
                parameters.get("HighPassFilter", "None"),
            )
        self.high_digital_filter = lookup(
            DIGITAL_FILTERS,
            "Filter1",
            parameters.get("Filter1", "High pass digital filter ON"),
        )

        raw_threshold = parameters.get("Frequency range threshold factor of -3 dB", 0.1)
        try:
            self.freq_range_threshold = float(raw_threshold)
        except (ValueError, TypeError) as e:
            msg = f"Please enter a number for the frequency range threshold, not '{raw_threshold}'."
            raise ValueError(msg) from e

        # An empty bias voltage field means no voltage bias
        raw_bias = parameters.get("BiasVoltage", "")
        self.use_bias = bool(raw_bias)
        if self.use_bias:
            try:
                self.bias_voltage = float(raw_bias)
            except (ValueError, TypeError) as e:
                msg = "Provide float value for the bias voltage or leave empty for no voltage bias."
                raise ValueError(msg) from e

    def apply_time_constant(self) -> None:
        """Write the traditional low pass output filter and update the additional wait time per point."""
        self.wait_time = 0.0 if self.wait_time_factor is None else self.wait_time_factor * self.lia_tc
        self.set_output_filter(self.lia_lowpass)
        if self.lia_lowpass:
            self.set_time_constant(self.lia_tc)
            self.set_output_filter_rolloff(self.lia_rolloff)

    # check_driver: ignore DC004 - a check of initialize(), not a command
    def check_device(self) -> None:
        """Verify that the module connected to the selected channel is a CM-10."""
        model = self.get_module_model()
        if "CM-10" not in model:
            msg = f"Device connected on channel M{self.slot} does not match this driver. Found: '{model}'"
            raise ValueError(msg)

    @staticmethod
    def convert_measurement(value_string: str) -> float:
        """Convert an M81 reading to float; 9.91e37 (PLL unlocked or invalid) becomes NaN.

        The overload value 9.90e37 is passed on unchanged, so that an overload still shows up in the plot.
        """
        try:
            value = float(value_string)
        except (ValueError, TypeError):
            return float("nan")
        if value == INVALID:
            return float("nan")
        return value
