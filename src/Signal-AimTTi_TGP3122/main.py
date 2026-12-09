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
# * Module: Signal
# * Instrument: AIM-TTi TGP3122

"""SweepMe! driver for the AIM-TTi TGP3122 pulse and function generator."""

# ruff: noqa: ARG002  # a command does not send the channel: @command selects it through apply_selectors

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Label, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# What the communication commands take. The instrument keeps the channel selected with CHN.
Channel = Annotated[int, Selector(stateful=True), Range(1, 2)]
Waveform = Literal["SINE", "SQUARE", "RAMP", "PULSE", "DOUBLEPULSE", "NOISE", "ARB", "TRIANG"]
Seconds = Annotated[float, Unit("s")]
Hertz = Annotated[float, Unit("Hz")]
Volts = Annotated[float, Unit("V")]
Degrees = Annotated[float, Unit("deg")]
HighLevel = Annotated[float, Unit("V"), Label("High level")]
LowLevel = Annotated[float, Unit("V"), Label("Low level")]

# GUI label -> instrument spelling of the waveform
WAVEFORMS = {
    "Sine": "SINE",
    "Square": "SQUARE",
    "Ramp": "RAMP",
    "Pulse": "PULSE",
    "Doublepulse": "DOUBLEPULSE",
    "Noise": "NOISE",
    "Arb": "ARB",
    "Triangle": "TRIANG",
}


