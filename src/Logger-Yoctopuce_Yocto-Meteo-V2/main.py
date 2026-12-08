# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2023-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Yoctopuce Yocto-Meteo-V2

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from yoctopuce.yocto_api import YAPI, YRefParam
from yoctopuce.yocto_humidity import YHumidity
from yoctopuce.yocto_pressure import YPressure
from yoctopuce.yocto_temperature import YTemperature

Celsius = Annotated[float, Unit("°C")]
Percent = Annotated[float, Unit("%")]
Millibar = Annotated[float, Unit("mbar")]


class Device(EmptyDevice):
    """Driver for the Yoctopuce Yocto-Meteo-V2 sensor of temperature, humidity and pressure, over USB."""

    def __init__(self) -> None:
        """Define the returned variables; the module is chosen by its name in the Port field."""
        super().__init__()

        self.shortname = "Yocto-Meteo-V2"

        self.variables = ["Temperature", "Humidity", "Pressure"]
        self.units = ["°C", "%", "mbar"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        # Module name as listed by find_ports, e.g. the serial number or the logical name
        self.port_string: str = ""
        self.temperature_sensor: Any = None
        self.humidity_sensor: Any = None
        self.pressure_sensor: Any = None

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields; the driver has none besides the port."""
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the module name of the Port field."""
        self.port_string = parameters.get("Port", "")

    def find_ports(self) -> list[str]:
        """Return the names of the connected modules that have a temperature sensor."""
        error_message = YRefParam()
        if YAPI.RegisterHub("usb", error_message) != YAPI.SUCCESS:
            debug(f"Yoctopuce {self.shortname}: USB access failed: {error_message.value}")
            return []

        ports: list[str] = []
        try:
            YAPI.UpdateDeviceList()
            sensor = YTemperature.FirstTemperature()
            while sensor is not None:
                module_name = sensor.get_module().get_friendlyName()
                if module_name not in ports:
                    ports.append(module_name)
                sensor = sensor.nextTemperature()
        finally:
            YAPI.UnregisterHub("usb")
            YAPI.FreeAPI()

        if not ports:
            debug(f"No Yoctopuce {self.shortname} connected.")
        return ports

    def connect(self) -> None:
        """Open the USB access of the Yoctopuce library and find the three sensors of the module."""
        error_message = YRefParam()
        if YAPI.RegisterHub("usb", error_message) != YAPI.SUCCESS:
            msg = f"Yoctopuce {self.shortname}: USB access failed: {error_message.value}"
            raise ConnectionError(msg)

        self.temperature_sensor = YTemperature.FindTemperature(f"{self.port_string}.temperature")
        self.humidity_sensor = YHumidity.FindHumidity(f"{self.port_string}.humidity")
        self.pressure_sensor = YPressure.FindPressure(f"{self.port_string}.pressure")

        for name, sensor in (
            ("Temperature", self.temperature_sensor),
            ("Humidity", self.humidity_sensor),
            ("Pressure", self.pressure_sensor),
        ):
            if not sensor.isOnline():
                self.disconnect()
                msg = f"Yoctopuce {self.shortname} '{self.port_string}': {name} sensor is not online."
                raise ConnectionError(msg)

    def disconnect(self) -> None:
        """Close the USB access and free the Yoctopuce library."""
        YAPI.UnregisterHub("usb")
        # Frees the memory of the library; it is opened again with the next RegisterHub
        YAPI.FreeAPI()

    def call(self) -> list[float]:
        """Return temperature, humidity and pressure."""
        return [self.get_temperature(), self.get_humidity(), self.get_pressure()]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("temperature",), reads="measurement")
    def get_temperature(self) -> Celsius:
        """Return the temperature in °C, or NaN if the sensor is not online."""
        if not self.temperature_sensor.isOnline():
            return float("nan")
        return self.temperature_sensor.get_currentValue()

    @command(returns=("humidity",), reads="measurement")
    def get_humidity(self) -> Percent:
        """Return the relative humidity in %, or NaN if the sensor is not online."""
        if not self.humidity_sensor.isOnline():
            return float("nan")
        return self.humidity_sensor.get_currentValue()

    @command(returns=("pressure",), reads="measurement")
    def get_pressure(self) -> Millibar:
        """Return the pressure in mbar, or NaN if the sensor is not online."""
        if not self.pressure_sensor.isOnline():
            return float("nan")
        return self.pressure_sensor.get_currentValue()
