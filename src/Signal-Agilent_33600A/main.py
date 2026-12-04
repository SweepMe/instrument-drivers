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
# * Instrument: Agilent_33600A

"""SweepMe! driver for the Agilent/Keysight 33500 and 33600 series waveform generators."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Channel = Annotated[int, Selector(), Range(1, 2)]
Seconds = Annotated[float, Unit("s")]
Hertz = Annotated[float, Unit("Hz")]
Volts = Annotated[float, Unit("V")]
Percent = Annotated[float, Unit("%")]
Degrees = Annotated[float, Unit("deg")]
FunctionType = Literal["SIN", "SQU", "RAMP", "PULS", "NOIS", "TRI", "DC", "ARB", "USER"]
OutputLoad = Literal["INF", "50"]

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

# Standard waveform label -> function of the generator; any other waveform names an arbitrary waveform file
WAVEFORMS: dict[str, str] = {
    "Sine": "SIN",
    "Square": "SQU",
    "Ramp": "RAMP",
    "Pulse": "PULS",
    "Noise": "NOIS",
    "Triangle": "TRI",
    "DC": "DC",
}
ARBITRARY_WAVEFORM_LABEL = "Arbitrary: <file name>"

# Output impedance label -> load setting of the output
IMPEDANCES: dict[str, str] = {
    "High-Z": "INF",
    "50 Ohm": "50",
}

PERIOD_FREQUENCY_TYPES: list[str] = ["Frequency in Hz", "Period in s"]
AMPLITUDE_HI_LEVEL_TYPES: list[str] = ["Amplitude in V", "HiLevel in V"]
OFFSET_LO_LEVEL_TYPES: list[str] = ["Offset in V", "LoLevel in V"]
DELAY_PHASE_TYPES: list[str] = ["Phase in deg", "Delay in s"]
DUTY_CYCLE_PULSE_WIDTH_TYPES: list[str] = ["Duty cycle in %", "Pulse width in s"]
CHANNELS: list[str] = ["1", "2"]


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


def arbitrary_waveform_name(waveform: str) -> str:
    """Return the name of an arbitrary waveform file as the generator knows it: no extension, upper case."""
    name = waveform.replace("Arbitrary:", "").strip()
    return name.replace(".ARB", "").replace(".arb", "").replace(".Arb", "").upper()


class Device(EmptyDevice):
    """Driver for the Agilent/Keysight 33500 and 33600 series waveform generators."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "33600A CH1"

        self.port_manager = True
        self.port_types = ["USB", "GPIB"]
        self.port_identifications = ["Agilent Technologies,336", "Agilent Technologies,335"]

        self.variables = ["Frequency"]
        self.units = ["Hz"]
        self.plottype = [True]
        self.savetype = [True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.channel: int = 1
        self.sweep_mode: str = "None"
        self.waveform: str = "Sine"
        self.period_frequency: str = "Frequency in Hz"
        self.period_frequency_value: float = 1000.0
        self.amplitude_hi_level: str = "Amplitude in V"
        self.amplitude_hi_level_value: float = 1.0
        self.offset_lo_level: str = "Offset in V"
        self.offset_lo_level_value: float = 0.0
        self.duty_cycle_pulse_width: str = "Duty cycle in %"
        self.duty_cycle_pulse_width_value: float = 50.0
        self.delay_phase: str = "Phase in deg"
        self.delay_phase_value: float = 0.0
        self.output_load: str = "INF"

        self.frequency: float = 1000.0
        self.amplitude: float = 1.0
        self.offset: float = 0.0
        self.phase: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": SWEEP_MODES,
            "Channel": CHANNELS,
            "PeriodFrequency": PERIOD_FREQUENCY_TYPES,
            "PeriodFrequencyValue": 1000,
            "AmplitudeHiLevel": AMPLITUDE_HI_LEVEL_TYPES,
            "AmplitudeHiLevelValue": 1.0,
            "OffsetLoLevel": OFFSET_LO_LEVEL_TYPES,
            "OffsetLoLevelValue": 0.0,
            "DelayPhase": DELAY_PHASE_TYPES,
            "DelayPhaseValue": 0,
            "DutyCyclePulseWidth": DUTY_CYCLE_PULSE_WIDTH_TYPES,
            "DutyCyclePulseWidthValue": 50,
            "Waveform": [*WAVEFORMS, ARBITRARY_WAVEFORM_LABEL],
            "Impedance": list(IMPEDANCES),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.shortname = "33600A CH" + str(parameters.get("Channel", "1"))

        if self.sweep_mode == "None":
            self.variables = []
            self.units = []
            self.plottype = []
            self.savetype = []
            return

        # The variable is the sweep mode without its unit; only frequency and period have their own unit
        self.variables = [self.sweep_mode[: self.sweep_mode.rfind(" ")]]
        if self.sweep_mode == "Frequency in Hz":
            self.units = ["Hz"]
        elif self.sweep_mode == "Period in s":
            self.units = ["s"]
        else:
            self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

    def configure(self) -> None:
        """Check the GUI parameters and set output load, waveform, frequency, levels, duty cycle and phase."""
        self.convert_gui_parameters(self.gui_parameters)

        self.set_output_load(self.channel, self.output_load)
        self.set_voltage_autorange(self.channel, True)

        self.calculate_frequency_and_levels()

        if self.waveform in WAVEFORMS:
            function_type = WAVEFORMS[self.waveform]
        else:
            name = arbitrary_waveform_name(self.waveform)
            self.set_function(self.channel, "ARB")
            self.set_user_function(name)
            if self.get_user_function() != name:
                msg = f"Cannot find the selected user function {name} (check spelling/uppercases)."
                raise ValueError(msg)
            function_type = "USER"

        self.apply_waveform(self.channel, function_type, self.frequency, self.amplitude, self.offset)

        if self.waveform == "Pulse":
            self.set_pulse_shape()
        elif self.waveform == "Square" and self.duty_cycle_pulse_width == "Duty cycle in %":
            self.set_square_duty_cycle(self.channel, self.duty_cycle_pulse_width_value)

        if self.delay_phase == "Delay in s":
            self.phase = self.delay_phase_value * self.frequency * 360.0
        else:
            self.phase = self.delay_phase_value

        if function_type != "DC":
            self.set_phase(self.channel, self.phase)

    def poweron(self) -> None:
        """Switch the output of the channel on."""
        self.set_output(self.channel, True)

    def poweroff(self) -> None:
        """Switch the output of the channel off."""
        self.set_output(self.channel, False)
        # The output only switches off reliably after it is queried
        self.get_output()

    def apply(self) -> None:
        """Set the quantity of the sweep value, then frequency, amplitude and offset."""
        if self.sweep_mode == "None":
            return

        value = float(self.value)

        if self.sweep_mode == "Frequency in Hz":
            self.period_frequency = "Frequency in Hz"
            self.period_frequency_value = value
        elif self.sweep_mode == "Period in s":
            self.period_frequency = "Frequency in Hz"
            self.period_frequency_value = 1.0 / value
        elif self.sweep_mode in AMPLITUDE_HI_LEVEL_TYPES:
            self.amplitude_hi_level = self.sweep_mode
            self.amplitude_hi_level_value = value
        elif self.sweep_mode in OFFSET_LO_LEVEL_TYPES:
            self.offset_lo_level = self.sweep_mode
            self.offset_lo_level_value = value
        elif self.sweep_mode in DUTY_CYCLE_PULSE_WIDTH_TYPES:
            self.duty_cycle_pulse_width = self.sweep_mode
            self.duty_cycle_pulse_width_value = value

        self.calculate_frequency_and_levels()
        self.set_frequency(self.channel, self.frequency)
        self.set_amplitude(self.channel, self.amplitude)
        self.set_offset(self.channel, self.offset)

        if self.waveform == "Pulse":
            self.set_pulse_shape()
        elif self.waveform == "Square" and self.sweep_mode == "Duty cycle in %":
            self.set_square_duty_cycle(self.channel, self.duty_cycle_pulse_width_value)

        if self.sweep_mode in DELAY_PHASE_TYPES:
            self.phase = value * self.frequency * 360.0 if self.sweep_mode == "Delay in s" else value
            self.set_phase(self.channel, self.phase)

    def call(self) -> list[float]:
        """Return the quantity of the sweep mode, read back from the generator where it reports it."""
        if self.sweep_mode == "None":
            return []

        _, frequency, amplitude, offset = self.get_applied_waveform(self.channel)

        if self.sweep_mode == "Frequency in Hz":
            result = frequency
        elif self.sweep_mode == "Period in s":
            result = 1.0 / frequency
        elif self.sweep_mode == "Amplitude in V":
            result = amplitude
        elif self.sweep_mode == "HiLevel in V":
            result = offset + amplitude / 2.0
        elif self.sweep_mode == "Offset in V":
            result = offset
        elif self.sweep_mode == "LoLevel in V":
            result = offset - amplitude / 2.0
        else:
            # Duty cycle, pulse width, delay and phase are not part of the APPLy? answer
            result = float(self.value)
        return [result]

    # --- Helpers ---

    def convert_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Check and convert the GUI parameters; raise a ValueError naming the value for invalid input."""
        self.sweep_mode = check_option(SWEEP_MODES, "SweepMode", parameters.get("SweepMode", "None"))
        self.channel = int(check_option(CHANNELS, "Channel", str(parameters.get("Channel", "1"))))
        self.waveform = str(parameters.get("Waveform", "Sine"))
        self.output_load = lookup(IMPEDANCES, "Impedance", parameters.get("Impedance", "High-Z"))

        self.period_frequency = check_option(
            PERIOD_FREQUENCY_TYPES,
            "PeriodFrequency",
            parameters.get("PeriodFrequency", "Frequency in Hz"),
        )
        self.amplitude_hi_level = check_option(
            AMPLITUDE_HI_LEVEL_TYPES,
            "AmplitudeHiLevel",
            parameters.get("AmplitudeHiLevel", "Amplitude in V"),
        )
        self.offset_lo_level = check_option(
            OFFSET_LO_LEVEL_TYPES,
            "OffsetLoLevel",
            parameters.get("OffsetLoLevel", "Offset in V"),
        )
        self.duty_cycle_pulse_width = check_option(
            DUTY_CYCLE_PULSE_WIDTH_TYPES,
            "DutyCyclePulseWidth",
            parameters.get("DutyCyclePulseWidth", "Duty cycle in %"),
        )
        self.delay_phase = check_option(DELAY_PHASE_TYPES, "DelayPhase", parameters.get("DelayPhase", "Phase in deg"))

        self.period_frequency_value = self.convert_number(parameters, "PeriodFrequencyValue", 1000)
        self.amplitude_hi_level_value = self.convert_number(parameters, "AmplitudeHiLevelValue", 1.0)
        self.offset_lo_level_value = self.convert_number(parameters, "OffsetLoLevelValue", 0.0)
        self.duty_cycle_pulse_width_value = self.convert_number(parameters, "DutyCyclePulseWidthValue", 50)
        self.delay_phase_value = self.convert_number(parameters, "DelayPhaseValue", 0)

        if self.period_frequency == "Period in s" and self.period_frequency_value == 0:
            msg = "PeriodFrequencyValue must not be 0 s."
            raise ValueError(msg)

    @staticmethod
    def convert_number(parameters: dict[str, Any], key: str, default: float) -> float:
        """Return the GUI value of key as a float, or raise a ValueError naming the value."""
        value = parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number, not '{value}'."
            raise ValueError(msg) from None

    # check_driver: ignore DC004 - helper of configure and apply; set_pulse_width/set_pulse_duty_cycle are the commands
    def set_pulse_shape(self) -> None:
        """Set the pulse width or the duty cycle of the pulse waveform, whichever the settings or the sweep use."""
        if self.duty_cycle_pulse_width == "Pulse width in s":
            self.set_pulse_width(self.channel, self.duty_cycle_pulse_width_value)
        else:
            self.set_pulse_duty_cycle(self.channel, self.duty_cycle_pulse_width_value)

    def calculate_frequency_and_levels(self) -> None:
        """Calculate frequency, amplitude and offset from the period/frequency and level settings."""
        if self.period_frequency == "Period in s":
            self.frequency = 1.0 / self.period_frequency_value
        else:
            self.frequency = self.period_frequency_value

        hi_or_amplitude = self.amplitude_hi_level_value
        lo_or_offset = self.offset_lo_level_value
        if self.amplitude_hi_level == "Amplitude in V":
            self.amplitude = hi_or_amplitude
            if self.offset_lo_level == "Offset in V":
                self.offset = lo_or_offset
            else:
                self.offset = hi_or_amplitude / 2.0 + lo_or_offset
        elif self.offset_lo_level == "Offset in V":
            self.amplitude = (hi_or_amplitude - lo_or_offset) * 2.0
            self.offset = lo_or_offset
        else:
            self.amplitude = hi_or_amplitude - lo_or_offset
            self.offset = (hi_or_amplitude + lo_or_offset) / 2.0

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the generator."""
        return self.port.query("*IDN?")

    @command
    def set_output_load(self, channel: Channel, output_load: OutputLoad) -> None:
        """Set the expected load of the output: INF (high impedance) or 50 Ohm."""
        self.port.write(f"OUTP{channel}:LOAD {output_load}")

    @command
    def set_voltage_autorange(self, channel: Channel, voltage_autorange: bool) -> None:
        """Switch the automatic voltage range of the channel on or off."""
        self.port.write(f"SOUR{channel}:VOLT:RANG:AUTO {'ON' if voltage_autorange else 'OFF'}")

    @command
    def set_function(self, channel: Channel, function_type: FunctionType) -> None:
        """Set the function of the channel, e.g. ARB for an arbitrary waveform."""
        self.port.write(f"SOUR{channel}:FUNC {function_type}")

    @command
    def set_user_function(self, user_function: str) -> None:
        """Select an arbitrary waveform by its file name without extension, in upper case."""
        self.port.write(f"FUNC:USER {user_function}")

    @command(returns=("user_function",), reads="setpoint")
    def get_user_function(self) -> str:
        """Return the name of the selected arbitrary waveform."""
        return self.port.query("FUNC:USER?")

    # check_driver: ignore DC010 - APPLy sets the function together with frequency, amplitude and offset
    @command
    def apply_waveform(
        self,
        channel: Channel,
        function_type: FunctionType,
        frequency: Hertz,
        amplitude: Volts,
        offset: Volts,
    ) -> None:
        """Set function, frequency, amplitude and offset of the channel in one command (APPLy)."""
        self.port.write(f"SOUR{channel}:APPL:{function_type} {frequency}, {amplitude}, {offset}")

    @command(returns=("function_type", "frequency", "amplitude", "offset"), reads="setpoint")
    def get_applied_waveform(self, channel: Channel) -> tuple[str, float, float, float]:
        """Return function, frequency, amplitude and offset of the channel (APPLy?)."""
        answer = self.port.query(f"SOUR{channel}:APPL?").replace('"', "")
        function_type, values = answer.split(" ")[:2]
        frequency, amplitude, offset = map(float, values.split(","))
        return function_type, frequency, amplitude, offset

    # check_driver: ignore DC010 - apply_waveform sets the frequency together with the others in one command
    @command
    def set_frequency(self, channel: Channel, frequency: Hertz) -> None:
        """Set the frequency of the channel."""
        self.port.write(f"SOUR{channel}:FREQ {frequency}")

    # check_driver: ignore DC010 - apply_waveform sets the amplitude together with the others in one command
    @command
    def set_amplitude(self, channel: Channel, amplitude: Volts) -> None:
        """Set the peak-to-peak amplitude of the channel."""
        self.port.write(f"SOUR{channel}:VOLT {amplitude}")

    # check_driver: ignore DC010 - apply_waveform sets the offset together with the others in one command
    @command
    def set_offset(self, channel: Channel, offset: Volts) -> None:
        """Set the DC offset of the channel."""
        self.port.write(f"SOUR{channel}:VOLT:OFFS {offset}")

    @command
    def set_pulse_width(self, channel: Channel, pulse_width: Seconds) -> None:
        """Set the pulse width of the pulse waveform."""
        self.port.write(f"SOUR{channel}:FUNC:PULS:WIDT {pulse_width}")

    @command
    def set_pulse_duty_cycle(self, channel: Channel, pulse_duty_cycle: Annotated[Percent, Range(0.0, 100.0)]) -> None:
        """Set the duty cycle of the pulse waveform in percent."""
        self.port.write(f"SOUR{channel}:FUNC:PULS:DCYC {pulse_duty_cycle}")

    @command
    def set_square_duty_cycle(
        self,
        channel: Channel,
        square_duty_cycle: Annotated[Percent, Range(0.0, 100.0)],
    ) -> None:
        """Set the duty cycle of the square waveform in percent."""
        self.port.write(f"SOUR{channel}:FUNC:SQU:DCYC {square_duty_cycle}")

    @command
    def set_phase(self, channel: Channel, phase: Degrees) -> None:
        """Set the phase of the channel in degrees."""
        self.port.write(f"SOUR{channel}:PHAS {phase} DEG")

    @command
    def set_output(self, channel: Channel, output: bool) -> None:
        """Switch the output of the channel on or off."""
        self.port.write(f"OUTP{channel} {'ON' if output else 'OFF'}")

    @command(returns=("output",), reads="state")
    def get_output(self) -> str:
        """Return the state of the output."""
        return self.port.query("OUTP?")
