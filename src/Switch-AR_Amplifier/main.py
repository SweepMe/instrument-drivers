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

# SweepMe! driver
# * Module: Switch
# * Instrument: AR Amplifier

"""SweepMe! driver for RF amplifiers of Amplifier Research (now AMETEK), e.g. 15S1G3 or 30W1000B."""

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, command
from pysweepme.EmptyDeviceClass import EmptyDevice

SWEEP_MODES: list[str] = ["Amplification (12 Bit)", "Amplification in Percent"]

MAX_GAIN = 4095
"""Largest gain value: the gain is set with 12 bit."""

Gain = Annotated[int, Range(0, MAX_GAIN)]


class Device(EmptyDevice):
    """Switch driver for RF amplifiers of Amplifier Research (now AMETEK)."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "AR Amplifier"

        self.variables = ["Gain"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]

        # Communication Parameters
        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "EOL": "\r\n",
            "timeout": 3,
        }

        # Measurement Parameters
        self.gui_parameters: dict[str, Any] = {}
        self.mode: str = "Amplification (12 Bit)"

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": SWEEP_MODES,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        mode = parameters.get("SweepMode", "Amplification (12 Bit)")
        self.units = ["%"] if mode == "Amplification in Percent" else [""]

    def initialize(self) -> None:
        """Reset the amplifier."""
        self.reset()

    def configure(self) -> None:
        """Check the sweep mode and switch the power on."""
        self.mode = self.gui_parameters.get("SweepMode", "Amplification (12 Bit)")
        if self.mode not in SWEEP_MODES:
            msg = f"SweepMode '{self.mode}' is not supported. Choose one of {SWEEP_MODES}."
            raise ValueError(msg)
        self.set_power(True)

    def unconfigure(self) -> None:
        """Switch the power off (standby)."""
        self.set_power(False)

    def apply(self) -> None:
        """Set the gain of the sweep value: 0 to 4095, or 0 to 100 in percent."""
        value = float(self.value)
        gain = int(MAX_GAIN * value / 100) if self.mode == "Amplification in Percent" else int(value)
        self.set_gain(gain)

    def call(self) -> int:
        """Return the gain: 0 to 4095, or in percent."""
        gain = self.get_gain()
        if self.mode == "Amplification in Percent":
            gain = int(gain / MAX_GAIN * 100)
        return gain

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def reset(self) -> None:
        """Reset the amplifier (R)."""
        self.port.write("R")

    @command
    def set_power(self, power: bool) -> None:
        """Switch the power on (P1) or to standby (P0)."""
        self.port.write("P1" if power else "P0")

    @command
    def set_gain(self, gain: Gain) -> None:
        """Set the gain as 12 bit value, 0 to 4095."""
        self.port.write(f"G{int(gain):04}")

    @command(returns=("gain",), reads="setpoint")
    def get_gain(self) -> int:
        """Return the gain as 12 bit value, 0 to 4095."""
        self.port.write("G?")
        return int(self.port.read()[1:])
