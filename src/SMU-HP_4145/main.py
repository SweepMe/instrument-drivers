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
# * Instrument: HP 4145

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Channel = Annotated[int, Selector(), Range(1, 4)]
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Speed = Literal["Fast", "Medium", "Slow"]
SourceFunction = Literal["DV", "DI"]

# Sweep mode -> source command
SOURCES: dict[str, SourceFunction] = {"Voltage in V": "DV", "Current in A": "DI"}

# Speed -> integration time of the IT command: 1 short (0.1 PLC), 2 medium (1 PLC), 3 long (10 PLC)
INTEGRATION_TIMES: dict[Speed, int] = {"Fast": 1, "Medium": 2, "Slow": 3}

# A reading above this value is the overflow sentinel of the instrument
OVERFLOW_VALUE = 1e37


class Device(EmptyDevice):
    """Driver for the HP 4145 semiconductor parameter analyzer."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "HP 4145"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "delay": 0.1,
            "timeout": 5.0,
        }

        # GUI parameters, as given
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.route_out: str = "Rear"
        self.sweep_mode: str = "Voltage in V"
        self.protection: Any = 1
        self.speed: str = "Fast"
        self.channel: str = "1"

        # Values that configure() converts from the GUI parameters
        self.source: SourceFunction = "DV"
        self.compliance: float = 1.0
        self.range: int = 0  # source range: auto

        self.v: float = float("nan")
        self.i: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": list(SOURCES),
            "Channel": ["CH1", "CH2", "CH3", "CH4"],
            "RouteOut": ["Rear"],
            "Speed": list(INTEGRATION_TIMES),
            "Compliance": 1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI; they are converted and checked in configure()."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.route_out = parameters.get("RouteOut", "Rear")
        self.sweep_mode = parameters.get("SweepMode", "Voltage in V")
        self.protection = parameters.get("Compliance", 1)
        self.speed = parameters.get("Speed", "Fast")
        self.channel = str(parameters.get("Channel") or "CH1")[-1]
        self.shortname = f"HP 4145 CH{self.channel}"

    def initialize(self) -> None:
        """Identify the instrument and set user mode, once per port."""
        unique_port_string = "HP4145_" + self.port_string

        # Only the first driver instance on this port sends the initialization
        if unique_port_string not in self.device_communication:
            self.get_identification()
            self.set_user_mode()
            self.clear_buffer()
            self.set_data_ready_service()

            self.device_communication[unique_port_string] = True

    def configure(self) -> None:
        """Convert and check the GUI values, then set the integration time."""
        if self.sweep_mode not in SOURCES:
            msg = f"SweepMode '{self.sweep_mode}' is not supported. Choose one of {', '.join(SOURCES)}."
            raise ValueError(msg)
        self.source = SOURCES[self.sweep_mode]

        if self.speed not in INTEGRATION_TIMES:
            msg = f"Speed '{self.speed}' is not supported. Choose one of {', '.join(INTEGRATION_TIMES)}."
            raise ValueError(msg)

        self.compliance = float(self.protection)
        self.range = 0

        # Source ranges of DV: 0 auto, 1 20 V, 2 and 3 200 V; of DI: 0 auto, 3 100 nA, 4 1 uA ... 9 100 mA
        self.set_speed(self.speed)

    def poweroff(self) -> None:
        """Switch the channel off."""
        self.switch_off(int(self.channel), self.source)

    def apply(self) -> None:
        """Source the sweep value."""
        if self.source == "DV":
            self.set_voltage(int(self.channel), self.range, float(self.value), self.compliance)
        else:
            self.set_current(int(self.channel), self.range, float(self.value), self.compliance)

    def call(self) -> list[float]:
        """Measure current and voltage; TI triggers the measurement, TV then reads fast."""
        self.i = self.get_current(int(self.channel))
        self.v = self.get_voltage(int(self.channel))
        return [self.v, self.i]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def set_user_mode(self) -> None:
        """Switch to user mode (US)."""
        self.port.write("US")

    @command
    def clear_buffer(self) -> None:
        """Clear the reading buffer (BC)."""
        self.port.write("BC")

    @command
    def set_data_ready_service(self) -> None:
        """Enable the data ready service request (DR1)."""
        self.port.write("DR1")

    @command
    def set_speed(self, speed: Speed) -> None:
        """Set the integration time: Fast (0.1 PLC), Medium (1 PLC) or Slow (10 PLC)."""
        self.port.write(f"IT{INTEGRATION_TIMES[speed]}")

    @command
    def switch_off(self, channel: Channel, source_function: SourceFunction) -> None:
        """Switch the channel off: the source command without arguments."""
        self.port.write(f"{source_function}{channel}")

    @command
    def set_voltage(self, channel: Channel, voltage_range: int, voltage: Volts, current_compliance: Amperes) -> None:
        """Source a voltage with the source range index (0 auto, 1 20 V, 2 200 V) and the current compliance."""
        self.port.write(f"DV{channel}, {voltage_range}, {voltage:1.4E}, {current_compliance}")

    @command
    def set_current(self, channel: Channel, current_range: int, current: Amperes, voltage_compliance: Volts) -> None:
        """Source a current with the source range index (0 auto, 3 100 nA ... 9 100 mA) and the voltage compliance."""
        self.port.write(f"DI{channel}, {current_range}, {current:1.4E}, {voltage_compliance}")

    @command(returns=("current",))
    def get_current(self, channel: Channel) -> Amperes:
        """Measure the current; NaN on overflow.

        A reading is "X Y Z +N.NNNNE+NN": status (N normal), channel (A to F), quantity (V or I), value.
        """
        answer = self.port.query(f"TI{channel}")
        current = float(answer[3:])
        return float("nan") if current > OVERFLOW_VALUE else current

    @command(returns=("voltage",))
    def get_voltage(self, channel: Channel) -> Volts:
        """Measure the voltage; NaN on overflow."""
        answer = self.port.query(f"TV{channel}")
        voltage = float(answer[3:])
        return float("nan") if voltage > OVERFLOW_VALUE else voltage
