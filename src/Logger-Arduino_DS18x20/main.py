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
# * Instrument: Arduino DS18x20

from __future__ import annotations

from typing import Any, Literal

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

UNITS = ["°C", "°F", "K"]
RESOLUTIONS = [12, 11, 10, 9]

# the unit in which the Arduino returns the temperatures: C (Celsius) or F (Fahrenheit)
ReadUnit = Literal["C", "F"]


class Device(EmptyDevice):
    """Driver for one or several DS18x20 temperature sensors read by an Arduino running the DS18x20 sketch."""

    def __init__(self) -> None:
        """Define the port and the default parameters."""
        super().__init__()

        self.shortname = "Arduino DS18x20"

        self.variables = ["Temperature"]
        self.units = ["°C"]
        self.plottype = [True]  # True to plot data
        self.savetype = [True]  # True to save data

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 3,
            "EOL": "\n",
            "baudrate": 9600,
        }

        self.sensors_count = 1

        self.gui_parameters: dict[str, Any] = {}
        self.unit_user: str = "°C"
        self.connected_sensors: int = 1
        self.resolution: int = 12
        self.wait_for_conversion: bool = False
        self.variable_names: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Unit": UNITS,
            "Connected sensors": 1,
            "Resolution in bit": RESOLUTIONS,
            "Variable names": "",
            "Wait for conversion": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Set one variable per sensor; initialize() and configure() validate the parameters."""
        self.gui_parameters = parameters
        self.unit_user = parameters.get("Unit", "°C")
        self.variable_names = str(parameters.get("Variable names", ""))
        try:
            self.connected_sensors = int(parameters.get("Connected sensors", 1))
        except ValueError:
            self.connected_sensors = 1

        if self.variable_names.strip() == "":
            self.variables = [f"Temperature {i + 1}" for i in range(self.connected_sensors)]
        else:
            self.variables = [x.strip() for x in self.variable_names.split(",")]
        self.units = [self.unit_user for _ in self.variables]
        self.plottype = [True for _ in self.variables]
        self.savetype = [True for _ in self.variables]

    def initialize(self) -> None:
        """Wait for the Arduino and check that as many sensors are connected as given."""
        self.connected_sensors = int(self.gui_parameters.get("Connected sensors", 1))

        # This line is very important as the driver needs to wait until the Arduino performed the setup function.
        self.read_startup_message()

        # this part is needed to make sure that as many sensors are connected as asked for by the user.
        self.sensors_count = self.get_sensor_count()
        if self.sensors_count != self.connected_sensors:
            msg = (
                f"Number of detected sensors: {self.sensors_count}. Please change 'Connected sensors' accordingly or "
                "check your devices."
            )
            raise ValueError(msg)

        if len(self.variables) != self.sensors_count and self.variable_names.strip() != "":
            msg = "Please define as many variable names as you have connected sensors. Use comma-separated strings."
            raise ValueError(msg)

    def configure(self) -> None:
        """Set the resolution and whether a reading waits for a new conversion."""
        if self.unit_user not in UNITS:
            msg = f"Unit '{self.unit_user}' is not supported. Use one of {UNITS}."
            raise ValueError(msg)
        self.resolution = int(self.gui_parameters.get("Resolution in bit", 12))
        self.wait_for_conversion = bool(self.gui_parameters.get("Wait for conversion", False))

        self.set_resolution(self.resolution)
        self.set_wait_for_conversion(self.wait_for_conversion)

    def measure(self) -> None:
        """Request the temperatures in °C (also for K) or °F."""
        self.request_temperatures("C" if self.unit_user in ["°C", "K"] else "F")

    def call(self) -> list[float]:
        """Return the temperatures in the selected unit."""
        temperatures = self.read_temperatures()
        if self.unit_user == "K":
            return [temperature + 273.15 for temperature in temperatures]
        return temperatures

    # --- Communication commands ---

    @command(returns=("startup_message",), reads="state")
    def read_startup_message(self) -> str:
        """Read the message the Arduino sends when its setup has finished."""
        return self.port.read()

    @command(returns=("sensor_count",), reads="state")
    def get_sensor_count(self) -> int:
        """Return the number of sensors the Arduino found."""
        return int(self.port.query("Sensors?"))

    @command
    def set_resolution(self, resolution: int) -> None:
        """Set the resolution of the sensors in bit: 9, 10, 11 or 12; the Arduino answers the resolution set."""
        self.port.query(f"Resolution={int(resolution)}")

    @command
    def set_wait_for_conversion(self, wait_for_conversion: bool) -> None:
        """Set whether a reading triggers a new conversion and waits for it, or returns the last known value."""
        self.port.query(f"WaitForConversion={int(wait_for_conversion)}")

    @command
    def request_temperatures(self, read_unit: ReadUnit) -> None:
        """Request the temperatures of all sensors in °C or °F."""
        self.port.write(f"Read{read_unit}?")

    @command(returns=("temperatures",), reads="last")
    def read_temperatures(self) -> list[float]:
        """Read the requested temperatures of all sensors."""
        return [float(temperature) for temperature in self.port.read().split(",")]
