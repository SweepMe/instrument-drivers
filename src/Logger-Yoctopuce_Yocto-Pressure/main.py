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
# * Instrument: Yoctopuce Yocto-Pressure

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from yoctopuce.yocto_api import YAPI, YRefParam
from yoctopuce.yocto_pressure import YPressure
from yoctopuce.yocto_temperature import YTemperature

Celsius = Annotated[float, Unit("°C")]
Millibars = Annotated[float, Unit("mbar")]


class Device(EmptyDevice):
    """Driver for the Yoctopuce Yocto-Pressure barometer, using the Yoctopuce Python library over USB."""

    def __init__(self) -> None:
        """Define the returned variables; the module is chosen by its name in the Port field."""
        super().__init__()

        self.shortname = "Yocto-Pressure"  # short name will be shown in the sequencer

        self.variables = ["Temperature", "Pressure"]
        self.units = ["°C", "mbar"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Module name as listed by find_ports, e.g. the serial number or the logical name
        self.port_serial: str = ""
        self.temperature_sensor: Any = None
        self.pressure_sensor: Any = None

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields; the driver has none besides the port."""
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the module name of the Port field."""
        self.port_serial = parameters.get("Port", "")

    def find_ports(self) -> list[str]:
        """Return the names of the connected Yocto-Pressure modules."""
        error_message = YRefParam()
        if YAPI.RegisterHub("usb", error_message) != YAPI.SUCCESS:
            debug(f"Yoctopuce {self.shortname}: USB access failed: {error_message.value}")
            return []

        ports: list[str] = []
        try:
            YAPI.UpdateDeviceList()
            sensor = YPressure.FirstPressure()
            while sensor is not None:
                module_name = sensor.get_module().get_friendlyName()
                if module_name not in ports:
                    ports.append(module_name)
                sensor = sensor.nextPressure()
        finally:
            YAPI.UnregisterHub("usb")
            # frees memory, but no further functions can be used until the next RegisterHub
            YAPI.FreeAPI()

        if not ports:
            debug(f"No Yoctopuce {self.shortname} connected.")
        return ports

    def connect(self) -> None:
        """Open the USB access of the Yoctopuce library and find the temperature and pressure sensors."""
        error_message = YRefParam()
        if YAPI.RegisterHub("usb", error_message) != YAPI.SUCCESS:
            msg = f"Yoctopuce {self.shortname}: USB access failed: {error_message.value}"
            raise ConnectionError(msg)

        self.temperature_sensor = YTemperature.FindTemperature(f"{self.port_serial}.temperature")
        self.pressure_sensor = YPressure.FindPressure(f"{self.port_serial}.pressure")

        for name, sensor in [("temperature", self.temperature_sensor), ("pressure", self.pressure_sensor)]:
            if not sensor.isOnline():
                self.disconnect()
                msg = f"Yoctopuce {self.shortname} '{self.port_serial}': the {name} sensor is not online."
                raise ConnectionError(msg)

    def disconnect(self) -> None:
        """Close the USB access and free the Yoctopuce library."""
        YAPI.UnregisterHub("usb")
        # frees memory, but no further functions can be used until the next RegisterHub
        YAPI.FreeAPI()

    def call(self) -> list[float]:
        """Return temperature and pressure."""
        return [self.get_temperature(), self.get_pressure()]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return product name, serial number and firmware of the module."""
        module = self.pressure_sensor.get_module()
        return f"{module.get_productName()},{module.get_serialNumber()},{module.get_firmwareRelease()}"

    @command(returns=("temperature",), reads="measurement")
    def get_temperature(self) -> Celsius:
        """Return the temperature in °C, or NaN if the sensor is not online."""
        if not self.temperature_sensor.isOnline():
            return float("nan")
        return self.temperature_sensor.get_currentValue()

    @command(returns=("pressure",), reads="measurement")
    def get_pressure(self) -> Millibars:
        """Return the pressure in mbar, or NaN if the sensor is not online."""
        if not self.pressure_sensor.isOnline():
            return float("nan")
        return self.pressure_sensor.get_currentValue()
