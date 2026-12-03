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
# * Module: Signal
# * Instrument: Keysight 81150A, 81160A

"""SweepMe! Signal driver for the Keysight 81150A and 81160A pulse function arbitrary noise generators."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Channel = Annotated[int, Selector(), Range(1, 2)]
Hertz = Annotated[float, Unit("Hz")]
Volts = Annotated[float, Unit("V")]
Seconds = Annotated[float, Unit("s")]
Percent = Annotated[float, Unit("%")]
Degrees = Annotated[float, Unit("deg")]
WaveformType = Literal["SIN", "SINusoid", "SQU", "SQUare", "RAMP", "PULS", "PULSe", "NOIS", "NOISe", "DC", "USER"]

# The Signal module matches some of these labels by their exact string: never reword them
SWEEP_MODES: list[str] = [
    "Frequency in Hz",
    "Period in s",
    "Amplitude in V",
    "HiLevel in V",
    "Offset in V",
    "LoLevel in V",
    "Pulse width in s",
    "Duty cycle in %",
    "Delay in s",
    "Phase in deg",
    "None",
]

# Units of the returned variable; every other sweep mode reports "V", as the driver always did
SWEEP_MODE_UNITS: dict[str, str] = {"Frequency in Hz": "Hz", "Period in s": "s"}

# GUI label -> internal name of the quantity the value field holds
PERIOD_OR_FREQUENCY: dict[str, str] = {"Frequency in Hz": "frequency", "Period in s": "period"}
AMPLITUDE_OR_HIGH_LEVEL: dict[str, str] = {"Amplitude in V": "amplitude", "HiLevel in V": "high level"}
OFFSET_OR_LOW_LEVEL: dict[str, str] = {"Offset in V": "offset", "LoLevel in V": "low level"}
DELAY_OR_PHASE: dict[str, str] = {"Phase in deg": "phase", "Delay in s": "delay"}
DUTY_CYCLE_OR_PULSE_WIDTH: dict[str, str] = {"Duty cycle in %": "duty cycle", "Pulse width in s": "pulse width"}

# GUI label -> instrument spelling
WAVEFORMS: dict[str, str] = {
    "Sine": "SIN",
    "Square": "SQU",
    "Ramp": "RAMP",
    "Pulse": "PULS",
    "Noise": "NOIS",
    "DC": "DC",
}
IMPEDANCES: dict[str, str] = {"High-Z": "MAX", "50 Ohm": "50"}
CHANNELS: dict[str, int] = {"Ch1": 1, "Ch2": 2}


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def gui_float(parameters: dict[str, Any], key: str, default: float) -> float:
    """Return a GUI value as float, or raise a ValueError naming the field."""
    value = parameters.get(key, default)
    try:
        return float(value)
    except (ValueError, TypeError) as e:
        msg = f"The value of {key} must be a number, not '{value}'."
        raise ValueError(msg) from e


class Device(EmptyDevice):
    """Driver for the Keysight 81150A and 81160A pulse function arbitrary noise generators."""

    def __init__(self) -> None:
        """Define the returned variable and the port."""
        super().__init__()

        self.shortname = "811x0A"

        self.variables = ["Frequency in"]
        self.units = ["Hz"]
        self.plottype = [True]  # True to plot data
        self.savetype = [True]  # True to save data

        self.port_manager = True
        self.port_types = ["USB", "GPIB", "TCPIP"]
        self.port_properties = {
            "timeout": 1,
        }

        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "Frequency in Hz"

        # converted in configure() and updated by apply()
        self.channel: int = 1
        self.waveform: str = "Sine"
        self.waveform_type: str = "SIN"
        self.period_or_frequency: str = "frequency"
        self.period_frequency_value: float = 1000.0
        self.amplitude_or_high_level: str = "amplitude"
        self.amplitude_high_level_value: float = 1.0
        self.offset_or_low_level: str = "offset"
        self.offset_low_level_value: float = 0.0
        self.delay_or_phase: str = "phase"
        self.delay_phase_value: float = 0.0
        self.duty_cycle_or_pulse_width: str = "duty cycle"
        self.duty_cycle_pulse_width_value: float = 50.0
        self.impedance: str = "MAX"

        self.frequency: float = float("nan")
        self.amplitude: float = float("nan")
        self.offset: float = float("nan")
        self.phase: float = float("nan")
        self.sweep_value: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": SWEEP_MODES,
            "PeriodFrequency": list(PERIOD_OR_FREQUENCY),
            "PeriodFrequencyValue": 1000,
            "AmplitudeHiLevel": list(AMPLITUDE_OR_HIGH_LEVEL),
            "AmplitudeHiLevelValue": 1.0,
            "OffsetLoLevel": list(OFFSET_OR_LOW_LEVEL),
            "OffsetLoLevelValue": 0.0,
            "DelayPhase": list(DELAY_OR_PHASE),
            "DelayPhaseValue": 0,
            "DutyCyclePulseWidth": list(DUTY_CYCLE_OR_PULSE_WIDTH),
            "DutyCyclePulseWidthValue": 50,
            "Waveform": list(WAVEFORMS),
            "Impedance": list(IMPEDANCES),
            "Channel": list(CHANNELS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variable; configure() converts and checks the values."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", "Frequency in Hz")

        if self.sweep_mode == "None":
            self.variables = []
            self.units = []
            self.plottype = []
            self.savetype = []
        else:
            # the variable keeps the name it always had: the label up to its last space, e.g. "Frequency in"
            self.variables = [self.sweep_mode[: self.sweep_mode.rfind(" ")]]
            self.units = [SWEEP_MODE_UNITS.get(self.sweep_mode, "V")]
            self.plottype = [True]
            self.savetype = [True]

    def configure(self) -> None:
        """Convert and check the GUI values, then set up the waveform."""
        parameters = self.gui_parameters

        if self.sweep_mode not in SWEEP_MODES:
            msg = f"SweepMode '{self.sweep_mode}' is not supported. Choose one of {SWEEP_MODES}."
            raise ValueError(msg)
        self.channel = lookup(CHANNELS, "Channel", parameters.get("Channel", "Ch1"))
        self.waveform = parameters.get("Waveform", "Sine")
        self.waveform_type = lookup(WAVEFORMS, "Waveform", self.waveform)
        self.impedance = lookup(IMPEDANCES, "Impedance", parameters.get("Impedance", "High-Z"))

        self.period_or_frequency = lookup(
            PERIOD_OR_FREQUENCY,
            "PeriodFrequency",
            parameters.get("PeriodFrequency", "Frequency in Hz"),
        )
        self.period_frequency_value = gui_float(parameters, "PeriodFrequencyValue", 1000.0)
        if self.period_or_frequency == "period" and self.period_frequency_value <= 0:
            msg = f"The period must be greater than 0 s, not {self.period_frequency_value} s."
            raise ValueError(msg)
        self.amplitude_or_high_level = lookup(
            AMPLITUDE_OR_HIGH_LEVEL,
            "AmplitudeHiLevel",
            parameters.get("AmplitudeHiLevel", "Amplitude in V"),
        )
        self.amplitude_high_level_value = gui_float(parameters, "AmplitudeHiLevelValue", 1.0)
        self.offset_or_low_level = lookup(
            OFFSET_OR_LOW_LEVEL,
            "OffsetLoLevel",
            parameters.get("OffsetLoLevel", "Offset in V"),
        )
        self.offset_low_level_value = gui_float(parameters, "OffsetLoLevelValue", 0.0)
        self.delay_or_phase = lookup(DELAY_OR_PHASE, "DelayPhase", parameters.get("DelayPhase", "Phase in deg"))
        self.delay_phase_value = gui_float(parameters, "DelayPhaseValue", 0.0)
        self.duty_cycle_or_pulse_width = lookup(
            DUTY_CYCLE_OR_PULSE_WIDTH,
            "DutyCyclePulseWidth",
            parameters.get("DutyCyclePulseWidth", "Duty cycle in %"),
        )
        self.duty_cycle_pulse_width_value = gui_float(parameters, "DutyCyclePulseWidthValue", 50.0)

        # The manual (page 110) distinguishes the output impedance and the expected load impedance; this driver sets
        # the expected load (OUTP:LOAD).
        self.set_source_impedance(self.channel, self.impedance)
        self.set_autorange_on(self.channel)

        self._update_frequency_amplitude_offset()
        self.apply_waveform(self.channel, self.waveform_type, self.frequency, self.amplitude, self.offset)

        if self.waveform == "Pulse":
            self._set_pulse_timing()
        elif self.waveform == "Square" and self.duty_cycle_or_pulse_width == "duty cycle":
            self.set_square_duty_cycle(self.channel, self.duty_cycle_pulse_width_value)

        if self.delay_or_phase == "delay":
            self.phase = self.delay_phase_value * self.frequency * 360.0
        else:
            self.phase = self.delay_phase_value

        if self.waveform_type != "DC":
            self.set_phase(self.channel, self.phase)

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output(self.channel, output=True)

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output(self.channel, output=False)

    def apply(self) -> None:
        """Set the new sweep value."""
        if self.sweep_mode == "None":
            return

        try:
            value = float(self.value)
        except (ValueError, TypeError) as e:
            msg = f"The sweep value must be a number, not '{self.value}'."
            raise ValueError(msg) from e
        self.sweep_value = value
        self._store_sweep_value(value)

        self._update_frequency_amplitude_offset()
        self.set_frequency(self.channel, self.frequency)
        self.set_amplitude(self.channel, self.amplitude)
        self.set_offset(self.channel, self.offset)

        if self.waveform == "Pulse":
            self._set_pulse_timing()
        elif self.waveform == "Square" and self.sweep_mode == "Duty cycle in %":
            self.set_square_duty_cycle(self.channel, value)

        if self.sweep_mode == "Delay in s":
            self.phase = value * self.frequency * 360.0
            self.set_phase(self.channel, self.phase)
        elif self.sweep_mode == "Phase in deg":
            self.phase = value
            self.set_phase(self.channel, self.phase)

    def call(self) -> list[float]:
        """Return the applied value of the swept quantity."""
        if self.sweep_mode == "None":
            return []

        # The reply reads e.g. SIN +5.0000000000000E+03,+3.0000000000000E+00,-2.5000000000000E+00
        reply = self.inquiry_waveform(self.channel).strip().strip('"')
        frequency, amplitude, offset = map(float, reply[reply.find("+") :].split(","))

        if self.sweep_mode == "Frequency in Hz":
            return_value = frequency
        elif self.sweep_mode == "Period in s":
            return_value = 1.0 / frequency
        elif self.sweep_mode == "Amplitude in V":
            return_value = amplitude
        elif self.sweep_mode == "HiLevel in V":
            return_value = offset + amplitude / 2.0
        elif self.sweep_mode == "Offset in V":
            return_value = offset
        elif self.sweep_mode == "LoLevel in V":
            return_value = offset - amplitude / 2.0
        else:
            # duty cycle, pulse width, delay and phase are not read back
            return_value = self.sweep_value

        return [return_value]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command(returns=("options",), reads="state")
    def get_options(self) -> str:
        """Return the options installed in the instrument (*OPT?)."""
        return self.port.query("*OPT?")

    @command
    def reset_instrument(self) -> None:
        """Reset the instrument to its default settings (*RST)."""
        self.port.write("*RST")

    @command
    def set_display_on(self) -> None:
        """Switch the front panel display on."""
        self.port.write(":DISP ON")

    @command
    def set_display_off(self) -> None:
        """Switch the front panel display off, which makes programming faster according to the manual."""
        self.port.write(":DISP OFF")

    @command(composite=True)
    def set_display(self, display: bool) -> None:
        """Switch the front panel display on or off."""
        if display:
            self.set_display_on()
        else:
            self.set_display_off()

    @command
    def set_text(self, text: str) -> None:
        """Show a text on the front panel display."""
        self.port.write(f"DISP:TEXT '{text}'")

    @command
    def clear_text(self) -> None:
        """Clear the text shown on the front panel display; switch the display on afterwards."""
        self.port.write("DISP:TEXT:CLE")

    @command
    def set_local_on(self) -> None:
        """Activate the local front panel."""
        self.port.write("SYST:COMM:RLST LOC")

    @command
    def set_output_on(self, channel: Channel) -> None:
        """Switch the front panel output connector of the channel on."""
        self.port.write(f"OUTP{channel} ON")

    @command
    def set_output_off(self, channel: Channel) -> None:
        """Switch the front panel output connector of the channel off."""
        self.port.write(f"OUTP{channel} OFF")

    @command(composite=True)
    def set_output(self, channel: Channel, output: bool) -> None:
        """Switch the front panel output connector of the channel on or off."""
        if output:
            self.set_output_on(channel)
        else:
            self.set_output_off(channel)

    @command(warnings="Switches the output of the channel on.")
    def apply_waveform(
        self,
        channel: Channel,
        waveform_type: WaveformType,
        frequency: Hertz,
        amplitude: Volts,
        offset: Volts,
    ) -> None:
        """Apply a waveform with frequency, amplitude and offset (APPL).

        The instrument also switches to continuous mode and voltage autorange, sets the duty cycle of a square wave
        to 50 % and the symmetry of a ramp to 100 %.
        """
        self.port.write(f"SOUR{channel}:APPL:{waveform_type} {frequency}, {amplitude}, {offset}")

    @command(returns=("applied_waveform",), reads="setpoint")
    def inquiry_waveform(self, channel: Channel) -> str:
        """Return the waveform, frequency, amplitude and offset of the channel as the instrument answers them."""
        return self.port.query(f"SOUR{channel}:APPL?")

    # check_driver: ignore DC010 - apply_waveform sets the same quantity, both are recorded as one series
    @command
    def set_frequency(self, channel: Channel, frequency: Hertz) -> None:
        """Set the frequency."""
        self.port.write(f"SOUR{channel}:FREQ {frequency}")

    # check_driver: ignore DC010 - apply_waveform sets the same quantity, both are recorded as one series
    @command
    def set_amplitude(self, channel: Channel, amplitude: Volts) -> None:
        """Set the amplitude."""
        self.port.write(f"SOUR{channel}:VOLT {amplitude}")

    # check_driver: ignore DC010 - apply_waveform sets the same quantity, both are recorded as one series
    @command
    def set_offset(self, channel: Channel, offset: Volts) -> None:
        """Set the offset."""
        self.port.write(f"SOUR{channel}:VOLT:OFFS {offset}")

    @command
    def set_pulse_width(self, channel: Channel, pulse_width: Seconds) -> None:
        """Set the pulse width; only for the pulse waveform."""
        self.port.write(f"SOUR{channel}:FUNC:PULS:WIDT {pulse_width} ")

    @command
    def set_pulse_duty_cycle(self, channel: Channel, pulse_duty_cycle: Percent) -> None:
        """Set the duty cycle of the pulse waveform."""
        self.port.write(f"SOUR{channel}:FUNC:PULS:DCYC {pulse_duty_cycle} ")

    @command
    def set_square_duty_cycle(self, channel: Channel, square_duty_cycle: Percent) -> None:
        """Set the duty cycle of the square waveform."""
        self.port.write(f"SOUR{channel}:FUNC:SQU:DCYC {square_duty_cycle} ")

    @command
    def set_phase(self, channel: Channel, phase: Degrees) -> None:
        """Set the phase; not for the DC waveform."""
        self.port.write(f"SOUR{channel}:PHAS {phase} DEG")

    @command
    def set_source_impedance(self, channel: Channel, impedance: str) -> None:
        """Set the expected load impedance of the output, e.g. '50' or 'MAX' for high impedance (OUTP:LOAD)."""
        self.port.write(f"OUTP{channel}:LOAD {impedance}")

    @command
    def set_autorange_on(self, channel: Channel) -> None:
        """Switch the voltage autorange on."""
        self.port.write(f"SOUR{channel}:VOLT:RANG:AUTO ON")

    # --- Helpers ---

    def _store_sweep_value(self, value: float) -> None:
        """Store the sweep value in the pair of values it belongs to, e.g. a swept period as frequency."""
        if self.sweep_mode == "Frequency in Hz":
            self.period_or_frequency = "frequency"
            self.period_frequency_value = value
        elif self.sweep_mode == "Period in s":
            if value <= 0:
                msg = f"The period must be greater than 0 s, not {value} s."
                raise ValueError(msg)
            self.period_or_frequency = "frequency"
            self.period_frequency_value = 1.0 / value
        elif self.sweep_mode == "Amplitude in V":
            self.amplitude_or_high_level = "amplitude"
            self.amplitude_high_level_value = value
        elif self.sweep_mode == "HiLevel in V":
            self.amplitude_or_high_level = "high level"
            self.amplitude_high_level_value = value
        elif self.sweep_mode == "Offset in V":
            self.offset_or_low_level = "offset"
            self.offset_low_level_value = value
        elif self.sweep_mode == "LoLevel in V":
            self.offset_or_low_level = "low level"
            self.offset_low_level_value = value
        elif self.sweep_mode == "Pulse width in s":
            self.duty_cycle_or_pulse_width = "pulse width"
            self.duty_cycle_pulse_width_value = value
        elif self.sweep_mode == "Duty cycle in %":
            self.duty_cycle_or_pulse_width = "duty cycle"
            self.duty_cycle_pulse_width_value = value

    def _update_frequency_amplitude_offset(self) -> None:
        """Compute frequency, amplitude and offset from the selected pairs of values."""
        if self.period_or_frequency == "period":
            self.frequency = 1.0 / self.period_frequency_value
        else:
            self.frequency = self.period_frequency_value

        if self.amplitude_or_high_level == "amplitude":
            self.amplitude = self.amplitude_high_level_value
            if self.offset_or_low_level == "offset":
                self.offset = self.offset_low_level_value
            else:
                self.offset = self.amplitude_high_level_value / 2.0 + self.offset_low_level_value
        elif self.offset_or_low_level == "offset":
            self.amplitude = (self.amplitude_high_level_value - self.offset_low_level_value) * 2.0
            self.offset = self.offset_low_level_value
        else:
            self.amplitude = self.amplitude_high_level_value - self.offset_low_level_value
            self.offset = (self.amplitude_high_level_value + self.offset_low_level_value) / 2.0

    def _set_pulse_timing(self) -> None:
        """Send the pulse width or the duty cycle of the pulse waveform, as selected."""
        if self.duty_cycle_or_pulse_width == "pulse width":
            self.set_pulse_width(self.channel, self.duty_cycle_pulse_width_value)
        else:
            self.set_pulse_duty_cycle(self.channel, self.duty_cycle_pulse_width_value)
