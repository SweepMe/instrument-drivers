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
# * Instrument: Voltcraft K204

"""SweepMe! driver for the Voltcraft K204 four-channel thermocouple datalogger."""

from __future__ import annotations

import math
from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Celsius = Annotated[float, Unit("°C")]

#: Temperature units offered by the "Unit" field; the first one is the default.
TEMPERATURE_UNITS: tuple[str, ...] = ("°C", "°F", "K")

#: Number of thermocouple inputs T1 to T4.
CHANNEL_COUNT = 4

#: Length of the answer to the "A" command, including the start byte 2 and the end byte 3.
FRAME_LENGTH = 45

#: Raw value the instrument sends for an input without a valid reading (open input or overload).
INVALID_VALUES = (2**15 - 1, -(2**15))


class Device(EmptyDevice):
    """Driver for the Voltcraft K204 datalogger: returns the temperatures of the selected inputs T1 to T4."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "K204"

        self.variables = ["Temperature1", "Temperature2", "Temperature3", "Temperature4"]
        self.units = ["°C", "°C", "°C", "°C"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 1,
            "baudrate": 9600,
            "bytesize": 8,
            "stopbits": 1,
            "parity": "N",
            "EOL": "",
        }

        self.gui_parameters: dict[str, Any] = {}
        self.channels: list[int] = [1, 2, 3, 4]
        self.temperature_unit: str = "°C"
        self.model: str = ""
        self.temperatures: tuple[float, float, float, float] = (float("nan"),) * CHANNEL_COUNT

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Channel1": True,
            "Channel1 variable": "Temperature1",
            "Channel2": True,
            "Channel2 variable": "Temperature2",
            "Channel3": True,
            "Channel3 variable": "Temperature3",
            "Channel4": True,
            "Channel4 variable": "Temperature4",
            "Unit": list(TEMPERATURE_UNITS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections and define one returned variable per selected channel."""
        self.gui_parameters = parameters

        unit = parameters.get("Unit", TEMPERATURE_UNITS[0])
        channels = self._selected_channels(parameters)

        self.variables = [parameters.get(f"Channel{channel} variable", f"Temperature{channel}") for channel in channels]
        self.units = [unit] * len(channels)
        self.plottype = [True] * len(channels)
        self.savetype = [True] * len(channels)

    def initialize(self) -> None:
        """Read the model number and leave the AVG/MAX/MIN mode."""
        self.model = self.get_identification()
        self.cancel_max_min_mode()

    def configure(self) -> None:
        """Check the temperature unit and take over the selected channels."""
        self.temperature_unit = self.gui_parameters.get("Unit", TEMPERATURE_UNITS[0])
        if self.temperature_unit not in TEMPERATURE_UNITS:
            msg = f"Unit must be one of {', '.join(TEMPERATURE_UNITS)}, not '{self.temperature_unit}'."
            raise ValueError(msg)

        self.channels = self._selected_channels(self.gui_parameters)

    def measure(self) -> None:
        """Read the temperatures of all four inputs."""
        self.temperatures = self.get_temperatures()

    def call(self) -> list[float]:
        """Return the temperatures of the selected channels in the selected unit, rounded to 0.1."""
        return [self._convert_temperature(self.temperatures[channel - 1]) for channel in self.channels]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the model number the instrument answers to the K command."""
        self.port.write("K")
        answer = self.port.read_bytes(4)
        return answer.decode("latin-1").rstrip().strip("\r")

    @command
    def cancel_max_min_mode(self) -> None:
        """Leave the AVG/MAX/MIN mode, so the instrument reports the current readings."""
        self.port.write("N")

    @command(returns=("t1_temperature", "t2_temperature", "t3_temperature", "t4_temperature"))
    def get_temperatures(self) -> tuple[Celsius, Celsius, Celsius, Celsius]:
        """Read the temperatures of the inputs T1 to T4 in °C, converted from °F if the instrument displays °F.

        An input without a valid reading, and all inputs if the answer is not a complete frame, return NaN.
        """
        self.port.write("A")
        answer = self.port.read_bytes(FRAME_LENGTH)

        if answer[0] != 2 or answer[-1] != 3:  # noqa: PLR2004 - start and end byte of the frame
            debug("Voltcraft K204: no data retrieved, the answer is not a complete frame.")
            return float("nan"), float("nan"), float("nan"), float("nan")

        # bit 7 of the status byte: 1 for °C, 0 for °F
        is_fahrenheit = f"{answer[1]:08b}"[0] == "0"

        temperatures = []
        for channel in range(1, CHANNEL_COUNT + 1):
            high_byte = answer[5 + 2 * channel]
            low_byte = answer[6 + 2 * channel]
            value = 256 * high_byte + low_byte - (2**16 if high_byte > 127 else 0)  # noqa: PLR2004 - sign bit

            if value in INVALID_VALUES:
                temperatures.append(float("nan"))
                continue

            temperature = value / 10.0
            if is_fahrenheit:
                temperature = (temperature - 32) * 5 / 9
            temperatures.append(temperature)

        return temperatures[0], temperatures[1], temperatures[2], temperatures[3]

    # --- Helpers ---

    @staticmethod
    def _selected_channels(parameters: dict[str, Any]) -> list[int]:
        """Return the numbers of the channels whose check box is set."""
        return [channel for channel in range(1, CHANNEL_COUNT + 1) if parameters.get(f"Channel{channel}", True)]

    def _convert_temperature(self, temperature: float) -> float:
        """Convert a temperature in °C to the selected unit and round it to 0.1; NaN stays NaN."""
        if math.isnan(temperature):
            return temperature

        if self.temperature_unit == "K":
            temperature += 273.15
        elif self.temperature_unit == "°F":
            temperature = temperature * 9 / 5 + 32

        return round(temperature, 1)
