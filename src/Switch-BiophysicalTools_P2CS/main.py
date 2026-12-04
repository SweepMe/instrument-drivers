# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2021-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Biophysical Tools P2CS

"""SweepMe! driver for the Biophysical Tools P2CS pressure controller."""

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# What the communication commands take and answer
Millibars = Annotated[float, Unit("mbar")]
Channel = Annotated[int, Selector(), Range(1, 4)]

# Number of pressure channels of the P2CS
NUMBER_OF_CHANNELS = 4

# SweepMode options
PRESSURE = "Pressure in mbar"

# Limits that the driver accepts for the GUI fields 'Pressure limit low in mbar' and 'Pressure limit high in mbar'
LOWEST_PRESSURE_LIMIT = -500.0


class Device(EmptyDevice):
    """Driver for the Biophysical Tools P2CS pressure controller.

    The user documentation is in doc/description.md.
    """

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "P2CS"

        self.variables = ["Pressure", "Pressure, set"]
        self.units = ["mbar", "mbar"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 2.0,
            "baudrate": 115200,
            "EOL": "\r\n",
        }

        # GUI parameters as chosen by the user, converted in 'configure'
        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = PRESSURE

        # Converted in 'configure'
        self.channel: int = 1
        self.pressure_limit_low: float = LOWEST_PRESSURE_LIMIT
        self.pressure_limit_high: float = 500.0

        # Measured pressure and the last pressure set, in mbar
        self.pressure_value: float = float("nan")
        self.pressure_setvalue: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the fields that are shown in the graphical user interface."""
        del parameters
        return {
            "SweepMode": [PRESSURE, "External", "None"],
            "Channel": ["1", "2", "3", "4"],
            "Pressure limit low in mbar": -500,
            "Pressure limit high in mbar": 500,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; they are converted in 'configure'."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", PRESSURE)

        self.variables = ["Pressure"]
        self.units = ["mbar"]
        self.plottype = [True]
        self.savetype = [True]

        if self.sweep_mode == PRESSURE:
            self.variables.append("Pressure, set")
            self.units.append("mbar")
            self.plottype.append(True)
            self.savetype.append(True)

    def connect(self) -> None:
        """Nothing to do, the port manager opens the port."""

    def disconnect(self) -> None:
        """Nothing to do, the port manager closes the port."""

    def initialize(self) -> None:
        """Start the run without a pressure set."""
        self.pressure_setvalue = float("nan")

    def deinitialize(self) -> None:
        """Set the pressure of all channels to 0 mbar."""
        self.reset_pressure()

    def configure(self) -> None:
        """Convert and check the GUI parameters and send the pressure limits."""
        self.channel = int(self.gui_parameters.get("Channel", "1"))
        self.pressure_limit_low = float(self.gui_parameters.get("Pressure limit low in mbar", -500))
        self.pressure_limit_high = float(self.gui_parameters.get("Pressure limit high in mbar", 500))

        if not 1 <= self.channel <= NUMBER_OF_CHANNELS:
            msg = f"Channel must be 1 to {NUMBER_OF_CHANNELS}, not {self.channel}."
            raise ValueError(msg)

        if self.pressure_limit_low > LOWEST_PRESSURE_LIMIT:
            msg = (
                f"Pressure low limit exceeds minimal possible value. Please use -500 mbar or lower, "
                f"not {self.pressure_limit_low} mbar."
            )
            raise ValueError(msg)

        if self.pressure_limit_high <= 0:
            msg = f"Pressure high limit must be above 0 mbar, not {self.pressure_limit_high} mbar."
            raise ValueError(msg)

        self.set_pressure_limit_low(self.pressure_limit_low)
        self.set_pressure_limit_high(self.pressure_limit_high)

    def unconfigure(self) -> None:
        """Nothing to do, the pressure is reset in 'deinitialize'."""

    def apply(self) -> None:
        """Set the pressure of the channel to the sweep value."""
        if self.sweep_mode == PRESSURE:
            self.set_pressure(self.channel, float(self.value))
            self.pressure_setvalue = float(self.value)

    def measure(self) -> None:
        """Measure the pressure of the channel."""
        self.pressure_value = self.get_pressure(self.channel)

    def call(self) -> list[float]:
        """Return the measured pressure, and the pressure set if the pressure is swept."""
        if self.sweep_mode == PRESSURE:
            return [self.pressure_value, self.pressure_setvalue]
        return [self.pressure_value]

    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the controller with firmware, hardware and serial number."""
        return self.port.query("*idn?")

    @command
    def set_pressure_limit_low(self, pressure_limit_low: Millibars) -> None:
        """Set the lowest pressure that the controller may output."""
        self.port.write(f"set:pressure:limit:lo {pressure_limit_low:1.1f}")
        self.port.read()

    @command
    def set_pressure_limit_high(self, pressure_limit_high: Millibars) -> None:
        """Set the highest pressure that the controller may output."""
        self.port.write(f"set:pressure:limit:hi {pressure_limit_high:1.1f}")
        self.port.read()

    @command
    def set_pressure(self, channel: Channel, pressure: Millibars) -> None:
        """Set the pressure of a channel, leaving the other channels unchanged."""
        pressures = ["x"] * NUMBER_OF_CHANNELS
        pressures[channel - 1] = f"{pressure:1.2f}"
        self.port.write(f"outp:pres {';'.join(pressures)}")
        self.port.read()

    @command
    def reset_pressure(self) -> None:
        """Set the pressure of all channels to 0 mbar."""
        self.port.write("output:pressure:reset")
        self.port.read()

    @command(returns=("pressure",))
    def get_pressure(self, channel: Channel) -> Millibars:
        """Measure the pressure of a channel."""
        answer = self.port.query("measure:pres")
        return float(answer.split(";")[channel - 1])
