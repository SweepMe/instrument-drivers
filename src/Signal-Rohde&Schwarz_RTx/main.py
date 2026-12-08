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
# * Module: Signal
# * Instrument: Rohde&Schwarz RTx

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# What the communication commands take and answer (checked by @command on every call). The instrument commands and
# the ranges of amplitude, offset and duty cycle are those of the user manuals of the R&S RTA4000 (1335.7898.02,
# version 09) and RTB2000 (1333.1611.02, version 13), chapter "Signal generation (option R&S RTx-B6)". The manuals
# give no fixed frequency range ("depends on the selected function"); the range below is the one this driver has
# always enforced.
Volts = Annotated[float, Unit("V")]
Hertz = Annotated[float, Unit("Hz")]
Percent = Annotated[float, Unit("%")]

Waveform = Literal["DC", "SIN", "SQU", "PULS", "TRI", "RAMP", "SINC", "ARB", "EXP"]  # WGENerator:FUNCtion
Load = Literal["R50", "HIGH"]  # WGENerator:OUTPut:LOAD

# GUI option -> instrument spelling; the first key is the default of the dropdown
WAVEFORMS: dict[str, Waveform] = {
    "DC": "DC",
    "Sinus": "SIN",
    "Square": "SQU",
    "Pulse": "PULS",
    "Triangle": "TRI",
    "Ramp": "RAMP",
    "Sinc": "SINC",
    "Arbitrary": "ARB",
    "Exponential": "EXP",
}
IMPEDANCES: dict[str, Load] = {
    "50 Ohm": "R50",
    "High-Z": "HIGH",
}

# GUI option -> the quantity it stands for
PERIOD_FREQUENCY_MODES: dict[str, str] = {
    "Frequency in Hz": "frequency",
    "Period in s": "period",
}
AMPLITUDE_MODES: dict[str, str] = {"Amplitude in V": "amplitude"}
OFFSET_MODES: dict[str, str] = {"Offset in V": "offset"}
DUTY_CYCLE_MODES: dict[str, str] = {"Duty cycle in %": "duty_cycle"}
SWEEP_MODES: dict[str, str] = {
    "None": "none",
    **PERIOD_FREQUENCY_MODES,
    **AMPLITUDE_MODES,
    **OFFSET_MODES,
    **DUTY_CYCLE_MODES,
}


