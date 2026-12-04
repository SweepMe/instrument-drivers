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
# * Instrument: TDK-Lambda Genesys

from __future__ import annotations

from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

SWEEP_MODES = ["Voltage in V", "Current in A", "Manual control"]
MANUAL_CONTROL = "Manual control"
# address of the power supply on the RS-485 bus; 6 is the default address
ADDRESSES = ["6"] + [str(address) for address in range(1, 31)]


class Device(EmptyDevice):
    """Driver for the TDK-Lambda Genesys power supplies; 'Manual control' only measures."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "Genesys"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]  # can be both RS-232 or RS-485. It depends on the used adapter.
        self.port_properties = {
            "timeout": 1,
            "EOL": "\r",
            "baudrate": 9600,  # factory default
        }

        self.sweepmode: str = "Voltage in V"
        self.protection: Any = 0.1
        self.channel: str = "6"
        self.port_str: str = ""
        self.device_name: str = ""
        self.v: float = float("nan")
        self.i: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "RouteOut": ["Rear"],
            "Channel": ADDRESSES,
            "Compliance": 0.1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode, compliance and the bus address."""
        self.sweepmode = str(parameters.get("SweepMode", "Voltage in V"))
        self.protection = parameters.get("Compliance", 0.1)
        self.channel = str(parameters.get("Channel", "6"))
        self.port_str = str(parameters.get("Port", ""))
        self.device_name = str(parameters.get("Device", ""))

    def initialize(self) -> None:
        """Check the address, read identification and serial number and set the remote mode."""
        if self.channel not in ADDRESSES:
            msg = f"Channel '{self.channel}' is not supported. Use an address from 1 to 30."
            raise ValueError(msg)

        self.get_identification()
        self.get_serial_number()

        # alternative to REM: LLO (local lockout)
        self.set_remote_mode("LOC" if self.sweepmode == MANUAL_CONTROL else "REM")

    def configure(self) -> None:
        """Set the compliance as limit and the sweep value to 0; nothing is set in manual control."""
        if self.sweepmode.startswith("Voltage"):
            self.set_current(float(self.protection))
            self.set_voltage(0.0)

        elif self.sweepmode.startswith("Current"):
            self.set_voltage(float(self.protection))
            self.set_current(0.0)

    def poweron(self) -> None:
        """Switch the output on, except in manual control."""
        if self.sweepmode != MANUAL_CONTROL:
            self.set_output_on()

    def poweroff(self) -> None:
        """Switch the output off, except in manual control."""
        if self.sweepmode != MANUAL_CONTROL:
            self.set_output_off()

    def apply(self) -> None:
        """Set the sweep value."""
        if self.sweepmode.startswith("Voltage"):
            self.set_voltage(float(self.value))

        elif self.sweepmode.startswith("Current"):
            self.set_current(float(self.value))

    def adapt(self) -> None:
        """Switch the output on again if it is off, e.g. after an interlock was removed."""
        if self.sweepmode != MANUAL_CONTROL and self.get_output() == "OFF":
            self.set_output_on()

    def measure(self) -> None:
        """Read voltage and current; get_status would return both with one query."""
        self.v = self.get_measured_voltage()
        self.i = self.get_measured_current()

    def call(self) -> list[float]:
        """Return voltage and current."""
        return [self.v, self.i]

    # --- Internal helpers ---

    def _change_address(self) -> None:
        """Select the power supply by its address if another address was used last on this port."""
        key = self.device_name + self.port_str + "Address"
        if self.device_communication.get(key) != self.channel:
            self.port.write(f"ADR {int(self.channel)}")
            self.port.read()  # confirmation
            self.device_communication[key] = self.channel

    def _query(self, cmd: str) -> str:
        """Select the address, send a query and return the answer."""
        self._change_address()
        self.port.write(cmd)
        return self.port.read()

    def _write_and_confirm(self, cmd: str) -> None:
        """Select the address, send a command and read the confirmation."""
        self._change_address()
        self.port.write(cmd)
        self.port.read()

    # --- Commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification."""
        return self._query("*IDN?")

    @command(returns=("serial_number",), reads="state")
    def get_serial_number(self) -> str:
        """Return the serial number."""
        return self._query("*SN?")

    @command(returns=("remote_mode",), reads="state")
    def get_remote_mode(self) -> str:
        """Return the remote mode: LOC, REM or LLO."""
        return self._query("RMT?")

    @command
    def set_remote_mode(self, remote_mode: str) -> None:
        """Set the remote mode: 'LOC' (0) local, 'REM' (1) remote, 'LLO' (2) local lockout (latched remote)."""
        self._write_and_confirm(f"RMT {remote_mode}")

    @command(
        returns=("measured_voltage", "programmed_voltage", "measured_current", "programmed_current"),
        reads="measurement",
    )
    def get_status(self) -> tuple[float, float, float, float]:
        """Return measured and programmed voltage in V and measured and programmed current in A.

        The answer also holds the status register (SR) and the fault register (FR), which are not returned.
        """
        answer = self._query("STT?")
        # MV(<measured voltage>),PV(<programmed voltage>),MC(<measured current>),PC(<programmed current>),SR(..),FR(..)
        measured_voltage, programmed_voltage, measured_current, programmed_current, _sr, _fr = answer.split(",")
        return (
            float(measured_voltage[3:-1]),
            float(programmed_voltage[3:-1]),
            float(measured_current[3:-1]),
            float(programmed_current[3:-1]),
        )

    @command
    def set_voltage(self, voltage: float) -> None:
        """Set the voltage in V; when sourcing current, this is the voltage limit."""
        self._write_and_confirm(f"PV {float(voltage):1.4f}")

    @command(returns=("voltage",), reads="measurement")
    def get_measured_voltage(self) -> float:
        """Return the measured voltage in V."""
        return float(self._query("MV?"))

    @command
    def set_current(self, current: float) -> None:
        """Set the current in A; when sourcing voltage, this is the current limit."""
        self._write_and_confirm(f"PC {float(current):1.4f}")

    @command(returns=("current",), reads="measurement")
    def get_measured_current(self) -> float:
        """Return the measured current in A."""
        return float(self._query("MC?"))

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output on or off."""
        self._write_and_confirm(f"OUT {'ON' if output else 'OFF'}")

    @command(returns=("output",), reads="state")
    def get_output(self) -> str:
        """Return the output state, 'ON' or 'OFF'."""
        return self._query("OUT?")

    @command(kind="run")
    def set_output_on(self) -> None:
        """Switch the output on."""
        self._write_and_confirm("OUT ON")

    @command(kind="run")
    def set_output_off(self) -> None:
        """Switch the output off."""
        self._write_and_confirm("OUT OFF")
