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
# * Instrument: LakeShore M81 CM-10

"""SweepMe! Logger driver for the CM-10 current measure module of the LakeShore M81-SSM."""

from __future__ import annotations

import math
from typing import Annotated, Any, Literal

from pysweepme.commands import Label, Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Amperes = Annotated[float, Unit("A")]
Volts = Annotated[float, Unit("V")]
Nplc = Annotated[float, Label("Averaging time in NPLC"), Range(0.01, 600.0)]
MeasurementMode = Literal["DC", "AC"]
CornerFrequency = Literal["NONE", "F10", "F30", "F100", "F300", "F1000", "F3000", "F10000"]
Rolloff = Literal[6, 12]
FilterOptimization = Literal["NOISe", "REServe"]

# Measurement modes of the Logger -> the reading of READ:SENSe#:<reading>?
# (Lock-in mode is available through the LockIn driver of the M81 CM-10.)
MODES: dict[str, str] = {
    "DC": "DC",
    "AC": "RMS",
}

# Current range limits of the CM-10 in A; 0 means autorange
RANGE_LIMITS: dict[str, float] = {
    "Auto": 0,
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

# Corner frequency options of the analog high and low pass filters
CORNER_FREQUENCIES: dict[str, str] = {
    "None": "NONE",
    "10 Hz": "F10",
    "30 Hz": "F30",
    "100 Hz": "F100",
    "300 Hz": "F300",
    "1 kHz": "F1000",
    "3 kHz": "F3000",
    "10 kHz": "F10000",
}

# Rolloff options of the analog high and low pass filters
FILTER_ROLLOFFS: dict[str, int] = {"6 dB/oct": 6, "12 dB/oct": 12}

# Filter optimization modes of the CM-10
FILTER_OPTIMIZATIONS: dict[str, str] = {
    "Lowest noise": "NOISe",
    "Highest reserve": "REServe",
}

HIGHEST_RANGE = 0.1
"""The 100 mA range in A, which the CM-10 does not offer with the filter optimization 'Highest reserve'."""

OVERLOAD = 9.90e37
"""Reading the M81 answers on an overload; converted to +inf."""

INVALID = 9.91e37
"""Reading the M81 answers while a value is invalid or settling; converted to NaN."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """SweepMe! Logger driver for the CM-10 current measure module of the LakeShore M81-SSM."""

    def __init__(self) -> None:
        """Initialize driver parameters."""
        super().__init__()

        self.shortname = "M81 CM-10"

        self.variables = ["Current DC"]
        self.units = ["A"]
        self.plottype = [True]
        self.savetype = [True]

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

        # Measurement Parameters
        self.gui_parameters: dict[str, Any] = {}
        self.slot: str = ""
        self.port_string: str = ""
        self.nplc: float = 0.1
        self.mode_set: str = "DC"
        self.mode_read: str = "DC"
        self.limit: float = 0.0
        self.use_bias: bool = False
        self.bias_voltage: float = 0.0
        self.current: float = float("nan")
        self.filter_on: bool = False
        self.filter_type: str = "NOISe"
        self.low_filter_cornerf: str = "NONE"
        self.low_filter_rolloff: int = 6
        self.high_filter_cornerf: str = "NONE"
        self.high_filter_rolloff: int = 6
        self.darkmode: bool = False

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields and their defaults, depending on the current selections."""
        gui_parameters: dict[str, Any] = {
            "Channel": ["M1", "M2", "M3"],
            "Mode": list(MODES),
            "Range limit": list(RANGE_LIMITS),
            "Averaging time (NPLC)": 0.1,
            "Enable bias voltage": False,
        }
        if parameters.get("Enable bias voltage"):
            gui_parameters["Bias voltage in V"] = 0.0

        gui_parameters["   "] = None  # Empty line 3
        gui_parameters["Analog input filter"] = False
        if parameters.get("Analog input filter"):
            gui_parameters["Filter optimization"] = list(FILTER_OPTIMIZATIONS)
            gui_parameters["Low pass corner frequency"] = list(CORNER_FREQUENCIES)
            gui_parameters["Low pass rolloff"] = list(FILTER_ROLLOFFS)
            if parameters.get("Mode", "DC") == "AC":
                gui_parameters["High pass corner frequency"] = list(CORNER_FREQUENCIES)
                gui_parameters["High pass rolloff"] = list(FILTER_ROLLOFFS)
            gui_parameters["    "] = None  # Empty line 4
        gui_parameters["Turn off LED"] = False
        return gui_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variable; configure() converts and checks the values."""
        self.gui_parameters = parameters

        channel = str(parameters.get("Channel", ""))
        if channel.strip().lower() in ["m1", "m2", "m3"]:
            self.slot = channel.strip()[1]  # e.g. "1" for "M1"
        else:
            self.slot = ""
        self.port_string = parameters.get("Port", "")
        self.mode_set = parameters.get("Mode", "DC")
        self.mode_read = MODES.get(self.mode_set, "DC")

        self.shortname = "CM-10 @ M " + self.slot

        self.variables = ["Current " + self.mode_read]
        self.units = ["A"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    # --- semantic standard functions called by SweepMe! during a measurement ---

    def initialize(self) -> None:
        """Check the channel selection and the connected module, then load the module defaults."""
        if not self.slot:
            msg = "Please give a correct channel number (M1, M2 or M3)."
            raise ValueError(msg)
        self.check_device()
        self.preset()

    def configure(self) -> None:
        """Convert and check the GUI values, then write them to the instrument."""
        parameters = self.gui_parameters
        self.mode_read = lookup(MODES, "Mode", self.mode_set)
        self.limit = lookup(RANGE_LIMITS, "Range limit", parameters.get("Range limit", "Auto"))
        try:
            self.nplc = float(parameters.get("Averaging time (NPLC)", 0.1))
        except (ValueError, TypeError) as e:
            msg = f"The averaging time (NPLC) must be a number, not '{parameters.get('Averaging time (NPLC)')}'."
            raise ValueError(msg) from e
        self.filter_on = bool(parameters.get("Analog input filter", False))
        self.darkmode = bool(parameters.get("Turn off LED", False))
        if self.filter_on:
            self.filter_type = lookup(
                FILTER_OPTIMIZATIONS,
                "Filter optimization",
                parameters.get("Filter optimization", "Lowest noise"),
            )
            self.low_filter_cornerf = lookup(
                CORNER_FREQUENCIES,
                "Low pass corner frequency",
                parameters.get("Low pass corner frequency", "None"),
            )
            self.low_filter_rolloff = lookup(
                FILTER_ROLLOFFS,
                "Low pass rolloff",
                parameters.get("Low pass rolloff", "6 dB/oct"),
            )
            if self.mode_set == "AC":
                self.high_filter_cornerf = lookup(
                    CORNER_FREQUENCIES,
                    "High pass corner frequency",
                    parameters.get("High pass corner frequency", "None"),
                )
                self.high_filter_rolloff = lookup(
                    FILTER_ROLLOFFS,
                    "High pass rolloff",
                    parameters.get("High pass rolloff", "6 dB/oct"),
                )
        self.use_bias = bool(parameters.get("Enable bias voltage", False))
        if self.use_bias:
            try:
                self.bias_voltage = float(parameters.get("Bias voltage in V", 0.0))
            except (ValueError, TypeError) as e:
                msg = f"The bias voltage must be a number in V, not '{parameters.get('Bias voltage in V')}'."
                raise ValueError(msg) from e

        self.set_mode(self.mode_set)
        self.set_range(self.limit)
        self.set_nplc(self.nplc)
        self.set_analog_filter(self.filter_on)
        if self.filter_on:
            self.set_filter_optimization(self.filter_type)
            self.set_lowpass_filter(self.low_filter_cornerf, self.low_filter_rolloff)
            if self.mode_set == "AC":
                self.set_highpass_filter(self.high_filter_cornerf, self.high_filter_rolloff)
        self.set_dark_mode(self.darkmode)
        # Bias voltage must be set after filter settings or a warning will appear on the touch panel.
        self.set_bias(self.use_bias, self.bias_voltage)

    # check_driver: ignore DC014 - the READ query is split over measure and read_result, so that other instruments
    # measure while the M81 settles and averages; get_dc_current and get_rms_current send it in one call
    def measure(self) -> None:
        """Trigger a new reading; the query returns after settling and the averaging time (NPLC)."""
        self.port.write(f"READ:SENS{self.slot}:{self.mode_read}?")

    def read_result(self) -> None:
        """Read the acquired current."""
        self.current = self.convert_measurement(self.port.read())

    def call(self) -> float:
        """Return the measured current in A."""
        return self.current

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
        """Set the measurement mode of the module (DC or AC)."""
        self.port.write(f"SENSe{self.slot}:MODE {measurement_mode}")

    @command
    def set_range(self, current_range: Annotated[Amperes, Range(0.0, 0.1)]) -> None:
        """Set the current range in A (0.1 down to 1e-9 in decades), or switch on autorange with 0."""
        if current_range == 0:  # auto-range mode
            self.port.write(f"SENSe{self.slot}:CURRent:RANGe:AUTO 1")
        else:
            # The CM-10 does not allow this combination. It would quietly reduce the range.
            if self.filter_on and self.filter_type == "REServe" and current_range == HIGHEST_RANGE:
                msg = "100 mA range cannot be used with filter optimization 'highest reserve'."
                raise ValueError(msg)
            self.port.write(f"SENSe{self.slot}:CURRent:RANGe:AUTO 0")
            self.port.write(f"SENSe{self.slot}:CURRent:RANGe {current_range}")

    @command
    def set_nplc(self, nplc: Nplc) -> None:
        """Set the averaging time in number of power line cycles (0.01 to 600)."""
        self.port.write(f"SENSe{self.slot}:NPLCycles {nplc}")

    @command
    def set_bias(self, bias: bool, bias_voltage: Volts) -> None:
        """Switch the bias voltage on or off and set it in V. A bias other than 0 V needs 'Highest reserve'."""
        self.port.write(f'SENSe{self.slot}:BIAS:STATe {"1" if bias else "0"}')
        if bias:
            if abs(bias_voltage) > 0:
                if self.filter_on and self.filter_type == "NOISe":
                    msg = "Bias voltage > 0 cannot be used with 'Lowest noise' filter optimization."
                    raise ValueError(msg)
                self.port.write(f"SENSe{self.slot}:BIAS:VOLTage {bias_voltage}")
            elif bias_voltage == 0:
                self.port.write(f"SENSe{self.slot}:BIAS:VOLTage 0")
            else:
                msg = (
                    "Bias voltage is enabled, but no value has been given. "
                    "Set a value in Volts or disable bias voltage."
                )
                raise ValueError(msg)

    @command
    def set_analog_filter(self, analog_filter: bool) -> None:
        """Switch the analog input filter (hardware high and low pass) on or off."""
        self.port.write(f"SENSe{self.slot}:FILTer:STATe {1 if analog_filter else 0}")
        self.filter_on = analog_filter

    @command
    def set_filter_optimization(self, filter_optimization: FilterOptimization) -> None:
        """Optimize the analog input filter for the lowest noise (NOISe) or the highest reserve (REServe)."""
        self.port.write(f"SENSe{self.slot}:FILTer:OPTimization {filter_optimization}")
        self.filter_type = filter_optimization

    @command
    def set_lowpass_filter(self, lowpass_corner: CornerFrequency, lowpass_rolloff: Rolloff) -> None:
        """Set the corner frequency and the rolloff in dB/oct of the analog low pass filter."""
        self.port.write(f"SENSe{self.slot}:FILTer:LPASs:FREQuency {lowpass_corner}")
        self.port.write(f"SENSe{self.slot}:FILTer:LPASs:ATTenuation R{lowpass_rolloff}")

    @command
    def set_highpass_filter(self, highpass_corner: CornerFrequency, highpass_rolloff: Rolloff) -> None:
        """Set the corner frequency and the rolloff in dB/oct of the analog high pass filter (AC mode)."""
        self.port.write(f"SENSe{self.slot}:FILTer:HPASs:FREQuency {highpass_corner}")
        self.port.write(f"SENSe{self.slot}:FILTer:HPASs:ATTenuation R{highpass_rolloff}")

    @command
    def set_dark_mode(self, dark_mode: bool) -> None:
        """Switch the LEDs of the module off (True) or on (False)."""
        self.port.write(f'SENSe{self.slot}:DMODe {"1" if dark_mode else "0"}')

    @command(returns=("dc_current",))
    def get_dc_current(self) -> Amperes:
        """Measure the DC current in A; returns after settling and the averaging time. +inf on overload."""
        return self.convert_measurement(self.port.query(f"READ:SENS{self.slot}:DC?"))

    @command(returns=("rms_current",))
    def get_rms_current(self) -> Amperes:
        """Measure the RMS current in A (AC mode); returns after settling and the averaging time. +inf on overload."""
        return self.convert_measurement(self.port.query(f"READ:SENS{self.slot}:RMS?"))

    # --- helpers ---

    # check_driver: ignore DC004 - a check of initialize(), not a command
    def check_device(self) -> None:
        """Verify that the module connected to the selected channel is a CM-10."""
        model = self.get_module_model()
        if "CM-10" not in model:
            msg = f"Device connected on channel M{self.slot} does not match this driver. Found: '{model}'"
            raise ValueError(msg)

    @staticmethod
    def convert_measurement(value_string: str) -> float:
        """Convert an M81 reading to float: 9.90e37 (overload) becomes +inf, 9.91e37 (invalid, settling) NaN."""
        value = float(value_string)
        if value == OVERLOAD:
            return math.inf
        if value == INVALID:
            return math.nan
        return value
