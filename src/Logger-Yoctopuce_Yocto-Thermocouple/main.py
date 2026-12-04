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
# * Instrument: Yoctopuce Yocto-Thermocouple

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from yoctopuce.yocto_api import YAPI, YRefParam
from yoctopuce.yocto_temperature import YTemperature

# the input of the module: 1 or 2
Input = Annotated[int, Selector()]
ThermocoupleType = Literal["K", "E", "J", "N", "R", "S", "T"]
TemperatureUnit = Literal["°C", "K", "°F"]

INPUTS = [1, 2]
TEMPERATURE_UNITS = ["°C", "K", "°F"]

THERMOCOUPLE_TYPES = {
    "K": YTemperature.SENSORTYPE_TYPE_K,
    "E": YTemperature.SENSORTYPE_TYPE_E,
    "J": YTemperature.SENSORTYPE_TYPE_J,
    "N": YTemperature.SENSORTYPE_TYPE_N,
    "R": YTemperature.SENSORTYPE_TYPE_R,
    "S": YTemperature.SENSORTYPE_TYPE_S,
    "T": YTemperature.SENSORTYPE_TYPE_T,
}


class Device(EmptyDevice):
    """Driver for the Yoctopuce Yocto-Thermocouple, using the Yoctopuce Python library over USB."""

    def __init__(self) -> None:
        """Define the returned variables; the module is chosen by its name in the Port field."""
        super().__init__()

        self.shortname = "Yocto-Thermocouple"  # short name will be shown in the sequencer

        # GUI label: thermocouple type; kept as attribute for scripts that read it
        self.sensor_types = {f"Type {key}": value for key, value in THERMOCOUPLE_TYPES.items()}

        self.variables = ["Temperature1"]
        self.units = ["°C"]
        self.plottype = [True]
        self.savetype = [True]

        # Module name as listed by find_ports, e.g. the serial number or the logical name
        self.port_serial: str = ""
        self.sensor_type: str = "Type K"
        self.temperature_unit: str = "°C"
        self.inputs: list[int] = [1]
        self.sensors: dict[int, Any] = {}

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the thermocouple type, the unit and one check box per input."""
        return {
            "Sensor type": list(self.sensor_types),
            "Temperature unit": TEMPERATURE_UNITS,
            "Sensor1": True,
            "Sensor2": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Set one variable per selected input."""
        self.port_serial = parameters.get("Port", "")
        self.sensor_type = parameters.get("Sensor type", "Type K")
        self.temperature_unit = parameters.get("Temperature unit", "°C")
        self.inputs = [i for i in INPUTS if parameters.get(f"Sensor{i}", i == 1)]

        self.variables = [f"Temperature{i}" for i in self.inputs]
        self.units = [self.temperature_unit] * len(self.inputs)
        self.plottype = [True] * len(self.inputs)
        self.savetype = [True] * len(self.inputs)

    def find_ports(self) -> list[str]:
        """Return the names of the connected Yocto-Thermocouple modules."""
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

        self.sensors = {i: YTemperature.FindTemperature(f"{self.port_serial}.temperature{i}") for i in self.inputs}

    def disconnect(self) -> None:
        """Close the USB access and free the Yoctopuce library."""
        YAPI.UnregisterHub("usb")
        # frees memory, but no further functions can be used until the next RegisterHub
        YAPI.FreeAPI()

    def initialize(self) -> None:
        """Check the parameters and set unit and thermocouple type of the selected inputs."""
        if self.sensor_type not in self.sensor_types:
            msg = f"Sensor type '{self.sensor_type}' is not supported. Use one of {list(self.sensor_types)}."
            raise ValueError(msg)
        if self.temperature_unit not in TEMPERATURE_UNITS:
            msg = f"Temperature unit '{self.temperature_unit}' is not supported. Use one of {TEMPERATURE_UNITS}."
            raise ValueError(msg)

        for i, sensor in self.sensors.items():
            if not sensor.isOnline():
                msg = f"Yoctopuce {self.shortname} '{self.port_serial}': input {i} is not online."
                raise ConnectionError(msg)
            self.set_unit(i, self.temperature_unit)
            self.set_thermocouple_type(i, self.sensor_type.removeprefix("Type "))

    def call(self) -> list[float]:
        """Return the temperatures of the selected inputs."""
        return [self.get_temperature(i) for i in self.inputs]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return product name, serial number and firmware of the module."""
        module = self.sensors[self.inputs[0]].get_module()
        return f"{module.get_productName()},{module.get_serialNumber()},{module.get_firmwareRelease()}"

    @command
    def set_unit(self, sensor_input: Input, unit: TemperatureUnit) -> None:
        """Set the unit in which an input returns the temperature."""
        self.sensors[sensor_input].set_unit(unit)

    @command
    def set_thermocouple_type(self, sensor_input: Input, thermocouple_type: ThermocoupleType) -> None:
        """Set the type of the thermocouple connected to an input."""
        self.sensors[sensor_input].set_sensorType(THERMOCOUPLE_TYPES[thermocouple_type])

    @command(returns=("temperature",), reads="measurement")
    def get_temperature(self, sensor_input: Input) -> float:
        """Return the temperature of an input in the set unit, or NaN if the input is not online."""
        sensor = self.sensors[sensor_input]
        if not sensor.isOnline():
            return float("nan")
        return sensor.get_currentValue()
