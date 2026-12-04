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
# * Module: SMU
# * Instrument: Keysight/Agilent B2900 series

"""SweepMe! driver for the Keysight/Agilent B2900 series of source measure units."""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# What the communication commands take and answer. The text choices use the SCPI spelling of the instrument.
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Seconds = Annotated[float, Unit("s")]
Channel = Annotated[int, Selector(), Range(1, 2)]
Function = Literal["VOLT", "CURR"]
Source = Annotated[Function, Selector()]
SourceMode = Literal["FIX", "SWE"]
SourceShape = Literal["DC", "PULS"]
AutorangeMode = Literal["NORM", "RES", "SPE"]
LowTerminal = Literal["GRO", "FLO"]
FormatElement = Literal["VOLT", "CURR", "RES", "TIME", "STAT", "SOUR"]
LineFrequency = Annotated[Literal[50, 60], Unit("Hz")]

# SweepMode option -> source function; the labels in brackets were used by earlier versions of the driver
SOURCE_FUNCTIONS: dict[str, Function] = {
    "Voltage in V": "VOLT",
    "Current in A": "CURR",
    "Voltage [V]": "VOLT",
    "Current [A]": "CURR",
}

# Channel option -> channel number
CHANNELS: dict[str, int] = {"CH1": 1, "CH2": 2}

# Speed option -> integration time in power line cycles (NPLC)
SPEEDS: dict[str, float] = {
    "Very fast (0.01)": 0.01,
    "Fast (0.1)": 0.1,
    "Medium (1)": 1.0,
    "Slow (10)": 10.0,
    "Very slow (100)": 100.0,
}

# Speed options of earlier versions of the driver, still accepted for saved sequences
LEGACY_SPEEDS: dict[str, float] = {
    "Standard (1)": 1.0,
    "Very Slow (100)": 100.0,
}

# Bits of the operation condition register that are set when transition and acquisition of a channel are finished
OPERATION_DONE_BITS: dict[int, tuple[int, int]] = {1: (1, 4), 2: (7, 10)}

# Shortest pulse width in s the driver accepts, see 'configure'
MIN_PULSE_WIDTH = 1e-3

# Shortest acquire delay in s; the pulse delay is added to it
MIN_ACQUIRE_DELAY = 500e-6

