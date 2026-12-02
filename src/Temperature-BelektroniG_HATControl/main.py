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
# * Module: Temperature
# * Instrument: BelektroniG HAT Control

"""SweepMe! driver of the BelektroniG HAT Control temperature controller."""

from __future__ import annotations

import struct
import time
from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Celsius = Annotated[float, Unit("°C")]
Percent = Annotated[float, Unit("%")]
VoltsPerCelsius = Annotated[float, Unit("V/°C")]
Seconds = Annotated[int, Unit("s")]
OperationMode = Literal[0, 1, 2, 3]
"""0 read only, 1 heat only, 2 cool only, 3 heat and cool."""

TEMPERATURE_UNITS: list[str] = ["K", "°C", "°F"]
"""The units offered for the temperature; the controller itself works in °C."""

ROOM_TEMPERATURE = 20.0
"""Temperature in °C the controller returns to after the sweep when 'ZeroPowerAfterSweep' is checked."""

EOL = b"\r"
"""Terminator of the binary write commands, which are sent with write_raw()."""


class Device(EmptyDevice):
    """Driver for the BelektroniG HAT Control temperature controller."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "HAT Control"

        self.variables = ["Temperature"]
        self.units = ["K"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 1,
            "EOL": "\r",
            "baudrate": 9600,
            "delay": 0.05,
        }

        self.sweep_mode: str = "None"
        self.temperature_unit: str = "K"
        self.zero_power_afterwards: bool = True
        self.measure_t: bool = False
        self.reach_temperature: bool = False

        self.setpoint_celsius: float = float("nan")
        self.temperature: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["None", "Temperature", "Output in %"],
            "TemperatureUnit": list(TEMPERATURE_UNITS),
            "ZeroPowerAfterSweep": True,
            "MeasureT": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections; without measurement in a temperature sweep, the setpoint is returned."""
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.temperature_unit = parameters.get("TemperatureUnit", "K")
        self.zero_power_afterwards = bool(parameters.get("ZeroPowerAfterSweep", True))
        self.measure_t = bool(parameters.get("MeasureT", False))
        # A field of the Temperature module, which waits for the setpoint itself through measure_temperature().
        self.reach_temperature = bool(parameters.get("ReachT", False))

        self.variables = ["Temperature"] if self._measurement_needed else ["Temperature, set"]
        self.units = [self.temperature_unit]
        self.plottype = [True]
        self.savetype = [True]

    @property
    def _measurement_needed(self) -> bool:
        """Whether the temperature is measured at each point; otherwise the setpoint is returned."""
        return self.measure_t or self.sweep_mode != "Temperature"

    def configure(self) -> None:
        """Check the GUI values and set the heating/cooling mode for the selected sweep mode."""
        if self.temperature_unit not in TEMPERATURE_UNITS:
            msg = f"Temperature unit '{self.temperature_unit}' is not supported. Choose one of {TEMPERATURE_UNITS}."
            raise ValueError(msg)

        if self.sweep_mode == "Temperature":
            self.set_mode(3)  # heat and cool
        elif self.sweep_mode == "Output in %":
            self.set_mode(0)  # read only, also needed to control the output directly
        # SweepMode None keeps the mode as it is, which the 'Get T' button relies on.

    def unconfigure(self) -> None:
        """Go back to room temperature, then switch to read only and the output to 0 %, if checked."""
        if self.zero_power_afterwards:
            self.set_temperature_C(ROOM_TEMPERATURE)
            self.set_mode(0)  # read only; must be sent before the output is changed to 0
            self.set_output(0.0)

    def apply(self) -> None:
        """Set the new temperature, converted from the selected unit to °C, or the output in %."""
        if self.sweep_mode == "Temperature":
            self.setpoint_celsius = self.to_celsius(float(self.value))
            self.set_temperature_C(self.setpoint_celsius)
        elif self.sweep_mode == "Output in %":
            self.set_output(float(self.value))

    def read_result(self) -> None:
        """Measure the temperature, or take the setpoint if no measurement is needed."""
        celsius = self._measured_celsius() if self._measurement_needed else self.setpoint_celsius
        self.temperature = self.from_celsius(celsius)

    def call(self) -> list[float]:
        """Return the temperature in the selected unit."""
        return [self.temperature]

    # A hook of the Temperature module, which polls it until the setpoint is reached ('Get T' button, ReachT).
    # check_driver: ignore DC004 - a hook of the Temperature module
    def measure_temperature(self) -> float:
        """Return the temperature in the selected unit, NaN if the answer cannot be read."""
        return self.from_celsius(self._measured_celsius())

    # Communication commands

    @command(returns=("model",), reads="state")
    def get_model(self) -> str:
        """Return the model name of the controller."""
        return self.port.query("N1")

    @command(returns=("serial_number",), reads="state")
    def get_serialnumber(self) -> str:
        """Return the serial number of the controller."""
        return self.port.query("N2")

    @command(returns=("identification",), reads="state", composite=True)
    def get_identification(self) -> str:
        """Return the model name and the serial number of the controller."""
        return f"{self.get_model()}, {self.get_serialnumber()}"

    @command(returns=("operation_mode",), reads="setpoint")
    def get_mode(self) -> int:
        """Return the mode: 0 read only, 1 heat only, 2 cool only, 3 heat and cool."""
        self.port.write("B1")
        answer = self.port.read_bytes(1)
        # the mode comes as one byte; an ASCII digit and a binary value are both accepted
        return int(answer.decode("latin-1")) if answer.isdigit() else answer[0]

    @command
    def set_mode(self, operation_mode: OperationMode) -> None:
        """Set the mode: 0 read only, 1 heat only, 2 cool only, 3 heat and cool."""
        self.port.write(f"b1{operation_mode}")

    @command(returns=("temperature",))
    def get_temperature_C(self) -> Celsius:  # noqa: N802 - released name
        """Measure the temperature."""
        self.port.write("T1")
        answer = self.port.read().replace(" ", "")
        answer = answer.rstrip("\x00")  # NUL characters that occasionally appear
        return float(answer)

    @command
    def set_temperature_C(self, temperature: Celsius) -> None:  # noqa: N802 - released name
        """Set the temperature setpoint without writing it to the EEPROM; waits 0.5 s for the controller."""
        # s9, the setpoint in m°C as signed 32-bit big-endian integer, CR
        self.port.write_raw(b"s9" + struct.pack(">i", int(temperature * 1000)) + EOL)
        time.sleep(0.5)  # the instrument needs some time to set the new value

    @command(returns=("output",), reads="setpoint")
    def get_output(self) -> Percent:
        """Return the output, rounded to 0.1 %."""
        self.port.write("A1")
        answer = self.port.read_raw()  # binary bytes up to the CR, not stripped
        first, second, third = answer[0], answer[1], answer[2]
        result = third / 256 * 100.0 if first == 0 and second == 0 else (third - 256) / 256 * 100.0
        return round(result, 1)

    @command
    def set_output(self, output: Annotated[Percent, Range(-100.0, 100.0)]) -> None:
        """Set the output in % while the mode is read only (0)."""
        # a1, the output in 1/655.36 % as signed 32-bit big-endian integer, CR
        self.port.write_raw(b"a1" + struct.pack(">i", int(output * 2**16 / 100)) + EOL)

    @command(returns=("p_gain",), reads="setpoint")
    def get_P(self) -> VoltsPerCelsius:  # noqa: N802 - released name
        """Return the P parameter of the PID control."""
        self.port.write("P1")
        answer = self.port.read_bytes(3)  # two bytes and the CR
        return round((answer[0] * 256 + answer[1]) * 0.1, 1)

    @command
    def set_P(self, p_gain: Annotated[VoltsPerCelsius, Range(0.0, 10.0)]) -> None:  # noqa: N802 - released name
        """Set the P parameter of the PID control, with a resolution of 0.1 V/°C."""
        # example: 0.6 V/°C is sent as b"p1\x00\x06\r"
        self.port.write_raw(b"p1" + int(10 * p_gain).to_bytes(2, "big") + EOL)

    @command(returns=("integral_time",), reads="setpoint")
    def get_I(self) -> Seconds:  # noqa: N802 - released name
        """Return the I parameter of the PID control."""
        self.port.write("I1")
        answer = self.port.read_bytes(3)  # two bytes and the CR
        return answer[0] * 256 + answer[1]

    @command
    def set_I(self, integral_time: Annotated[Seconds, Range(0, 65535)]) -> None:  # noqa: N802 - released name
        """Set the I parameter of the PID control."""
        # example: 10 s is sent as b"i1\x00\x0a\r"
        self.port.write_raw(b"i1" + integral_time.to_bytes(2, "big") + EOL)

    @command(returns=("derivative_time",), reads="setpoint")
    def get_D(self) -> Seconds:  # noqa: N802 - released name
        """Return the D parameter of the PID control."""
        self.port.write("D1")
        answer = self.port.read_bytes(3)  # two bytes and the CR
        return answer[0] * 256 + answer[1]

    @command
    def set_D(self, derivative_time: Annotated[Seconds, Range(0, 65535)]) -> None:  # noqa: N802 - released name
        """Set the D parameter of the PID control."""
        # example: 10 s is sent as b"d1\x00\x0a\r"
        self.port.write_raw(b"d1" + derivative_time.to_bytes(2, "big") + EOL)

    # Helpers

    def _measured_celsius(self) -> float:
        """Measure the temperature in °C, NaN if the answer is not a number."""
        try:
            return self.get_temperature_C()
        except ValueError as error:
            debug(f"HAT Control: the temperature could not be read, NaN is returned: {error}")
            return float("nan")

    def to_celsius(self, temperature: float) -> float:
        """Convert a temperature from the selected unit to °C."""
        if self.temperature_unit == "K":
            return temperature - 273.15
        if self.temperature_unit == "°F":
            return 5.0 / 9.0 * (temperature - 32.0)
        return temperature

    def from_celsius(self, temperature: float) -> float:
        """Convert a temperature in °C to the selected unit."""
        if self.temperature_unit == "K":
            return temperature + 273.15
        if self.temperature_unit == "°F":
            return 9.0 / 5.0 * temperature + 32.0
        return temperature
