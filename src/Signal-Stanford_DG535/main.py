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
# * Instrument: Stanford Research Systems DG535

"""SweepMe! Signal driver for the Stanford Research Systems DG535 digital delay and pulse generator."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Seconds = Annotated[float, Unit("s")]
Hertz = Annotated[float, Unit("Hz")]
Volts = Annotated[float, Unit("V")]

DelayChannel = Annotated[Literal["A", "B", "C", "D"], Selector()]
"""A delay output whose delay time can be set."""

ReferenceChannel = Literal["T0", "A", "B", "C", "D"]
"""The channel a delay is referenced to."""

OutputChannel = Annotated[Literal["T0", "A", "B", "AB", "C", "D", "CD"], Selector()]
"""A front panel output; AB and CD address both the normal and the inverted output."""

ImpedanceChannel = Annotated[Literal["TI", "T0", "A", "B", "AB", "C", "D", "CD"], Selector()]
"""A front panel output or the trigger input (TI) whose termination impedance can be set."""

RateType = Annotated[Literal[0, 1], Selector()]
"""0: internal trigger rate, 1: burst trigger rate."""

Impedance = Literal[0, 1]
"""0: 50 Ohm load, 1: high-Z load."""

OutputMode = Literal[0, 1, 2, 3]
"""0: TTL, 1: NIM, 2: ECL, 3: variable amplitude and offset."""

Polarity = Literal[0, 1]
"""0: inverted, 1: normal."""

TriggerMode = Literal[0, 1, 2, 3]
"""0: internal, 1: external, 2: single shot, 3: burst."""

TriggerSlope = Literal[0, 1]
"""0: falling edge, 1: rising edge."""

# Integer codes of the front panel BNCs used by the delay and output commands
CHANNEL_NUMBERS: dict[str, int] = {
    "TI": 0,  # Trigger input
    "T0": 1,  # T0 output
    "A": 2,  # A output
    "B": 3,  # B output
    "AB": 4,  # AB and -AB outputs
    "C": 5,  # C output
    "D": 6,  # D output
    "CD": 7,  # CD and -CD outputs
}
CHANNEL_NAMES: dict[int, str] = {number: name for name, number in CHANNEL_NUMBERS.items()}

# Channel options: "A -> T0" is output A with its delay referenced to T0; T0, AB and CD have no delay of their own
_DELAY_CHANNELS = ["T0", "A", "B", "C", "D"]
CHANNELS: list[str] = [
    "T0",
    *[f"{x} -> {y}" for x in _DELAY_CHANNELS for y in _DELAY_CHANNELS if x not in ("T0", y)],
    "AB",
    "CD",
]

SWEEP_MODES: list[str] = ["None", "Delay in s"]

# Waveform label -> (output mode code, polarity code); the variable mode has no polarity
WAVEFORMS: dict[str, tuple[int, int | None]] = {
    "TTL normal": (0, 1),
    "TTL inverted": (0, 0),
    "NIM normal": (1, 1),
    "NIM inverted": (1, 0),
    "ECL normal": (2, 1),
    "ECL inverted": (2, 0),
    "Variable": (3, None),
}

IMPEDANCES: dict[str, int] = {
    "50 Ohm": 0,
    "High-Z": 1,
}

# Trigger label -> trigger mode code; the burst mode (3) is not offered
TRIGGERS: dict[str, int] = {
    "Internal": 0,
    "External": 1,
    "Single-Shot": 2,
}

# Limits of the output level (offset plus amplitude) in the variable mode
VARIABLE_LEVEL_MIN = -3.0
VARIABLE_LEVEL_MAX = 4.0

# Largest delay: 1000 s minus the 5 ps resolution
DELAY_MAX = 999.999999999995

SINGLE_SHOT = 2
"""Trigger mode code of the single-shot trigger, also used to stop triggering at the end of the run."""

# PeriodFrequency label -> the quantity its value field holds
PERIOD_FREQUENCY_TYPES: dict[str, str] = {
    "Frequency in Hz:": "frequency",
    "Period in s:": "period",
}


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def to_float(key: str, value: Any) -> float:  # noqa: ANN401 - a GUI value of any type
    """Convert a GUI value to float, or raise a ValueError naming the field."""
    try:
        return float(value)
    except (ValueError, TypeError) as e:
        msg = f"{key} must be a number, not '{value}'."
        raise ValueError(msg) from e


class Device(EmptyDevice):
    """SweepMe! Signal driver for the Stanford Research Systems DG535 digital delay and pulse generator."""

    def __init__(self) -> None:
        """Define the port and the driver attributes."""
        super().__init__()

        self.shortname = "DG535"

        self.port_manager = True
        self.port_types = ["GPIB"]

        # GUI parameters
        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "None"

        # Set by configure() from the GUI parameters
        self.channel: str = "T0"
        self.ref_channel: str | None = None  # None for T0, AB and CD, which have no delay of their own
        self.trigger_mode: int = SINGLE_SHOT

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Channel": CHANNELS,
            "SweepMode": SWEEP_MODES,
            "Waveform": list(WAVEFORMS),
            "PeriodFrequency": list(PERIOD_FREQUENCY_TYPES),
            "PeriodFrequencyValue": 1000,
            "AmplitudeHiLevel": ["Amplitude in V:"],
            "OffsetLoLevel": ["Offset in V:"],
            "AmplitudeHiLevelValue": 1.0,
            "OffsetLoLevelValue": 0.0,
            "DelayPhase": ["Delay in s:"],
            "DelayPhaseValue": 0.0,
            "Impedance": list(IMPEDANCES),
            "Trigger": list(TRIGGERS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", "None")

        if self.sweep_mode == "Delay in s":
            self.variables = ["Delay"]
            self.units = ["s"]
            self.plottype = [True]
            self.savetype = [True]
        else:
            self.variables = []
            self.units = []
            self.plottype = []
            self.savetype = []

    def initialize(self) -> None:
        """Reset the instrument to its default settings."""
        self.clear_instrument()

    def configure(self) -> None:
        """Convert and check the GUI values, then set delay, output and trigger."""
        parameters = self.gui_parameters

        self._read_channel(parameters.get("Channel", "T0"))

        waveform = parameters.get("Waveform", "TTL normal")
        output_mode, polarity = lookup(WAVEFORMS, "Waveform", waveform)
        impedance = lookup(IMPEDANCES, "Impedance", parameters.get("Impedance", "50 Ohm"))
        trigger_type = parameters.get("Trigger", "Internal")
        self.trigger_mode = lookup(TRIGGERS, "Trigger", trigger_type)
        period_frequency_label = parameters.get("PeriodFrequency", "Frequency in Hz:")
        period_frequency_type = lookup(PERIOD_FREQUENCY_TYPES, "PeriodFrequency", period_frequency_label)

        period_frequency_value = to_float(period_frequency_label, parameters.get("PeriodFrequencyValue", 1000))
        amplitude = to_float("Amplitude", parameters.get("AmplitudeHiLevelValue", 1.0))
        offset = to_float("Offset", parameters.get("OffsetLoLevelValue", 0.0))
        delay = to_float("Delay", parameters.get("DelayPhaseValue", 0.0))

        if self.ref_channel is None and delay != 0.0:
            msg = f"A delay cannot be set for channel {self.channel}, only for the channels A, B, C and D."
            raise ValueError(msg)

        if waveform == "Variable" and not VARIABLE_LEVEL_MIN <= amplitude + offset <= VARIABLE_LEVEL_MAX:
            msg = (
                f"Amplitude {amplitude} V plus offset {offset} V must stay within {VARIABLE_LEVEL_MIN} V and "
                f"{VARIABLE_LEVEL_MAX} V."
            )
            raise ValueError(msg)

        trigger_rate = 0.0
        if trigger_type == "Internal":
            trigger_rate = self._trigger_rate(period_frequency_label, period_frequency_type, period_frequency_value)

        # Delay
        if self.ref_channel is not None:  # excluding T0, AB and CD
            self.set_delay(self.channel, self.ref_channel, delay)

        # Polarity, only for the delay outputs T0, A, B, C and D and not in the variable mode
        if self.channel in _DELAY_CHANNELS and polarity is not None:
            self.set_output_polarity(self.channel, polarity)

        self.set_output_mode(self.channel, output_mode)
        self.set_impedance(self.channel, impedance)

        if waveform == "Variable":
            self.set_output_amplitude(self.channel, amplitude)
            self.set_output_offset(self.channel, offset)

        # The internal rate generator needs up to 2 s to settle to a new rate (manual).
        if trigger_type == "Internal":
            self.set_trigger_rate(0, trigger_rate)

        if self.sweep_mode == "None":
            self.set_trigger_mode(self.trigger_mode)

    def unconfigure(self) -> None:
        """Stop triggering by selecting the single-shot trigger mode."""
        self.set_trigger_mode(SINGLE_SHOT)

    def apply(self) -> None:
        """Set the new delay and start triggering."""
        if self.sweep_mode == "Delay in s":
            if self.ref_channel is not None:  # excluding T0, AB and CD
                self.set_delay(self.channel, self.ref_channel, float(self.value))

            self.set_trigger_mode(self.trigger_mode)

    def measure(self) -> None:
        """Send a single trigger in the single-shot trigger mode."""
        if self.trigger_mode == SINGLE_SHOT:
            self.trigger_single()

    def call(self) -> list[float]:
        """Return the delay that is set when sweeping the delay."""
        if self.sweep_mode == "Delay in s":
            delay_time, _ = self.get_delay(self.channel)  # type: ignore[arg-type]  # checked in configure()
            return [delay_time]
        return []

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def clear_instrument(self) -> None:
        """Reset the instrument to its default settings (CL)."""
        self.port.write("CL")

    @command
    def set_display_string(self, display_string: str) -> None:
        """Show a text of up to 20 characters on the display; spaces become underscores, an empty text clears it."""
        display_string = display_string.replace(" ", "_")[:20]  # maximum 20 characters

        if len(display_string) > 0:
            self.port.write(f"DS {display_string}")
        else:
            self.port.write("DS")  # clear display string

    @command
    def clear_display_string(self) -> None:
        """Clear the display string."""
        self.port.write("DS")

    @command
    def set_delay(
        self,
        channel: DelayChannel,
        ref_channel: ReferenceChannel,
        delay_time: Annotated[Seconds, Range(None, DELAY_MAX)],
    ) -> None:
        """Set the delay of an output relative to a reference channel; rounded to 5 ps, below 1000 s."""
        # delay time is sent with ps resolution
        self.port.write(f"DT {CHANNEL_NUMBERS[channel]},{CHANNEL_NUMBERS[ref_channel]},{float(delay_time):1.12f}")

    @command(returns=("delay_time", "ref_channel"), reads="setpoint")
    def get_delay(self, channel: DelayChannel) -> tuple[Seconds, str]:
        """Return the delay in s of an output and the channel it is referenced to."""
        answer = self.port.query(f"DT {CHANNEL_NUMBERS[channel]}")
        ref_channel = CHANNEL_NAMES[int(answer.split(",")[0])]
        delay_time = float(answer.split(",")[1])
        return delay_time, ref_channel

    @command
    def set_impedance(self, channel: ImpedanceChannel, impedance: Impedance) -> None:
        """Set the termination impedance of an output, or the input impedance of TI: 0 = 50 Ohm, 1 = high-Z."""
        self.port.write(f"TZ {CHANNEL_NUMBERS[channel]},{int(impedance)}")

    @command(returns=("impedance",), reads="setpoint")
    def get_impedance(self, channel: ImpedanceChannel) -> int:
        """Return the impedance of an output or of the trigger input TI: 0 = 50 Ohm, 1 = high-Z."""
        return int(self.port.query(f"TZ {CHANNEL_NUMBERS[channel]}"))

    @command
    def set_output_mode(self, channel: OutputChannel, output_mode: OutputMode) -> None:
        """Set the output mode: 0 = TTL (0 to 4 V), 1 = NIM, 2 = ECL, 3 = variable amplitude and offset."""
        self.port.write(f"OM {CHANNEL_NUMBERS[channel]},{int(output_mode)}")

    @command(returns=("output_mode",), reads="setpoint")
    def get_output_mode(self, channel: OutputChannel) -> int:
        """Return the output mode: 0 = TTL, 1 = NIM, 2 = ECL, 3 = variable amplitude and offset."""
        return int(self.port.query(f"OM {CHANNEL_NUMBERS[channel]}"))

    @command
    def set_output_amplitude(self, channel: OutputChannel, amplitude: Annotated[Volts, Range(-4.0, 4.0)]) -> None:
        """Set the amplitude in the variable mode; amplitude plus offset must stay within -3 V and +4 V."""
        self.port.write(f"OA {CHANNEL_NUMBERS[channel]},{float(amplitude):1.3f}")

    @command(returns=("amplitude",), reads="setpoint")
    def get_output_amplitude(self, channel: OutputChannel) -> Volts:
        """Return the amplitude of the variable mode."""
        return float(self.port.query(f"OA {CHANNEL_NUMBERS[channel]}"))

    @command
    def set_output_offset(self, channel: OutputChannel, offset: Annotated[Volts, Range(-3.0, 4.0)]) -> None:
        """Set the offset in the variable mode; amplitude plus offset must stay within -3 V and +4 V."""
        self.port.write(f"OO {CHANNEL_NUMBERS[channel]},{float(offset):1.3f}")

    @command(returns=("offset",), reads="setpoint")
    def get_output_offset(self, channel: OutputChannel) -> Volts:
        """Return the offset of the variable mode."""
        return float(self.port.query(f"OO {CHANNEL_NUMBERS[channel]}"))

    @command
    def set_output_polarity(self, channel: OutputChannel, polarity: Polarity) -> None:
        """Set the polarity of the TTL, NIM and ECL outputs: 0 = inverted, 1 = normal."""
        self.port.write(f"OP {CHANNEL_NUMBERS[channel]},{int(polarity)}")

    @command(returns=("polarity",), reads="setpoint")
    def get_output_polarity(self, channel: OutputChannel) -> int:
        """Return the polarity of the TTL, NIM and ECL outputs: 0 = inverted, 1 = normal."""
        return int(self.port.query(f"OP {CHANNEL_NUMBERS[channel]}"))

    @command
    def set_trigger_mode(self, trigger_mode: TriggerMode) -> None:
        """Set the trigger mode: 0 = internal, 1 = external, 2 = single shot, 3 = burst."""
        self.port.write(f"TM {int(trigger_mode)}")

    @command(returns=("trigger_mode",), reads="setpoint")
    def get_trigger_mode(self) -> int:
        """Return the trigger mode: 0 = internal, 1 = external, 2 = single shot, 3 = burst."""
        return int(self.port.query("TM"))

    @command
    def trigger_single(self, count: Annotated[int, Range(1, None)] = 1) -> None:
        """Send one or more single-shot triggers; the trigger mode must be single shot (2)."""
        self.port.write("SS" + "; SS" * (int(count) - 1))

    @command
    def set_trigger_rate(self, rate_type: RateType, trigger_rate: Annotated[Hertz, Range(0.001, 1e6)]) -> None:
        """Set the internal (rate type 0) or burst (rate type 1) trigger rate."""
        self.port.write(f"TR {int(rate_type)},{float(trigger_rate):1.4f}")

    @command(returns=("trigger_rate",), reads="setpoint")
    def get_trigger_rate(self, rate_type: RateType) -> Hertz:
        """Return the internal (rate type 0) or burst (rate type 1) trigger rate."""
        return float(self.port.query(f"TR {int(rate_type)}"))

    @command
    def set_trigger_slope(self, trigger_slope: TriggerSlope) -> None:
        """Set the slope of the external trigger: 0 = falling edge, 1 = rising edge."""
        self.port.write(f"TS {int(trigger_slope)}")

    @command(returns=("trigger_slope",), reads="setpoint")
    def get_trigger_slope(self) -> int:
        """Return the slope of the external trigger: 0 = falling edge, 1 = rising edge."""
        return int(self.port.query("TS"))

    # --- Helpers ---

    def _read_channel(self, channel_label: str) -> None:
        """Split a channel option like 'A -> T0' into output and reference channel and check the sweep mode."""
        if channel_label not in CHANNELS:
            msg = f"Channel '{channel_label}' is not supported. Choose one of {CHANNELS}."
            raise ValueError(msg)
        channel_parts = channel_label.split(" -> ")
        self.channel = channel_parts[0]
        self.ref_channel = channel_parts[1] if len(channel_parts) > 1 else None

        if self.sweep_mode not in SWEEP_MODES:
            msg = f"SweepMode '{self.sweep_mode}' is not supported. Choose one of {SWEEP_MODES}."
            raise ValueError(msg)
        if self.ref_channel is None and self.sweep_mode == "Delay in s":
            msg = f"A delay sweep cannot be done for channel {self.channel}, only for the channels A, B, C and D."
            raise ValueError(msg)

    @staticmethod
    def _trigger_rate(label: str, period_frequency_type: str, period_frequency_value: float) -> float:
        """Return the internal trigger rate in Hz from the frequency or the period of the GUI."""
        if period_frequency_value <= 0:
            msg = f"{label} must be greater than 0, not {period_frequency_value}."
            raise ValueError(msg)
        if period_frequency_type == "frequency":
            return period_frequency_value
        return 1.0 / period_frequency_value
