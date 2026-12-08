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


# SweepMe! driver
# * Module: SMU
# * Instrument: Keithley 236

"""SweepMe! SMU driver for the Keithley 236, 237 and 238 source measure units (DDC commands over GPIB)."""

from __future__ import annotations

import math
from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
MAX_PULSE_TIME_MS = 65000
"""Longest delay, pulse on and pulse off time of the instrument in ms."""
Milliseconds = Annotated[int, Unit("ms"), Range(0, MAX_PULSE_TIME_MS)]
RangeCode = Annotated[int, Range(0, 10)]
"""Source or measurement range code of the B, L and Q commands, 0 = Auto (see RANGES)."""
SourceType = Literal[0, 1]
SourceFunction = Literal[0, 1]
IntegrationTime = Literal[0, 1, 2, 3]
FilterReadings = Literal[1, 2, 4, 8, 16, 32]
OutputItems = Annotated[int, Range(0, 15)]
OutputFormat = Literal[0, 1, 2, 3, 4]
OutputLines = Literal[0, 1, 2]
TriggerOrigin = Literal[0, 1, 2, 3, 4]
TriggerIn = Annotated[int, Range(0, 8)]
TriggerOut = Annotated[int, Range(0, 8)]
SweepEndTrigger = Literal[0, 1]

# SweepMode -> source type of the F command (0 = source V and measure I, 1 = source I and measure V)
SOURCES: dict[str, int] = {
    "Voltage in V": 0,
    "Current in A": 1,
    "Voltage [V]": 0,  # label of earlier versions of this driver, still found in saved sequences
    "Current [A]": 1,  # label of earlier versions of this driver, still found in saved sequences
}

# Source and measuring range -> range code of the B, L and Q commands; the code defines limit and resolution.
# A code means a current range for a current and a voltage range for a voltage.
RANGE_1100_V = "1 uA | (1100 V 237 only)"
RANGE_1_A = "1A (238 only)"
RANGES: dict[str, int] = {
    "Auto": 0,
    "1 nA | 1.1 V (1.5 V 238 only)": 1,
    "10 nA | 11 V (15 V 238 only)": 2,
    "100 nA | 110 V": 3,
    RANGE_1100_V: 4,
    "10 uA": 5,
    "100 uA": 6,
    "1 mA": 7,
    "10 mA": 8,
    "100 mA": 9,
    RANGE_1_A: 10,
}

# Measuring range -> current limit in A, to check a current compliance
CURRENT_LIMITS: dict[str, float] = {
    "1 nA | 1.1 V (1.5 V 238 only)": 1e-09,
    "10 nA | 11 V (15 V 238 only)": 1e-08,
    "100 nA | 110 V": 1e-07,
    RANGE_1100_V: 1e-06,
    "10 uA": 1e-05,
    "100 uA": 1e-04,
    "1 mA": 1e-03,
    "10 mA": 1e-02,
    "100 mA": 1e-01,
    RANGE_1_A: 1,
}

# Measuring range -> voltage limit in V, to check a voltage compliance; the other ranges are current ranges only
VOLTAGE_LIMITS: dict[str, float] = {
    "1 nA | 1.1 V (1.5 V 238 only)": 1.1,
    "10 nA | 11 V (15 V 238 only)": 11,
    "100 nA | 110 V": 110,
    RANGE_1100_V: 1100,
}

# Speed -> integration time code of the S command (0 = 416 us, 1 = 4 ms, 2 = 16.67 ms, 3 = 20 ms)
SPEEDS: dict[str, int] = {"Fast": 0, "Medium": 1, "Slow": 3}

# Range Validity Check and Pulse Timing Check
CHECKS: dict[str, bool] = {"Enabled": True, "Disabled": False}

# Number of readings of the filter -> code of the P command
FILTER_CODES: dict[int, int] = {1: 0, 2: 1, 4: 2, 8: 3, 16: 4, 32: 5}
MAX_FILTER_EXPONENT = 5
"""The filter averages at most 2**5 = 32 readings."""