class Device(EmptyDevice):
    """Driver for the AIM-TTi TGP3122.

    The user documentation is in doc/description.md.
    """

    def __init__(self) -> None:
        """Initialize the driver and the port configuration."""
        super().__init__()

        self.shortname = "TGP3122"

        self.idlevalue = None

        self.port_manager = True
        self.port_types = ["COM"]

        self.port_properties = {
            "EOL": "\n",
            "Baudrate": 9600,
            "timeout": 1,
        }

        # Measurement Parameters
        self.sweep_mode: str = "None"
        self.channel: int = 1
        self.waveform: str = "Sine"
        self.period_frequency: str = "Frequency in Hz"
        self.period_frequency_value: float = 1000
        self.amplitude_hi_level: str = "Amplitude in V"
        self.amplitude_hi_level_value: float = 1.0
        self.offset_lo_level: str = "Offset in V"
        self.offset_lo_level_value: float = 0.0
        self.duty_cycle_pulse_width: str = "Duty cycle in %"
        self.duty_cycle_pulse_width_value: float = 50
        self.delay_phase: str = "Phase in deg"
        self.delay_phase_value: float = 0

        self.variables = []
        self.units = []
        self.plottype = []  # True to plot data
        self.savetype = []  # True to save data

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Returns a dictionary with keys and values to generate GUI elements in the SweepMe! GUI."""
        del parameters
        return {
            "SweepMode": [
                "Frequency in Hz",
                "Period in s",
                "Amplitude in V",
                "Offset in V",
                "HiLevel in V",
                "LoLevel in V",
                "Phase in deg",
                "Delay in s",
                "None",
            ],
            "Channel": ["1", "2"],
            "Waveform": list(WAVEFORMS),
            "PeriodFrequency": ["Period in s", "Frequency in Hz"],
            "AmplitudeHiLevel": ["Amplitude in V", "HiLevel in V"],
            "OffsetLoLevel": ["Offset in V", "LoLevel in V"],
            "DelayPhase": ["Phase in deg", "Delay in s"],
            "PeriodFrequencyValue": 1000,
            "AmplitudeHiLevelValue": 1.0,
            "OffsetLoLevelValue": 0.0,
            "DelayPhaseValue": 0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        port = parameters.get("Port", "")  # e.g. "COM3"
        self.shortname = "TGP3122" + port[-4:]
        self.channel = int(str(parameters.get("Channel", "1"))[-1])

        self.sweep_mode = parameters.get("SweepMode", "None")
        self.waveform = parameters.get("Waveform", "Sine")
        self.period_frequency = parameters.get("PeriodFrequency", "Frequency in Hz")
        self.period_frequency_value = parameters.get("PeriodFrequencyValue", 1000)
        self.amplitude_hi_level = parameters.get("AmplitudeHiLevel", "Amplitude in V")
        self.amplitude_hi_level_value = parameters.get("AmplitudeHiLevelValue", 1.0)
        self.offset_lo_level = parameters.get("OffsetLoLevel", "Offset in V")
        self.offset_lo_level_value = parameters.get("OffsetLoLevelValue", 0.0)
        self.duty_cycle_pulse_width = parameters.get("DutyCyclePulseWidth", "Duty cycle in %")
        self.duty_cycle_pulse_width_value = parameters.get("DutyCyclePulseWidthValue", 50)
        self.delay_phase = parameters.get("DelayPhase", "Phase in deg")
        self.delay_phase_value = parameters.get("DelayPhaseValue", 0)

        if self.sweep_mode == "None":
            self.variables = []
            self.units = []
            self.plottype = []
            self.savetype = []
        else:
            # The variable is the first word of the sweep mode, e.g. "Frequency" for "Frequency in Hz"
            quantity, _, unit = self.sweep_mode.partition(" in ")
            self.variables = [quantity]
            self.units = [unit]
            self.plottype = [True]
            self.savetype = [True]

    def initialize(self) -> None:
        """Switch off the beeper."""
        self.set_beep(False)

    def configure(self) -> None:
        """Set waveform, period or frequency, amplitude or high level, offset or low level, and phase."""
        if self.waveform not in WAVEFORMS:
            msg = f"Waveform '{self.waveform}' is not supported. Use one of {', '.join(WAVEFORMS)}."
            raise ValueError(msg)

        self.set_waveform(self.channel, WAVEFORMS[self.waveform])
        self.align_channels()

        self.apply_quantity(self.period_frequency, float(self.period_frequency_value))
        self.apply_quantity(self.amplitude_hi_level, float(self.amplitude_hi_level_value))
        self.apply_quantity(self.offset_lo_level, float(self.offset_lo_level_value))
        self.apply_quantity(self.delay_phase, float(self.delay_phase_value))

    def poweron(self) -> None:
        """Turn on the output of the channel."""
        self.set_output(self.channel, True)

    def poweroff(self) -> None:
        """Turn off the output of the channel."""
        self.set_output(self.channel, False)

    def apply(self) -> None:
        """Apply the sweep value."""
        if self.sweep_mode == "None":
            return

        self.apply_quantity(self.sweep_mode, float(self.value))

    def call(self) -> list[float]:
        """Return the current sweep value as a 1-element list, or nothing without a sweep mode."""
        if self.sweep_mode == "None":
            return []

        return [float(self.value)]

    # Functions that are used by the semantic functions start here

    def apply_quantity(self, label: str, value: float) -> None:
        """Set the quantity named by a GUI label, e.g. 'Frequency in Hz'; a delay is set as phase."""
        if label == "Period in s":
            self.set_period(self.channel, value)
        elif label == "Frequency in Hz":
            self.set_frequency(self.channel, value)
        elif label == "Amplitude in V":
            self.set_amplitude(self.channel, value)
        elif label == "HiLevel in V":
            self.set_high_level(self.channel, value)
        elif label == "Offset in V":
            self.set_offset(self.channel, value)
        elif label == "LoLevel in V":
            self.set_low_level(self.channel, value)
        elif label == "Phase in deg":
            self.set_phase(self.channel, value)
        elif label == "Delay in s":
            self.set_phase(self.channel, self.delay_to_phase(value))
        else:
            msg = f"'{label}' cannot be set by this driver."
            raise ValueError(msg)

    def delay_to_phase(self, delay: float) -> float:
        """Convert a delay in s into a phase in deg, using the period or frequency of the GUI."""
        if self.period_frequency == "Period in s":
            return 360.0 * delay / float(self.period_frequency_value)
        return 360.0 * delay * float(self.period_frequency_value)

    def apply_selectors(self, channel: Channel) -> None:
        """Select the channel the following commands act on."""
        self.port.write(f"CHN {channel}")

    # Communication commands start here

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument."""
        return self.port.query("*IDN?")

    @command
    def set_beep(self, beep: bool) -> None:
        """Switch the beeper on or off."""
        self.port.write(f"BEEPMODE {'ON' if beep else 'OFF'}")

    @command
    def align_channels(self) -> None:
        """Align the phase of the two channels."""
        self.port.write("ALIGN")

    @command
    def set_waveform(self, channel: Channel, waveform: Waveform) -> None:
        """Set the waveform of the channel."""
        self.port.write(f"WAVE {waveform}")

    @command
    def set_period(self, channel: Channel, period: Seconds) -> None:
        """Set the period of the waveform."""
        self.port.write(f"PER {period}")

    @command
    def set_frequency(self, channel: Channel, frequency: Hertz) -> None:
        """Set the frequency of the waveform."""
        self.port.write(f"FREQ {frequency}")

    @command
    def set_amplitude(self, channel: Channel, amplitude: Volts) -> None:
        """Set the peak-to-peak amplitude of the waveform."""
        self.port.write(f"AMPL {amplitude}")

    @command
    def set_high_level(self, channel: Channel, high_level: HighLevel) -> None:
        """Set the high level of the waveform."""
        self.port.write(f"HILVL {high_level}")

    @command
    def set_offset(self, channel: Channel, offset: Volts) -> None:
        """Set the DC offset of the waveform."""
        self.port.write(f"DCOFFS {offset}")

    @command
    def set_low_level(self, channel: Channel, low_level: LowLevel) -> None:
        """Set the low level of the waveform."""
        self.port.write(f"LOLVL {low_level}")

    @command
    def set_phase(self, channel: Channel, phase: Degrees) -> None:
        """Set the phase of the waveform."""
        self.port.write(f"PHASE {phase}")

    @command
    def set_output(self, channel: Channel, output: bool) -> None:
        """Switch the output of the channel on or off."""
        self.port.write(f"OUTPUT {'ON' if output else 'OFF'}")
