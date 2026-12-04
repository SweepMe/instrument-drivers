# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022-2026 Gennaro Tortone
# (Istituto Nazionale di Fisica Nucleare - Sezione di Napoli - tortone@na.infn.it)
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
# * Instrument: Keysight N6705

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Channel = Annotated[int, Selector(), Range(1, 4)]
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Seconds = Annotated[float, Unit("s"), Range(0, None)]
SourceQuantity = Literal["Voltage", "Current"]

# Sweep mode -> sourced quantity. "Current A" is the label of earlier versions, kept for saved sequences.
SOURCES: dict[str, SourceQuantity] = {
    "Voltage in V": "Voltage",
    "Current in A": "Current",
    "Current A": "Current",
}

# Measure range labels -> range in V or A; autorange is supported only by the N678x modules
VOLTAGE_RANGES: dict[str, float] = {
    "51 V": 51.0,
    "5.5 V": 5.5,
}
CURRENT_RANGES: dict[str, float] = {
    "3.06 A": 3.06,
    "100 mA": 0.1,
    "200 µA": 0.0002,  # option 2UA
    "100 µA": 0.0001,  # option 1UA
}

SPEEDS = ("Fast", "Medium", "Slow")

# Measurement points of one power line cycle at 50 Hz (the Medium speed); 3255 at 60 Hz
POINTS_PER_PLC = 3906

# Quantity -> SCPI node of the source and of the arbitrary waveform (pulse) commands
SOURCE_COMMANDS: dict[SourceQuantity, str] = {"Voltage": "VOLT", "Current": "CURR"}
ARB_FUNCTIONS: dict[SourceQuantity, str] = {"Voltage": "VOLTAGE", "Current": "CURRENT"}

# Bits of the questionable status condition register
OVERVOLTAGE_BIT = 1 << 0
OVERCURRENT_BIT = 1 << 1


