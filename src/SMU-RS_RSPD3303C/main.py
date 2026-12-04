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
# * Module: SMU
# * Instrument: RS RSPD3303C

from __future__ import annotations

import time
from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

SWEEP_MODES = ["Voltage in V", "Current in A"]
CHANNELS = {
    "CH1": 1,
    "CH2": 2,
}
OUTPUT_MODES = {
    "Independent": 0,
    "Series": 1,
    "Parallel": 2,
}
WAIT_TIME_S = 0.02

# Commands of the power supply: *IDN?, *SAV, *RCL, INSTrument {CH1|CH2}, INSTrument?, MEASure:CURRent?,
# MEAsure:VOLTage?, [SOURce:]CURRent <current>, [SOURce:]CURRent?, [SOURce:]VOLTage <volt>, [SOURce:]VOLTage?,
# OUTPut, OUTPut:TRACk, SYSTem:ERRor?, SYSTem:VERSion?, SYSTem:STATus?


class Device(EmptyDevice):
    """Driver for the RS PRO RSPD3303C two channel power supply."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "RSPD3303C"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["USB"]

        self._is_output_on = False
        # voltage and current cannot be set or read as long as the channel is unknown
        self._current_channel: int | None = None

        self.channels = CHANNELS
        self.output_modes = OUTPUT_MODES

        self.write_wait_time = WAIT_TIME_S
        self.read_wait_time = WAIT_TIME_S

        self.port_string: str = ""
        self.sweepmode: str = "Voltage in V"
        self.protection: Any = 1e-3
        self.channel_name: str = "CH1"

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "Channel": list(CHANNELS),
            "RouteOut": ["Front"],
            "Compliance": 1e-3,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode, compliance and channel."""
        self.port_string = str(parameters.get("Port", ""))
        self.sweepmode = str(parameters.get("SweepMode", "Voltage in V"))
        self.protection = parameters.get("Compliance", 1e-3)
        self.channel_name = str(parameters.get("Channel", "CH1"))
        self._current_channel = CHANNELS.get(self.channel_name)

    def initialize(self) -> None:
        """Check the channel, read the identification and use the independent output mode."""
        if self._current_channel is None:
            msg = f"Channel '{self.channel_name}' is not supported. Use one of {list(CHANNELS)}."
            raise ValueError(msg)

        self.get_identification()

        # other modes are currently not available in combination with the SMU module
        self.set_output_mode("Independent")

    def configure(self) -> None:
        """Set the start value 0 and the compliance as limit."""
        if self.sweepmode.startswith("Voltage"):
            self.set_voltage(0.0)
            self.set_current(float(self.protection))

        elif self.sweepmode.startswith("Current"):
            self.set_current(0.0)
            self.set_voltage(float(self.protection))

    def unconfigure(self) -> None:
        """Set the sweep value back to 0."""
        if self.sweepmode.startswith("Voltage"):
            self.set_voltage(0.0)

        elif self.sweepmode.startswith("Current"):
            self.set_current(0.0)

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output_on()

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output_off()

    def apply(self) -> None:
        """Set the sweep value."""
        if self.sweepmode.startswith("Voltage"):
            self.set_voltage(float(self.value))

        elif self.sweepmode.startswith("Current"):
            self.set_current(float(self.value))

    def call(self) -> list[float]:
        """Return the measured voltage and current."""
        voltage = self.get_voltage()
        current = self.get_current()
        return [voltage, current]

    # --- Internal helpers ---

    def _channel_number(self, action: str) -> int:
        """Return the channel number, or raise if it is not defined before an action."""
        if self._current_channel is None:
            msg = f"Channel number must be defined before {action}."
            raise ValueError(msg)
        return self._current_channel

    def _write(self, cmd: str) -> None:
        """Wait the write time and send a command."""
        time.sleep(self.write_wait_time)
        self.port.write(cmd)

    def _query(self, cmd: str) -> str:
        """Send a command, wait the read time and return the answer."""
        self._write(cmd)
        time.sleep(self.read_wait_time)
        return self.port.read()

    # --- Commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification."""
        return self._query("*IDN?")

    @command
    def save_state(self, state_name: str) -> None:
        """Save the current state under a name."""
        self._write(f"*SAV {state_name}")

    @command
    def load_state(self, state_name_to_load: str) -> None:
        """Load the state saved under a name."""
        self._write(f"*RCL {state_name_to_load}")

    @command
    def set_channel(self, active_channel: int | str = 1) -> None:
        """Select the channel: 1 or 'CH1' (default), 2 or 'CH2'."""
        channel = CHANNELS.get(active_channel, active_channel) if isinstance(active_channel, str) else active_channel
        channel = int(channel)
        if channel not in CHANNELS.values():
            msg = "Channel number can only be 1 or 2."
            raise ValueError(msg)

        self._write(f"INST CH{channel}")
        self._current_channel = channel

    @command(returns=("active_channel",), reads="state")
    def get_channel(self) -> int:
        """Return the selected channel, 1 or 2."""
        return CHANNELS[self._query("INST?")]  # the answer is "CH1" or "CH2"

    @command
    def set_voltage(self, voltage: float) -> None:
        """Set the voltage in V; when sourcing current, this is the voltage limit."""
        channel = self._channel_number("voltage can be set")
        self._write(f"CH{channel}:VOLT {float(voltage):1.3f}")

    @command(returns=("voltage",), reads="measurement")
    def get_voltage(self) -> float:
        """Return the measured voltage in V."""
        channel = self._channel_number("voltage can be queried")
        return float(self._query(f"MEAS:VOLT? CH{channel}"))

    @command
    def set_current(self, current: float) -> None:
        """Set the current in A; when sourcing voltage, this is the current limit."""
        channel = self._channel_number("current can be set")
        self._write(f"CH{channel}:CURR {float(current):1.3f}")

    @command(returns=("current",), reads="measurement")
    def get_current(self) -> float:
        """Return the measured current in A."""
        channel = self._channel_number("current can be queried")
        return float(self._query(f"MEAS:CURR? CH{channel}"))

    @command(kind="run")
    def set_output_on(self) -> None:
        """Switch the output on."""
        channel = self._channel_number("output can be switched on")
        self._write(f"OUTP CH{channel}, ON")
        self._is_output_on = True

    @command(kind="run")
    def set_output_off(self) -> None:
        """Switch the output off."""
        channel = self._channel_number("output can be switched off")
        self._write(f"OUTP CH{channel}, OFF")
        self._is_output_on = False

    @command
    def set_output_mode(self, output_mode: str | int) -> None:
        """Set the output mode: 'Independent' (0), 'Series' (1) or 'Parallel' (2)."""
        mode = OUTPUT_MODES.get(output_mode, output_mode) if isinstance(output_mode, str) else output_mode
        self._write(f"OUTP:TRACK {int(mode)}")

    @command(returns=("error",), reads="state")
    def get_error(self) -> str:
        """Return the last error code and information."""
        self._write("SYST:ERR?")
        return self.port.read()

    @command(returns=("version",), reads="state")
    def get_version(self) -> str:
        """Return the system version."""
        return self._query("SYST:VERS?")

    @command(returns=("status",), reads="state")
    def get_status(self) -> str:
        """Return the status as hexadecimal value.

        Bit 0: CH1 CV (0) or CC (1) mode; bit 1: CH2 CV (0) or CC (1) mode; bits 2 and 3: 01 independent, 10 parallel,
        11 series mode; bit 4: CH1 off (0) or on (1); bit 5: CH2 off (0) or on (1).
        """
        return self._query("SYST:STAT?")
