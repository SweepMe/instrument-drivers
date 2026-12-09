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
# * Module: SMU
# * Instrument: HP 4142B

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Channel = Annotated[int, Selector(), Range(1, 6)]
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]

# GUI label -> current range index of DI: 0 auto, else the lowest range of a limited auto range
CURRENT_RANGES: dict[str, int] = {
    "Auto": 0,
    "1 pA limited auto": 8,
    "10 pA limited auto": 9,
    "100 pA limited auto": 10,
    "1 nA limited auto": 11,
    "10 nA limited auto": 12,
    "100 nA limited auto": 13,
    "1 μA limited auto": 14,
    "10 μA limited auto": 15,
    "100 μA limited auto": 16,
    "1 mA limited auto": 17,
    "10 mA limited auto": 18,
    "100 mA limited auto": 19,
    "1 A limited auto": 20,
}

SWEEP_MODES = ["Voltage in V", "Current in A"]


class Device(EmptyDevice):
    """Driver for the HP 4142B modular DC source/monitor."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "HP4142B"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "timeout": 5,
        }

        self.current_ranges = CURRENT_RANGES

        # GUI parameters, as given
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.route_out: str = "Rear"
        self.source: str = "Voltage in V"
        self.range_label: str = "Auto"
        self.protection: Any = 100e-6
        self.average_text: Any = 1
        self.channel: str = "1"

        # Values that configure() converts from the GUI parameters
        self.irange: int = 0
        self.vrange: int = 0  # voltage auto range
        self.compliance: float = 100e-6
        self.average: int = 1

        self.v: float = float("nan")
        self.i: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "Channel": ["CH1", "CH2", "CH3", "CH4", "CH5", "CH6"],
            "RouteOut": ["Rear"],
            "Range": list(CURRENT_RANGES),
            "Compliance": 100e-6,
            "Average": 1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI; they are converted and checked in configure()."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.route_out = parameters.get("RouteOut", "Rear")
        self.source = parameters.get("SweepMode", "Voltage in V")
        self.range_label = parameters.get("Range", "Auto")
        self.protection = parameters.get("Compliance", 100e-6)
        self.average_text = parameters.get("Average", 1)
        self.channel = str(parameters.get("Channel") or "CH1")[-1]
        self.shortname = f"HP4142B CH{self.channel}"

    def initialize(self) -> None:
        """Identify and reset the instrument, once per port."""
        unique_port_string = "HP4142B_" + self.port_string

        # Only the first driver instance on this port sends the initialization
        if unique_port_string not in self.device_communication:
            self.get_identification()
            self.reset()
            self.clear_buffer()
            self.set_output_format(2)

            self.device_communication[unique_port_string] = True

    def configure(self) -> None:
        """Convert and check the GUI values, switch the channel on, set the source to 0 and the averaging."""
        if self.source not in SWEEP_MODES:
            msg = f"SweepMode '{self.source}' is not supported. Choose one of {', '.join(SWEEP_MODES)}."
            raise ValueError(msg)
        if self.range_label not in CURRENT_RANGES:
            msg = f"Range '{self.range_label}' is not supported. Choose one of {', '.join(CURRENT_RANGES)}."
            raise ValueError(msg)
        self.irange = CURRENT_RANGES[self.range_label]
        self.vrange = 0
        self.compliance = float(self.protection)
        self.average = int(self.average_text)

        # CN resets parameters, so it comes first; sent later (e.g. in poweron) it would undo the configuration
        self.enable_channel(int(self.channel))

        # Different syntax of DV and DI than the B1500
        if self.source == "Voltage in V":
            self.set_voltage(int(self.channel), self.vrange, 0.0, self.compliance)
        else:
            self.set_current(int(self.channel), self.irange, 0.0, self.compliance)

        # Measure ranges (RI, RV) stay at their default, auto range
        self.set_average(self.average)

    def unconfigure(self) -> None:
        """Set the channel to zero output."""
        self.set_zero_output(int(self.channel))

    def poweroff(self) -> None:
        """Switch the channel off."""
        self.disable_channel(int(self.channel))

    def apply(self) -> None:
        """Source the sweep value."""
        if self.source == "Voltage in V":
            self.set_voltage(int(self.channel), self.vrange, float(self.value))
        else:
            self.set_current(int(self.channel), self.irange, float(self.value))

    # check_driver: ignore DC014 - both measurements are requested before both answers are read, as tested
    def measure(self) -> None:
        """Request the current and the voltage measurement; call() reads both answers."""
        self.port.write(f"TI{self.channel},0")
        self.port.write(f"TV{self.channel},0")

    def call(self) -> list[float]:
        """Read the answers requested in measure() and return voltage and current."""
        # The output format FMT 2 sends the values without the status characters
        self.i = float(self.port.read())
        self.v = float(self.port.read())
        return [self.v, self.i]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset to the initial settings (*RST)."""
        self.port.write("*RST")

    @command
    def clear_buffer(self) -> None:
        """Clear the output buffer (BC)."""
        self.port.write("BC")

    @command
    def set_output_format(self, output_format: int) -> None:
        """Set the output data format (FMT)."""
        self.port.write(f"FMT {output_format}")

    @command
    def enable_channel(self, channel: Channel) -> None:
        """Switch the channel on (CN); this resets parameters of the channel."""
        self.port.write(f"CN {channel}")

    @command
    def set_zero_output(self, channel: Channel) -> None:
        """Set the channel to zero output (IN)."""
        self.port.write(f"IN{channel}")

    @command
    def disable_channel(self, channel: Channel) -> None:
        """Switch the channel off (CL)."""
        self.port.write(f"CL {channel}")

    @command
    def set_average(self, average: int) -> None:
        """Set the number of samples averaged per measurement (AV)."""
        self.port.write(f"AV {average}")

    @command
    def set_voltage(
        self,
        channel: Channel,
        voltage_range: int,
        voltage: Volts,
        current_compliance: Amperes | None = None,
    ) -> None:
        """Source a voltage with the voltage range index (0 auto); with a current compliance, polarity auto."""
        if current_compliance is None:
            self.port.write(f"DV {channel},{voltage_range},{voltage:.4E}")
        else:
            self.port.write(f"DV {channel},{voltage_range},{voltage:.4E},{current_compliance}, 0")

    @command
    def set_current(
        self,
        channel: Channel,
        current_range: int,
        current: Amperes,
        voltage_compliance: Volts | None = None,
    ) -> None:
        """Source a current with the current range index (0 auto, 8 1 pA ... 20 1 A); with a voltage compliance."""
        if voltage_compliance is None:
            self.port.write(f"DI {channel},{current_range},{current:.4E}")
        else:
            self.port.write(f"DI {channel},{current_range},{current:.4E},{voltage_compliance}, 0")

    @command(returns=("current",))
    def get_current(self, channel: Channel) -> Amperes:
        """Measure the current (output format FMT 2: the value only)."""
        return float(self.port.query(f"TI{channel},0"))

    @command(returns=("voltage",))
    def get_voltage(self, channel: Channel) -> Volts:
        """Measure the voltage (output format FMT 2: the value only)."""
        return float(self.port.query(f"TV{channel},0"))
