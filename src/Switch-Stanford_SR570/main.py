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

# We like to thank Jakob Wolansky/TU Dresden for contributing to the improvement
# of the driver.

# SweepMe! driver
# * Module: Switch
# * Instrument: Stanford SR570

"""SweepMe! driver for the Stanford Research Systems SR570 low-noise current preamplifier."""

from __future__ import annotations

import math
from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

AmperesPerVolt = Annotated[float, Unit("A/V")]
Amperes = Annotated[float, Unit("A")]
Hertz = Annotated[float, Unit("Hz")]
Volts = Annotated[float, Unit("V")]
Percent = Annotated[float, Unit("%")]

GainMode = Literal["Low noise", "High bandwidth", "Low drift"]
FilterType = Literal["6 db highpass", "12 db highpass", "6 db bandpass", "6 db lowpass", "12 db lowpass", "None"]

# The setting codes of the SR570 are the positions in these tables, starting at 0.

# Sensitivity label -> sensitivity in A/V
SENSITIVITIES: dict[str, float] = {
    "1 pA/V": 1e-12,
    "2 pA/V": 2e-12,
    "5 pA/V": 5e-12,
    "10 pA/V": 10e-12,
    "20 pA/V": 20e-12,
    "50 pA/V": 50e-12,
    "100 pA/V": 100e-12,
    "200 pA/V": 200e-12,
    "500 pA/V": 500e-12,
    "1 nA/V": 1e-9,
    "2 nA/V": 2e-9,
    "5 nA/V": 5e-9,
    "10 nA/V": 10e-9,
    "20 nA/V": 20e-9,
    "50 nA/V": 50e-9,
    "100 nA/V": 100e-9,
    "200 nA/V": 200e-9,
    "500 nA/V": 500e-9,
    "1 µA/V": 1e-6,
    "2 µA/V": 2e-6,
    "5 µA/V": 5e-6,
    "10 µA/V": 10e-6,
    "20 µA/V": 20e-6,
    "50 µA/V": 50e-6,
    "100 µA/V": 100e-6,
    "200 µA/V": 200e-6,
    "500 µA/V": 500e-6,
    "1 mA/V": 1e-3,
}

# Input offset current label -> current in A
INPUT_OFFSET_CURRENTS: dict[str, float] = {
    "1 pA": 1e-12,
    "2 pA": 2e-12,
    "5 pA": 5e-12,
    "10 pA": 10e-12,
    "20 pA": 20e-12,
    "50 pA": 50e-12,
    "100 pA": 100e-12,
    "200 pA": 200e-12,
    "500 pA": 500e-12,
    "1 nA": 1e-9,
    "2 nA": 2e-9,
    "5 nA": 5e-9,
    "10 nA": 10e-9,
    "20 nA": 20e-9,
    "50 nA": 50e-9,
    "100 nA": 100e-9,
    "200 nA": 200e-9,
    "500 nA": 500e-9,
    "1 µA": 1e-6,
    "2 µA": 2e-6,
    "5 µA": 5e-6,
    "10 µA": 10e-6,
    "20 µA": 20e-6,
    "50 µA": 50e-6,
    "100 µA": 100e-6,
    "200 µA": 200e-6,
    "500 µA": 500e-6,
    "1 mA": 1e-3,
    "2 mA": 2e-3,
    "5 mA": 5e-3,
}

# Filter frequency label -> frequency in Hz
FILTER_FREQUENCIES: dict[str, float] = {
    "0.03 Hz": 0.03,
    "0.1 Hz": 0.1,
    "0.3 Hz": 0.3,
    "1 Hz": 1.0,
    "3 Hz": 3.0,
    "10 Hz": 10.0,
    "30 Hz": 30.0,
    "100 Hz": 100.0,
    "300 Hz": 300.0,
    "1 kHz": 1e3,
    "3 kHz": 3e3,
    "10 kHz": 10e3,
    "30 kHz": 30e3,
    "100 kHz": 100e3,
    "300 kHz": 300e3,
    "1 MHz": 1e6,
}

# The high pass filter supports only the frequencies from 0.03 Hz to 10 kHz
HIGHPASS_FREQUENCIES: dict[str, float] = dict(list(FILTER_FREQUENCIES.items())[:-4])

