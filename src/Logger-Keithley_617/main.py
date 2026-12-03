# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2021-2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: Logger
# * Instrument: Keithley 617

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Mode = Literal["Volts", "Amps", "Ohms", "Coulombs", "External feedback", "V/I Ohms"]
MeasureRange = Literal["R0", "R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9", "R10", "R11", "R12", "R13", "R14"]
TriggerMode = Literal["Internal", "External"]
DisplayMode = Literal["Electrometer", "Voltage source"]
Volts = Annotated[float, Unit("V")]

# Mode -> function command F, the variable and its unit
MODES: dict[str, str] = {
    "Volts": "F0",
    "Amps": "F1",
    "Ohms": "F2",
    "Coulombs": "F3",
    "External feedback": "F4",
    "V/I Ohms": "F5",
}
MODE_VARIABLES: dict[str, str] = {
    "Volts": "Voltage",
    "Amps": "Current",
    "Ohms": "Resistance",
    "Coulombs": "Charge",
    "External feedback": "Voltage",
    "V/I Ohms": "Resistance V/I",
}
MODE_UNITS: dict[str, str] = {
    "Volts": "V",
    "Amps": "A",
    "Ohms": "Ohm",
    "Coulombs": "C",
    "External feedback": "V",
    "V/I Ohms": "Ohm",
}

# The range commands R0 to R14; the meaning of each depends on the mode (see doc/description.md)
RANGES: tuple[str, ...] = tuple(f"R{index}" for index in range(15))

# Trigger -> trigger command T
TRIGGER_MODES: dict[str, str] = {
    "Internal": "T2",  # continuous, triggered by GET
    "External": "T6",  # continuous, triggered by the external trigger
}

# Display mode -> display command D
DISPLAY_MODES: dict[str, str] = {
    "Electrometer": "D0",
    "Voltage source": "D1",
}

AUTO_ZERO_OPTIONS: tuple[str, ...] = ("Off", "On")
ZERO_CORRECT_OPTIONS: tuple[str, ...] = ("Disabled", "Enabled", "As is")

# Baseline suppression -> on or off; None leaves the instrument as it is
BASELINE_SUPPRESSIONS: dict[str, bool | None] = {
    "Disabled": False,
    "Enabled": True,
    "As is": None,
}