WARNING_VALUE_OUT_OF_RANGE = 5
"""Index of the 'Value Out of Range' bit in the U9 warning status word 'WRSxx1xxxxxxx'."""

WARNING_PULSE_TIMES_NOT_MET = 8
"""Index of the 'Pulse Times Not Met' bit in the U9 warning status word 'WRSxxxxx1xxxx'."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the Keithley 236, 237 and 238 source measure units."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Keithley236"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["GPIB"]

        self.port_properties = {
            # appended to every write: executes the commands and avoids the "value out of range" error on GPIB start
            "GPIB_EOLwrite": "X",
            # avoids I/O errors when the warning status is requested right after reading a measurement result
            "delay": 0.1,
        }

        self.gui_parameters: dict[str, Any] = {}
        self.model_id: str = ""

        # typed values, converted from the GUI parameters in configure()
        self.source_type: int = 0
        self.source_range_label: str = "Auto"
        self.source_range: int = 0
        self.measure_range_label: str = "Auto"
        self.measure_range: int = 0
        self.compliance: float = 100e-6
        self.integration_time: int = 0
        self.four_wire: bool = False
        self.filter_readings: int = 1
        self.range_check: bool = True
        self.pulse_check: bool = True
        self.pulse_mode: bool = False
        self.pulse_count: int = 1  # several pulses are not supported yet
        self.pulse_on_time_ms: int = 100
        self.pulse_off_time_ms: int = 100
        self.pulse_off_level: float = 0.0

        self.warnings: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": list(SOURCES)[:2],  # without the labels of earlier versions
            "RouteOut": ["Rear"],
            "Speed": list(SPEEDS),
            "Average": 1,
            "4wire": False,
            "Compliance": 100e-6,
            "Sourcing Range": list(RANGES),
            "Measuring Range": list(RANGES),
            "Range Validity Check": list(CHECKS),
            "Pulse Timing Check": list(CHECKS),
            "CheckPulse": False,
            "PulseOnTime": 0.100,
            "PulseOffTime": 0.100,
            "PulseOffLevel": 0.0,
            # a PulseCount field is not offered: several pulses are not supported yet
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and checks them."""
        self.gui_parameters = parameters

    def initialize(self) -> None:
        """Read the model (236 standard, 237 high voltage or 238 high current) and restore the factory defaults."""
        self.model_id = self.get_identification()
        self.reset()

    def deinitialize(self) -> None:
        """Switch back to local sensing."""
        self.set_remote_sense(False)

    def configure(self) -> None:
        """Convert and check the GUI parameters, then write the configuration to the instrument."""
        self._convert_gui_parameters()
        self._check_ranges()

        if self.pulse_mode:
            self.set_source_and_function(self.source_type, 1)  # sweep function for pulses
            self.set_output_data_format(5, 2, 1)  # source and measure value, ASCII, one line of sweep data per talk
            self.set_trigger_configuration(4, 8, 0, 0)  # immediate trigger (H0) starts a single pulse
        else:
            self.set_source_and_function(self.source_type, 0)  # DC function
            self.set_output_data_format(5, 2, 0)  # source and measure value, ASCII, one line of DC data per talk
            self.set_trigger_configuration(4, 0, 0, 0)  # immediate trigger (H0), continuous

        self.set_compliance(self.compliance, self.measure_range)
        self.set_integration_time(self.integration_time)
        self.set_remote_sense(self.four_wire)
        self.set_filter(self.filter_readings)
        # enable the triggers in case they were disabled
        self.set_trigger_control(True)

    def poweron(self) -> None:
        """Set the unit to operate."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Set the unit to standby."""
        self.set_output(False)

    def apply(self) -> None:
        """Apply the sweep value as DC level, or as pulse level on top of the pulse off level."""
        if not self.pulse_mode:
            self.set_bias(float(self.value), self.source_range, 0)
        else:
            # The bias and the pulses must use the same source range. Otherwise, the range might switch in between,
            # and the instrument cannot meet the pulse times.
            self.set_bias(self.pulse_off_level, self.source_range, 0)
            self.set_pulsed_sweep(
                float(self.value),
                self.source_range,
                self.pulse_count,
                self.pulse_on_time_ms,
                self.pulse_off_time_ms,
            )

    def measure(self) -> None:
        """Trigger the measurement; call() reads the result."""
        self.trigger()

    def call(self) -> list[float]:
        """Read voltage and current, and raise if the warning status reports a range or pulse timing problem."""
        voltage, current = self.fetch_voltage_and_current()

        # The warning status is read after the measurement result, so that the output buffer is read first.
        self.warnings = self.get_warning_status()

        # The instrument reports "Value Out of Range" when the compliance is above the measuring range or the
        # sweep value is above the source range. The compliance is checked in configure(), so a warning here means
        # that the sweep value is out of the source range.
        if self.range_check and self.warnings[WARNING_VALUE_OUT_OF_RANGE] == "1":
            msg = (
                'The instrument reported the warning "Value Out of Range": it could not apply the sweep value '
                f"{self.value} within the Sourcing Range '{self.source_range_label}'. Choose a larger Sourcing Range, "
                "or switch off the Range Validity Check."
            )
            raise ValueError(msg)

        if self.pulse_mode and self.pulse_check and self.warnings[WARNING_PULSE_TIMES_NOT_MET] == "1":
            msg = (
                'The instrument reported the warning "Pulse Times Not Met": it could not apply the pulse for '
                f"{self.pulse_on_time_ms} ms on and {self.pulse_off_time_ms} ms off. Check the pulse times, or switch "
                "off the Pulse Timing Check."
            )
            raise ValueError(msg)

        return [voltage, current]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the model number and firmware revision (U0), e.g. '236A01'."""
        return self.port.query("U0")

    @command
    def reset(self) -> None:
        """Restore the factory defaults (J0)."""
        self.port.write("J0")

    @command
    def set_source_and_function(self, source_type: SourceType, source_function: SourceFunction) -> None:
        """Set the source (0 = source V and measure I, 1 = source I and measure V) and function (0 = DC, 1 = sweep)."""
        self.port.write(f"F{source_type},{source_function}")
        self.source_type = source_type

    @command
    def set_output_data_format(
        self,
        output_items: OutputItems,
        output_format: OutputFormat,
        output_lines: OutputLines,
    ) -> None:
        """Set the output data format (G): items (sum of 1 source, 2 delay, 4 measure, 8 time), format and lines."""
        self.port.write(f"G{output_items},{output_format},{output_lines}")

    @command
    def set_trigger_configuration(
        self,
        trigger_origin: TriggerOrigin,
        trigger_in: TriggerIn,
        trigger_out: TriggerOut,
        sweep_end_trigger: SweepEndTrigger,
    ) -> None:
        """Set the trigger configuration (T): origin (4 = H0 only), input effect, output and sweep end trigger."""
        self.port.write(f"T{trigger_origin},{trigger_in},{trigger_out},{sweep_end_trigger}")

    @command
    def set_compliance(self, compliance: float, measure_range: RangeCode) -> None:
        """Set the compliance (in A when sourcing a voltage, in V when sourcing a current) and measuring range."""
        self.port.write(f"L{compliance},{measure_range}")

    @command
    def set_integration_time(self, integration_time: IntegrationTime) -> None:
        """Set the integration time: 0 = 416 us, 1 = 4 ms, 2 = 16.67 ms (60 Hz), 3 = 20 ms (50 Hz)."""
        self.port.write(f"S{integration_time}")

    @command
    def set_remote_sense(self, remote_sense: bool) -> None:
        """Switch remote (4-wire) sensing on or off (local sensing)."""
        self.port.write("O1" if remote_sense else "O0")

    @command
    def set_filter(self, filter_readings: FilterReadings) -> None:
        """Set the number of readings the filter averages; 1 switches the filter off."""
        self.port.write(f"P{FILTER_CODES[filter_readings]}")

    @command
    def set_trigger_control(self, trigger_control: bool) -> None:
        """Enable or disable input triggering and the generation of output triggers."""
        self.port.write("R1" if trigger_control else "R0")

    @command
    def set_output(self, output: bool) -> None:
        """Set the unit to operate (output on) or to standby (output off)."""
        self.port.write("N1" if output else "N0")

    @command
    def set_bias(self, bias: float, source_range: RangeCode, delay: Milliseconds) -> None:
        """Set the DC source level (in V when sourcing a voltage, in A when sourcing a current), range and delay."""
        self.port.write(f"B{bias},{source_range},{delay}")

    @command
    def set_pulsed_sweep(
        self,
        pulse_level: float,
        pulse_range: RangeCode,
        pulse_count: int,
        pulse_on_time: Milliseconds,
        pulse_off_time: Milliseconds,
    ) -> None:
        """Create a fixed level pulsed sweep (Q3) at the level, in V or A, on top of the bias level."""
        self.port.write(f"Q3,{pulse_level},{pulse_range},{pulse_count},{pulse_on_time},{pulse_off_time}")

    @command
    def trigger(self) -> None:
        """Trigger a measurement immediately (H0)."""
        self.port.write("H0")

    @command(returns=("voltage", "current"), reads="last")
    def fetch_voltage_and_current(self) -> tuple[Volts, Amperes]:
        """Read the source and measure value of the last trigger and return them as voltage and current."""
        source_value, measure_value = self.port.read().split(",")
        if self.source_type == SOURCES["Voltage in V"]:
            return float(source_value), float(measure_value)
        return float(measure_value), float(source_value)

    @command(returns=("warning_status",), reads="state")
    def get_warning_status(self) -> str:
        """Return the warning status word (U9), e.g. 'WRS0000000000'."""
        return self.port.query("U9")

    # --- Helpers of the semantic functions ---

    def _convert_gui_parameters(self) -> None:
        """Convert the GUI parameters into typed attributes and check the single values."""
        parameters = self.gui_parameters

        self.source_type = lookup(SOURCES, "SweepMode", parameters.get("SweepMode", "Voltage in V"))
        self.source_range_label = parameters.get("Sourcing Range", "Auto")
        self.source_range = lookup(RANGES, "Sourcing Range", self.source_range_label)
        self.measure_range_label = parameters.get("Measuring Range", "Auto")
        self.measure_range = lookup(RANGES, "Measuring Range", self.measure_range_label)
        self.integration_time = lookup(SPEEDS, "Speed", parameters.get("Speed", "Fast"))
        self.range_check = lookup(CHECKS, "Range Validity Check", parameters.get("Range Validity Check", "Enabled"))
        self.pulse_check = lookup(CHECKS, "Pulse Timing Check", parameters.get("Pulse Timing Check", "Enabled"))
        self.four_wire = bool(parameters.get("4wire", False))
        self.pulse_mode = bool(parameters.get("CheckPulse", False))

        compliance = parameters.get("Compliance", 100e-6)
        try:
            self.compliance = float(compliance)
        except (TypeError, ValueError) as e:
            msg = f"Compliance must be a number, not '{compliance}'."
            raise ValueError(msg) from e

        average = parameters.get("Average", 1)
        try:
            average_count = int(average)
        except (TypeError, ValueError) as e:
            msg = f"Average must be a whole number, not '{average}'."
            raise ValueError(msg) from e
        # the filter averages 2**n readings; other numbers are rounded to the nearest one on a log2 scale
        exponent = round(math.log2(average_count)) if average_count >= 1 else -1
        if not 0 <= exponent <= MAX_FILTER_EXPONENT:
            msg = f"Average {average} is not supported. Use 1, 2, 4, 8, 16 or 32 for the number of averages."
            raise ValueError(msg)
        self.filter_readings = 2**exponent

        if self.pulse_mode:
            self.pulse_on_time_ms = self._convert_pulse_time("PulseOnTime", parameters.get("PulseOnTime", 0.1))
            self.pulse_off_time_ms = self._convert_pulse_time("PulseOffTime", parameters.get("PulseOffTime", 0.1))
            pulse_off_level = parameters.get("PulseOffLevel", 0.0)
            try:
                self.pulse_off_level = float(pulse_off_level)
            except (TypeError, ValueError) as e:
                msg = f"PulseOffLevel must be a number, not '{pulse_off_level}'."
                raise ValueError(msg) from e

    @staticmethod
    def _convert_pulse_time(key: str, pulse_time: Any) -> int:  # noqa: ANN401 - a GUI value of any type
        """Convert a pulse time in s into whole ms (truncated), as the instrument expects."""
        try:
            pulse_time_ms = int(float(pulse_time) * 1000)
        except (TypeError, ValueError) as e:
            msg = f"{key} must be a number in s, not '{pulse_time}'."
            raise ValueError(msg) from e
        if not 0 <= pulse_time_ms <= MAX_PULSE_TIME_MS:
            msg = f"{key} must be between 0 s and 65 s, not {pulse_time} s."
            raise ValueError(msg)
        return pulse_time_ms

    def _check_ranges(self) -> None:
        """Check the ranges against the model, the pulse mode and the compliance."""
        is_237 = self.model_id.startswith("237")
        is_238 = self.model_id.startswith("238")
        source_voltage = self.source_type == SOURCES["Voltage in V"]

        # Range code 4 is 1100 V for a voltage (237 only), range code 10 is 1 A for a current (238 only).
        source_1100_v = source_voltage and self.source_range_label == RANGE_1100_V
        measure_1100_v = not source_voltage and self.measure_range_label == RANGE_1100_V
        if not is_237 and (source_1100_v or measure_1100_v):
            msg = f"The 1100 V range is only available on the Keithley 237, not on the connected '{self.model_id}'."
            raise ValueError(msg)

        source_1_a = not source_voltage and self.source_range_label == RANGE_1_A
        measure_1_a = source_voltage and self.measure_range_label == RANGE_1_A
        if not is_238 and (source_1_a or measure_1_a):
            msg = f"The 1 A range is only available on the Keithley 238, not on the connected '{self.model_id}'."
            raise ValueError(msg)

        # Auto ranging is not possible in pulse mode
        if self.pulse_mode and self.source_range == RANGES["Auto"]:
            msg = "Sourcing Range 'Auto' is not possible in pulse mode. Choose a fixed range."
            raise ValueError(msg)
        if self.pulse_mode and self.measure_range == RANGES["Auto"]:
            msg = "Measuring Range 'Auto' is not possible in pulse mode. Choose a fixed range."
            raise ValueError(msg)

        # The compliance must not be above the measuring range; Auto has no such limit.
        if self.measure_range_label == "Auto":
            return
        if source_voltage:
            # sourcing a voltage, the compliance is a current
            limit = CURRENT_LIMITS[self.measure_range_label]
            unit = "A"
        elif self.measure_range_label in VOLTAGE_LIMITS:
            # sourcing a current, the compliance is a voltage
            limit = VOLTAGE_LIMITS[self.measure_range_label]
            unit = "V"
        else:
            msg = (
                f"Measuring Range '{self.measure_range_label}' is a current range only and cannot measure the voltage "
                f"when sourcing a current. Choose one of {list(VOLTAGE_LIMITS)} or Auto."
            )
            raise ValueError(msg)
        if self.compliance > limit:
            msg = (
                f"Compliance {self.compliance} {unit} is higher than the Measuring Range '{self.measure_range_label}' "
                f"({limit} {unit}). Choose a larger measuring range or a lower compliance."
            )
            raise ValueError(msg)
