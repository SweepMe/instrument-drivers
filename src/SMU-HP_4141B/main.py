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
# * Instrument: HP 4141B

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Channel = Annotated[int, Selector(), Range(1, 4)]
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Speed = Literal["Fast", "Medium", "Slow"]

# GUI label -> current range index of DI: 0 auto, else the lowest range of a limited auto range
CURRENT_RANGES: dict[str, int] = {
    "Auto": 0,
    "1 nA limited auto": 1,
    "10 nA limited auto": 2,
    "100 nA limited auto": 3,
    "1 μA limited auto": 4,
    "10 μA limited auto": 5,
    "100 μA limited auto": 6,
    "1 mA limited auto": 7,
    "10 mA limited auto": 8,
    "100 mA limited auto": 9,
}

SWEEP_MODES = ["Voltage in V", "Current in A"]

# Speed -> IT: 1 short (4 samples, 4 per PLC), 2 medium (16 samples, 16 per PLC), 3 long (256 samples, 16 per PLC)
INTEGRATION_TIMES: dict[Speed, int] = {"Fast": 1, "Medium": 2, "Slow": 3}


class Device(EmptyDevice):
    """Driver for the HP 4141B DC source/monitor."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "HP4141B"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "timeout": 3,
        }

        self.current_ranges = CURRENT_RANGES

        # GUI parameters, as given
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.route_out: str = "Rear"
        self.source: str = "Voltage in V"
        self.range_label: str = "Auto"
        self.protection: Any = 100e-6
        self.speed: str = "Fast"
        self.average_text: Any = 1
        self.channel: str = "1"

        # Values that configure() converts from the GUI parameters
        self.irange: int = 0
        self.vrange: int = 0  # voltage auto range
        self.compliance: float = 100e-6
        self.average: int = 1  # read, but the 4141B driver does not average

        self.v: float = float("nan")
        self.i: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "Channel": ["CH1", "CH2", "CH3", "CH4"],
            "RouteOut": ["Rear"],
            "Speed": list(INTEGRATION_TIMES),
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
        self.speed = parameters.get("Speed", "Fast")
        self.average_text = parameters.get("Average", 1)
        self.channel = str(parameters.get("Channel") or "CH1")[-1]
        self.shortname = f"HP4141B CH{self.channel}"

    def initialize(self) -> None:
        """Identify and reset the instrument, once per port."""
        unique_port_string = "HP4141B_" + self.port_string

        # Only the first driver instance on this port sends the initialization
        if unique_port_string not in self.device_communication:
            self.get_identification()
            self.reset()
            self.clear_buffer()
            self.set_output_format(2)

            self.device_communication[unique_port_string] = True

    def configure(self) -> None:
        """Convert and check the GUI values, then switch the channel on and set the integration time."""
        if self.source not in SWEEP_MODES:
            msg = f"SweepMode '{self.source}' is not supported. Choose one of {', '.join(SWEEP_MODES)}."
            raise ValueError(msg)
        if self.range_label not in CURRENT_RANGES:
            msg = f"Range '{self.range_label}' is not supported. Choose one of {', '.join(CURRENT_RANGES)}."
            raise ValueError(msg)
        if self.speed not in INTEGRATION_TIMES:
            msg = f"Speed '{self.speed}' is not supported. Choose one of {', '.join(INTEGRATION_TIMES)}."
            raise ValueError(msg)
        self.irange = CURRENT_RANGES[self.range_label]
        self.vrange = 0
        self.compliance = float(self.protection)
        self.average = int(self.average_text)

        # CN resets parameters, so it comes first; sent later (e.g. in poweron) it would undo the configuration
        self.enable_channel(int(self.channel))
        self.set_speed(self.speed)

    def unconfigure(self) -> None:
        """Set the channel to zero output."""
        self.set_zero_output(int(self.channel))

    def poweroff(self) -> None:
        """Switch all channels off.

        CL with a channel number does not work on the 4141B, so every instance switches all channels off, also
        channels that should stay on in the next branch of the sequencer.
        """
        self.disable_all_channels()

    def apply(self) -> None:
        """Source the sweep value."""
        if self.source == "Voltage in V":
            self.set_voltage(int(self.channel), self.vrange, float(self.value), self.compliance)
        else:
            self.set_current(int(self.channel), self.irange, float(self.value), self.compliance)

    def measure(self) -> None:
        """Measure current and voltage."""
        self.i = self.get_current(int(self.channel))
        self.v = self.get_voltage(int(self.channel))

    def call(self) -> list[float]:
        """Return voltage and current."""
        return [self.v, self.i]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification (ID)."""
        return self.port.query("ID")

    @command
    def reset(self) -> None:
        """Reset to the initial settings.

        Sends "*RST?" as the driver always did, although the manual form is likely "*RST"; the answer is not read.
        """
        self.port.write("*RST?")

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

    @command(warnings="Switches all channels off, not only the one of this driver instance.")
    def disable_all_channels(self) -> None:
        """Switch all channels off (CL)."""
        self.port.write("CL")

    @command
    def set_speed(self, speed: Speed) -> None:
        """Set the integration time: Fast, Medium or Slow."""
        self.port.write(f"IT {INTEGRATION_TIMES[speed]}")

    @command
    def set_voltage(self, channel: Channel, voltage_range: int, voltage: Volts, current_compliance: Amperes) -> None:
        """Source a voltage with the voltage range index (0 auto) and the current compliance."""
        self.port.write(f"DV {channel},{voltage_range},{voltage:.4E},{current_compliance}")

    @command
    def set_current(self, channel: Channel, current_range: int, current: Amperes, voltage_compliance: Volts) -> None:
        """Source a current with the current range index (0 auto, 1 1 nA ... 9 100 mA) and the voltage compliance."""
        self.port.write(f"DI {channel},{current_range},{current:.4E},{voltage_compliance}")

    @command(returns=("current",))
    def get_current(self, channel: Channel) -> Amperes:
        """Measure the current; the answer starts with three status characters (NAI, XAI, ...)."""
        answer = self.port.query(f"TI {channel}")
        return float(answer[3:])

    @command(returns=("voltage",))
    def get_voltage(self, channel: Channel) -> Volts:
        """Measure the voltage; the answer starts with three status characters (NAV, XAV, ...)."""
        answer = self.port.query(f"TV {channel}")
        return float(answer[3:])
