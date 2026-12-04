# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2025-2026 SweepMe! GmbH (sweep-me.net)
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


# SweepMe! instrument driver
# * Module: Switch
# * Instrument: NI DAQmx

"""SweepMe! driver for the analog voltage outputs of NI DAQ devices (NI-DAQmx)."""

from __future__ import annotations

from typing import Annotated, Any

import nidaqmx
from nidaqmx.system import System
from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]


class Device(EmptyDevice):
    """Driver for the analog voltage outputs of NI DAQ devices (NI-DAQmx)."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.variables = ["Voltage"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.device_name: str | None = None
        self.ao_channel: str = "ao0"
        self.voltage_min: float = -10.0
        self.voltage_max: float = 10.0

        self.task_ao: nidaqmx.Task | None = None
        self.voltage = 0.0

    def find_ports(self) -> list[str]:
        """Return the connected NI DAQ devices as '<name> (<product type>, SN:<serial number>)'."""
        devices = System.local().devices
        return [f"{device.name} ({device.product_type}, SN:{device.serial_number})" for device in devices]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": ["Voltage in V"],
            "AO Channel": "ao0",
            "Minimum voltage": -10.0,
            "Maximum voltage": 10.0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")

    def connect(self) -> None:
        """Find the name of the device whose product type and serial number are in the port string."""
        self.device_name = None
        for device in System.local().devices:
            identifier = f"({device.product_type}, SN:{device.serial_number})"
            if identifier in self.port_string:
                self.device_name = device.name
                break

        if not self.device_name:
            msg = f"Device with port {self.port_string} not found."
            raise ValueError(msg)

    def configure(self) -> None:
        """Check the GUI parameters and create the analog output task of the channel."""
        self.ao_channel = str(self.gui_parameters.get("AO Channel", "ao0"))
        self.voltage_min = self.convert_voltage("Minimum voltage", -10.0)
        self.voltage_max = self.convert_voltage("Maximum voltage", 10.0)
        if self.voltage_min >= self.voltage_max:
            msg = f"Minimum voltage ({self.voltage_min} V) must be below the maximum voltage ({self.voltage_max} V)."
            raise ValueError(msg)

        if self.task_ao:
            self.task_ao.close()

        self.task_ao = nidaqmx.Task()
        self.task_ao.ao_channels.add_ao_voltage_chan(
            f"{self.device_name}/{self.ao_channel}",
            min_val=self.voltage_min,
            max_val=self.voltage_max,
        )

    def unconfigure(self) -> None:
        """Set the voltage back to 0 V and close the task."""
        if self.task_ao:
            self.set_voltage(0.0)
            self.task_ao.close()
            self.task_ao = None

    def apply(self) -> None:
        """Set the voltage of the sweep value."""
        self.voltage = float(self.value)
        self.set_voltage(self.voltage)

    def call(self) -> list[float]:
        """Return the voltage that was set."""
        return [self.voltage]

    # --- Helpers ---

    def convert_voltage(self, key: str, default: float) -> float:
        """Return the GUI value of key as a float, or raise a ValueError naming the value."""
        value = self.gui_parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number in V, not '{value}'."
            raise ValueError(msg) from None

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def set_voltage(self, voltage: Volts) -> None:
        """Set the voltage of the analog output channel; configure creates the task of the channel."""
        if self.task_ao is None:
            msg = "The analog output task does not exist yet; it is created when the run configures the driver."
            raise RuntimeError(msg)
        self.task_ao.write(voltage)
