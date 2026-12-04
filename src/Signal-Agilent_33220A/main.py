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
# * Module: Signal
# * Instrument: Agilent_33220A

"""SweepMe! driver for the Agilent 33220A function/arbitrary waveform generator."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any, Literal

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Seconds = Annotated[float, Unit("s")]
Hertz = Annotated[float, Unit("Hz")]
Volts = Annotated[float, Unit("V")]
FunctionType = Literal["SIN", "SQU", "RAMP", "PULS", "NOIS", "DC", "USER"]

# Sweep modes the module offers; phase and delay need Option 001 and are not implemented
SWEEP_MODES: list[str] = [
    "Frequency [Hz]",
    "Period [s]",
    "Amplitude [V]",
    "Offset [V]",
    "HiLevel [V]",
    "LoLevel [V]",
    "Phase [deg]",
    "Delay [s]",
    "None",
]
UNSUPPORTED_SWEEP_MODES: list[str] = ["Phase [deg]", "Delay [s]"]

# Waveform label -> function of the generator
WAVEFORMS: dict[str, str] = {
    "Sine": "SIN",
    "Square": "SQU",
    "Ramp": "RAMP",
    "Pulse": "PULS",
    "Noise": "NOIS",
    "DC": "DC",
    "Arb": "USER",
}

PERIOD_FREQUENCY_TYPES: list[str] = ["Period [s]", "Frequency [Hz]"]
AMPLITUDE_HI_LEVEL_TYPES: list[str] = ["Amplitude [V]", "HiLevel [V]"]
OFFSET_LO_LEVEL_TYPES: list[str] = ["Offset [V]", "LoLevel [V]"]


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def check_option(options: list[str], key: str, label: str) -> str:
    """Return the label of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {options}."
        raise ValueError(msg)
    return label


