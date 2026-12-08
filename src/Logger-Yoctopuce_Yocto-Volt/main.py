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
# * Instrument: Yoctopuce Yocto-Volt

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from yoctopuce.yocto_api import YAPI, YRefParam
from yoctopuce.yocto_voltage import YVoltage

# the input of the module: 1 or 2
Input = Annotated[int, Selector()]
Volts = Annotated[float, Unit("V")]

INPUTS = [1, 2]


class Device(EmptyDevice):
    """Driver for the Yoctopuce Yocto-Volt isolated voltmeter, using the Yoctopuce Python library over USB."""

    def __init__(self) -> None:
        """Define the returned variables; the module is chosen by its name in the Port field."""
        super().__init__()

        self.shortname = "Yocto-Volt"  # short name will be shown in the sequencer

        self.variables = ["Voltage1", "Voltage2"]
        self.units = ["V", "V"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Module name as listed by find_ports, e.g. the serial number or the logical name
        self.port_serial: str = ""
        self.inputs: list[int] = [1, 2]
        self.sensors: dict[int, Any] = {}

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return one check box per input."""
        return {
            "Sensor1": True,
            "Sensor2": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Set one variable per selected input."""
        self.port_serial = parameters.get("Port", "")
        self.inputs = [i for i in INPUTS if parameters.get(f"Sensor{i}", True)]

        self.variables = [f"Voltage{i}" for i in self.inputs]
        self.units = ["V"] * len(self.inputs)
        self.plottype = [True] * len(self.inputs)
        self.savetype = [True] * len(self.inputs)

    def find_ports(self) -> list[str]:
        """Return the names of the connected Yocto-Volt modules."""
        error_message = YRefParam()
        if YAPI.RegisterHub("usb", error_message) != YAPI.SUCCESS:
            debug(f"Yoctopuce {self.shortname}: USB access failed: {error_message.value}")
            return []

        ports: list[str] = []
        try:
            YAPI.UpdateDeviceList()
            sensor = YVoltage.FirstVoltage()
            while sensor is not None:
                module_name = sensor.get_module().get_friendlyName()
                if module_name not in ports:
                    ports.append(module_name)
                sensor = sensor.nextVoltage()
        finally:
            YAPI.UnregisterHub("usb")
            # frees memory, but no further functions can be used until the next RegisterHub
            YAPI.FreeAPI()

        if not ports:
            debug(f"No Yoctopuce {self.shortname} connected.")
        return ports

    def connect(self) -> None:
        """Open the USB access of the Yoctopuce library and find the selected inputs of the module."""
        error_message = YRefParam()
        if YAPI.RegisterHub("usb", error_message) != YAPI.SUCCESS:
            msg = f"Yoctopuce {self.shortname}: USB access failed: {error_message.value}"
            raise ConnectionError(msg)

        self.sensors = {i: YVoltage.FindVoltage(f"{self.port_serial}.voltage{i}") for i in self.inputs}
        for i, sensor in self.sensors.items():
            if not sensor.isOnline():
                self.disconnect()
                msg = f"Yoctopuce {self.shortname} '{self.port_serial}': input {i} is not online."
                raise ConnectionError(msg)

    def disconnect(self) -> None:
        """Close the USB access and free the Yoctopuce library."""
        YAPI.UnregisterHub("usb")
        # frees memory, but no further functions can be used until the next RegisterHub
        YAPI.FreeAPI()

    def call(self) -> list[float]:
        """Return the voltages of the selected inputs."""
        return [self.get_voltage(i) for i in self.inputs]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return product name, serial number and firmware of the module."""
        module = self.sensors[self.inputs[0]].get_module()
        return f"{module.get_productName()},{module.get_serialNumber()},{module.get_firmwareRelease()}"

    @command(returns=("voltage",), reads="measurement")
    def get_voltage(self, sensor_input: Input) -> Volts:
        """Return the voltage of an input in V, or NaN if the input is not online."""
        sensor = self.sensors[sensor_input]
        if not sensor.isOnline():
            return float("nan")
        return sensor.get_currentValue()
