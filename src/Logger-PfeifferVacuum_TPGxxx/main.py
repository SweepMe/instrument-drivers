# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2019-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Pfeiffer Vacuum TPGxxx

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

NUMBER_OF_CHANNELS = 6
ENQ = chr(0x05)
# The device returns a status as the first digit
STATUS = {
    0: "OK",
    1: "Underrange",
    2: "Overrange",
    3: "Sensor error",
    4: "Sensor off",
    5: "No sensor",
    6: "Identification error",
}
# a gauge channel of the controller; TPG 25x have one or two, TPG 256 A and TPG 366 six
Channel = Annotated[int, Selector(), Range(1, NUMBER_OF_CHANNELS)]


class Device(EmptyDevice):
    """Driver for the Pfeiffer Vacuum TPG 25x and TPG 36x gauge controllers."""

    def __init__(self) -> None:
        """Define the port and the variables of the first channel."""
        super().__init__()

        self.shortname = "TPGxxx"

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "EOLread": "\r\n",
            "timeout": 1,
            "baudrate": 9600,
            "bytesize": 8,
            "stopbits": 1,
        }

        self.status = STATUS

        self.channels: list[int] = [1]
        self.variables = ["Ch 1 pressure", "Ch 1 status"]
        self.units = ["mbar", ""]
        self.plottype = [True, True]
        self.savetype = [True, True]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return a check box and a name for each channel; only channel 1 is used by default."""
        gui_parameters: dict[str, Any] = {}
        for channel in range(1, NUMBER_OF_CHANNELS + 1):
            gui_parameters[f"Use Channel {channel}"] = channel == 1
            gui_parameters[f"Channel {channel}"] = f"Ch {channel}"
        return gui_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Set a pressure and a status variable for each used channel."""
        self.channels = []
        self.variables = []
        self.units = []
        self.plottype = []
        self.savetype = []

        for channel in range(1, NUMBER_OF_CHANNELS + 1):
            if parameters.get(f"Use Channel {channel}", channel == 1):
                name = str(parameters.get(f"Channel {channel}", f"Ch {channel}"))
                self.channels.append(channel)
                self.variables += [f"{name} pressure", f"{name} status"]
                self.units += ["mbar", ""]
                self.plottype += [True, True]
                self.savetype += [True, True]

    def call(self) -> list[Any]:
        """Return pressure and status of each used channel."""
        values: list[Any] = []
        for channel in self.channels:
            status, pressure = self.get_pressure(channel)
            values += [pressure, status]
        return values

    @command(returns=("status", "pressure"), reads="measurement")
    def get_pressure(self, channel: Channel) -> tuple[str, float]:
        """Return the status text and the pressure in mbar of a channel, 1 to 6."""
        self.port.write(f"PR{int(channel)}\r")
        self.port.read()  # acknowledge
        self.port.write(ENQ)
        status, pressure = self.port.read().split(",")
        return STATUS.get(int(status), f"Unknown status {status}"), float(pressure)
