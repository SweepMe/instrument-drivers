# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022 Gennaro Tortone (Istituto Nazionale di Fisica Nucleare - Sezione di Napoli - tortone@na.infn.it)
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
# * Instrument: Keysight N6705

"""SweepMe! driver of the Keysight N6705 DC power analyzer as arbitrary waveform generator."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Channel = Annotated[int, Selector(), Range(1, 4)]
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Seconds = Annotated[float, Unit("s")]
Hertz = Annotated[float, Unit("Hz")]

# The instrument's spelling of the arbitrary waveform shapes, as the driver sends them
ArbShape = Literal["SIN", "STEP", "RAMP", "STAIRCASE", "PULSE", "TRAPEZOID", "EXP"]
# The shapes each shape-specific ARB:VOLT:<shape>:... command is sent for
StartShape = Literal["STEP", "RAMP", "STAIRCASE", "PULSE", "TRAPEZOID", "EXP"]
EndLevelShape = Literal["STEP", "RAMP", "STAIRCASE", "EXP"]
EndTimeShape = Literal["RAMP", "STAIRCASE", "PULSE", "TRAPEZOID"]
RiseTimeShape = Literal["RAMP", "TRAPEZOID"]
TopShape = Literal["PULSE", "TRAPEZOID"]
TransitionTimeShape = Literal["STAIRCASE", "EXP"]
# Only the choices the driver sends; the instrument knows more
VoltageMode = Literal["ARB"]
ArbFunctionType = Literal["VOLT"]
ArbCount = Literal["INF"]
ArbTriggerSource = Literal["IMM"]

# GUI labels of the type dropdowns and the sweep modes; saved sequences hold them, so they must not change
PERIOD = "Period in s"
FREQUENCY = "Frequency in Hz"
AMPLITUDE = "Amplitude in V"
HILEVEL = "High level in V"
OFFSET = "Offset in V"
LOLEVEL = "Low level in V"
PHASE = "Phase in deg"
DELAY = "Delay in s"
DUTYCYCLE = "Duty cycle in %"
PULSEWIDTH = "Pulse width in s"
RISETIME = "RiseTime"
FALLTIME = "FallTime"
NSTEPS = "Number of steps"
TCONSTANT = "Time constant"

SWEEP_MODES: list[str] = [
    PERIOD,
    FREQUENCY,
    AMPLITUDE,
    HILEVEL,
    OFFSET,
    LOLEVEL,
    PHASE,
    DELAY,
    DUTYCYCLE,
    PULSEWIDTH,
    RISETIME,
    FALLTIME,
    NSTEPS,
    TCONSTANT,
    "None",
]
CHANNELS: list[str] = ["1", "2", "3", "4"]

# GUI label -> the instrument's spelling of the shape
WAVEFORMS: dict[str, ArbShape] = {
    "Sine": "SIN",
    "Step": "STEP",
    "Ramp": "RAMP",
    "Staircase": "STAIRCASE",
    "Pulse": "PULSE",
    "Trapezoid": "TRAPEZOID",
    "Exponential": "EXP",
}

# GUI label of each type dropdown -> the quantity its value field holds; the first key is the default
PERIOD_FREQUENCY_TYPES: dict[str, str] = {PERIOD: "period", FREQUENCY: "frequency"}
AMPLITUDE_HI_LEVEL_TYPES: dict[str, str] = {AMPLITUDE: "amplitude", HILEVEL: "high_level"}
OFFSET_LO_LEVEL_TYPES: dict[str, str] = {OFFSET: "offset", LOLEVEL: "low_level"}
DELAY_PHASE_TYPES: dict[str, str] = {PHASE: "phase", DELAY: "delay"}
DUTY_CYCLE_PULSE_WIDTH_TYPES: dict[str, str] = {
    DUTYCYCLE: "duty_cycle",
    PULSEWIDTH: "pulse_width",
    NSTEPS: "steps",
    TCONSTANT: "time_constant",
}


class Device(EmptyDevice):
    """Driver for the Keysight N6705 DC power analyzer, using the voltage arbitrary waveforms of one channel."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Keysight N6705"

        self.variables = ["Voltage in V", "Current in A"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["TCPIP", "GPIB"]
        self.port_properties = {
            "EOL": "\n",
        }

        # GUI selections, as SweepMe! hands them over
        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "None"
        self.waveform: str = "Sine"
        self.channel_label: str = "1"

        # converted in configure(); a sweep value replaces one of the values in apply()
        self.channel: int = 1
        self.shape: ArbShape = "SIN"
        self.period_frequency: str = "period"
        self.period_frequency_value: float = 1.0
        self.amplitude_hi_level: str = "amplitude"
        self.amplitude_hi_level_value: float = 1.0
        self.offset_lo_level: str = "offset"
        self.offset_lo_level_value: float = 0.0
        self.delay_phase: str = "phase"
        self.delay_phase_value: float = 0.0
        self.duty_cycle_pulse_width: str = "duty_cycle"
        self.duty_cycle_pulse_width_value: float = 0.0
        self.rise_time: float = 1.0
        self.fall_time: float = 1.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": SWEEP_MODES,
            "Channel": CHANNELS,
            "Waveform": list(WAVEFORMS),
            "PeriodFrequency": list(PERIOD_FREQUENCY_TYPES),
            "AmplitudeHiLevel": list(AMPLITUDE_HI_LEVEL_TYPES),
            "OffsetLoLevel": list(OFFSET_LO_LEVEL_TYPES),
            "DelayPhase": list(DELAY_PHASE_TYPES),
            "DutyCyclePulseWidth": list(DUTY_CYCLE_PULSE_WIDTH_TYPES),
            "PeriodFrequencyValue": 2,
            "AmplitudeHiLevelValue": 1.0,
            "OffsetLoLevelValue": 0.0,
            "DelayPhaseValue": 10,
            "DutyCyclePulseWidthValue": 5,
            "RiseTime": 1,
            "FallTime": 1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the values of the GUI parameters; configure() converts and checks them."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.waveform = parameters.get("Waveform", "Sine")
        self.channel_label = str(parameters.get("Channel", "1"))
        self.shortname = "Keysight N6705 CH" + self.channel_label

    def initialize(self) -> None:
        """Reset the device at the start of the measurement."""
        self.reset()

    def configure(self) -> None:
        """Convert and check the GUI values, then send the waveform parameters of the selected waveform."""
        if self.channel_label not in CHANNELS:
            msg = f"Channel '{self.channel_label}' is not supported. Choose one of {CHANNELS}."
            raise ValueError(msg)
        self.channel = int(self.channel_label)

        if self.sweep_mode not in SWEEP_MODES:
            msg = f"Sweep mode '{self.sweep_mode}' is not supported. Choose one of {SWEEP_MODES}."
            raise ValueError(msg)
        self.shape = self._lookup("Waveform", self.waveform, WAVEFORMS)

        self.period_frequency = self._lookup_type("PeriodFrequency", PERIOD, PERIOD_FREQUENCY_TYPES)
        self.amplitude_hi_level = self._lookup_type("AmplitudeHiLevel", AMPLITUDE, AMPLITUDE_HI_LEVEL_TYPES)
        self.offset_lo_level = self._lookup_type("OffsetLoLevel", OFFSET, OFFSET_LO_LEVEL_TYPES)
        self.delay_phase = self._lookup_type("DelayPhase", PHASE, DELAY_PHASE_TYPES)
        self.duty_cycle_pulse_width = self._lookup_type(
            "DutyCyclePulseWidth",
            DUTYCYCLE,
            DUTY_CYCLE_PULSE_WIDTH_TYPES,
        )
        if self.shape in ("PULSE", "TRAPEZOID") and self.duty_cycle_pulse_width not in ("duty_cycle", "pulse_width"):
            msg = (
                f"The waveform {self.waveform} needs DutyCyclePulseWidth '{DUTYCYCLE}' or '{PULSEWIDTH}', "
                f"not '{self.gui_parameters.get('DutyCyclePulseWidth')}'."
            )
            raise ValueError(msg)

        # the fallback values of a missing or empty field are those of the earlier versions of this driver
        self.period_frequency_value = self._gui_float("PeriodFrequencyValue", 1.0)
        self.amplitude_hi_level_value = self._gui_float("AmplitudeHiLevelValue", 1.0)
        self.offset_lo_level_value = self._gui_float("OffsetLoLevelValue", 0.0)
        self.delay_phase_value = self._gui_float("DelayPhaseValue", 0.0)
        self.duty_cycle_pulse_width_value = self._gui_float("DutyCyclePulseWidthValue", 0.0)
        self.rise_time = self._gui_float("RiseTime", 1.0)
        self.fall_time = self._gui_float("FallTime", 1.0)

        self._send_waveform()

    def poweron(self) -> None:
        """Switch the channel to the voltage arbitrary waveform, turn on the output and start the waveform."""
        self.set_voltage_mode(self.channel, "ARB")
        self.set_arb_function_type(self.channel, "VOLT")
        self.set_arb_shape(self.channel, self.shape)
        self.set_arb_count(self.channel, "INF")
        self.set_arb_trigger_source("IMM")
        self.set_output(self.channel, True)
        self.initiate_transient(self.channel)

    def poweroff(self) -> None:
        """Turn off the output and abort pending waveform generation."""
        self.set_output(self.channel, False)
        self.abort_transient(self.channel)

    def apply(self) -> None:
        """Send the whole waveform again with the new sweep value."""
        if self.sweep_mode == "None":
            return

        self._apply_sweep_value(float(self.value))
        self.abort_transient(self.channel, wait=True)
        self._send_waveform()
        self.initiate_transient(self.channel)

    def call(self) -> list[float]:
        """Measure voltage and current of the channel in the same phase to allow multi-channel use."""
        return [self.get_voltage(self.channel), self.get_current(self.channel)]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument to its power-on settings (*RST)."""
        self.port.write("*RST")

    @command
    def set_voltage_mode(self, channel: Channel, voltage_mode: VoltageMode) -> None:
        """Set what controls the output voltage of the channel; ARB lets an arbitrary waveform control it."""
        self.port.write(f"VOLT:MODE {voltage_mode}, (@{channel})")

    @command
    def set_arb_function_type(self, channel: Channel, arb_function_type: ArbFunctionType) -> None:
        """Set whether the arbitrary waveform of the channel drives the voltage (VOLT) or the current."""
        self.port.write(f"ARB:FUNC:TYPE {arb_function_type}, (@{channel})")

    @command
    def set_arb_shape(self, channel: Channel, arb_shape: ArbShape) -> None:
        """Set the shape of the arbitrary waveform of the channel."""
        self.port.write(f"ARB:FUNC:SHAPE {arb_shape}, (@{channel})")

    @command
    def set_arb_count(self, channel: Channel, arb_count: ArbCount) -> None:
        """Set how often the arbitrary waveform of the channel repeats; INF repeats it until it is aborted."""
        self.port.write(f"ARB:COUNT {arb_count}, (@{channel})")

    @command
    def set_arb_trigger_source(self, arb_trigger_source: ArbTriggerSource) -> None:
        """Set the trigger source of the arbitrary waveforms of all channels; IMM starts them at once."""
        self.port.write(f"TRIG:ARB:SOURCE {arb_trigger_source}")

    @command
    def set_output(self, channel: Channel, output: bool) -> None:
        """Switch the output of the channel on or off."""
        self.port.write(f"OUTP {'ON' if output else 'OFF'}, (@{channel})")

    @command
    def initiate_transient(self, channel: Channel) -> None:
        """Initiate the transient system of the channel, which starts the arbitrary waveform once triggered."""
        self.port.write(f"INIT:TRAN (@{channel})")

    @command(kind="run")
    def abort_transient(self, channel: Channel, wait: bool = False) -> None:
        """Abort the transient system of the channel, which stops the arbitrary waveform.

        With wait=True, *WAI is appended, so that the instrument completes the abort before the next command.
        """
        self.port.write(f"ABORT:TRAN (@{channel}){'; *WAI' if wait else ''}")

    @command
    def set_arb_sine_frequency(self, channel: Channel, frequency: Hertz) -> None:
        """Set the frequency of the sine waveform of the channel."""
        self.port.write(f"ARB:VOLTAGE:SIN:FREQ {frequency}, (@{channel}); *WAI")

    @command
    def set_arb_sine_amplitude(self, channel: Channel, amplitude: Volts) -> None:
        """Set the amplitude (peak) of the sine waveform of the channel."""
        self.port.write(f"ARB:VOLTAGE:SIN:AMPL {amplitude}, (@{channel}); *WAI")

    @command
    def set_arb_sine_offset(self, channel: Channel, offset: Volts) -> None:
        """Set the offset of the sine waveform of the channel."""
        self.port.write(f"ARB:VOLTAGE:SIN:OFFSET {offset}, (@{channel}); *WAI")

    @command
    def set_arb_start_time(self, channel: Channel, shape: StartShape, start_time: Seconds) -> None:
        """Set the time the waveform of the given shape stays at its start level before it changes."""
        self.port.write(f"ARB:VOLTAGE:{shape}:START:TIME {start_time}, (@{channel}); *WAI")

    # check_driver: ignore DC010 - shape is a fixed choice that qualifies the series, not a quantity
    @command
    def set_arb_start_level(self, channel: Channel, shape: StartShape, start_level: Volts) -> None:
        """Set the start level of the waveform of the given shape."""
        self.port.write(f"ARB:VOLTAGE:{shape}:START:LEVEL {start_level}, (@{channel}); *WAI")

    @command
    def set_arb_end_level(self, channel: Channel, shape: EndLevelShape, end_level: Volts) -> None:
        """Set the end level of the waveform of the given shape."""
        self.port.write(f"ARB:VOLTAGE:{shape}:END:LEVEL {end_level}, (@{channel}); *WAI")

    @command
    def set_arb_end_time(self, channel: Channel, shape: EndTimeShape, end_time: Seconds) -> None:
        """Set the time the waveform of the given shape stays at its end level after it changed."""
        self.port.write(f"ARB:VOLTAGE:{shape}:END:TIME {end_time}, (@{channel}); *WAI")

    @command
    def set_arb_rise_time(self, channel: Channel, shape: RiseTimeShape, rise_time: Seconds) -> None:
        """Set the rise time of the ramp or trapezoid waveform."""
        self.port.write(f"ARB:VOLTAGE:{shape}:RTIME {rise_time}, (@{channel}); *WAI")

    @command
    def set_arb_trapezoid_fall_time(self, channel: Channel, fall_time: Seconds) -> None:
        """Set the fall time of the trapezoid waveform of the channel."""
        self.port.write(f"ARB:VOLTAGE:TRAPEZOID:FTIME {fall_time}, (@{channel}); *WAI")

    @command
    def set_arb_top_time(self, channel: Channel, shape: TopShape, top_time: Seconds) -> None:
        """Set the time the pulse or trapezoid waveform stays at its top level."""
        self.port.write(f"ARB:VOLTAGE:{shape}:TOP:TIME {top_time}, (@{channel}); *WAI")

    @command
    def set_arb_top_level(self, channel: Channel, shape: TopShape, top_level: Volts) -> None:
        """Set the top level of the pulse or trapezoid waveform."""
        self.port.write(f"ARB:VOLTAGE:{shape}:TOP:LEVEL {top_level}, (@{channel}); *WAI")

    @command
    def set_arb_transition_time(self, channel: Channel, shape: TransitionTimeShape, transition_time: Seconds) -> None:
        """Set the time the staircase or exponential waveform takes from its start to its end level."""
        self.port.write(f"ARB:VOLTAGE:{shape}:TIME {transition_time}, (@{channel}); *WAI")

    @command
    def set_arb_staircase_steps(self, channel: Channel, steps: float) -> None:
        """Set the number of steps of the staircase waveform of the channel; the number is sent as given."""
        self.port.write(f"ARB:VOLTAGE:STAIRCASE:NSTEPS {steps}, (@{channel}); *WAI")

    @command
    def set_arb_exponential_time_constant(self, channel: Channel, time_constant: Seconds) -> None:
        """Set the time constant of the exponential waveform of the channel."""
        self.port.write(f"ARB:VOLTAGE:EXP:TCONSTANT {time_constant}, (@{channel}); *WAI")

    @command(returns=("voltage",))
    def get_voltage(self, channel: Channel) -> Volts:
        """Measure the output voltage of the channel."""
        return float(self.port.query(f"MEAS:VOLT? (@{channel})"))

    @command(returns=("current",))
    def get_current(self, channel: Channel) -> Amperes:
        """Measure the output current of the channel."""
        return float(self.port.query(f"MEAS:CURR? (@{channel})"))

    # --- Helpers ---

    @staticmethod
    def _lookup(key: str, label: str, options: dict[str, Any]) -> Any:  # noqa: ANN401
        """Return the internal value of a dropdown label, or raise a ValueError naming the allowed labels."""
        if label not in options:
            msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
            raise ValueError(msg)
        return options[label]

    def _lookup_type(self, key: str, default: str, options: dict[str, str]) -> str:
        """Return the quantity the type dropdown `key` selects."""
        return self._lookup(key, self.gui_parameters.get(key, default), options)

    def _gui_float(self, key: str, default: float) -> float:
        """Return the number in the GUI field `key`; a missing or empty field gives the default."""
        value = self.gui_parameters.get(key, default)
        if value is None or (isinstance(value, str) and not value.strip()):
            return default
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number, not '{value}'."
            raise ValueError(msg) from None

    def _apply_sweep_value(self, value: float) -> None:
        """Replace the value that the sweep mode sweeps; the type dropdown of the pair decides its meaning."""
        if self.sweep_mode in (PERIOD, FREQUENCY):
            self.period_frequency_value = value
        elif self.sweep_mode in (AMPLITUDE, HILEVEL):
            self.amplitude_hi_level_value = value
        elif self.sweep_mode in (OFFSET, LOLEVEL):
            self.offset_lo_level_value = value
        elif self.sweep_mode in (PHASE, DELAY):
            self.delay_phase_value = value
        elif self.sweep_mode in (DUTYCYCLE, PULSEWIDTH):
            self.duty_cycle_pulse_width_value = value
        elif self.sweep_mode == RISETIME:
            self.rise_time = value
        elif self.sweep_mode == FALLTIME:
            self.fall_time = value
        # NSTEPS and TCONSTANT change nothing: the waveform is sent again unchanged (see doc/description.md)

    def _send_waveform(self) -> None:
        """Send the parameters of the selected waveform, in the order of the earlier versions of this driver."""
        channel = self.channel
        if self.shape == "SIN":
            frequency, amplitude, offset = self._sine_parameters()
            self.set_arb_sine_frequency(channel, frequency)
            self.set_arb_sine_amplitude(channel, amplitude)
            self.set_arb_sine_offset(channel, offset)
            return

        if self.shape == "STEP":
            # the delay field is a delay in s here, also when 'Phase in deg' is selected
            low_level, high_level = self._levels()
            self.set_arb_start_time(channel, "STEP", self.delay_phase_value)
            self.set_arb_start_level(channel, "STEP", low_level)
            self.set_arb_end_level(channel, "STEP", high_level)
            return

        period, delay, low_level, high_level = self._timing_and_levels()
        if self.shape == "RAMP":
            self.set_arb_start_time(channel, "RAMP", delay)
            self.set_arb_rise_time(channel, "RAMP", self.rise_time)
            self.set_arb_end_time(channel, "RAMP", period - self.rise_time - delay)
            self.set_arb_start_level(channel, "RAMP", low_level)
            self.set_arb_end_level(channel, "RAMP", high_level)
        elif self.shape == "STAIRCASE":
            self.set_arb_start_time(channel, "STAIRCASE", delay)
            self.set_arb_transition_time(channel, "STAIRCASE", self.rise_time)
            self.set_arb_end_time(channel, "STAIRCASE", period - self.rise_time - delay)
            self.set_arb_start_level(channel, "STAIRCASE", low_level)
            self.set_arb_end_level(channel, "STAIRCASE", high_level)
            self.set_arb_staircase_steps(channel, self.duty_cycle_pulse_width_value)
        elif self.shape == "PULSE":
            pulse_width = self._pulse_width(period)
            self.set_arb_start_time(channel, "PULSE", delay)
            self.set_arb_start_level(channel, "PULSE", low_level)
            self.set_arb_top_level(channel, "PULSE", high_level)
            self.set_arb_top_time(channel, "PULSE", pulse_width)
            self.set_arb_end_time(channel, "PULSE", period - pulse_width - delay)
        elif self.shape == "TRAPEZOID":
            pulse_width = self._pulse_width(period)
            # unlike ramp and pulse, the end time of the trapezoid does not subtract the delay
            end_time = period - self.rise_time - pulse_width - self.fall_time
            self.set_arb_start_time(channel, "TRAPEZOID", delay)
            self.set_arb_start_level(channel, "TRAPEZOID", low_level)
            self.set_arb_rise_time(channel, "TRAPEZOID", self.rise_time)
            self.set_arb_top_level(channel, "TRAPEZOID", high_level)
            self.set_arb_top_time(channel, "TRAPEZOID", pulse_width)
            self.set_arb_trapezoid_fall_time(channel, self.fall_time)
            self.set_arb_end_time(channel, "TRAPEZOID", end_time)
        elif self.shape == "EXP":
            self.set_arb_start_time(channel, "EXP", delay)
            self.set_arb_start_level(channel, "EXP", low_level)
            self.set_arb_transition_time(channel, "EXP", self.rise_time)
            self.set_arb_end_level(channel, "EXP", high_level)
            self.set_arb_exponential_time_constant(channel, self.duty_cycle_pulse_width_value)

    def _sine_parameters(self) -> tuple[float, float, float]:
        """Return frequency in Hz, amplitude in V and offset in V of the sine waveform."""
        if self.period_frequency == "period":
            frequency = 1 / self._nonzero(self.period_frequency_value, PERIOD)
        else:
            frequency = self.period_frequency_value

        high_low = self.amplitude_hi_level_value
        offset_low = self.offset_lo_level_value
        if self.offset_lo_level == "offset":
            offset = offset_low
            amplitude = high_low if self.amplitude_hi_level == "amplitude" else high_low - offset
        elif self.amplitude_hi_level == "amplitude":
            amplitude = high_low
            offset = offset_low + high_low
        else:
            amplitude = (high_low - offset_low) / 2
            offset = offset_low + ((high_low - offset_low) / 2)
        return frequency, amplitude, offset

    def _levels(self) -> tuple[float, float]:
        """Return low and high level in V; the offset field is the low level, an amplitude is added to it."""
        low_level = self.offset_lo_level_value
        if self.amplitude_hi_level == "amplitude":
            high_level = self.amplitude_hi_level_value + low_level
        else:
            high_level = self.amplitude_hi_level_value
        return low_level, high_level

    def _timing_and_levels(self) -> tuple[float, float, float, float]:
        """Return period in s, delay in s, low and high level in V of the ramp-like waveforms."""
        if self.period_frequency == "period":
            period = self.period_frequency_value
        else:
            period = float(1 / self._nonzero(self.period_frequency_value, FREQUENCY))

        delay = self.delay_phase_value if self.delay_phase == "delay" else float(period * self.delay_phase_value / 360)

        low_level, high_level = self._levels()
        return period, delay, low_level, high_level

    def _pulse_width(self, period: float) -> float:
        """Return the pulse width in s, given directly or as duty cycle in % of the period."""
        if self.duty_cycle_pulse_width == "pulse_width":
            return self.duty_cycle_pulse_width_value
        return self.duty_cycle_pulse_width_value / 100 * period

    @staticmethod
    def _nonzero(value: float, label: str) -> float:
        """Return the value, or raise a ValueError if it is 0 and would be divided by."""
        if value == 0:
            msg = f"{label} must not be 0."
            raise ValueError(msg)
        return value
