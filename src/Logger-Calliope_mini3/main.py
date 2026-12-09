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
# * Module: Logger
# * Instrument: Calliope mini 3

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Celsius = Annotated[float, Unit("°C")]
Milligravity = Annotated[float, Unit("mg")]
Degrees = Annotated[float, Unit("°")]
Microtesla = Annotated[float, Unit("µT")]
SensorValues = tuple[
    float,
    float,
    Celsius,
    Milligravity,
    Milligravity,
    Milligravity,
    Degrees,
    Degrees,
    Microtesla,
    Microtesla,
    Microtesla,
    bool,
    bool,
]

NUMBER_OF_VALUES = 13
"""Values in one answer of the Calliope script: eleven sensor readings and the two buttons."""


class Device(EmptyDevice):
    """Driver for the Calliope mini 3, reading its built-in sensors through the SweepMe! Calliope script."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Calliope mini 3"
        self.variables = [
            "Light level",
            "Sound level",
            "Temperature",
            "Acceleration x",
            "Acceleration y",
            "Acceleration z",
            "Rotation pitch",
            "Rotation roll",
            "Magnetic force x",
            "Magnetic force y",
            "Magnetic force z",
            "Button A",
            "Button B",
        ]
        self.units = ["", "", "°C", "mg", "mg", "mg", "°", "°", "µT", "µT", "µT", "", ""]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 1,
            "baudrate": 115200,
            "EOL": "\n",
        }

        self.sensor_values: list[Any] = [float("nan")] * len(self.variables)

    def measure(self) -> None:
        """Request and read the sensor values."""
        self.sensor_values = list(self.get_sensor_values())

    def call(self) -> list[Any]:
        """Return the sensor values and the states of the buttons."""
        return self.sensor_values

    # --- Communication commands ---------------------------------------------------------------------------------

    @command(
        returns=(
            "light_level",
            "sound_level",
            "temperature",
            "acceleration_x",
            "acceleration_y",
            "acceleration_z",
            "rotation_pitch",
            "rotation_roll",
            "magnetic_force_x",
            "magnetic_force_y",
            "magnetic_force_z",
            "button_a",
            "button_b",
        ),
    )
    def get_sensor_values(self) -> SensorValues:
        """Read all sensors and whether the buttons A and B are pressed."""
        self.port.write("R")
        answer = self.port.read()
        results = answer.split(",")

        try:
            values = [float(result) for result in results[0:-2]]
        except ValueError:
            values = []
        if len(results) != NUMBER_OF_VALUES or len(values) != NUMBER_OF_VALUES - 2:
            msg = (
                f"Cannot read the sensor values from the answer '{answer}'. Close the Calliope online editor or "
                "disconnect the Calliope mini there, and check that the SweepMe! script runs on the Calliope mini."
            )
            raise ValueError(msg)

        button_a = results[-2] == "true"
        button_b = results[-1] == "true"
        light, sound, temperature, acc_x, acc_y, acc_z, pitch, roll, mag_x, mag_y, mag_z = values
        return light, sound, temperature, acc_x, acc_y, acc_z, pitch, roll, mag_x, mag_y, mag_z, button_a, button_b