class Device(EmptyDevice):
    """Driver for one output channel of the Keysight N6705 DC power analyzer."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Keysight N6705"

        self.variables = ["Voltage", "Current", "OVP", "OCP"]
        self.units = ["V", "A", "", ""]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.port_manager = True
        self.port_types = ["TCPIP", "GPIB"]
        self.port_properties = {
            "EOL": "\n",
        }

        # GUI parameters, as given; configure() converts and checks them
        self.sweep_mode: str = "Voltage in V"
        self.channel_text: str = "1"
        self.protection: Any = 100e-6
        self.voltage_range_label: str = "51 V"
        self.current_range_label: str = "3.06 A"
        self.four_wire: bool = False
        self.speed: str = "Fast"
        self.pulse: bool = False
        self.pulse_on_time_text: Any = 0.5
        self.pulse_off_time_text: Any = 0.5
        self.pulse_off_level_text: Any = 0.0

        # Converted values
        self.channel: int = 1
        self.source: SourceQuantity = "Voltage"
        self.compliance: float = 100e-6
        self.voltage_range: float = 51.0
        self.current_range: float = 3.06
        self.pulse_on_time: float = 0.5
        self.pulse_off_time: float = 0.5
        self.pulse_off_level: float = 0.0
        self.channel_model: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["Voltage in V", "Current in A"],
            "Channel": ["1", "2", "3", "4"],
            "Range": list(CURRENT_RANGES),
            "RangeVoltage": list(VOLTAGE_RANGES),
            "Compliance": 100e-6,
            "4wire": False,
            "Speed": list(SPEEDS),
            "CheckPulse": False,
            "PulseOnTime": 0.5,
            "PulseOffTime": 0.5,
            "PulseOffLevel": 0.0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI; they are converted and checked in configure()."""
        self.sweep_mode = parameters.get("SweepMode", "Voltage in V")
        self.protection = parameters.get("Compliance", 100e-6)
        self.voltage_range_label = parameters.get("RangeVoltage", "51 V")
        self.current_range_label = parameters.get("Range", "3.06 A")
        self.four_wire = bool(parameters.get("4wire", False))
        self.speed = parameters.get("Speed", "Fast")

        self.pulse = bool(parameters.get("CheckPulse", False))
        self.pulse_on_time_text = parameters.get("PulseOnTime", 0.5)
        self.pulse_off_time_text = parameters.get("PulseOffTime", 0.5)
        self.pulse_off_level_text = parameters.get("PulseOffLevel", 0.0)

        self.channel_text = str(parameters.get("Channel", "1"))

    def initialize(self) -> None:
        """Reset the instrument at the start of the run."""
        self.reset()

    def configure(self) -> None:
        """Convert and check the GUI values, then set up source, compliance, pulse and measurement of the channel."""
        self.convert_gui_parameters()

        self.channel_model = self.get_channel_model(self.channel)
        is_n678x = self.channel_model.startswith("N678")

        if self.source == "Voltage":
            self.set_remote_sense(self.channel, self.four_wire)
            self.set_source_mode(self.channel, "Voltage", "Fixed")

            # Compliance: current limit of the N678x, else the current setting with the overcurrent protection
            if is_n678x:
                self.set_current_limit(self.channel, self.compliance)
            else:
                self.set_current(self.channel, self.compliance)
                self.set_current_protection_state(self.channel, True)

        else:
            self.set_source_mode(self.channel, "Current", "Fixed")

            # Compliance: overvoltage protection, sensed at the 4-wire terminals by the N678x
            if is_n678x:
                self.set_remote_voltage_protection(self.channel, self.compliance)
            else:
                self.set_voltage_protection(self.channel, self.compliance)

        if self.pulse:
            self.set_source_mode(self.channel, self.source, "Arbitrary")
            self.set_arb_shape(self.channel, "Pulse")
            self.set_arb_function(self.channel, self.source)
            self.set_arb_count(self.channel, "Infinite")

        self.set_voltage_measure_range(self.channel, self.voltage_range)
        self.set_current_measure_range(self.channel, self.current_range)

        # Speed: Medium is 1 PLC, Fast 0.1 PLC, Slow 10 PLC
        sweep_points = POINTS_PER_PLC
        if self.speed == "Fast":
            sweep_points = int(sweep_points / 10)
        elif self.speed == "Slow":
            sweep_points *= 10
        self.set_sweep_points(self.channel, sweep_points)

    def poweron(self) -> None:
        """Switch the output on; for pulses, also start the arbitrary waveform."""
        if self.pulse:
            self.set_arb_count(self.channel, "Infinite")
            self.set_arb_trigger_source("Immediate")
            self.set_output(self.channel, True)
            self.initiate_transient(self.channel)
        else:
            self.set_output(self.channel, True)

    def poweroff(self) -> None:
        """Switch the output off; for pulses, also abort the arbitrary waveform."""
        self.set_output(self.channel, False)
        if self.pulse:
            self.abort_transient(self.channel)

    def apply(self) -> None:
        """Source the sweep value, as a level or as the top level of the pulse."""
        value = float(self.value)

        if self.pulse:
            self.abort_transient(self.channel, wait=True)
            self.set_pulse(
                self.channel,
                self.source,
                start_time=self.pulse_off_time / 2,
                start_level=self.pulse_off_level,
                top_time=self.pulse_on_time,
                top_level=value,
                end_time=self.pulse_off_time / 2,
            )
            self.initiate_transient(self.channel)
        elif self.source == "Voltage":
            self.set_voltage(self.channel, value)
        else:
            self.set_current(self.channel, value)

    def call(self) -> list[float | bool]:
        """Measure voltage and current and read the overvoltage and overcurrent protection states."""
        voltage = self.get_voltage(self.channel)

        # The N6761A and N6762A measure voltage and current at the same time
        if self.channel_model.startswith("N676"):
            current = self.fetch_current(self.channel)
        else:
            current = self.get_current(self.channel)

        condition = self.get_questionable_condition(self.channel)

        return [voltage, current, bool(condition & OVERVOLTAGE_BIT), bool(condition & OVERCURRENT_BIT)]

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def convert_gui_parameters(self) -> None:
        """Convert the GUI values and refuse unknown selections."""
        if self.sweep_mode not in SOURCES:
            msg = f"SweepMode '{self.sweep_mode}' is not supported. Choose 'Voltage in V' or 'Current in A'."
            raise ValueError(msg)
        self.source = SOURCES[self.sweep_mode]

        try:
            self.channel = int(self.channel_text)
        except ValueError as e:
            msg = f"Channel '{self.channel_text}' is not supported. Choose one of 1, 2, 3, 4."
            raise ValueError(msg) from e

        if self.voltage_range_label not in VOLTAGE_RANGES:
            choices = ", ".join(VOLTAGE_RANGES)
            msg = f"RangeVoltage '{self.voltage_range_label}' is not supported. Choose one of {choices}."
            raise ValueError(msg)
        self.voltage_range = VOLTAGE_RANGES[self.voltage_range_label]

        if self.current_range_label not in CURRENT_RANGES:
            msg = f"Range '{self.current_range_label}' is not supported. Choose one of {', '.join(CURRENT_RANGES)}."
            raise ValueError(msg)
        self.current_range = CURRENT_RANGES[self.current_range_label]

        if self.speed not in SPEEDS:
            msg = f"Speed '{self.speed}' is not supported. Choose one of {', '.join(SPEEDS)}."
            raise ValueError(msg)

        self.compliance = self.to_float("Compliance", self.protection)
        if self.pulse:
            self.pulse_on_time = self.to_float("PulseOnTime", self.pulse_on_time_text)
            self.pulse_off_time = self.to_float("PulseOffTime", self.pulse_off_time_text)
            self.pulse_off_level = self.to_float("PulseOffLevel", self.pulse_off_level_text)

    @staticmethod
    def to_float(key: str, value: str | float) -> float:
        """Convert a GUI value to a float, with a message naming the field."""
        try:
            return float(value)
        except (TypeError, ValueError) as e:
            msg = f"{key} '{value}' is not a number."
            raise ValueError(msg) from e

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST)."""
        self.port.write("*RST")

    @command(returns=("channel_model",), reads="state")
    def get_channel_model(self, channel: Channel) -> str:
        """Return the model of the module in the channel, e.g. N6781A."""
        return self.port.query(f"SYST:CHAN:MODEL? (@{channel})")

    @command
    def set_remote_sense(self, channel: Channel, remote_sense: bool) -> None:
        """Sense the voltage at the external 4-wire terminals (True) or internally (False)."""
        sense_source = "EXT" if remote_sense else "INT"
        self.port.write(f"VOLT:SENSE:SOURCE {sense_source}, (@{channel})")

    @command
    def set_source_mode(
        self,
        channel: Channel,
        source: SourceQuantity,
        source_mode: Literal["Fixed", "Arbitrary"],
    ) -> None:
        """Set the mode of the voltage or current source: a fixed level or the arbitrary waveform (pulse)."""
        if source_mode == "Fixed":
            self.port.write(f"{SOURCE_COMMANDS[source]}:MODE FIX, (@{channel})")
        else:
            self.port.write(f"{ARB_FUNCTIONS[source]}:MODE ARB, (@{channel})")

    @command
    def set_voltage(self, channel: Channel, voltage: Volts) -> None:
        """Set the output voltage."""
        self.port.write(f"VOLT {voltage}, (@{channel})")

    @command
    def set_current(self, channel: Channel, current: Amperes) -> None:
        """Set the output current; in voltage mode of modules other than the N678x it is the current compliance."""
        self.port.write(f"CURR {current}, (@{channel})")

    @command
    def set_current_limit(self, channel: Channel, current_limit: Amperes) -> None:
        """Set the current limit of an N678x module in voltage mode."""
        self.port.write(f"CURR:LIMIT {current_limit}, (@{channel})")

    @command
    def set_current_protection_state(self, channel: Channel, current_protection: bool) -> None:
        """Switch the overcurrent protection on or off."""
        self.port.write(f"CURR:PROT:STAT {'ON' if current_protection else 'OFF'}, (@{channel})")

    @command
    def set_voltage_protection(self, channel: Channel, voltage_protection: Volts) -> None:
        """Set the overvoltage protection level."""
        self.port.write(f"VOLT:PROT {voltage_protection}, (@{channel})")

    @command
    def set_remote_voltage_protection(self, channel: Channel, remote_voltage_protection: Volts) -> None:
        """Set the overvoltage protection level of an N678x module, sensed at the 4-wire terminals."""
        self.port.write(f"VOLT:PROT:REMOTE {remote_voltage_protection}, (@{channel})")

    @command
    def set_arb_shape(self, channel: Channel, arb_shape: Literal["Pulse"]) -> None:
        """Set the shape of the arbitrary waveform."""
        self.port.write(f"ARB:FUNC:SHAPE {arb_shape.upper()}, (@{channel})")

    @command
    def set_arb_function(self, channel: Channel, arb_function: SourceQuantity) -> None:
        """Set whether the arbitrary waveform is a voltage or a current waveform."""
        self.port.write(f"ARB:FUNC:TYPE {ARB_FUNCTIONS[arb_function]}, (@{channel})")

    @command
    def set_arb_count(self, channel: Channel, arb_count: Literal["Infinite"]) -> None:
        """Set how often the arbitrary waveform repeats: infinite."""
        self.port.write(f"ARB:COUNT {arb_count[:3].upper()}, (@{channel})")

    @command
    def set_arb_trigger_source(self, trigger_source: Literal["Immediate"]) -> None:
        """Set the trigger source of the arbitrary waveforms of all channels."""
        self.port.write(f"TRIG:ARB:SOURCE {trigger_source[:3].upper()}")

    @command
    def set_pulse(  # noqa: PLR0913  # the five values of the pulse
        self,
        channel: Channel,
        pulse_source: SourceQuantity,
        start_time: Seconds,
        start_level: float,
        top_time: Seconds,
        top_level: float,
        end_time: Seconds,
    ) -> None:
        """Set the pulse: start time at the start level, top time at the top level, end time at the start level.

        The levels are in V for a voltage pulse and in A for a current pulse.
        """
        prefix = f"ARB:{ARB_FUNCTIONS[pulse_source]}:PULSE"
        self.port.write(f"{prefix}:START:TIME {start_time}, (@{channel})")
        self.port.write(f"{prefix}:START:LEVEL {start_level}, (@{channel})")
        self.port.write(f"{prefix}:TOP:TIME {top_time}, (@{channel})")
        self.port.write(f"{prefix}:TOP:LEVEL {top_level}, (@{channel})")
        self.port.write(f"{prefix}:END:TIME {end_time}, (@{channel})")

    @command
    def initiate_transient(self, channel: Channel) -> None:
        """Start the transient system, which runs the arbitrary waveform."""
        self.port.write(f"INIT:TRAN (@{channel})")

    @command
    def abort_transient(self, channel: Channel, wait: bool = False) -> None:
        """Abort the transient system; with wait, the instrument finishes the abort before the next command."""
        suffix = "; *WAI" if wait else ""
        self.port.write(f"ABORT:TRAN (@{channel}){suffix}")

    @command
    def set_output(self, channel: Channel, output: bool) -> None:
        """Switch the output on or off."""
        self.port.write(f"OUTP {'ON' if output else 'OFF'}, (@{channel})")

    @command
    def set_voltage_measure_range(self, channel: Channel, voltage_range: Volts) -> None:
        """Set the voltage measurement range: 51 V or 5.5 V."""
        self.port.write(f"SENSE:VOLT:RANGE {voltage_range:g}, (@{channel})")

    @command
    def set_current_measure_range(self, channel: Channel, current_range: Amperes) -> None:
        """Set the current measurement range: 3.06 A, 100 mA, or 200 µA / 100 µA with the options 2UA / 1UA."""
        self.port.write(f"SENSE:CURR:RANGE {current_range:g}, (@{channel})")

    @command
    def set_sweep_points(self, channel: Channel, sweep_points: Annotated[int, Range(1, None)]) -> None:
        """Set the number of points of one measurement, which sets the integration time."""
        self.port.write(f"SENSE:SWEEP:POINTS {sweep_points}, (@{channel})")

    @command(returns=("voltage",))
    def get_voltage(self, channel: Channel) -> Volts:
        """Measure the voltage."""
        return float(self.port.query(f"MEAS:VOLT? (@{channel})"))

    @command(returns=("current",))
    def get_current(self, channel: Channel) -> Amperes:
        """Measure the current."""
        return float(self.port.query(f"MEAS:CURR? (@{channel})"))

    @command(returns=("current",), reads="last")
    def fetch_current(self, channel: Channel) -> Amperes:
        """Return the current of the last measurement, for modules that measure voltage and current together."""
        return float(self.port.query(f"FETCH:CURR? (@{channel})"))

    @command(returns=("questionable_condition",), reads="state")
    def get_questionable_condition(self, channel: Channel) -> int:
        """Return the questionable status condition register: bit 0 overvoltage, bit 1 overcurrent protection."""
        return int(self.port.query(f"STAT:QUES:COND? (@{channel})"))
