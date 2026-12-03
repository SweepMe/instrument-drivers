# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2019-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: HP 8114A

# The protection limits are switched off.
# It can happen that the pulse generator does not switch off after the measurement for unknown reason.

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Seconds = Annotated[float, Unit("s")]
Hertz = Annotated[float, Unit("Hz")]
Volts = Annotated[float, Unit("V")]
Degrees = Annotated[float, Unit("deg")]
Percent = Annotated[float, Unit("%")]

Polarity = Literal["POS", "NEG"]
# the load the output levels refer to: 50 Ohm or high impedance (999 kOhm)
LoadImpedance = Literal["50OHM", "999KOHM"]
# the quantity kept constant when the load changes: voltage or current
HoldQuantity = Literal["VOLT", "CURR"]

# GUI label: name of the setter and the getter. SweepMode writes pulse width and duty cycle with a space, the
# DutyCyclePulseWidth field without one; both spellings are accepted.
QUANTITIES = {
    "Period [s]": ("set_period", "get_period"),
    "Frequency [Hz]": ("set_frequency", "get_frequency"),
    "HiLevel [V]": ("set_high_level", "get_high_level"),
    "LoLevel [V]": ("set_low_level", "get_low_level"),
    "Phase [deg]": ("set_phase", "get_phase"),
    "Delay [s]": ("set_delay", "get_delay"),
    "PulseWidth [s]": ("set_pulse_width", "get_pulse_width"),
    "Pulse width [s]": ("set_pulse_width", "get_pulse_width"),
    "DutyCycle [%]": ("set_duty_cycle", "get_duty_cycle"),
    "Duty cycle [%]": ("set_duty_cycle", "get_duty_cycle"),
}

IMPEDANCES: dict[str, LoadImpedance] = {
    "50 Ohm": "50OHM",
    "High-Z": "999KOHM",
}