class Device(EmptyDevice):
    """Driver for the function generator (option B6) of Rohde&Schwarz RTA4000 and RTB2000 oscilloscopes."""

    def __init__(self) -> None:
        """Define the port; the driver returns no variables."""
        super().__init__()

        self.shortname = "RTx"

        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP", "USB"]
        self.port_properties = {
            "timeout": 2.0,
        }

        self.variables = []
        self.units = []
        self.plottype = []
        self.savetype = []

        # GUI parameters, exactly as they arrive from the GUI; converted in configure()
        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "None"
        self.waveform_label: str = "Sinus"
        self.impedance_label: str = "50 Ohm"
        self.period_frequency_mode: str = "Frequency in Hz"
        self.amplitude_mode: str = "Amplitude in V"
        self.offset_mode: str = "Offset in V"
        self.duty_cycle_mode: str = "Duty cycle in %"

        # Values derived from the GUI parameters in configure()
        self.waveform: Waveform = "SIN"
        self.impedance: Load = "R50"
        self.frequency: float = 1000.0
        self.amplitude: float = 1.0
        self.offset: float = 0.0
        self.duty_cycle: float = 50.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields of the Signal module."""
        return {
            "SweepMode": [
                "None",
                "Frequency in Hz",
                "Period in s",
                "Amplitude in V",
                "Offset in V",
                "Duty cycle in %",
            ],
            "PeriodFrequency": list(PERIOD_FREQUENCY_MODES),
            "PeriodFrequencyValue": 1000,
            "AmplitudeHiLevel": list(AMPLITUDE_MODES),
            "AmplitudeHiLevelValue": 1.0,
            "OffsetLoLevel": list(OFFSET_MODES),
            "OffsetLoLevelValue": 0.0,
            "DutyCyclePulseWidth": list(DUTY_CYCLE_MODES),
            "DutyCyclePulseWidthValue": 50,
            "Waveform": list(WAVEFORMS),
            "Impedance": list(IMPEDANCES),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections; the values are converted to numbers in configure().

        SweepMode is deliberately not read: the driver has never applied sweep values, and reading it would add
        commands to apply() (see "Known limitations" in doc/description.md). self.sweep_mode stays "None".
        """
        self.gui_parameters = dict(parameters)
        self.waveform_label = parameters.get("Waveform", "Sinus")
        self.impedance_label = parameters.get("Impedance", "50 Ohm")
        self.period_frequency_mode = parameters.get("PeriodFrequency", "Frequency in Hz")
        self.amplitude_mode = parameters.get("AmplitudeHiLevel", "Amplitude in V")
        self.offset_mode = parameters.get("OffsetLoLevel", "Offset in V")
        self.duty_cycle_mode = parameters.get("DutyCyclePulseWidth", "Duty cycle in %")

    def initialize(self) -> None:
        """Clear the status of the instrument.

        No reset (*RST or SYST:PRES): the Scope and SpectrumAnalyzer drivers of the same oscilloscope may be in use at
        the same time, and options left as they are must stay as set on the instrument.
        """
        self.clear_status()

    def configure(self) -> None:
        """Convert and check the GUI values, then write load, waveform, amplitude, offset, frequency and duty cycle."""
        self.waveform = self._lookup("Waveform", self.waveform_label, WAVEFORMS)
        self.impedance = self._lookup("Impedance", self.impedance_label, IMPEDANCES)
        frequency_mode = self._lookup("PeriodFrequency", self.period_frequency_mode, PERIOD_FREQUENCY_MODES)
        self._lookup("AmplitudeHiLevel", self.amplitude_mode, AMPLITUDE_MODES)
        self._lookup("OffsetLoLevel", self.offset_mode, OFFSET_MODES)
        self._lookup("DutyCyclePulseWidth", self.duty_cycle_mode, DUTY_CYCLE_MODES)

        period_frequency = self._number("PeriodFrequencyValue", 1000, frequency_mode.capitalize())
        if frequency_mode == "period":
            if period_frequency <= 0:
                msg = f"Period must be greater than 0 s, not {period_frequency} s."
                raise ValueError(msg)
            self.frequency = 1 / period_frequency
        else:
            self.frequency = period_frequency
        self.amplitude = self._number("AmplitudeHiLevelValue", 1.0, "Amplitude")
        self.offset = self._number("OffsetLoLevelValue", 0.0, "Offset")
        self.duty_cycle = self._number("DutyCyclePulseWidthValue", 50, "Duty cycle")

        self.set_impedance(self.impedance)
        self.set_waveform(self.waveform)
        self.set_amplitude(self.amplitude)
        self.set_offset(self.offset)
        self.set_frequency(self.frequency)
        self.set_duty_cycle(self.duty_cycle)

    def poweron(self) -> None:
        """Switch the output of the function generator on."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the output of the function generator off."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the new sweep value of the selected sweep mode."""
        quantity = SWEEP_MODES.get(self.sweep_mode, "none")
        if quantity == "none":
            return

        value = float(self.value)
        if quantity == "frequency":
            self.set_frequency(value)
        elif quantity == "period":
            self.set_frequency(1 / value)
        elif quantity == "amplitude":
            self.set_amplitude(value)
        elif quantity == "offset":
            self.set_offset(value)
        elif quantity == "duty_cycle":
            self.set_duty_cycle(value)

    # Communication commands, one per instrument command

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def clear_status(self) -> None:
        """Clear the status registers and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command(returns=("error_count",), reads="state")
    def get_error_count(self) -> int:
        """Return the number of entries in the error queue."""
        return int(self.port.query("SYST:ERR:COUN?"))

    @command(returns=("error_codes",), reads="state")
    def get_error_codes(self) -> list[str]:
        """Return the codes of all entries in the error queue and clear it."""
        return self.port.query("SYST:ERR:CODE:ALL?").split(",")

    @command(composite=True)
    def read_errors(self) -> None:
        """Read out all entries of the error queue and write their codes to the debug output."""
        if self.get_error_count() > 0:
            for error_code in self.get_error_codes():
                debug("Signal R&S RTx error:", error_code)

    @command
    def set_impedance(self, impedance: Load) -> None:
        """Set the load the waveform is calculated for: 50 Ohm (R50) or high impedance (HIGH)."""
        self.port.write(f"WGEN:OUTP:LOAD {impedance}")

    @command
    def set_waveform(self, waveform: Waveform) -> None:
        """Set the function of the generator."""
        self.port.write(f"WGEN:FUNC {waveform}")

    @command
    def set_amplitude(self, amplitude: Annotated[Volts, Range(0.06, 6.0)]) -> None:
        """Set the peak-to-peak amplitude of the generator."""
        self.port.write(f"WGEN:VOLT {amplitude}")

    @command
    def set_offset(self, offset: Annotated[Volts, Range(-3.0, 3.0)]) -> None:
        """Set the DC offset of the generator."""
        self.port.write(f"WGEN:VOLT:OFFS {offset}")

    @command
    def set_frequency(self, frequency: Annotated[Hertz, Range(1e-6, 1e6)]) -> None:
        """Set the frequency of the generator; the instrument limit depends on the function (see the data sheet)."""
        self.port.write(f"WGEN:FREQ {frequency}")

    @command
    def set_duty_cycle(self, duty_cycle: Annotated[Percent, Range(10.0, 90.0)]) -> None:
        """Set the duty cycle of the pulse function."""
        self.port.write(f"WGEN:FUNC:PULS:DCYC {duty_cycle}")

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output of the function generator on (True) or off (False)."""
        self.port.write(f"WGEN:OUTP {'ON' if output else 'OFF'}")

    # Helpers

    def _lookup(self, key: str, label: str, options: dict[str, Any]) -> Any:  # noqa: ANN401
        """Return the entry of a GUI option, or raise naming the allowed options."""
        if label not in options:
            msg = f"{key} '{label}' is not supported. Choose one of: {', '.join(options)}."
            raise ValueError(msg)
        return options[label]

    def _number(self, key: str, default: float, name: str) -> float:
        """Return a numeric GUI value as float, or raise naming the field."""
        value = self.gui_parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{name} must be a number, not '{value}'."
            raise ValueError(msg) from None