class Device(EmptyDevice):
    """Driver for the Agilent 33220A function/arbitrary waveform generator."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "33220A"
        self.idlevalue = None

        self.port_manager = True
        self.port_types = ["USB", "GPIB"]
        self.port_identifications = ["Agilent Technologies,33220A"]

        self.variables = ["Frequency"]
        self.units = ["Hz"]
        self.plottype = [True]
        self.savetype = [True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "None"
        self.function_type: str = "SIN"
        self.results: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": SWEEP_MODES,
            "Waveform": list(WAVEFORMS),
            "PeriodFrequency": PERIOD_FREQUENCY_TYPES,
            "AmplitudeHiLevel": AMPLITUDE_HI_LEVEL_TYPES,
            "OffsetLoLevel": OFFSET_LO_LEVEL_TYPES,
            "PeriodFrequencyValue": 1000,
            "AmplitudeHiLevelValue": 1.0,
            "OffsetLoLevelValue": 0.0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", "None")

        if self.sweep_mode == "None":
            self.variables = []
            self.units = []
            self.plottype = []
            self.savetype = []
        else:
            # e.g. "Frequency [Hz]" -> variable "Frequency", unit "Hz"
            name, unit = self.sweep_mode.split(" ")[:2]
            self.variables = [name]
            self.units = [unit[1:-1]]
            self.plottype = [True]
            self.savetype = [True]

    def initialize(self) -> None:
        """Reset the generator and switch the automatic voltage range on."""
        self.reset()
        self.set_voltage_autorange(True)

    def deinitialize(self) -> None:
        """Reset the generator and return it to local control."""
        self.reset()
        self.go_to_local()

    def configure(self) -> None:
        """Check the GUI parameters and set waveform, period or frequency, and the levels."""
        parameters = self.gui_parameters
        self.sweep_mode = check_option(SWEEP_MODES, "SweepMode", parameters.get("SweepMode", "None"))
        if self.sweep_mode in UNSUPPORTED_SWEEP_MODES:
            msg = f"SweepMode '{self.sweep_mode}' is not supported by this driver."
            raise ValueError(msg)
        self.function_type = lookup(WAVEFORMS, "Waveform", parameters.get("Waveform", "Sine"))

        period_frequency = check_option(
            PERIOD_FREQUENCY_TYPES,
            "PeriodFrequency",
            parameters.get("PeriodFrequency", "Period [s]"),
        )
        amplitude_hi_level = check_option(
            AMPLITUDE_HI_LEVEL_TYPES,
            "AmplitudeHiLevel",
            parameters.get("AmplitudeHiLevel", "Amplitude [V]"),
        )
        offset_lo_level = check_option(
            OFFSET_LO_LEVEL_TYPES,
            "OffsetLoLevel",
            parameters.get("OffsetLoLevel", "Offset [V]"),
        )
        period_frequency_value = self.convert_number(parameters, "PeriodFrequencyValue", 1000)
        amplitude_hi_level_value = self.convert_number(parameters, "AmplitudeHiLevelValue", 1.0)
        offset_lo_level_value = self.convert_number(parameters, "OffsetLoLevelValue", 0.0)

        self.set_function(self.function_type)
        self.setter(period_frequency)(period_frequency_value)
        self.setter(amplitude_hi_level)(amplitude_hi_level_value)
        self.setter(offset_lo_level)(offset_lo_level_value)

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the quantity of the sweep mode to the sweep value."""
        if self.sweep_mode != "None":
            self.setter(self.sweep_mode)(float(self.value))

    def read_result(self) -> None:
        """Read back the quantity of the sweep mode."""
        self.results = [] if self.sweep_mode == "None" else [self.getter(self.sweep_mode)()]

    def call(self) -> list[float]:
        """Return the quantity of the sweep mode as read back from the generator."""
        return self.results

    # --- Helpers ---

    @staticmethod
    def convert_number(parameters: dict[str, Any], key: str, default: float) -> float:
        """Return the GUI value of key as a float, or raise a ValueError naming the value."""
        value = parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number, not '{value}'."
            raise ValueError(msg) from None

    def setter(self, quantity: str) -> Callable[[float], None]:
        """Return the setter command of a quantity label such as 'Frequency [Hz]'."""
        return {
            "Frequency [Hz]": self.set_frequency,
            "Period [s]": self.set_period,
            "Amplitude [V]": self.set_amplitude,
            "Offset [V]": self.set_offset,
            "HiLevel [V]": self.set_high_level,
            "LoLevel [V]": self.set_low_level,
        }[quantity]

    def getter(self, quantity: str) -> Callable[[], float]:
        """Return the reader command of a quantity label such as 'Frequency [Hz]'."""
        return {
            "Frequency [Hz]": self.get_frequency,
            "Period [s]": self.get_period,
            "Amplitude [V]": self.get_amplitude,
            "Offset [V]": self.get_offset,
            "HiLevel [V]": self.get_high_level,
            "LoLevel [V]": self.get_low_level,
        }[quantity]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the generator."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the generator to its default settings."""
        self.port.write("*RST")

    @command
    def go_to_local(self) -> None:
        """Return the generator to local (front panel) control."""
        self.port.write("SYST:LOC")

    @command
    def set_voltage_autorange(self, voltage_autorange: bool) -> None:
        """Switch the automatic voltage range on or off."""
        self.port.write(f"VOLT:RANG:AUTO {'ON' if voltage_autorange else 'OFF'}")

    @command
    def set_function(self, function_type: FunctionType) -> None:
        """Set the output function; USER is the selected arbitrary waveform."""
        self.port.write(f"FUNC {function_type}")

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output on or off."""
        self.port.write(f"OUTP {'ON' if output else 'OFF'}")

    @command
    def set_frequency(self, frequency: Hertz) -> None:
        """Set the frequency."""
        self.port.write(f"FREQ {frequency}")

    @command(returns=("frequency",), reads="setpoint")
    def get_frequency(self) -> float:
        """Return the frequency."""
        return float(self.port.query("FREQ?"))

    @command
    def set_period(self, period: Seconds) -> None:
        """Set the period."""
        self.port.write(f"PER {period}")

    @command(returns=("period",), reads="setpoint")
    def get_period(self) -> float:
        """Return the period."""
        return float(self.port.query("PER?"))

    @command
    def set_amplitude(self, amplitude: Volts) -> None:
        """Set the peak-to-peak amplitude."""
        self.port.write(f"VOLT {amplitude}")

    @command(returns=("amplitude",), reads="setpoint")
    def get_amplitude(self) -> float:
        """Return the peak-to-peak amplitude."""
        return float(self.port.query("VOLT?"))

    @command
    def set_offset(self, offset: Volts) -> None:
        """Set the DC offset."""
        self.port.write(f"VOLT:OFFS {offset}")

    @command(returns=("offset",), reads="setpoint")
    def get_offset(self) -> float:
        """Return the DC offset."""
        return float(self.port.query("VOLT:OFFS?"))

    @command
    def set_high_level(self, high_level: Volts) -> None:
        """Set the high level."""
        self.port.write(f"VOLT:HIGH {high_level}")

    @command(returns=("high_level",), reads="setpoint")
    def get_high_level(self) -> float:
        """Return the high level."""
        return float(self.port.query("VOLT:HIGH?"))

    @command
    def set_low_level(self, low_level: Volts) -> None:
        """Set the low level."""
        self.port.write(f"VOLT:LOW {low_level}")

    @command(returns=("low_level",), reads="setpoint")
    def get_low_level(self) -> float:
        """Return the low level."""
        return float(self.port.query("VOLT:LOW?"))
