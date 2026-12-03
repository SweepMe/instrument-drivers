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
# * Instrument: Yoctopuce Yocto-0-10V-Rx

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from yoctopuce.yocto_api import YAPI, YRefParam
from yoctopuce.yocto_genericsensor import YGenericSensor

Channel = Annotated[int, Selector(), Range(1, 2)]
Volts = Annotated[float, Unit("V")]

CHANNELS = (1, 2)


class Device(EmptyDevice):
    """Driver for the two inputs of the Yoctopuce Yocto-0-10V-Rx, using the Yoctopuce Python library over USB."""

    def __init__(self) -> None:
        """Define the port and the variables of the default selection."""
        super().__init__()

        self.shortname = "Yocto-0-10V-Rx"

        # Variables of the default selection; apply_gui_parameters sets the ones of the used inputs
        self.variables = ["Voltage1", "Voltage2"]
        self.units = ["V", "V"]
        self.plottype = [True] * 2
        self.savetype = [True] * 2

        # Module name as listed by find_ports, e.g. the serial number or the logical name
        self.port_string: str = ""
        self.used_channels: list[int] = list(CHANNELS)
        # Channel -> generic sensor object of the library, for the used channels
        self.sensors: dict[int, Any] = {}

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Sensor1": True,
            "Sensor2": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the module name and the used inputs, and set one variable per used input."""
        self.port_string = parameters.get("Port", "")
        self.used_channels = [channel for channel in CHANNELS if parameters.get(f"Sensor{channel}", True)]

        self.variables = [f"Voltage{channel}" for channel in self.used_channels]
        self.units = ["V"] * len(self.used_channels)
        self.plottype = [True] * len(self.used_channels)
        self.savetype = [True] * len(self.used_channels)

    def find_ports(self) -> list[str]:
        """Return the names of the connected modules that have a generic sensor."""
        error_message = YRefParam()
        if YAPI.RegisterHub("usb", error_message) != YAPI.SUCCESS:
            debug(f"Yoctopuce {self.shortname}: USB access failed: {error_message.value}")
            return []

        ports: list[str] = []
        try:
            YAPI.UpdateDeviceList()
            sensor = YGenericSensor.FirstGenericSensor()
            while sensor is not None:
                module_name = sensor.get_module().get_friendlyName()
                if module_name not in ports:
                    ports.append(module_name)
                sensor = sensor.nextGenericSensor()
        finally:
            YAPI.UnregisterHub("usb")
            YAPI.FreeAPI()

        if not ports:
            debug(f"No Yoctopuce {self.shortname} connected.")
        return ports

    def connect(self) -> None:
        """Open the USB access of the Yoctopuce library and find the sensors of the used inputs."""
        error_message = YRefParam()
        if YAPI.RegisterHub("usb", error_message) != YAPI.SUCCESS:
            msg = f"Yoctopuce {self.shortname}: USB access failed: {error_message.value}"
            raise ConnectionError(msg)

        self.sensors = {}
        for channel in self.used_channels:
            sensor = YGenericSensor.FindGenericSensor(f"{self.port_string}.genericSensor{channel}")
            if not sensor.isOnline():
                self.disconnect()
                msg = f"Yoctopuce {self.shortname} '{self.port_string}': Sensor{channel} is not online."
                raise ConnectionError(msg)
            self.sensors[channel] = sensor

    def disconnect(self) -> None:
        """Close the USB access and free the Yoctopuce library."""
        YAPI.UnregisterHub("usb")
        # Frees the memory of the library; it is opened again with the next RegisterHub
        YAPI.FreeAPI()

    def call(self) -> list[float]:
        """Return the voltage of each used input."""
        return [self.get_voltage(channel) for channel in self.used_channels]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("voltage",), reads="measurement")
    def get_voltage(self, channel: Channel) -> Volts:
        """Return the voltage of an input in V, or NaN if its sensor is not online."""
        sensor = self._get_sensor(channel)
        if not sensor.isOnline():
            return float("nan")
        return sensor.get_signalValue()

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _get_sensor(self, channel: int) -> Any:  # noqa: ANN401 - a sensor object of the Yoctopuce library
        """Return the sensor of a used input."""
        if channel not in self.sensors:
            msg = f"Sensor{channel} is not used. Activate it in the GUI."
            raise ValueError(msg)
        return self.sensors[channel]