GAIN_MODES: list[str] = ["Low noise", "High bandwidth", "Low drift"]

FILTER_TYPES: list[str] = ["6 db highpass", "12 db highpass", "6 db bandpass", "6 db lowpass", "12 db lowpass", "None"]

# Input offset current sign label -> whether the sign is positive
INPUT_OFFSET_CURRENT_SIGNS: dict[str, bool] = {
    "Negative": False,
    "Positive": True,
}

# Prefix and unit of a sensitivity label -> the decade in A/V, from the largest to the smallest
SENSITIVITY_DECADES: dict[float, str] = {
    1e-3: "mA/V",
    1e-6: "µA/V",
    1e-9: "nA/V",
    1e-12: "pA/V",
}

BIAS_VOLTAGE_LIMIT_V = 5.0
SENSITIVITY_VERNIER_RANGE = (0, 100)
INPUT_OFFSET_VERNIER_RANGE = (-100.0, 100.0)


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def code_of(table: dict[str, float], value: float, quantity: str) -> int:
    """Return the setting code of a value, i.e. its position in the table, or raise a ValueError."""
    for code, table_value in enumerate(table.values()):
        if math.isclose(float(value), table_value, rel_tol=1e-6):
            return code
    msg = f"{quantity} {value} is not supported. Choose one of {list(table.values())}."
    raise ValueError(msg)