class Device(EmptyDevice):
    """Driver for the HP 8114A pulse generator."""

    def __init__(self) -> None:
        """Define the port and the default parameters."""
        super().__init__()

        self.shortname = "HP8114A"

        self.idlevalue = None

        self.variables = []
        self.units = []
        self.plottype = []  # True to plot data
        self.savetype = []  # True to save data

        self.port_manager = True
        self.port_types = ["GPIB"]

        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "None"
        self.waveform: str = "Pulse positive"
        self.periodfrequency: str = "Frequency [Hz]"
        self.periodfrequencyvalue: float = 1000.0
        self.hilevelvalue: float = 1.0
        self.lolevelvalue: float = 0.0
        self.delayphase: str = "Phase [deg]"
        self.delayphasevalue: float = 0.0
        self.dutycyclepulsewidth: str = "DutyCycle [%]"
        self.dutycyclepulsewidthvalue: float = 50.0
        self.impedance: str = "50 Ohm"
        self.measured_value: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": [
                "None",
                "Frequency [Hz]",
                "Period [s]",
                "HiLevel [V]",
                "LoLevel [V]",
                "Phase [deg]",
                "Delay [s]",
                "Pulse width [s]",
                "Duty cycle [%]",
            ],
            "Waveform": ["Pulse positive", "Pulse negative"],
            "PeriodFrequency": ["Frequency [Hz]", "Period [s]"],
            "AmplitudeHiLevel": ["HiLevel [V]"],
            "OffsetLoLevel": ["LoLevel [V]"],
            "DelayPhase": ["Phase [deg]", "Delay [s]"],
            "PeriodFrequencyValue": 1000,
            "AmplitudeHiLevelValue": 1.0,
            "OffsetLoLevelValue": 0.0,
            "DelayPhaseValue": 0,
            "DutyCyclePulseWidth": ["DutyCycle [%]", "PulseWidth [s]"],
            "DutyCyclePulseWidthValue": 50,
            "Impedance": ["50 Ohm", "High-Z"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the variable of the swept quantity."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.waveform = parameters.get("Waveform", "Pulse positive")
        self.periodfrequency = parameters.get("PeriodFrequency", "Frequency [Hz]")
        self.delayphase = parameters.get("DelayPhase", "Phase [deg]")
        self.dutycyclepulsewidth = parameters.get("DutyCyclePulseWidth", "DutyCycle [%]")
        self.impedance = parameters.get("Impedance", "50 Ohm")

        if self.sweep_mode == "None":
            self.variables = []
            self.units = []
            self.plottype = []
            self.savetype = []
        else:
            # The released variable name is the first word of the label ("Pulse width [s]" -> "Pulse", unit "s"); saved
            # sequences refer to it, so it stays. The unit is the text in the brackets.
            label, _, unit = self.sweep_mode.partition(" [")
            self.variables = [label.split(" ")[0]]
            self.units = [unit.rstrip("]")]
            self.plottype = [True]  # True to plot data
            self.savetype = [True]  # True to save data

    def initialize(self) -> None:
        """Reset the instrument and switch the voltage limits off."""
        self.reset()
        self.select_positive_output()
        self.set_voltage_limits(False)

    def deinitialize(self) -> None:
        """Press the LOCAL key."""
        self.go_to_local()

    def configure(self) -> None:
        """Check the parameters and set polarity, load, timing and levels."""
        self.periodfrequencyvalue = float(self.gui_parameters.get("PeriodFrequencyValue", 1000))
        self.hilevelvalue = float(self.gui_parameters.get("AmplitudeHiLevelValue", 1.0))
        self.lolevelvalue = float(self.gui_parameters.get("OffsetLoLevelValue", 0.0))
        self.delayphasevalue = float(self.gui_parameters.get("DelayPhaseValue", 0))
        self.dutycyclepulsewidthvalue = float(self.gui_parameters.get("DutyCyclePulseWidthValue", 50))
        for name, value, options in [
            ("SweepMode", self.sweep_mode, ["None", *QUANTITIES]),
            ("PeriodFrequency", self.periodfrequency, QUANTITIES),
            ("DelayPhase", self.delayphase, QUANTITIES),
            ("DutyCyclePulseWidth", self.dutycyclepulsewidth, QUANTITIES),
            ("Impedance", self.impedance, IMPEDANCES),
        ]:
            if value not in options:
                msg = f"{name} '{value}' is not supported. Use one of {list(options)}."
                raise ValueError(msg)

        self.set_polarity("NEG" if self.waveform == "Pulse negative" else "POS")
        self.set_load_impedance(IMPEDANCES[self.impedance])
        self._set_quantity(self.periodfrequency, self.periodfrequencyvalue)

        # Voltage system
        self.set_hold("VOLT")
        self.set_high_level(self.hilevelvalue)
        self.set_low_level(self.lolevelvalue)

        self._set_quantity(self.delayphase, self.delayphasevalue)
        self._set_quantity(self.dutycyclepulsewidth, self.dutycyclepulsewidthvalue)

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the swept quantity."""
        if self.sweep_mode != "None":
            self._set_quantity(self.sweep_mode, float(self.value))

    def measure(self) -> None:
        """Read back the swept quantity."""
        if self.sweep_mode != "None":
            self.measured_value = getattr(self, QUANTITIES[self.sweep_mode][1])()

    def call(self) -> list[float]:
        """Return the swept quantity as set in the instrument."""
        if self.sweep_mode == "None":
            return []
        return [self.measured_value]

    # --- Helpers ---

    def _set_quantity(self, label: str, value: float) -> None:
        """Set a quantity given by its GUI label, e.g. 'Frequency [Hz]'."""
        getattr(self, QUANTITIES[label][0])(value)

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command(kind="run")
    def reset(self) -> None:
        """Reset the instrument to its default settings."""
        self.port.write("*RST")

    @command(kind="run")
    def select_positive_output(self) -> None:
        """Send :OUTP:POS, which the driver always sent at the start; it is not the pulse polarity (set_polarity)."""
        self.port.write(":OUTP:POS")

    @command
    def set_voltage_limits(self, voltage_limits: bool) -> None:
        """Switch the protection limits of the output voltage on or off."""
        self.port.write(f":VOLT:LIM:STAT {'ON' if voltage_limits else 'OFF'}")

    @command(kind="run")
    def go_to_local(self) -> None:
        """Press the LOCAL key to return to local operation."""
        # figure out why it does not go back to LOCAL
        self.port.write(":SYST:KEY 19")

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output on or off."""
        self.port.write(f":OUTP {'ON' if output else 'OFF'}")

    @command
    def set_polarity(self, polarity: Polarity) -> None:
        """Set the pulse polarity: positive or negative pulses."""
        self.port.write(f"OUTP:POL {polarity}")

    @command
    def set_load_impedance(self, load_impedance: LoadImpedance) -> None:
        """Set the load the output levels refer to."""
        self.port.write(f":OUTP:IMP:EXT {load_impedance}")

    @command
    def set_hold(self, hold: HoldQuantity) -> None:
        """Set whether voltage or current levels are kept when the load changes."""
        self.port.write(f":HOLD {hold}")

    @command
    def set_period(self, period: Seconds) -> None:
        """Set the pulse period in s."""
        self.port.write(f":PULS:PER {period}S")

    @command(returns=("period",), reads="setpoint")
    def get_period(self) -> Seconds:
        """Return the pulse period in s."""
        return float(self.port.query(":PULS:PER?"))

    @command
    def set_frequency(self, frequency: Hertz) -> None:
        """Set the pulse frequency in Hz."""
        self.port.write(f"FREQ {frequency}")

    @command(returns=("frequency",), reads="setpoint")
    def get_frequency(self) -> Hertz:
        """Return the pulse frequency in Hz."""
        return float(self.port.query("FREQ?"))

    @command
    def set_high_level(self, high_level: Volts) -> None:
        """Set the high level in V."""
        self.port.write(f":VOLT:HIGH {high_level}V")

    @command(returns=("high_level",), reads="setpoint")
    def get_high_level(self) -> Volts:
        """Return the high level in V."""
        return float(self.port.query(":VOLT:HIGH?"))

    @command
    def set_low_level(self, low_level: Volts) -> None:
        """Set the low level in V."""
        self.port.write(f":VOLT:LOW {low_level}V")

    @command(returns=("low_level",), reads="setpoint")
    def get_low_level(self) -> Volts:
        """Return the low level in V."""
        return float(self.port.query(":VOLT:LOW?"))

    @command
    def set_phase(self, phase: Degrees) -> None:
        """Set the phase in degrees."""
        self.port.write(f"PHAS {phase}")

    @command(returns=("phase",), reads="setpoint")
    def get_phase(self) -> Degrees:
        """Return the phase in degrees."""
        return float(self.port.query("PHAS?"))

    @command
    def set_delay(self, delay: Seconds) -> None:
        """Set the pulse delay in s."""
        self.port.write(f":PULS:DEL {delay}S")

    @command(returns=("delay",), reads="setpoint")
    def get_delay(self) -> Seconds:
        """Return the pulse delay in s."""
        return float(self.port.query(":PULS:DEL?"))

    @command
    def set_pulse_width(self, pulse_width: Seconds) -> None:
        """Set the pulse width in s."""
        self.port.write(f":PULS:WIDT {pulse_width}S")

    @command(returns=("pulse_width",), reads="setpoint")
    def get_pulse_width(self) -> Seconds:
        """Return the pulse width in s."""
        return float(self.port.query(":PULS:WIDT?"))

    @command
    def set_duty_cycle(self, duty_cycle: Percent) -> None:
        """Set the duty cycle in %."""
        self.port.write(f":PULS:DCYC {duty_cycle}")

    @command(returns=("duty_cycle",), reads="setpoint")
    def get_duty_cycle(self) -> Percent:
        """Return the duty cycle in %."""
        return float(self.port.query(":PULS:DCYC?"))
