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

# SweepMe! driver
# * Module: Logger
# * Instrument: Simulation MultiMeter

from __future__ import annotations

import random
from typing import Annotated, Any

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Channel = Annotated[int, Selector(), Range(1, None)]
Percent = Annotated[float, Unit("%")]
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]


def parse_channels(channels: str) -> list[int]:
    """Return the channel numbers of a comma-separated text; spaces and empty tokens are skipped."""
    return [int(token) for token in str(channels).replace(" ", "").split(",") if token.isdigit()]


class Device(EmptyDevice):
    """Device class to implement functionalities of a simulation multi meter."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "Simulation"  # short name will be shown in the sequencer

        # Define the variables that can be measured by the device and that are returned by the 'call' function
        self.variables = []
        self.units = []
        self.plottype = []
        self.savetype = []

        # Measurement Parameters
        self.gui_parameters: dict[str, Any] = {}
        self.voltage_channels: list[int] = []
        self.current_channels: list[int] = []
        self.noise_level: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Voltage Channels": "1,2",
            "Current Channels": "3,4",
            "Noise level in %": "0.1",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts the noise level."""
        self.gui_parameters = parameters

        self.variables = []
        self.units = []
        self.voltage_channels = parse_channels(parameters.get("Voltage Channels", "1,2"))
        for channel in self.voltage_channels:
            self.variables.append(f"Voltage CH{channel}")
            self.units.append("V")

        self.current_channels = parse_channels(parameters.get("Current Channels", "3,4"))
        for channel in self.current_channels:
            self.variables.append(f"Current CH{channel}")
            self.units.append("A")

        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    # check_driver: ignore DC004 - a hook of the Logger module
    def find_ports(self) -> list[str]:
        """Return the port items offered when the user presses the 'Find ports' button."""
        return ["Port1", "Port2"]

    def configure(self) -> None:
        """Validate the channels and convert the noise level."""
        for key in ("Voltage Channels", "Current Channels"):
            text = str(self.gui_parameters.get(key, ""))
            tokens = [token for token in text.replace(" ", "").split(",") if token]
            if not all(token.isdigit() and int(token) >= 1 for token in tokens):
                msg = f"{key} must be a comma-separated list of channel numbers from 1 up, such as '1,2', not '{text}'."
                raise ValueError(msg)

        # GUI value is a percentage; divide by 100 to use it as a fractional multiplier.
        noise_level = float(self.gui_parameters.get("Noise level in %", 0.1))
        if not 0 <= noise_level <= 100:  # noqa: PLR2004 - percent
            msg = f"Noise level in % must be between 0 and 100, not {noise_level}."
            raise ValueError(msg)
        self.noise_level = noise_level / 100

    def call(self) -> list[float]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        simulated_values = []
        for channel in self.voltage_channels:
            simulated_values.append(self.simulate_voltage(channel))
        for channel in self.current_channels:
            simulated_values.append(self.simulate_current(channel))

        return simulated_values

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    # The simulated multimeter returns 1 V per channel number as voltage and 0.1 A per channel number as current,
    # each with some noise. The commands do not need 'initialize' or 'configure'.

    @command(returns=("voltage",))
    def get_voltage(self, channel: Channel) -> Volts:
        """Measure the voltage in V of a channel (1 or higher)."""
        return float(self.simulate_voltage(channel))

    @command(returns=("current",))
    def get_current(self, channel: Channel) -> Amperes:
        """Measure the current in A of a channel (1 or higher)."""
        return float(self.simulate_current(channel))

    @command
    def set_noise_level(self, noise_level: Annotated[Percent, Range(0.0, 100.0)]) -> None:
        """Set the noise of the simulated readings in percent of the value. Use 0 for no noise."""
        self.noise_level = noise_level / 100

    @command(returns=("noise_level",), reads="setpoint")
    def get_noise_level(self) -> Percent:
        """Return the noise of the simulated readings in percent."""
        return float(self.noise_level * 100)

    # --- Helpers: the simulated device under test ---

    def simulate_voltage(self, channel: int) -> float:
        """Simulate the voltage measurement."""
        voltage = channel * 1.0
        noise = random.uniform(-1, 1) * self.noise_level * voltage  # noqa: S311 - simulated noise
        return voltage + noise

    def simulate_current(self, channel: int) -> float:
        """Simulate the current measurement."""
        current = channel * 0.1
        noise = random.uniform(-1, 1) * self.noise_level * current  # noqa: S311 - simulated noise
        return current + noise