class Device(EmptyDevice):
    """Driver for the Stanford Research Systems SR570 low-noise current preamplifier."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "SR570"

        # The RS-232 interface of the SR570 is listen-only (9600 baud, 8 data bits, no parity, 2 stop bits). Its data
        # pins 2 and 3 are shorted, so every command comes back as an echo, which the driver reads after each command.
        # The ERROR LED on the front panel lights when the SR570 receives an unknown or improperly worded command.
        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "EOL": "\r\n",
            "timeout": 3,
            "baudrate": 9600,
            "stopbits": 2,
        }

        self.variables = ["Sensitivity", "Bias"]
        self.units = ["A/V", "V"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.sweepmode: str = "None"
        self.sensitivity: str = "1 mA/V"
        self.sensitivity_uncalibrated: bool = False
        self.uncalibrated_sensitivity_vernier: int = 0
        self.use_input_offset_current: bool = False
        self.input_offset_current: str = "1 pA"
        self.input_offset_current_positive: bool = False
        self.input_offset_uncalibrated: bool = False
        self.uncalibrated_input_offset_vernier: float = 0.0
        self.gain_mode: str = "Low noise"
        self.signal_inverted: bool = False
        self.use_bias_voltage: bool = False
        self.bias_voltage: float = 0.0
        self.filter_type: str = "6 db highpass"
        self.lowpass_frequency: str = "1 MHz"
        self.highpass_frequency: str = "0.03 Hz"
        self.frontend_blanked: bool = False

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": ["None", "Sensitivity in A/V", "Voltage in V"],
            "Bias voltage:": None,
            "Use bias voltage": False,
            "Bias voltage -5..+5 [V]": "0.0",
            "Input offset current:": None,
            "Use input offset current": False,
            "Input offset current sign": list(INPUT_OFFSET_CURRENT_SIGNS),
            "Input offset current": list(INPUT_OFFSET_CURRENTS),
            "Input offset uncalibrated": False,
            "Uncalibrated input offset vernier -100..+100 [%]": 0.0,
            "Filter:": None,
            "Filter": FILTER_TYPES,
            "High pass filter": list(HIGHPASS_FREQUENCIES),
            "Low pass filter": list(FILTER_FREQUENCIES)[::-1],
            "Sensitivity:": None,
            "Sensitivity": list(SENSITIVITIES)[::-1],
            "Sensitivity uncalibrated": False,
            "Uncalibrated sensitivity vernier 0..100 [%]": 0,
            "Other:": None,
            "Gain mode": GAIN_MODES,
            "Invert signal": False,
            "Blank front-end output": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.sweepmode = parameters.get("SweepMode", "None")

    def initialize(self) -> None:
        """Reset the instrument to its default settings."""
        self.reset()

    def configure(self) -> None:
        """Check the GUI parameters and send all settings to the instrument."""
        self.convert_gui_parameters(self.gui_parameters)

        self.reset_overload()
        self.set_sensitivity(SENSITIVITIES[self.sensitivity])
        self.set_sensitivity_uncalibrated(self.sensitivity_uncalibrated)
        self.set_uncalibrated_sensitivity_vernier(self.uncalibrated_sensitivity_vernier)
        self.set_input_offset_current_enabled(self.use_input_offset_current)
        self.set_input_offset_current(INPUT_OFFSET_CURRENTS[self.input_offset_current])
        self.set_uncalibrated_input_offset_vernier(self.uncalibrated_input_offset_vernier)
        self.set_input_offset_current_positive(self.input_offset_current_positive)
        self.set_input_offset_uncalibrated(self.input_offset_uncalibrated)
        self.set_gain_mode(self.gain_mode)
        self.set_signal_inverted(self.signal_inverted)
        self.set_bias_voltage_enabled(self.use_bias_voltage)
        self.set_bias_voltage(self.bias_voltage)
        self.set_filter_type(self.filter_type)
        self.set_lowpass_frequency(FILTER_FREQUENCIES[self.lowpass_frequency])
        self.set_highpass_frequency(FILTER_FREQUENCIES[self.highpass_frequency])
        self.set_frontend_blanked(self.frontend_blanked)

    def unconfigure(self) -> None:
        """Clear an overload condition and switch the bias voltage off."""
        self.reset_overload()
        self.set_bias_voltage_enabled(False)

    def reconfigure(
        self,
        parameters: dict[str, Any] | None = None,
        keys: list[str] | None = None,  # noqa: ARG002 - the bias voltage is set again whatever changed
    ) -> None:
        """Set only the bias voltage again when a GUI parameter changes during the run."""
        parameters = parameters or {}
        self.bias_voltage = self.convert_bias_voltage(parameters.get("Bias voltage -5..+5 [V]", "0.0"))
        self.set_bias_voltage(self.bias_voltage)

    def apply(self) -> None:
        """Set the sensitivity or the bias voltage of the sweep value."""
        if self.sweepmode.startswith("Sensitivity"):
            self.sensitivity = self.find_sensitivity_label(float(self.value))
            self.set_sensitivity(SENSITIVITIES[self.sensitivity])

        if self.sweepmode == "Voltage in V":
            bias_voltage = float(self.value)
            self.set_bias_voltage_enabled(True)
            self.set_bias_voltage(bias_voltage)
            self.bias_voltage = bias_voltage

    def call(self) -> list[float]:
        """Return the sensitivity in A/V and the bias voltage."""
        if not self.use_bias_voltage and self.sweepmode != "Voltage in V":
            self.bias_voltage = 0.0
        return [SENSITIVITIES[self.sensitivity], self.bias_voltage]

    # --- Helpers ---

    def convert_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Check and convert the GUI parameters; raise a ValueError naming the value for invalid input."""
        self.sensitivity = parameters.get("Sensitivity", "1 mA/V")
        lookup(SENSITIVITIES, "Sensitivity", self.sensitivity)
        self.sensitivity_uncalibrated = bool(parameters.get("Sensitivity uncalibrated", False))
        self.uncalibrated_sensitivity_vernier = int(
            self.convert_number(parameters, "Uncalibrated sensitivity vernier 0..100 [%]", SENSITIVITY_VERNIER_RANGE),
        )

        self.use_input_offset_current = bool(parameters.get("Use input offset current", False))
        self.input_offset_current = parameters.get("Input offset current", "1 pA")
        lookup(INPUT_OFFSET_CURRENTS, "Input offset current", self.input_offset_current)
        sign = parameters.get("Input offset current sign", "Negative")
        self.input_offset_current_positive = lookup(INPUT_OFFSET_CURRENT_SIGNS, "Input offset current sign", sign)
        self.input_offset_uncalibrated = bool(parameters.get("Input offset uncalibrated", False))
        self.uncalibrated_input_offset_vernier = self.convert_number(
            parameters,
            "Uncalibrated input offset vernier -100..+100 [%]",
            INPUT_OFFSET_VERNIER_RANGE,
        )

        self.gain_mode = parameters.get("Gain mode", "Low noise")
        if self.gain_mode not in GAIN_MODES:
            msg = f"Gain mode '{self.gain_mode}' is not supported. Choose one of {GAIN_MODES}."
            raise ValueError(msg)
        self.signal_inverted = bool(parameters.get("Invert signal", False))

        self.use_bias_voltage = bool(parameters.get("Use bias voltage", False))
        self.bias_voltage = self.convert_bias_voltage(parameters.get("Bias voltage -5..+5 [V]", "0.0"))

        self.filter_type = parameters.get("Filter", "6 db highpass")
        if self.filter_type not in FILTER_TYPES:
            msg = f"Filter '{self.filter_type}' is not supported. Choose one of {FILTER_TYPES}."
            raise ValueError(msg)
        self.lowpass_frequency = parameters.get("Low pass filter", "1 MHz")
        lookup(FILTER_FREQUENCIES, "Low pass filter", self.lowpass_frequency)
        self.highpass_frequency = parameters.get("High pass filter", "0.03 Hz")
        lookup(HIGHPASS_FREQUENCIES, "High pass filter", self.highpass_frequency)
        if self.filter_type == "6 db bandpass" and (
            FILTER_FREQUENCIES[self.lowpass_frequency] <= FILTER_FREQUENCIES[self.highpass_frequency]
        ):
            msg = (
                f"The low pass frequency ({self.lowpass_frequency}) of the band pass filter must be above its high "
                f"pass frequency ({self.highpass_frequency})."
            )
            raise ValueError(msg)

        self.frontend_blanked = bool(parameters.get("Blank front-end output", False))

    @staticmethod
    def convert_number(parameters: dict[str, Any], key: str, limits: tuple[float, float]) -> float:
        """Return the GUI value of key as a float, or raise a ValueError when it is no number or out of limits."""
        value = parameters.get(key, 0)
        try:
            number = float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number, not '{value}'."
            raise ValueError(msg) from None
        if not limits[0] <= number <= limits[1]:
            msg = f"{key} must be between {limits[0]} and {limits[1]}, not {number}."
            raise ValueError(msg)
        return number

    @staticmethod
    def convert_bias_voltage(value: Any) -> float:  # noqa: ANN401 - text or number from the GUI
        """Return the bias voltage in V; an empty field means 0 V. Raise a ValueError outside -5 V to +5 V."""
        if value == "":
            return 0.0
        try:
            bias_voltage = float(value)
        except (TypeError, ValueError):
            msg = f"Bias voltage must be a number in V, not '{value}'."
            raise ValueError(msg) from None
        if abs(bias_voltage) > BIAS_VOLTAGE_LIMIT_V:
            msg = f"Bias voltage must be between -5 V and +5 V, not {bias_voltage} V."
            raise ValueError(msg)
        return bias_voltage

    @staticmethod
    def find_sensitivity_label(sensitivity: float) -> str:
        """Return the label of the sensitivity step (1, 2 or 5 times a power of ten) closest to a value in A/V."""
        for decade, unit in SENSITIVITY_DECADES.items():
            if sensitivity > 0.75 * decade:
                number = round(sensitivity / decade)
                for multiplicator in [1, 10, 100]:
                    if number <= 1.5 * multiplicator:
                        label = f"{multiplicator} {unit}"
                        break
                    if number <= 3.5 * multiplicator:
                        label = f"{2 * multiplicator} {unit}"
                        break
                    if number <= 7.5 * multiplicator:
                        label = f"{5 * multiplicator} {unit}"
                        break
                else:
                    label = ""
                if label in SENSITIVITIES:
                    return label
                break
        msg = f"Sensitivity {sensitivity} A/V is outside the range of the SR570 from 1 pA/V to 1 mA/V."
        raise ValueError(msg)

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    # Every command is a query: the instrument does not answer, but the RS-232 cable returns the echo of the command.

    @command
    def reset(self) -> None:
        """Reset the instrument to its default settings."""
        self.port.query("*RST")

    @command
    def reset_overload(self) -> None:
        """Reset the filter capacitors to clear an overload condition."""
        self.port.query("ROLD")

    @command
    def set_sensitivity(self, sensitivity: AmperesPerVolt) -> None:
        """Set the sensitivity: 1, 2 or 5 times a power of ten from 1 pA/V to 1 mA/V."""
        self.port.query(f"SENS {code_of(SENSITIVITIES, sensitivity, 'Sensitivity in A/V')}")

    @command
    def set_sensitivity_uncalibrated(self, sensitivity_uncalibrated: bool) -> None:
        """Set the sensitivity calibration mode: calibrated (False) or uncalibrated (True)."""
        # The manual says 0 = calibrated and 1 = uncalibrated, but tests showed that 0 switches the vernier off
        self.port.query(f"SUCM {int(sensitivity_uncalibrated)}")

    @command
    def set_uncalibrated_sensitivity_vernier(
        self,
        sensitivity_vernier: Annotated[Percent, Range(0, 100)],
    ) -> None:
        """Set the uncalibrated sensitivity vernier in percent of full scale."""
        self.port.query(f"SUCV {int(sensitivity_vernier)}")

    @command
    def set_input_offset_current_enabled(self, input_offset_current_enabled: bool) -> None:
        """Switch the input offset current on or off."""
        self.port.query(f"IOON {int(input_offset_current_enabled)}")

    @command
    def set_input_offset_current(self, input_offset_current: Amperes) -> None:
        """Set the calibrated input offset current level: 1, 2 or 5 times a power of ten from 1 pA to 5 mA."""
        self.port.query(f"IOLV {code_of(INPUT_OFFSET_CURRENTS, input_offset_current, 'Input offset current in A')}")

    @command
    def set_uncalibrated_input_offset_vernier(
        self,
        input_offset_vernier: Annotated[Percent, Range(-100.0, 100.0)],
    ) -> None:
        """Set the uncalibrated input offset vernier in percent, with a resolution of 0.1 %."""
        self.port.query(f"IOUV {round(input_offset_vernier * 10)}")

    @command
    def set_input_offset_current_positive(self, input_offset_current_positive: bool) -> None:
        """Set the sign of the input offset current: negative (False) or positive (True)."""
        self.port.query(f"IOSN {int(input_offset_current_positive)}")

    @command
    def set_input_offset_uncalibrated(self, input_offset_uncalibrated: bool) -> None:
        """Set the input offset calibration mode: calibrated (False) or uncalibrated (True)."""
        self.port.query(f"IOUC {int(input_offset_uncalibrated)}")

    @command
    def set_gain_mode(self, gain_mode: GainMode) -> None:
        """Set the gain mode of the amplifier."""
        self.port.query(f"GNMD {GAIN_MODES.index(gain_mode)}")

    @command
    def set_signal_inverted(self, signal_inverted: bool) -> None:
        """Set the signal invert sense: non-inverted (False) or inverted (True)."""
        self.port.query(f"INVT {int(signal_inverted)}")

    @command
    def set_bias_voltage_enabled(self, bias_voltage_enabled: bool) -> None:
        """Switch the bias voltage on or off."""
        self.port.query(f"BSON {int(bias_voltage_enabled)}")

    @command
    def set_bias_voltage(self, bias_voltage: Annotated[Volts, Range(-5.0, 5.0)]) -> None:
        """Set the bias voltage from -5 V to +5 V, with a resolution of 1 mV."""
        self.port.query(f"BSLV {round(bias_voltage * 1000)}")

    @command
    def set_filter_type(self, filter_type: FilterType) -> None:
        """Set the filter type."""
        self.port.query(f"FLTT {FILTER_TYPES.index(filter_type)}")

    @command
    def set_lowpass_frequency(self, lowpass_frequency: Hertz) -> None:
        """Set the 3 dB point of the low pass filter: 1 or 3 times a power of ten from 0.03 Hz to 1 MHz."""
        self.port.query(f"LFRQ {code_of(FILTER_FREQUENCIES, lowpass_frequency, 'Low pass frequency in Hz')}")

    @command
    def set_highpass_frequency(self, highpass_frequency: Hertz) -> None:
        """Set the 3 dB point of the high pass filter: 1 or 3 times a power of ten from 0.03 Hz to 10 kHz."""
        self.port.query(f"HFRQ {code_of(HIGHPASS_FREQUENCIES, highpass_frequency, 'High pass frequency in Hz')}")

    @command
    def set_frontend_blanked(self, frontend_blanked: bool) -> None:
        """Blank (True) or unblank (False) the front-end output of the amplifier."""
        self.port.query(f"BLNK {int(frontend_blanked)}")