class Device(EmptyDevice):
    """Driver for the Keithley 617 programmable electrometer."""

    actions = ["auto_zero"]  # noqa: RUF012 - read by SweepMe!'s ActionManager

    def __init__(self) -> None:
        """Define the port; the variable depends on the mode and is set in apply_gui_parameters."""
        super().__init__()

        self.shortname = "Keithley617"

        # Variable of the default mode; apply_gui_parameters sets the one of the selected mode
        self.variables = ["Voltage"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB"]

        self.port_properties = {
            "timeout": 3.0,
            "delay": 0.1,
        }

        # GUI parameters, as given; configure() checks and converts them
        self.mode: str = "Volts"
        self.range: str = "R0"
        self.port_string: str = ""
        self.voltage_source_value: str = "0.0"
        self.zero_auto: str = "Off"  # not auto_zero, which is the action
        self.zero_correct: str = "Disabled"
        self.baseline_suppression: str = "Disabled"
        self.display_mode: str = "Electrometer"
        self.trigger_mode: str = "Internal"

        # the converted voltage of the voltage source, set by configure
        self.source_voltage: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Mode": list(MODES),
            "Range": list(RANGES),
            "Voltage source in V": "0.0",
            "Auto zero": list(AUTO_ZERO_OPTIONS),
            "Zero correct": list(ZERO_CORRECT_OPTIONS),
            "Baseline suppression": list(BASELINE_SUPPRESSIONS),
            "Display mode": list(DISPLAY_MODES),
            "Trigger": list(TRIGGER_MODES),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI and set the variable of the selected mode."""
        self.mode = parameters.get("Mode", "Volts")
        self.range = parameters.get("Range", "R0")
        self.port_string = parameters.get("Port", "")
        self.voltage_source_value = parameters.get("Voltage source in V", "0.0")
        self.zero_auto = parameters.get("Auto zero", "Off")
        self.zero_correct = parameters.get("Zero correct", "Disabled")
        self.baseline_suppression = parameters.get("Baseline suppression", "Disabled")
        self.display_mode = parameters.get("Display mode", "Electrometer")
        self.trigger_mode = parameters.get("Trigger", "Internal")

        self.variables = [MODE_VARIABLES.get(self.mode, "Voltage")]
        self.units = [MODE_UNITS.get(self.mode, "V")]
        self.plottype = [True]
        self.savetype = [True]

    def configure(self) -> None:
        """Check the GUI values, then set mode, trigger, range, zero, display, data format and voltage source."""
        for key, value, choices in (
            ("Mode", self.mode, MODES),
            ("Range", self.range, RANGES),
            ("Auto zero", self.zero_auto, AUTO_ZERO_OPTIONS),
            ("Zero correct", self.zero_correct, ZERO_CORRECT_OPTIONS),
            ("Baseline suppression", self.baseline_suppression, BASELINE_SUPPRESSIONS),
            ("Display mode", self.display_mode, DISPLAY_MODES),
            ("Trigger", self.trigger_mode, TRIGGER_MODES),
        ):
            if value not in choices:
                msg = f"{key} '{value}' is not supported. Choose one of {', '.join(choices)}."
                raise ValueError(msg)
        self.source_voltage = self._convert_source_voltage(self.voltage_source_value)

        self.set_measurement_mode(self.mode)
        self.set_trigger_mode(self.trigger_mode)
        self.set_measure_range(self.range)

        if self.zero_auto == "On":
            self.auto_zero()

        # "Enabled" sends nothing, as in earlier versions of the driver (see Known limitations)
        if self.zero_correct == "Disabled":
            self.set_zero_correct(False)

        baseline_suppression = BASELINE_SUPPRESSIONS[self.baseline_suppression]
        if baseline_suppression is not None:
            self.set_baseline_suppression(baseline_suppression)

        self.set_reading_mode(0)  # electrometer readings
        self.set_display_mode(self.display_mode)
        self.set_data_store(7)  # data store disabled
        self.set_data_format(0)  # reading with prefix, e.g. NDCV-1.23456E+00

        self.set_source_voltage(self._round_source_voltage(self.source_voltage))
        self.set_source_output(self.source_voltage != 0.0)

    def reconfigure(self, parameters: dict[str, Any], keys: list[str]) -> None:
        """Send a new voltage of the voltage source when it changed during the run; other changes are not sent."""
        if "Voltage source in V" in keys:
            self.voltage_source_value = parameters.get("Voltage source in V", "0.0")
            self.source_voltage = self._convert_source_voltage(self.voltage_source_value)
            self.set_source_voltage(self._round_source_voltage(self.source_voltage))

    def measure(self) -> None:
        """Trigger a reading if the trigger is internal."""
        if self.trigger_mode == "Internal":
            self.trigger_reading()

    def call(self) -> list[float]:
        """Read and return the reading."""
        return [self.read_reading()]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands. Each command ends with X, which makes the instrument execute the commands it received.

    @command(composite=True)
    def auto_zero(self) -> None:
        """Correct the zero: zero check on, zero correct enabled, zero check off (C1, Z1, C0)."""
        if self.port is None:
            msg = "The Keithley 617 is not connected. Start a run or connect the instrument first."
            raise RuntimeError(msg)
        # One write with three commands, as proposed in the manual
        self.port.write("C1XZ1XC0X")

    @command
    def set_measurement_mode(self, measurement_mode: Mode) -> None:
        """Set the measurement function (F0 to F5)."""
        self.port.write(f"{MODES[measurement_mode]}X")

    @command
    def set_trigger_mode(self, trigger_mode: TriggerMode) -> None:
        """Set the trigger: Internal is continuous, triggered by GET (T2), External by the external trigger (T6)."""
        self.port.write(f"{TRIGGER_MODES[trigger_mode]}X")

    @command
    def set_measure_range(self, measure_range: MeasureRange) -> None:
        """Set the range (R0 auto, R1 to R11 fixed, R12 cancel); its meaning depends on the mode."""
        self.port.write(f"{measure_range}X")

    @command
    def set_zero_correct(self, zero_correct: bool) -> None:
        """Enable or disable zero correct (Z1 or Z0)."""
        self.port.write(f"Z{int(zero_correct)}X")

    @command
    def set_baseline_suppression(self, baseline_suppression: bool) -> None:
        """Enable or disable baseline suppression (N1 or N0)."""
        self.port.write(f"N{int(baseline_suppression)}X")

    @command
    def set_reading_mode(self, reading_mode: int) -> None:
        """Set the reading mode B; the driver uses B0, the electrometer readings."""
        self.port.write(f"B{reading_mode}X")

    @command
    def set_display_mode(self, display_mode: DisplayMode) -> None:
        """Show the electrometer reading (D0) or the voltage source value (D1) on the display."""
        self.port.write(f"{DISPLAY_MODES[display_mode]}X")

    @command
    def set_data_store(self, data_store: int) -> None:
        """Set the data store Q; the driver uses Q7, which disables it."""
        self.port.write(f"Q{data_store}X")

    @command
    def set_data_format(self, data_format: int) -> None:
        """Set the data format G; the driver uses G0, the reading with prefix (NDCV-1.23456E+00)."""
        self.port.write(f"G{data_format}X")

    @command
    def set_source_voltage(self, source_voltage: Volts) -> None:
        """Set the voltage of the built-in voltage source (V)."""
        self.port.write(f"V{source_voltage:1.4f}X")

    @command
    def set_source_output(self, source_output: bool) -> None:
        """Switch the output of the voltage source on or off (O1 or O0)."""
        self.port.write(f"O{int(source_output)}X")

    @command
    def trigger_reading(self) -> None:
        """Trigger a reading; sent as the text GET, read it with read_reading."""
        self.port.write("GET")

    @command(returns=("reading",), reads="last")
    def read_reading(self) -> float:
        """Read the reading in the unit of the mode, without its four-character prefix."""
        answer = self.port.read()
        return float(answer[4:])

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    @staticmethod
    def _convert_source_voltage(voltage_source_value: str) -> float:
        """Convert the GUI value of the voltage source to a float."""
        try:
            return float(voltage_source_value)
        except (TypeError, ValueError):
            msg = f"Voltage source in V must be a number, not '{voltage_source_value}'."
            raise ValueError(msg) from None

    @staticmethod
    def _round_source_voltage(source_voltage: float) -> float:
        """Round the voltage to steps of 50 mV."""
        return round(source_voltage * 2.0, 1) / 2.0
