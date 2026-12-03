# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Keysight 815xxA

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# the slot of the attenuator module in the mainframe
Slot = Annotated[int, Selector()]
# the channel of the attenuator module
Channel = Annotated[int, Selector()]
Decibels = Annotated[float, Unit("dB")]
Meters = Annotated[float, Unit("m")]


class Device(EmptyDevice):
    """Driver for the Keysight 815xxA optical attenuator modules."""

    def __init__(self) -> None:
        """Define the port and the returned variable."""
        super().__init__()

        self.shortname = "Keysight 815xxA"  # short name will be shown in the sequencer
        self.variables = ["Attenuation"]
        self.units = ["dB"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP"]
        self.port_properties = {
            "timeout": 5,
        }

        self.gui_parameters: dict[str, Any] = {}
        self.sweepmode: str = "None"
        self.input_slot: int = 1
        self.channel: int = 1
        self.attenuation: float = 0.0

        self._last_attenuation = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["None", "Attenuation in dB"],
            "Channel": ["1", "2"],
            "Slot": "1",
            "Attenuation in dB": "0",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts them."""
        self.gui_parameters = parameters
        self.sweepmode = parameters.get("SweepMode", "None")

    def initialize(self) -> None:
        """Reset the instrument."""
        self.reset()

    def configure(self) -> None:
        """Convert the GUI parameters and set the attenuation if it is not swept."""
        self.input_slot = int(self.gui_parameters.get("Slot", 1))
        self.channel = int(self.gui_parameters.get("Channel", 1))
        self.attenuation = float(self.gui_parameters.get("Attenuation in dB", 0))

        if self.sweepmode == "None":
            self.set_attenuation(self.input_slot, self.channel, self.attenuation)

    def apply(self) -> None:
        """Set the attenuation given as sweep value."""
        self.set_attenuation(self.input_slot, self.channel, float(self.value))

    def call(self) -> list[float]:
        """Return the last set attenuation."""
        return [self._last_attenuation]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST)."""
        self.port.write("*RST")

    @command(returns=("error",), reads="state")
    def get_error_message(self) -> str:
        """Return the next entry of the error queue."""
        return self.port.query("SYST:ERR?")

    @command
    def set_attenuation(self, slot: Slot, channel: Channel, attenuation: Decibels) -> None:
        """Set the attenuation in dB."""
        self._last_attenuation = float(attenuation)
        self.port.write(f"INP{int(slot)}:CHAN{int(channel)}:ATT {self._last_attenuation:1.3f}dB")

    @command(returns=("attenuation",), reads="setpoint")
    def get_attenuation(self, slot: Slot, channel: Channel) -> Decibels:
        """Get the attenuation in dB."""
        return float(self.port.query(f"INP{int(slot)}:CHAN{int(channel)}:ATT?"))

    @command
    def set_offset(self, slot: Slot, channel: Channel, offset: Decibels) -> None:
        """Set the attenuation offset in dB."""
        self.port.write(f":INP{int(slot)}:CHAN{int(channel)}:OFFS {float(offset):1.3f}dB")

    @command(returns=("offset",), reads="setpoint")
    def get_offset(self, slot: Slot, channel: Channel) -> Decibels:
        """Get the attenuation offset in dB."""
        return float(self.port.query(f":INP{int(slot)}:CHAN{int(channel)}:OFFS?"))

    @command
    def set_wavelength(self, slot: Slot, channel: Channel, wavelength: Meters) -> None:
        """Set the operating wavelength in m."""
        self.port.write(f":INP{int(slot)}:CHAN{int(channel)}:WAV {float(wavelength):1.3e}")

    @command(returns=("wavelength",), reads="setpoint")
    def get_wavelength(self, slot: Slot, channel: Channel) -> Meters:
        """Get the operating wavelength in m."""
        return float(self.port.query(f":INP{int(slot)}:CHAN{int(channel)}:WAV?"))
