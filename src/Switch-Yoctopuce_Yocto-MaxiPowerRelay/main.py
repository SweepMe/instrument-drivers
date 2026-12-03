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
# * Module: Switch
# * Instrument: Yoctopuce Yocto-MaxiPowerRelay

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from yoctopuce.yocto_api import YAPI, YRefParam
from yoctopuce.yocto_relay import YRelay

# the relay of the module: 1 to 5
Channel = Annotated[int, Selector()]

CHANNELS = [1, 2, 3, 4, 5]


class Device(EmptyDevice):
    """Driver for one relay of a Yoctopuce Yocto-MaxiPowerRelay, using the Yoctopuce Python library over USB."""

    def __init__(self) -> None:
        """Define the returned variable; the module is chosen by its name in the Port field."""
        super().__init__()

        self.shortname = "Yocto-MaxiPowerRelay"  # short name will be shown in the sequencer

        self.variables = ["State1"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]

        # Module name as listed by find_ports, e.g. the serial number or the logical name
        self.port_serial: str = ""
        self.channel: str = "1"
        self.relay: Any = None
        self.state: int = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the sweep mode and the relay."""
        return {
            "SweepMode": ["State"],
            "Channel": [str(channel) for channel in CHANNELS],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Set the variable of the selected relay."""
        self.port_serial = parameters.get("Port", "")
        self.channel = str(parameters.get("Channel", "1"))

        self.variables = [f"State{self.channel}"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]

    def find_ports(self) -> list[str]:
        """Return the names of the connected Yocto-MaxiPowerRelay modules."""
        error_message = YRefParam()
        if YAPI.RegisterHub("usb", error_message) != YAPI.SUCCESS:
            debug(f"Yoctopuce {self.shortname}: USB access failed: {error_message.value}")
            return []

        ports: list[str] = []
        try:
            YAPI.UpdateDeviceList()
            relay = YRelay.FirstRelay()
            while relay is not None:
                module_name = relay.get_module().get_friendlyName()
                if module_name not in ports:
                    ports.append(module_name)
                relay = relay.nextRelay()
        finally:
            YAPI.UnregisterHub("usb")
            # frees memory, but no further functions can be used until the next RegisterHub
            YAPI.FreeAPI()

        if not ports:
            debug(f"No Yoctopuce {self.shortname} connected.")
        return ports

    def connect(self) -> None:
        """Open the USB access of the Yoctopuce library and find the selected relay."""
        if int(self.channel) not in CHANNELS:
            msg = f"Channel '{self.channel}' is not supported. Use one of {CHANNELS}."
            raise ValueError(msg)

        error_message = YRefParam()
        if YAPI.RegisterHub("usb", error_message) != YAPI.SUCCESS:
            msg = f"Yoctopuce {self.shortname}: USB access failed: {error_message.value}"
            raise ConnectionError(msg)

        self.relay = YRelay.FindRelay(f"{self.port_serial}.relay{self.channel}")
        if not self.relay.isOnline():
            self.disconnect()
            msg = f"Yoctopuce {self.shortname} '{self.port_serial}': relay {self.channel} is not online."
            raise ConnectionError(msg)

    def disconnect(self) -> None:
        """Close the USB access and free the Yoctopuce library."""
        YAPI.UnregisterHub("usb")
        # frees memory, but no further functions can be used until the next RegisterHub
        YAPI.FreeAPI()

    def initialize(self) -> None:
        """Switch the relay off; the run always starts in the off state."""
        self.set_relay(int(self.channel), False)

    def deinitialize(self) -> None:
        """Switch the relay off."""
        self.set_relay(int(self.channel), False)

    def apply(self) -> None:
        """Switch the relay on for values of 1 and above, else off."""
        try:
            # handles int, float, bool and strings that can be converted to a number
            state = int(float(self.value))
        except (TypeError, ValueError) as exc:
            msg = f"Value '{self.value}' is not a number. Use 1 (on) or 0 (off)."
            raise ValueError(msg) from exc
        self.set_relay(int(self.channel), state >= 1)

    def call(self) -> list[int]:
        """Return the state set: 1 (on) or 0 (off)."""
        return [self.state]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return product name, serial number and firmware of the module."""
        module = self.relay.get_module()
        return f"{module.get_productName()},{module.get_serialNumber()},{module.get_firmwareRelease()}"

    @command
    def set_relay(self, channel: Channel, relay_on: bool) -> None:
        """Switch a relay on (state B) or off (state A)."""
        relay = YRelay.FindRelay(f"{self.port_serial}.relay{channel}")
        if not relay.isOnline():
            msg = f"Yoctopuce {self.shortname} '{self.port_serial}': relay {channel} is not online."
            raise ConnectionError(msg)
        relay.set_state(YRelay.STATE_B if relay_on else YRelay.STATE_A)
        if channel == int(self.channel):
            self.state = int(relay_on)
