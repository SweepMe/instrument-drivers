# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2026 SweepMe! GmbH (sweep-me.net)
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
#
# SweepMe! driver
# * Module: Switch
# * Instrument: Keysight 8159xx

"""SweepMe! driver for the Keysight 8159xx optical switch modules."""

from __future__ import annotations

import time
from typing import Annotated, Any

from pysweepme.commands import Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# What the communication commands take: the slot of the module in the mainframe and the switch of a dual module
Slot = Annotated[int, Selector()]
Channel = Annotated[int, Selector()]


class Device(EmptyDevice):
    """Driver for the Keysight 8159xx.

    The user documentation is in doc/description.md.
    """

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "8159xx"  # short name will be shown in the sequencer

        # SweepMe! parameters
        self.variables = ["Route"]
        self.units = [""]
        self.plottype = [False]
        self.savetype = [True]

        # Communication Parameters
        self.port_string: str = ""
        self.port_manager = True
        self.port_types = ["GPIB", "COM", "TCPIP"]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        """Parameters as received from the graphical user interface, never converted in place."""
        self.channel: int = 1
        self.slot: int = 1
        self.sweep_mode: str = "None"
        self.available_left_ports: list[str] = []
        self.available_right_ports: list[str] = []
        self.route: str = ""  # Initial route to set in configure

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        del parameters
        return {
            "Channel": "1",
            "Slot": "1",
            "SweepMode": ["Route", "None"],
            "Route": "A:1",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Apply the parameters received from the SweepMe GUI or the pysweepme instance to the driver instance."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.route = parameters.get("Route", "")

    def configure(self) -> None:
        """Configure the device. This function is called every time the device is used in the sequencer."""
        slot = self.gui_parameters.get("Slot", "")
        try:
            self.slot = int(slot)
        except ValueError as e:
            msg = f"Slot must be an integer, got '{slot}'."
            raise ValueError(msg) from e

        channel = self.gui_parameters.get("Channel", "")
        try:
            self.channel = int(channel)
        except ValueError as e:
            msg = f"Channel must be an integer, got '{channel}'."
            raise ValueError(msg) from e

        self.available_left_ports, self.available_right_ports = self.get_available_ports(self.slot, self.channel)
        # Apply initial route if set in GUI
        if self.route:
            self.apply_route_string(self.route)

    def apply(self) -> None:
        """'apply' is used to set the new setvalue that is always available as 'self.value'."""
        if self.sweep_mode == "Route":
            self.apply_route_string(self.value)

    def call(self) -> str:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        return self.get_route(self.slot, self.channel)

    # Functions that are used by the semantic functions start here

    def apply_route_string(self, route_string: str) -> None:
        """Apply a route string to the device.

        Args:
            route_string (str): The route string to apply, e.g. "A:1;B:2".
        """
        routes = route_string.split(";")
        for route in routes:
            try:
                left_port, right_port = route.split(":")
            except ValueError as e:
                msg = f"Invalid route format for route '{route}'. Expected format 'LeftPort:RightPort', got '{route}'."
                raise ValueError(msg) from e

            if left_port not in self.available_left_ports:
                msg = f"Left port '{left_port}' is not available. Available ports: {self.available_left_ports}"
                raise ValueError(msg)

            if right_port not in self.available_right_ports:
                msg = f"Right port '{right_port}' is not available. Available ports: {self.available_right_ports}"
                raise ValueError(msg)

            # A route that is already set is not sent again
            current_route = self.get_route(self.slot, self.channel).strip()
            if current_route != f"{left_port},{right_port}":
                self.set_route(self.slot, self.channel, left_port, right_port)
            self.wait_for_completion()

    def wait_for_completion(self) -> None:
        """Wait for the device to complete the current operation."""
        while not self.is_run_stopped():
            if self.is_operation_complete():
                break

            time.sleep(0.05)

    # Communication commands start here

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the device."""
        return self.port.query("*IDN?")

    @command(returns=("operation_complete",), reads="state")
    def is_operation_complete(self) -> bool:
        """Return whether all pending operations are complete (*OPC?)."""
        return self.port.query("*OPC?").strip() == "1"

    @command
    def set_route(self, slot: Slot, channel: Channel, left_port: str, right_port: str) -> None:
        """Connect a left port (a letter, e.g. A) with a right port (a digit, e.g. 1)."""
        if len(left_port) != 1 or not left_port.isalpha():
            msg = f"Left port must be a single alphabetic character, got '{left_port}'."
            raise ValueError(msg)

        if len(right_port) != 1 or not right_port.isdigit():
            msg = f"Right port must be a single digit, got '{right_port}'."
            raise ValueError(msg)

        self.port.write(f":ROUT{slot}:CHAN{channel} {left_port},{right_port}")

    @command(returns=("route",), reads="setpoint")
    def get_route(self, slot: Slot, channel: Channel) -> str:
        """Get the current route as 'LeftPort,RightPort', e.g. 'A,1'."""
        return self.port.query(f":ROUT{slot}:CHAN{channel}?")

    @command(returns=("left_ports", "right_ports"), reads="state")
    def get_available_ports(self, slot: Slot, channel: Channel) -> tuple[list[str], list[str]]:
        """Return the available left ports and right ports of the module."""
        response = self.port.query(f":ROUT{slot}:CHAN{channel}:CONF?")
        left_port_limits, right_port_limits = response.split(";")

        left_port_min, left_port_max = left_port_limits.split(",")
        left_ports = [chr(i) for i in range(ord(left_port_min), ord(left_port_max) + 1)]

        right_port_min, right_port_max = right_port_limits.split(",")
        right_ports = [str(i) for i in range(int(right_port_min), int(right_port_max) + 1)]

        return left_ports, right_ports
