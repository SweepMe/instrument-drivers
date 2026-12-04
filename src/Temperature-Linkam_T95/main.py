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
# * Instrument: Linkam T95

"""SweepMe! driver of the Linkam T95 temperature controller."""

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.Ports import IncompleteMessageError

Celsius = Annotated[float, Unit("°C")]
CelsiusPerMinute = Annotated[float, Unit("°C/min")]

TEMPERATURE_UNITS: list[str] = ["K", "°C", "°F"]
"""The units offered for the temperature; the controller itself works in °C."""

ROOM_TEMPERATURE = 20.0
"""Temperature in °C the stage returns to after the sweep when 'ZeroPowerAfterSweep' is checked."""

T_ANSWER_LENGTH = 11
"""Bytes of the answer to 'T': status, error, pump and gen status byte, two unused bytes, four hex digits, CR."""


class Device(EmptyDevice):
    """Driver for the Linkam T95 temperature controller."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "T95"

        self.variables = ["Temperature"]
        self.units = ["K"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 1,
            "EOL": "\r",
            "baudrate": 19200,
            "delay": 0.05,
        }

        self.sweep_mode: str = "None"
        self.temperature_unit: str = "K"
        self.rate_string: str = "20.0"
        self.zero_power_afterwards: bool = True
        self.measure_t: bool = True
        self.reach_temperature: bool = False

        self.rate: float | None = None
        self.temperature: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["None", "Temperature"],
            "TemperatureUnit": list(TEMPERATURE_UNITS),
            "ZeroPowerAfterSweep": True,
            "MeasureT": True,
            "Rate": "20.0",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections; the variable unit follows the selected temperature unit."""
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.temperature_unit = parameters.get("TemperatureUnit", "K")
        self.rate_string = str(parameters.get("Rate", "20.0"))
        self.zero_power_afterwards = bool(parameters.get("ZeroPowerAfterSweep", True))
        self.measure_t = bool(parameters.get("MeasureT", True))
        # A field of the Temperature module, which waits for the setpoint itself through measure_temperature().
        self.reach_temperature = bool(parameters.get("ReachT", False))

        self.variables = ["Temperature"]
        self.units = [self.temperature_unit]
        self.plottype = [True]
        self.savetype = [True]

    def initialize(self) -> None:
        """Request the temperature once: the manual says the first command must be 'T'."""
        self.get_temperature_C()

    def configure(self) -> None:
        """Check the GUI values and set the heating and cooling rate."""
        if self.temperature_unit not in TEMPERATURE_UNITS:
            msg = f"Temperature unit '{self.temperature_unit}' is not supported. Choose one of {TEMPERATURE_UNITS}."
            raise ValueError(msg)

        self.rate = None
        if self.rate_string.strip() != "":
            try:
                self.rate = float(self.rate_string)
            except ValueError:
                msg = f"Rate must be a number in °C/min or empty, not '{self.rate_string}'."
                raise ValueError(msg) from None
            self.set_rate(self.rate)

    def unconfigure(self) -> None:
        """Go back to room temperature and stop the ramp, if 'ZeroPowerAfterSweep' is checked."""
        if self.zero_power_afterwards:
            self.set_temperature_C(ROOM_TEMPERATURE)
            self.set_stop()

    def apply(self) -> None:
        """Set the new temperature, converted from the selected unit to °C."""
        if self.sweep_mode == "Temperature":
            self.set_temperature_C(self.to_celsius(float(self.value)))

    def read_result(self) -> None:
        """Read the temperature and convert it to the selected unit."""
        self.temperature = self.from_celsius(self.get_temperature_C())

    def call(self) -> list[float]:
        """Return the temperature in the selected unit."""
        return [self.temperature]

    # A hook of the Temperature module, which polls it until the setpoint is reached ('Get T' button, ReachT).
    # check_driver: ignore DC004 - a hook of the Temperature module
    def measure_temperature(self) -> float:
        """Return the temperature in the selected unit."""
        return self.from_celsius(self.get_temperature_C())

    # Communication commands

    @command
    def set_start(self) -> None:
        """Start the ramp to the limit temperature with the set rate."""
        self.port.write("S")
        self._read_reply(1)  # the carriage return that acknowledges the command

    @command
    def set_stop(self) -> None:
        """Stop the ramp and the heating."""
        self.port.write("E")
        self._read_reply(1)  # the carriage return that acknowledges the command

    @command
    def set_hold(self) -> None:
        """Hold the current temperature."""
        self.port.write("O")
        self._read_reply(1)  # the carriage return that acknowledges the command

    @command
    def set_heat(self) -> None:
        """Continue heating after a hold."""
        self.port.write("H")
        self._read_reply(1)  # the carriage return that acknowledges the command

    @command
    def set_cool(self) -> None:
        """Continue cooling after a hold."""
        self.port.write("C")
        self._read_reply(1)  # the carriage return that acknowledges the command

    @command(returns=("status",), reads="state")
    def get_status(self) -> str:
        """Return the status byte: 01H stopped, 10H heating, 20H cooling, 30H/40H/50H holding."""
        self.port.write("SB1")
        return self.port.read()

    @command
    def set_rate(self, rate: CelsiusPerMinute) -> None:
        """Set the heating and cooling rate of ramp 1, sent with two decimals."""
        digits = round(rate * 100.0)
        self.port.write(f"R1{digits}")
        self._read_reply(1)  # the carriage return that acknowledges the command

    @command
    def set_limit(self, limit: Celsius) -> None:
        """Set the limit temperature of ramp 1, sent with one decimal."""
        digits = round(limit * 10.0)
        self.port.write(f"L1{digits}")
        self._read_reply(1)  # the carriage return that acknowledges the command

    @command(returns=("temperature",))
    def get_temperature_C(self) -> Celsius:  # noqa: N802 - released name
        """Measure the temperature of the stage."""
        # Answer: status byte SB1, error byte EB1, pump byte PB1, gen status GS1, two unused bytes, the temperature
        # times 10 as a signed 16-bit integer in four ASCII hex digits (F858H to 3A98H for -196.0 to 1500.0 °C), CR.
        # The first bytes are binary and may contain a CR, so the answer is read by its length.
        self.port.write("T")
        answer = self._read_reply(T_ANSWER_LENGTH)
        temperature = int(answer[6:10].decode("latin-1"), 16)
        if temperature > 2**15:
            temperature -= 2**16
        return temperature * 0.1

    @command(composite=True)
    def set_temperature_C(self, temperature: Celsius) -> None:  # noqa: N802 - released name
        """Ramp to the temperature: set it as limit of ramp 1 and start the ramp."""
        self.set_limit(temperature)
        self.set_start()

    # Helpers

    def _read_reply(self, count: int) -> bytes:
        """Read a reply of count bytes; a controller that answers nothing raises one sentence that names the port."""
        try:
            return self.port.read_bytes(count)
        except IncompleteMessageError as error:
            if error.received:
                raise
            port_id = self.port.port_properties["ID"]
            msg = f"Port {port_id} does not respond. Check that the Linkam T95 is switched on and connected to it."
            raise TimeoutError(msg) from None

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
