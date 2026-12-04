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

# Contribution: We like to thank TU Dresden/Jacob Hille for providing the initial version of this driver.

# SweepMe! driver
# * Module: Signal
# * Instrument: Siglent SDG Series

"""SweepMe! driver for the Siglent SDG series function/arbitrary waveform generators."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Channel = Annotated[int, Selector(), Range(1, 2)]
Hertz = Annotated[float, Unit("Hz")]
Volts = Annotated[float, Unit("V")]
Seconds = Annotated[float, Unit("s")]
Degrees = Annotated[float, Unit("deg")]
DUTY_CYCLE_MIN = 0.0
DUTY_CYCLE_MAX = 100.0
Percent = Annotated[float, Unit("%"), Range(DUTY_CYCLE_MIN, DUTY_CYCLE_MAX)]
Waveform = Literal["Sine", "Square", "Ramp", "Pulse", "Noise", "DC", "Arbitrary"]
Impedance = Literal["High-Z", "50 Ohm"]

# Channel label -> channel number, sent as C1 or C2
CHANNELS: dict[str, int] = {"CH1": 1, "CH2": 2}

SWEEP_MODES: list[str] = [
    "None",
    "Frequency in Hz",
    "Period in s",
    "Amplitude in V",
    "High level in V",
    "Offset in V",
    "Low level in V",
    "Pulse width in s",
    "Duty cycle in %",
    "Delay in s",
    "Phase in deg",
]

# Sweep mode -> unit of the returned sweep value; the other sweep modes return "V"
SWEEP_UNITS: dict[str, str] = {
    "Frequency in Hz": "Hz",
    "Period in s": "s",
    "Duty cycle in %": "%",
}

# Waveform label -> waveform type of the generator (WVTP)
WAVEFORMS: dict[str, str] = {
    "Sine": "SINE",
    "Square": "SQUARE",
    "Ramp": "RAMP",
    "Pulse": "PULSE",
    "Noise": "NOISE",
    "DC": "DC",
    "Arbitrary": "ARB",
}

# Waveform options of the GUI; arbitrary waveforms are not supported yet
WAVEFORM_OPTIONS: list[str] = ["Sine", "Square", "Ramp", "Pulse", "Noise", "DC", "Arbitrary: <file name>"]

# Impedance label -> output load of the generator (OUTP LOAD)
IMPEDANCES: dict[str, str] = {"High-Z": "HZ", "50 Ohm": "50"}

PERIOD_FREQUENCY_TYPES: list[str] = ["Frequency in Hz", "Period in s"]
AMPLITUDE_HI_LEVEL_TYPES: list[str] = ["Amplitude in V", "High level in V", "Mean level in V"]
OFFSET_LO_LEVEL_TYPES: list[str] = ["Offset in V", "Low level in V", "Standard deviation in V"]
DELAY_PHASE_TYPES: list[str] = ["Phase in deg", "Delay in s"]
DUTY_CYCLE_PULSE_WIDTH_TYPES: list[str] = ["Duty cycle in %", "Pulse width in s"]

# Sweep modes that change the amplitude or offset setting and cannot be used with the Noise waveform
LEVEL_SWEEP_MODES: list[str] = ["Amplitude in V", "High level in V", "Offset in V", "Low level in V"]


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


def convert_number(parameters: dict[str, Any], key: str, default: float) -> float:
    """Return the GUI value of key as a float, or raise a ValueError naming the value."""
    value = parameters.get(key, default)
    try:
        return float(value)
    except (TypeError, ValueError):
        msg = f"{key} must be a number, not '{value}'."
        raise ValueError(msg) from None


class Device(EmptyDevice):
    """Driver for the Siglent SDG series function/arbitrary waveform generators."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "SDG Series"

        self.port_manager = True
        self.port_types = ["USB", "TCPIP"]
        self.port_identifications = [""]

        self.variables = []
        self.units = []
        self.plottype = []
        self.savetype = []

        self.gui_parameters: dict[str, Any] = {}

        # Sweep parameters
        self.channel: int = 1
        self.sweep_mode: str = "None"

        # Measurement parameters
        self.waveform: str = "Sine"

        # Frequency / period
        self.period_or_frequency_mode: str = "Frequency in Hz"
        self.period_or_frequency_value: float = 1000.0
        self.frequency: float = 1000.0

        # Amplitude / high level / mean and offset / low level / standard deviation
        self.amplitude_or_high_level_mode: str = "Amplitude in V"
        self.amplitude_or_high_level_value: float = 1.0
        self.amplitude: float = 1.0
        self.offset_or_low_level_mode: str = "Offset in V"
        self.offset_or_low_level_value: float = 0.0
        self.offset: float = 0.0

        # Noise specific
        self.mean: float = 0.0
        self.stdev: float = 0.1

        self.duty_cycle_or_pulse_width_mode: str = "Duty cycle in %"
        self.duty_cycle_or_pulse_width_value: float = 50.0
        self.delay_or_phase_mode: str = "Delay in s"
        self.delay_or_phase_value: float = 0.0
        self.phase: float = 0.0

        self.impedance: str = "High-Z"

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Channel": list(CHANNELS),
            "SweepMode": SWEEP_MODES,
            "PeriodFrequency": PERIOD_FREQUENCY_TYPES,
            "PeriodFrequencyValue": 1000,
            "AmplitudeHiLevel": AMPLITUDE_HI_LEVEL_TYPES,
            "AmplitudeHiLevelValue": 1.0,
            "OffsetLoLevel": OFFSET_LO_LEVEL_TYPES,
            "OffsetLoLevelValue": 0.0,
            # Delay in ms or µs is not offered yet
            "DelayPhase": DELAY_PHASE_TYPES,
            "DelayPhaseValue": 0,
            # Pulse width in ms or µs is not offered yet
            "DutyCyclePulseWidth": DUTY_CYCLE_PULSE_WIDTH_TYPES,
            "DutyCyclePulseWidthValue": 50,
            "Waveform": WAVEFORM_OPTIONS,
            "Impedance": list(IMPEDANCES),
            # "Trigger": ["Not supported yet"]
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        channel = parameters.get("Channel", "CH1")
        self.shortname = f"SDG Series C{channel[-1:]}"

        sweep_mode = parameters.get("SweepMode", "None")
        if sweep_mode == "None":
            self.variables = []
            self.units = []
            self.plottype = []
            self.savetype = []
        else:
            # e.g. "Frequency in Hz" -> variable "Frequency"
            self.variables = [sweep_mode.split(" in")[0]]
            self.units = [SWEEP_UNITS.get(sweep_mode, "V")]
            self.plottype = [True]
            self.savetype = [True]

    def configure(self) -> None:
        """Check the GUI parameters, set the output impedance and the generated signal."""
        parameters = self.gui_parameters
        self.channel = lookup(CHANNELS, "Channel", parameters.get("Channel", "CH1"))
        self.sweep_mode = check_option(SWEEP_MODES, "SweepMode", parameters.get("SweepMode", "None"))

        self.waveform = parameters.get("Waveform", "Sine")
        if self.waveform.startswith("Arbitrary"):
            msg = f"Waveform '{self.waveform}' is not supported yet. Choose one of {list(WAVEFORMS)[:-1]}."
            raise ValueError(msg)
        lookup(WAVEFORMS, "Waveform", self.waveform)
        self.impedance = parameters.get("Impedance", "High-Z")
        lookup(IMPEDANCES, "Impedance", self.impedance)

        self.period_or_frequency_mode = check_option(
            PERIOD_FREQUENCY_TYPES,
            "PeriodFrequency",
            parameters.get("PeriodFrequency", "Frequency in Hz"),
        )
        self.amplitude_or_high_level_mode = check_option(
            AMPLITUDE_HI_LEVEL_TYPES,
            "AmplitudeHiLevel",
            parameters.get("AmplitudeHiLevel", "Amplitude in V"),
        )
        self.offset_or_low_level_mode = check_option(
            OFFSET_LO_LEVEL_TYPES,
            "OffsetLoLevel",
            parameters.get("OffsetLoLevel", "Offset in V"),
        )
        self.duty_cycle_or_pulse_width_mode = check_option(
            DUTY_CYCLE_PULSE_WIDTH_TYPES,
            "DutyCyclePulseWidth",
            parameters.get("DutyCyclePulseWidth", "Duty cycle in %"),
        )
        self.delay_or_phase_mode = check_option(
            DELAY_PHASE_TYPES,
            "DelayPhase",
            parameters.get("DelayPhase", "Phase in deg"),
        )

        self.period_or_frequency_value = convert_number(parameters, "PeriodFrequencyValue", 1000)
        self.amplitude_or_high_level_value = convert_number(parameters, "AmplitudeHiLevelValue", 1.0)
        self.offset_or_low_level_value = convert_number(parameters, "OffsetLoLevelValue", 0.0)
        self.duty_cycle_or_pulse_width_value = convert_number(parameters, "DutyCyclePulseWidthValue", 50)
        self.delay_or_phase_value = convert_number(parameters, "DelayPhaseValue", 0)

        self.check_signal_parameters()

        self.set_impedance(self.channel, self.impedance)
        self.update_generated_signal()

    def poweron(self) -> None:
        """Turn on the output when entering a sequencer branch if it was not already used in the previous branch."""
        self.set_output(self.channel, True)

    def poweroff(self) -> None:
        """Turn off the output when leaving a sequencer branch."""
        self.set_output(self.channel, False)

    def apply(self) -> None:
        """Update the generated signal according to the current sweep value."""
        if self.sweep_mode == "None":
            return

        self.update_signal_parameters_with_sweep_value()
        self.update_generated_signal()

    def call(self) -> float | None:
        """Return the sweep value, or nothing if no sweep mode is chosen."""
        if self.sweep_mode != "None":
            return float(self.value)
        return None

    # --- Convenience functions ---

    def check_signal_parameters(self) -> None:
        """Raise a ValueError for combinations of GUI parameters the generator cannot produce."""
        noise_levels = (
            self.amplitude_or_high_level_mode == "Mean level in V"
            and self.offset_or_low_level_mode == "Standard deviation in V"
        )
        uses_noise_level = (
            self.amplitude_or_high_level_mode == "Mean level in V"
            or self.offset_or_low_level_mode == "Standard deviation in V"
        )
        if self.waveform == "Noise":
            if not noise_levels:
                msg = "Choose 'Mean level in V' and 'Standard deviation in V' for the Noise waveform."
                raise ValueError(msg)
            if self.sweep_mode in LEVEL_SWEEP_MODES:
                msg = f"SweepMode '{self.sweep_mode}' cannot be used with the Noise waveform."
                raise ValueError(msg)
        elif uses_noise_level:
            msg = "'Mean level in V' and 'Standard deviation in V' can only be used with the Noise waveform."
            raise ValueError(msg)

        if self.period_or_frequency_mode == "Period in s" and self.period_or_frequency_value <= 0:
            msg = f"Period must be larger than 0 s, not {self.period_or_frequency_value} s."
            raise ValueError(msg)

        duty_cycle = self.duty_cycle_or_pulse_width_value
        uses_duty_cycle = (
            self.waveform in ("Pulse", "Square") and self.duty_cycle_or_pulse_width_mode == "Duty cycle in %"
        )
        if uses_duty_cycle and not DUTY_CYCLE_MIN <= duty_cycle <= DUTY_CYCLE_MAX:
            msg = f"Duty cycle must be between 0 and 100 %, not {duty_cycle} %."
            raise ValueError(msg)

    def update_generated_signal(self) -> None:
        """Update the generated signal according to the current settings."""
        self.calculate_frequency()
        self.calculate_amplitude_and_offset()
        self.calculate_phase()

        # Set waveform with standard parameters
        if self.waveform not in ["Noise", "DC"]:
            self.set_frequency(self.channel, self.frequency)

            if self.waveform not in ["Pulse"]:
                self.set_phase(self.channel, self.phase)

        self.set_amplitude(self.channel, self.amplitude)
        self.set_offset(self.channel, self.offset)
        self.set_waveform(self.channel, self.waveform)

        # handling parameters only compatible with specific wave types
        if self.waveform == "Noise":
            self.set_noise(self.channel, self.mean, self.stdev)

        elif self.waveform == "Pulse":
            if self.duty_cycle_or_pulse_width_mode.startswith("Pulse width"):
                self.set_pulse_width(self.channel, self.duty_cycle_or_pulse_width_value)
            elif self.duty_cycle_or_pulse_width_mode.startswith("Duty cycle"):
                self.set_duty_cycle(self.channel, self.duty_cycle_or_pulse_width_value)

        elif self.waveform == "Square" and self.duty_cycle_or_pulse_width_mode.startswith("Duty cycle"):
            self.set_duty_cycle(self.channel, self.duty_cycle_or_pulse_width_value)

    def calculate_frequency(self) -> None:
        """Handle frequency and period settings."""
        if self.period_or_frequency_mode.startswith("Period"):
            self.frequency = 1.0 / self.period_or_frequency_value
        else:
            self.frequency = self.period_or_frequency_value

    def calculate_amplitude_and_offset(self) -> None:
        """Handle amplitude/high level and offset/low level settings."""
        if self.amplitude_or_high_level_mode.startswith("Amplitude"):
            self.amplitude = self.amplitude_or_high_level_value

            if self.offset_or_low_level_mode.startswith("Offset"):
                self.offset = self.offset_or_low_level_value
            else:  # Amplitude/2 + Low level
                self.offset = self.amplitude_or_high_level_value / 2.0 + self.offset_or_low_level_value

        elif self.amplitude_or_high_level_mode.startswith("High level"):
            if self.offset_or_low_level_mode.startswith("Offset"):
                # amplitude = (high level - offset) * 2
                self.amplitude = (self.amplitude_or_high_level_value - self.offset_or_low_level_value) * 2.0
                self.offset = self.offset_or_low_level_value
            else:  # Low level
                self.amplitude = self.amplitude_or_high_level_value - self.offset_or_low_level_value
                # offset = (high level + low level) / 2
                self.offset = (self.amplitude_or_high_level_value + self.offset_or_low_level_value) / 2.0

        elif self.amplitude_or_high_level_mode.startswith("Mean"):
            self.mean = self.amplitude_or_high_level_value
            if self.offset_or_low_level_mode.startswith("Standard deviation"):
                self.stdev = self.offset_or_low_level_value

    def calculate_phase(self) -> None:
        """Calculate phase from delay or vice versa."""
        if self.delay_or_phase_mode.startswith("Delay"):
            self.phase = self.delay_or_phase_value * self.frequency * 360.0

        elif self.delay_or_phase_mode.startswith("Phase"):
            self.phase = self.delay_or_phase_value

    def update_signal_parameters_with_sweep_value(self) -> None:  # noqa: C901 - one branch per sweep mode
        """Update the signal parameters according to the current sweep mode and value."""
        if self.sweep_mode.startswith("Frequency"):
            self.period_or_frequency_mode = "Frequency in Hz"
            self.period_or_frequency_value = self.value

        elif self.sweep_mode.startswith("Period"):
            self.period_or_frequency_mode = "Frequency in Hz"
            self.period_or_frequency_value = 1.0 / self.value

        elif self.sweep_mode.startswith("Amplitude"):
            self.amplitude_or_high_level_mode = "Amplitude in V"
            self.amplitude_or_high_level_value = self.value

        elif self.sweep_mode.startswith("High level"):
            self.amplitude_or_high_level_mode = "High level in V"
            self.amplitude_or_high_level_value = self.value

        elif self.sweep_mode.startswith("Offset"):
            self.offset_or_low_level_mode = "Offset in V"
            self.offset_or_low_level_value = self.value

        elif self.sweep_mode.startswith("Low level"):
            self.offset_or_low_level_mode = "Low level in V"
            self.offset_or_low_level_value = self.value

        elif self.sweep_mode.startswith("Pulse width"):
            self.duty_cycle_or_pulse_width_mode = "Pulse width in s"
            self.duty_cycle_or_pulse_width_value = self.value

        elif self.sweep_mode.startswith("Duty cycle"):
            self.duty_cycle_or_pulse_width_mode = "Duty cycle in %"
            self.duty_cycle_or_pulse_width_value = self.value

        elif self.sweep_mode.startswith("Delay"):
            self.delay_or_phase_mode = "Delay in s"
            self.delay_or_phase_value = self.value

        elif self.sweep_mode.startswith("Phase"):
            self.delay_or_phase_mode = "Phase in deg"
            self.delay_or_phase_value = self.value

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the generator."""
        return self.port.query("*IDN?")

    @command
    def set_output(self, channel: Channel, output: bool) -> None:
        """Switch the output of a channel on or off."""
        self.port.write(f"C{channel}:OUTP {'ON' if output else 'OFF'}")

    @command
    def set_impedance(self, channel: Channel, impedance: Impedance) -> None:
        """Set the output load of a channel: High-Z or 50 Ohm."""
        load = lookup(IMPEDANCES, "Impedance", impedance)
        self.port.write(f"C{channel}:OUTP LOAD,{load}")

    @command
    def set_phase(self, channel: Channel, phase: Degrees) -> None:
        """Set the phase of a channel; not available for the DC, Pulse and Noise waveforms."""
        self.port.write(f"C{channel}:BSWV PHSE,{phase}")

    @command
    def set_pulse_width(self, channel: Channel, pulse_width: Seconds) -> None:
        """Set the pulse width of a channel; only available for the Pulse waveform."""
        self.port.write(f"C{channel}:BSWV WIDTH,{pulse_width}")

    @command
    def set_duty_cycle(self, channel: Channel, duty_cycle: Percent) -> None:
        """Set the duty cycle of a channel; only available for the Pulse and Square waveforms."""
        self.port.write(f"C{channel}:BSWV DUTY,{duty_cycle}")

    @command
    def set_frequency(self, channel: Channel, frequency: Hertz) -> None:
        """Set the frequency of a channel."""
        self.port.write(f"C{channel}:BSWV FREQ,{frequency}")

    @command
    def set_amplitude(self, channel: Channel, amplitude: Volts) -> None:
        """Set the peak-to-peak amplitude of a channel."""
        self.port.write(f"C{channel}:BSWV AMP,{amplitude}")

    @command
    def set_offset(self, channel: Channel, offset: Volts) -> None:
        """Set the DC offset of a channel."""
        self.port.write(f"C{channel}:BSWV OFST,{offset}")

    @command
    def set_waveform(self, channel: Channel, waveform: Waveform) -> None:
        """Set the waveform type of a channel; Arbitrary uses the arbitrary waveform selected on the generator."""
        waveform_type = lookup(WAVEFORMS, "Waveform", waveform)
        self.port.write(f"C{channel}:BSWV WVTP,{waveform_type}")

    @command
    def set_noise(self, channel: Channel, mean: Volts, standard_deviation: Volts) -> None:
        """Set mean and standard deviation of the Noise waveform of a channel."""
        self.port.write(f"C{channel}:BSWV MEAN,{mean},STDEV,{standard_deviation}")
