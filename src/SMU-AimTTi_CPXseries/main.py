# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2024-2026 SweepMe! GmbH (sweep-me.net)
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
# Contribution: We like to thank Heliatek GmbH/Dustin Fischer for providing the initial version of this driver.
#
# SweepMe! driver
# * Module: SMU
# * Instrument: AimTTi CPX series

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Channel = Annotated[Literal[1, 2], Selector()]

SWEEP_MODES = ["Voltage in V", "Current in A"]
CHANNELS = ["1", "2"]
DEFAULT_COMPLIANCE = 0.1


class Device(EmptyDevice):
    """Driver for the AimTTi CPX series power supplies: sets voltage or current of one channel and measures both."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "CPX"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 1,
            "EOL": "\n",
            "baudrate": 9600,
            "delay": 0.1,
        }

        # GUI values as entered; configure converts them
        self.source: str = SWEEP_MODES[0]
        self.compliance_text: Any = DEFAULT_COMPLIANCE
        self.channel_text: Any = CHANNELS[0]

        self.channel: int = 1
        self.protection: float = DEFAULT_COMPLIANCE
        self.voltage: float = float("nan")
        self.current: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": list(SWEEP_MODES),
            "Channel": list(CHANNELS),
            "RouteOut": ["Front"],
            "Compliance": DEFAULT_COMPLIANCE,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode, compliance and channel; configure converts them."""
        self.source = parameters.get("SweepMode", SWEEP_MODES[0])
        self.compliance_text = parameters.get("Compliance", DEFAULT_COMPLIANCE)
        self.channel_text = parameters.get("Channel", CHANNELS[0])

    def initialize(self) -> None:
        """Read the identification; it is not checked."""
        self.get_identification()

    def configure(self) -> None:
        """Set the source to 0 and the compliance: the current limit when sourcing voltage, and vice versa."""
        if self.source not in SWEEP_MODES:
            msg = f"Sweep mode '{self.source}' is not supported. Choose one of {', '.join(SWEEP_MODES)}."
            raise ValueError(msg)
        if str(self.channel_text) not in CHANNELS:
            msg = f"Channel '{self.channel_text}' is not supported. Choose one of {', '.join(CHANNELS)}."
            raise ValueError(msg)
        try:
            self.protection = float(self.compliance_text)
        except ValueError as e:
            msg = f"Compliance '{self.compliance_text}' is not a number."
            raise ValueError(msg) from e

        self.channel = int(self.channel_text)

        if self.source == "Voltage in V":
            self.set_voltage(self.channel, 0.0)
            self.set_current(self.channel, self.protection)
        else:
            self.set_current(self.channel, 0.0)
            self.set_voltage(self.channel, self.protection)

    def poweron(self) -> None:
        """Switch the output of the channel on."""
        self.set_output(self.channel, True)

    def poweroff(self) -> None:
        """Switch the output of the channel off."""
        self.set_output(self.channel, False)

    def apply(self) -> None:
        """Set the sweep value as voltage or current."""
        if self.source == "Voltage in V":
            self.set_voltage(self.channel, float(self.value))
        else:
            self.set_current(self.channel, float(self.value))

    def measure(self) -> None:
        """Measure current and voltage of the channel."""
        self.current = self.get_current(self.channel)
        self.voltage = self.get_voltage(self.channel)

    def call(self) -> list[float]:
        """Return voltage and current."""
        return [self.voltage, self.current]

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _read_value(self) -> float:
        """Read an answer like '1.234V' and return the number without the unit letter."""
        return float(self.port.read()[:-1])

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument."""
        self.port.write("*IDN?")
        return self.port.read()

    @command
    def set_voltage(self, channel: Channel, voltage: Volts) -> None:
        """Set the voltage of a channel, sent with three decimals; when sourcing current it is the voltage limit."""
        self.port.write(f"V{channel} {voltage:1.3f}")

    @command
    def set_current(self, channel: Channel, current: Amperes) -> None:
        """Set the current of a channel, sent with three decimals; when sourcing voltage it is the current limit."""
        self.port.write(f"I{channel} {current:1.3f}")

    @command
    def set_output(self, channel: Channel, output: bool) -> None:
        """Switch the output of a channel on or off."""
        self.port.write(f"OP{channel} {int(output)}")

    @command(returns=("voltage",), reads="measurement")
    def get_voltage(self, channel: Channel) -> Volts:
        """Return the measured output voltage of a channel."""
        self.port.write(f"V{channel}O?")
        return self._read_value()

    @command(returns=("current",), reads="measurement")
    def get_current(self, channel: Channel) -> Amperes:
        """Return the measured output current of a channel."""
        self.port.write(f"I{channel}O?")
        return self._read_value()

    @command(returns=("voltage",), reads="setpoint")
    def get_target_voltage(self, channel: Channel) -> Volts:
        """Return the set voltage of a channel."""
        self.port.write(f"V{channel}?")
        return self._read_value()

    @command(returns=("current",), reads="setpoint")
    def get_target_current(self, channel: Channel) -> Amperes:
        """Return the set current of a channel."""
        self.port.write(f"I{channel}?")
        return self._read_value()