# Time in s between two polls of the operation condition register while a pulse is running
POLL_INTERVAL = 0.5


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the Keysight/Agilent B2900 series of source measure units.

    The user documentation is in doc/description.md.
    """

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Agilent B29xx"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["USB", "GPIB"]

        self.port_properties = {}

        # Enables the pulse option of the SMU module
        self.pulse_mode = True

        # GUI parameters as chosen by the user, converted in 'configure'
        self.gui_parameters: dict[str, Any] = {}

        # Converted in 'configure'
        self.channel: int = 1
        self.source_function: Function = "VOLT"
        self.four_wire: bool = False
        self.compliance: float = 100e-6
        self.nplc: float = 0.01
        self.pulse: bool = False
        self.pulse_width: float = 1e-3
        """Pulse width in s, rounded to the step width of 1 µs."""
        self.pulse_delay: float = 0.0
        """Delay in s before the pulse, rounded to the step width of 1 µs."""
        self.pulse_off_level: float = 0.0
        """Source level during pulse-off (base level) in V or A."""
        self.pulse_count: int = 1

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the fields that are shown in the graphical user interface."""
        del parameters
        return {
            "SweepMode": ["Voltage in V", "Current in A"],
            "Channel": list(CHANNELS),
            "4wire": False,
            # NPLCs included to transparently allow for user based measurement time estimations
            "Speed": list(SPEEDS),
            "Compliance": 100e-6,
            "CheckPulse": False,
            "PulseOnTime": 1e-3,  # pulse width in s
            "PulseDelay": 0,  # delay in s before the pulse
            "PulseOffLevel": 0.0,  # source level during pulse-off
            "PulseCount": 1,  # number of pulses
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Take over the parameters that were chosen by the user in the graphical user interface."""
        self.gui_parameters = parameters

    def initialize(self) -> None:
        """Reset the instrument, switch off the beeper and set the line frequency to 50 Hz."""
        self.reset()
        self.set_beeper(False)
        self.set_line_frequency(50)

    def deinitialize(self) -> None:
        """Return to 2-wire sensing and an integration time of 1 NPLC."""
        if self.four_wire:
            self.set_four_wire(False)

        self.set_current_nplc(self.channel, 1.0)
        self.set_voltage_nplc(self.channel, 1.0)

    def configure(self) -> None:
        """Convert the parameters, then set source, sensing, compliance, speed and the pulse or DC output."""
        self.convert_parameters()
        channel = self.channel

        if self.source_function == "VOLT":
            self.set_source_function(channel, "VOLT")
            # The sweep mode allows for several pulses
            self.set_source_mode(channel, "VOLT", "SWE" if self.pulse else "FIX")
            self.set_sense_function(channel, "CURR")
            self.set_current_nplc(channel, self.nplc)
            self.set_current_compliance(channel, self.compliance)
            self.set_current_measure_autorange(channel, True)
            # It is unclear why the current source range must be set when voltage is sourced, but other software
            # does the same and it has no negative effect so far.
            self.set_current_source_autorange(channel, True)
        else:
            self.set_source_function(channel, "CURR")
            # The sweep mode allows for several pulses
            self.set_source_mode(channel, "CURR", "SWE" if self.pulse else "FIX")
            self.set_sense_function(channel, "VOLT")
            self.set_voltage_nplc(channel, self.nplc)
            self.set_voltage_compliance(channel, self.compliance)
            self.set_voltage_measure_autorange(channel, True)
            # It is unclear why the voltage source range must be set when current is sourced, but other software
            # does the same and it has no negative effect so far.
            self.set_voltage_source_autorange(channel, True)

        self.set_current_autorange_mode(channel, "RES")
        self.set_four_wire(self.four_wire)

        if self.pulse:
            self.configure_pulse()
        else:
            self.set_source_shape("DC")

        self.set_low_terminal(channel, "GRO")

    def poweron(self) -> None:
        """Switch on the output."""
        self.set_output(self.channel, True)

    def poweroff(self) -> None:
        """Switch off the output."""
        self.set_output(self.channel, False)

    def apply(self) -> None:
        """Check the new source level against the limits of the instrument and set it, or arm the pulse with it."""
        value = float(self.value)
        self.check_source_value(value)

        if self.pulse:
            # The base level during pulse-off
            if self.source_function == "VOLT":
                self.set_voltage(self.channel, self.pulse_off_level)
            else:
                self.set_current(self.channel, self.pulse_off_level)

            # The pulse is armed by a sweep with identical start and stop values, which allows for a number of pulses.
            # It is triggered in 'measure'.
            if self.source_function == "CURR":
                self.set_current_start(self.channel, value)
                self.set_current_stop(self.channel, value)
            else:
                self.set_voltage_start(self.channel, value)
                self.set_voltage_stop(self.channel, value)
        elif self.source_function == "VOLT":
            self.set_voltage(self.channel, value)
        else:
            self.set_current(self.channel, value)

    def measure(self) -> None:
        """Trigger the pulse, just when the measurement is performed."""
        if self.pulse:
            self.initiate(self.channel)

    def call(self) -> list[float]:
        """Return voltage in V and current in A."""
        if self.pulse:
            if not self.wait_for_pulse():
                return [float("nan"), float("nan")]
            # The values measured during the pulse are read from the memory
            voltage, current = self.fetch_voltage_and_current(self.channel)
        else:
            # Measure and read in the same phase, so that several instances of this driver can share the instrument,
            # e.g. for several channels
            voltage, current = self.get_voltage_and_current(self.channel)

        return [voltage, current]

    # Functions that are used by the semantic functions start here

    def convert_parameters(self) -> None:
        """Convert and check the parameters of the graphical user interface."""
        parameters = self.gui_parameters

        self.channel = lookup(CHANNELS, "Channel", str(parameters.get("Channel", "CH1")))
        self.source_function = lookup(SOURCE_FUNCTIONS, "SweepMode", str(parameters.get("SweepMode", "Voltage in V")))
        self.nplc = lookup(SPEEDS | LEGACY_SPEEDS, "Speed", str(parameters.get("Speed", "Very fast (0.01)")))
        self.four_wire = bool(parameters.get("4wire", False))
        self.pulse = bool(parameters.get("CheckPulse", False))

        self.compliance = self.to_float("Compliance", parameters.get("Compliance", 100e-6))
        # Minimum step width of 1 µs
        self.pulse_width = round(self.to_float("PulseOnTime", parameters.get("PulseOnTime", 1e-3)), 6)
        self.pulse_delay = round(self.to_float("PulseDelay", parameters.get("PulseDelay", 0)), 6)
        self.pulse_off_level = self.to_float("PulseOffLevel", parameters.get("PulseOffLevel", 0.0))

        pulse_count = parameters.get("PulseCount", 1)
        try:
            self.pulse_count = int(pulse_count)
        except (ValueError, TypeError) as e:
            msg = f"PulseCount must be a whole number, not '{pulse_count}'."
            raise ValueError(msg) from e

        self.check_compliance()

        if self.pulse:
            if self.pulse_width < MIN_PULSE_WIDTH:
                msg = (
                    f"Pulse width {self.pulse_width} s is too short, the shortest is 1 ms. A measurement at 0.01 NPLC "
                    "needs at least 200 µs at 50 Hz line frequency, and the measurement starts 750 µs after the "
                    "pulse at the earliest, to allow for the long ramp-up times of high currents and voltages."
                )
                raise ValueError(msg)
            if self.pulse_delay < 0:
                msg = f"Pulse delay must not be negative, not {self.pulse_delay} s."
                raise ValueError(msg)
            if self.pulse_count < 1:
                msg = f"Pulse count must be at least 1, not {self.pulse_count}."
                raise ValueError(msg)

    @staticmethod
    def to_float(key: str, text: object) -> float:
        """Return a GUI value as float, or raise a ValueError naming the field."""
        try:
            return float(text)  # type: ignore[arg-type]
        except (ValueError, TypeError) as e:
            msg = f"{key} must be a number, not '{text}'."
            raise ValueError(msg) from e

    def check_compliance(self) -> None:
        """Raise a ValueError if the compliance is beyond the limit for the source function and output shape.

        The limits for DC and pulse operation are different.
        """
        compliance = self.compliance
        if self.source_function == "VOLT":
            limit = 10.5 if self.pulse else 3.03
            unit = "A"
        else:
            limit = 200.0 if self.pulse else 210.0
            unit = "V"
        if abs(compliance) > limit:
            shape = "pulse " if self.pulse else ""
            msg = f"Compliance {compliance} {unit} is outside the {shape}range of -{limit} {unit} to {limit} {unit}."
            raise ValueError(msg)

    def check_source_value(self, value: float) -> None:
        """Raise a ValueError if the source level or its combination with the compliance is beyond the limits.

        The limits for DC and pulse operation are different.
        """
        compliance = self.compliance

        if self.source_function == "VOLT":
            limit = 200.0 if self.pulse else 210.0
            # (voltage above which the current compliance is limited, current compliance limit)
            areas = [(6.0, 1.515)] if self.pulse else [(6.0, 1.515), (21.0, 0.105)]
            unit, compliance_unit = "V", "A"
        else:
            limit = 10.5 if self.pulse else 3.03
            # (current above which the voltage compliance is limited, voltage compliance limit)
            areas = [(1.515, 6.0)] if self.pulse else [(0.105, 21.0), (1.515, 6.0)]
            unit, compliance_unit = "A", "V"

        shape = "pulse " if self.pulse else ""
        if abs(value) > limit:
            msg = f"Source level {value} {unit} is outside the {shape}range of -{limit} {unit} to {limit} {unit}."
            raise ValueError(msg)

        for value_limit, compliance_limit in areas:
            if (compliance > compliance_limit and value > value_limit) or (
                compliance < -compliance_limit and value < -value_limit
            ):
                msg = (
                    f"Compliance {compliance} {compliance_unit} is too high for the {shape}source level {value} "
                    f"{unit}: beyond ±{value_limit} {unit}, the compliance is limited to ±{compliance_limit} "
                    f"{compliance_unit}."
                )
                raise ValueError(msg)

    def configure_pulse(self) -> None:
        """Set the pulse output, the sweep used for the number of pulses and the trigger."""
        channel = self.channel

        self.set_source_shape("PULS")
        self.set_pulse_width(self.pulse_width)
        self.set_pulse_delay(self.pulse_delay)

        # The number of pulses is set with the sweep function
        self.set_sweep_points(channel, self.pulse_count)
        self.set_continuous_trigger(channel, False)
        # Wait for any change of the amplitude after the pulse
        self.set_source_wait(channel, True)
        # Start the measurement after the delay
        self.set_sense_wait(channel, True)
        self.set_transient_delay(channel, None)

        # The measurement starts after the minimum acquire delay plus the pulse delay, which allows for the ramp-up
        self.set_acquire_delay(channel, self.pulse_delay + MIN_ACQUIRE_DELAY)

        self.set_trigger_count(channel, 1)
        self.disable_lan_triggers(channel)
        self.set_trigger_source(channel, "AINT")
        # One trigger per pulse
        self.set_trigger_count(channel, self.pulse_count)
        # Not to be mixed up with the pulse delay
        self.set_trigger_timer(channel, None)

        self.set_format_elements(["VOLT", "CURR", "TIME", "STAT", "SOUR"])
        self.set_timer_count_auto_reset(True)

    def wait_for_pulse(self) -> bool:
        """Wait until transition and acquisition of the channel are finished; False if the run was stopped.

        There is no timeout, as the time depends on the number of pulses and their delays.
        """
        transition_bit, acquisition_bit = OPERATION_DONE_BITS[self.channel]
        while not self.is_run_stopped():
            condition = self.get_operation_condition()
            if (condition >> transition_bit) & 1 and (condition >> acquisition_bit) & 1:
                return True
            time.sleep(POLL_INTERVAL)
        return False

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST)."""
        self.port.write("*RST")

    @command
    def set_beeper(self, beeper: bool) -> None:
        """Switch the beeper on or off."""
        self.port.write(f"SYST:BEEP:STAT {'ON' if beeper else 'OFF'}")

    @command
    def set_line_frequency(self, line_frequency: LineFrequency) -> None:
        """Set the power line frequency."""
        self.port.write(f":SYST:LFR {line_frequency}")

    @command
    def set_source_function(self, channel: Channel, source_function: Function) -> None:
        """Set whether the channel sources voltage or current."""
        self.port.write(f":SOUR{channel}:FUNC:MODE {source_function}")

    @command
    def set_source_mode(self, channel: Channel, source: Source, source_mode: SourceMode) -> None:
        """Set the source mode of voltage or current: a fixed level (FIX) or a sweep (SWE)."""
        self.port.write(f":SOUR{channel}:{source}:MODE {source_mode}")

    @command
    def set_sense_function(self, channel: Channel, sense_function: Function) -> None:
        """Set the measured quantity."""
        self.port.write(f':SENS{channel}:FUNC "{sense_function}"')

    @command
    def set_current_nplc(self, channel: Channel, current_nplc: float) -> None:
        """Set the integration time of the current measurement in power line cycles."""
        self.port.write(f":SENS{channel}:CURR:NPLC {current_nplc:g}")

    @command
    def set_voltage_nplc(self, channel: Channel, voltage_nplc: float) -> None:
        """Set the integration time of the voltage measurement in power line cycles."""
        self.port.write(f":SENS{channel}:VOLT:NPLC {voltage_nplc:g}")

    @command
    def set_current_compliance(self, channel: Channel, current_compliance: Amperes) -> None:
        """Set the current compliance while voltage is sourced."""
        self.port.write(f":SENS{channel}:CURR:PROT {current_compliance}")

    @command
    def set_voltage_compliance(self, channel: Channel, voltage_compliance: Volts) -> None:
        """Set the voltage compliance while current is sourced."""
        self.port.write(f":SENS{channel}:VOLT:PROT {voltage_compliance}")

    @command
    def set_current_measure_autorange(self, channel: Channel, current_measure_autorange: bool) -> None:
        """Switch the auto ranging of the current measurement on or off."""
        self.port.write(f":SENS{channel}:CURR:RANG:AUTO {'ON' if current_measure_autorange else 'OFF'}")

    @command
    def set_voltage_measure_autorange(self, channel: Channel, voltage_measure_autorange: bool) -> None:
        """Switch the auto ranging of the voltage measurement on or off."""
        self.port.write(f":SENS{channel}:VOLT:RANG:AUTO {'ON' if voltage_measure_autorange else 'OFF'}")

    @command
    def set_current_source_autorange(self, channel: Channel, current_source_autorange: bool) -> None:
        """Switch the auto ranging of the current output on or off."""
        self.port.write(f":SOUR{channel}:CURR:RANG:AUTO {'ON' if current_source_autorange else 'OFF'}")

    @command
    def set_voltage_source_autorange(self, channel: Channel, voltage_source_autorange: bool) -> None:
        """Switch the auto ranging of the voltage output on or off."""
        self.port.write(f":SOUR{channel}:VOLT:RANG:AUTO {'ON' if voltage_source_autorange else 'OFF'}")

    @command
    def set_current_autorange_mode(self, channel: Channel, current_autorange_mode: AutorangeMode) -> None:
        """Set the auto range mode of the current measurement: normal, resolution or speed."""
        self.port.write(f":SENS{channel}:CURR:RANG:AUTO:MODE {current_autorange_mode}")

    @command
    def set_four_wire(self, four_wire: bool) -> None:
        """Switch between 4-wire (remote) and 2-wire (local) sensing; the command addresses channel 1."""
        self.port.write(f"SENS:REM {'ON' if four_wire else 'OFF'}")

    @command
    def set_source_shape(self, source_shape: SourceShape) -> None:
        """Set a DC or a pulse output; the command addresses channel 1."""
        self.port.write(f":FUNC {source_shape}")

    @command
    def set_pulse_width(self, pulse_width: Seconds) -> None:
        """Set the pulse width; the command addresses channel 1."""
        self.port.write(f":PULS:WIDT {pulse_width}")

    @command
    def set_pulse_delay(self, pulse_delay: Seconds) -> None:
        """Set the delay before the pulse; the command addresses channel 1."""
        self.port.write(f":PULS:DEL {pulse_delay}")

    @command
    def set_sweep_points(self, channel: Channel, sweep_points: int) -> None:
        """Set the number of sweep points, used as number of pulses."""
        self.port.write(f":SOUR{channel}:SWE:POIN {sweep_points}")

    @command
    def set_continuous_trigger(self, channel: Channel, continuous_trigger: bool) -> None:
        """Switch the continuous operation of the internal trigger on or off."""
        self.port.write(f":SOUR{channel}:FUNC:TRIG:CONT {'ON' if continuous_trigger else 'OFF'}")

    @command
    def set_source_wait(self, channel: Channel, source_wait: bool) -> None:
        """Switch the wait time of the source on or off."""
        self.port.write(f":SOUR{channel}:WAIT {'ON' if source_wait else 'OFF'}")

    @command
    def set_sense_wait(self, channel: Channel, sense_wait: bool) -> None:
        """Switch the wait time of the measurement on or off."""
        self.port.write(f":SENS{channel}:WAIT {'ON' if sense_wait else 'OFF'}")

    @command
    def set_transient_delay(self, channel: Channel, transient_delay: Seconds | None) -> None:
        """Set the delay of the source output (transient) trigger, None for the minimum."""
        self.port.write(f":TRIG{channel}:TRAN:DEL {'MIN' if transient_delay is None else transient_delay}")

    @command
    def set_acquire_delay(self, channel: Channel, acquire_delay: Seconds) -> None:
        """Set the delay of the measurement (acquire) trigger."""
        self.port.write(f":TRIG{channel}:ACQ:DEL {acquire_delay:.4E}")

    @command
    def set_trigger_count(self, channel: Channel, trigger_count: int) -> None:
        """Set the number of triggers of transient and acquire."""
        self.port.write(f":TRIG{channel}:ALL:COUN {trigger_count}")

    @command
    def disable_lan_triggers(self, channel: Channel) -> None:
        """Disable all LXI LAN triggers."""
        self.port.write(f":TRIG{channel}:LXI:LAN:DIS:ALL")

    @command
    def set_trigger_source(self, channel: Channel, trigger_source: str) -> None:
        """Set the trigger source of transient and acquire, e.g. AINT for the automatic internal trigger."""
        self.port.write(f":TRIG{channel}:ALL:SOUR {trigger_source}")

    @command
    def set_trigger_timer(self, channel: Channel, trigger_timer: Seconds | None) -> None:
        """Set the interval of the timer trigger, None for the minimum."""
        self.port.write(f":TRIG{channel}:ALL:TIM {'MIN' if trigger_timer is None else trigger_timer}")

    @command
    def set_format_elements(self, format_elements: list[FormatElement]) -> None:
        """Set the elements that a measurement answers, in this order."""
        self.port.write(f":FORM:ELEM:SENS {','.join(format_elements)}")

    @command
    def set_timer_count_auto_reset(self, timer_count_auto_reset: bool) -> None:
        """Switch the automatic reset of the time stamp counter at the start of a measurement on or off."""
        self.port.write(f":SYST:TIME:TIM:COUN:RES:AUTO {'ON' if timer_count_auto_reset else 'OFF'}")

    @command
    def set_low_terminal(self, channel: Channel, low_terminal: LowTerminal) -> None:
        """Set the low terminal to ground (GRO) or floating (FLO)."""
        self.port.write(f":OUTP{channel}:LOW {low_terminal}")

    @command
    def set_output(self, channel: Channel, output: bool) -> None:
        """Switch the output on or off."""
        self.port.write(f":OUTP{channel} {'ON' if output else 'OFF'}")

    @command
    def set_output_protection(self, channel: Channel, output_protection: bool) -> None:
        """Switch the output protection on or off: the output switches off when the compliance is reached.

        This protects the device under test from further voltage or current. It does not change whether the
        compliance is active. The default after a reset (*RST) is off.
        """
        self.port.write(f":OUTP{channel}:PROT {'ON' if output_protection else 'OFF'}")

    @command
    def set_voltage(self, channel: Channel, voltage: Volts) -> None:
        """Set the output voltage, or the base voltage of a pulse."""
        # Five significant digits keep the command short
        self.port.write(f":SOUR{channel}:VOLT {voltage:.4E}")

    @command
    def set_current(self, channel: Channel, current: Amperes) -> None:
        """Set the output current, or the base current of a pulse."""
        self.port.write(f":SOUR{channel}:CURR {current:.4E}")

    @command
    def set_voltage_start(self, channel: Channel, voltage_start: Volts) -> None:
        """Set the start voltage of a sweep, the pulse voltage in pulse mode."""
        self.port.write(f":SOUR{channel}:VOLT:STAR {voltage_start:.4E}")

    @command
    def set_voltage_stop(self, channel: Channel, voltage_stop: Volts) -> None:
        """Set the stop voltage of a sweep, the pulse voltage in pulse mode."""
        self.port.write(f":SOUR{channel}:VOLT:STOP {voltage_stop:.4E}")

    @command
    def set_current_start(self, channel: Channel, current_start: Amperes) -> None:
        """Set the start current of a sweep, the pulse current in pulse mode."""
        self.port.write(f":SOUR{channel}:CURR:STAR {current_start:.4E}")

    @command
    def set_current_stop(self, channel: Channel, current_stop: Amperes) -> None:
        """Set the stop current of a sweep, the pulse current in pulse mode."""
        self.port.write(f":SOUR{channel}:CURR:STOP {current_stop:.4E}")

    @command
    def initiate(self, channel: Channel) -> None:
        """Start the transient and acquire actions of the channel, e.g. the pulses."""
        self.port.write(f":INIT (@{channel})")

    @command(returns=("operation_condition",), reads="state")
    def get_operation_condition(self) -> int:
        """Return the operation condition register."""
        return int(self.port.query(":STAT:OPER:COND?"))

    @command(returns=("voltage", "current"))
    def get_voltage_and_current(self, channel: Channel) -> tuple[Volts, Amperes]:
        """Measure voltage and current."""
        values = self.port.query(f":MEAS? (@{channel})").split(",")
        return float(values[0]), float(values[1])

    @command(returns=("voltage", "current"), reads="last")
    def fetch_voltage_and_current(self, channel: Channel) -> tuple[Volts, Amperes]:
        """Return voltage and current of the first reading in the memory, e.g. of the last pulse measurement."""
        values = self.port.query(f":FETC:ARR? (@{channel})").split(",")
        return float(values[0]), float(values[1])
