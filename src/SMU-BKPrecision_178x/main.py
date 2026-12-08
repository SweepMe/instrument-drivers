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
#
# This driver makes use of code from the file "lib1785b.py" that is part of the
# package "1785B_Series" released by B&K Precision on github:
# https://github.com/BKPrecisionCorp/1785B_Series
# The package and its license can be found in the lib folder of this driver.
#
# Contribution: We like to thank GRIP Molecular Technologies, Inc/John Myers-Bangsund, Ph.D. for providing the
# initial version of this driver.
#
# SweepMe! driver
# * Module: SMU
# * Instrument: BK Precision 178x

from __future__ import annotations

import time
from typing import Annotated, Any

from pysweepme import debug
from pysweepme.commands import CommandError, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]

SWEEP_MODES = ["Voltage in V", "Current in A"]
DEFAULT_COMPLIANCE = 3

# Every frame of the binary protocol is 26 bytes long: start byte 0xAA, address, command, data, checksum.
FRAME_LENGTH = 26
START_BYTE = 0xAA
STATUS_FRAME = 0x12
STATUS_OK = 0x80
STATUS_ERRORS = {
    0x90: "Checksum error",
    0xA0: "Parameter incorrect",
    0xB0: "Unrecognized command",
    0xC0: "Invalid command",
}


class Device(EmptyDevice):
    """Driver for the BK Precision 1785B to 1788B power supplies: sets voltage or current and measures both."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "BK-Precision 178x"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 38400,
            "EOL": "",
            "raw_write": True,
            "timeout": 5,
        }

        self.port_identifications = [""]

        # Fixed voltage offset which may be instrument dependent, and a wait after each new sweep value
        self.voltage_correction: float = 0.0
        self.settle_time_s: float = 0.0

        # GUI values as entered; configure converts them
        self.source: str = SWEEP_MODES[0]
        self.compliance_text: Any = DEFAULT_COMPLIANCE

        self.compliance: float = float(DEFAULT_COMPLIANCE)
        self.readings: dict[str, float | int | str] = {}

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": list(SWEEP_MODES),
            "Compliance": DEFAULT_COMPLIANCE,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode and compliance; configure converts them."""
        self.source = parameters.get("SweepMode", SWEEP_MODES[0])
        self.compliance_text = parameters.get("Compliance", DEFAULT_COMPLIANCE)

    def initialize(self) -> None:
        """Switch the instrument to remote control."""
        self.set_remote_mode(True)

    def configure(self) -> None:
        """Set the source to 0 and the compliance: the current limit when sourcing voltage, and vice versa."""
        if self.source not in SWEEP_MODES:
            msg = f"Sweep mode '{self.source}' is not supported. Choose one of {', '.join(SWEEP_MODES)}."
            raise ValueError(msg)
        try:
            self.compliance = float(self.compliance_text)
        except ValueError as e:
            msg = f"Compliance '{self.compliance_text}' is not a number."
            raise ValueError(msg) from e

        if self.source == "Voltage in V":
            self.set_output_voltage(0)
            self.set_output_current(self.compliance)
        else:
            self.set_output_voltage(self.compliance)
            self.set_output_current(0)

        # Set the voltage to zero initially. When sourcing current, this also overwrites the voltage limit set above.
        self.set_output_voltage(0)

    def unconfigure(self) -> None:
        """Leave the voltage at 0 when done with the measurement."""
        self.set_output_voltage(0)

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output_state(True)

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output_state(False)

    def apply(self) -> None:
        """Set the sweep value as voltage or current."""
        value = float(self.value)
        if self.source == "Voltage in V":
            self.set_output_voltage(value + self.voltage_correction)
        else:
            self.set_output_current(value)

    def reach(self) -> None:
        """Wait the settle time after a new sweep value."""
        time.sleep(self.settle_time_s)

    def measure(self) -> None:
        """Read the measured voltage and current together with the status of the instrument."""
        self.readings = self.get_readings()

    def call(self) -> list[Any]:
        """Return voltage and current."""
        return [self.readings["V"], self.readings["I"]]

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers, ported from lib1785b.py of B&K Precision

    @staticmethod
    def _checksum(frame: list[int]) -> int:
        """Return the checksum of a frame: the sum of its first 25 bytes, modulo 256."""
        checksum = 0
        for i in range(FRAME_LENGTH - 1):
            checksum = checksum + frame[i]
        return 0xFF & checksum

    @staticmethod
    def _new_frame(command_byte: int) -> list[int]:
        """Return an empty frame for the given command byte."""
        frame = [0] * FRAME_LENGTH
        frame[2] = command_byte
        return frame

    def _send_frame(self, frame: list[int]) -> bytes | None:
        """Send a frame and read the 26 bytes of the answer.

        Returns:
            The answer if it is a data frame, or None if it is a status frame reporting success.

        Raises:
            CommandError: If the status frame reports an error.
        """
        frame[0] = START_BYTE
        frame[FRAME_LENGTH - 1] = self._checksum(frame)
        self.port.write_raw(bytes(frame))
        response = self.port.read_bytes(FRAME_LENGTH)
        if response[2] != STATUS_FRAME:
            return response

        status = response[3]
        if status in STATUS_ERRORS:
            msg = f"BK Precision 178x: {STATUS_ERRORS[status]} for command 0x{frame[2]:02X}."
            raise CommandError(msg, code=status)
        if status != STATUS_OK:
            debug(f"BK Precision 178x: unknown status 0x{status:02X} for command {bytes(frame).hex(' ')}.")
        return None

    def _query_frame(self, frame: list[int]) -> bytes:
        """Send a frame that is answered with a data frame and return that frame."""
        response = self._send_frame(frame)
        if response is None:
            msg = f"BK Precision 178x: no data returned for command 0x{frame[2]:02X}."
            raise CommandError(msg)
        return response

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def set_remote_mode(self, remote_mode: bool) -> None:
        """Switch remote control on or off."""
        frame = self._new_frame(0x20)
        frame[3] = 1 if remote_mode else 0
        self._send_frame(frame)

    @command
    def set_output_state(self, output: bool) -> None:
        """Switch the output on or off."""
        frame = self._new_frame(0x21)
        frame[3] = 1 if output else 0
        self._send_frame(frame)

    @command
    def set_max_voltage(self, max_voltage: Volts) -> None:
        """Set the maximum voltage, sent in mV."""
        value = int(max_voltage * 1000)
        frame = self._new_frame(0x22)
        frame[3] = value & 0xFF
        frame[4] = (value >> 8) & 0xFF
        frame[5] = (value >> 16) & 0xFF
        frame[6] = (value >> 24) & 0xFF
        self._send_frame(frame)

    @command
    def set_output_voltage(self, voltage: Volts) -> None:
        """Set the output voltage, sent in mV; when sourcing current it is the voltage limit."""
        value = int(voltage * 1000)
        frame = self._new_frame(0x23)
        frame[3] = value & 0xFF
        frame[4] = (value >> 8) & 0xFF
        frame[5] = (value >> 16) & 0xFF
        frame[6] = (value >> 24) & 0xFF
        self._send_frame(frame)

    @command
    def set_output_current(self, current: Amperes) -> None:
        """Set the output current, sent in mA; when sourcing voltage it is the current limit."""
        value = int(current * 1000)
        frame = self._new_frame(0x24)
        frame[3] = value & 0xFF
        frame[4] = (value >> 8) & 0xFF
        self._send_frame(frame)

    @command
    def set_comm_address(self, address: int) -> None:
        """Set the communication address of the instrument."""
        frame = self._new_frame(0x25)
        frame[3] = address & 0xFF
        self._send_frame(frame)

    @command(returns=("readings",), reads="measurement")
    def get_readings(self) -> dict[str, float | int | str]:
        """Return measured current and voltage in A and V, the status, and the set values.

        The keys are 'I', 'V', 'output', 'overheat', 'mode' (CV, CC or UNREG), 'fanSpeed', 'remoteCtl', 'C_set',
        'V_max' and 'V_set'.
        """
        response = self._query_frame(self._new_frame(0x26))
        readings: dict[str, float | int | str] = {}
        readings["I"] = (response[3] + (response[4] << 8)) / 1000
        readings["V"] = (response[5] + (response[6] << 8) + (response[7] << 16) + (response[8] << 24)) / 1000
        readings["output"] = response[9] & 0x01
        readings["overheat"] = response[9] & 0x02
        regulation = (response[9] & 0x0C) >> 2
        if regulation == 1:
            readings["mode"] = "CV"
        elif regulation == 2:  # noqa: PLR2004
            readings["mode"] = "CC"
        else:
            readings["mode"] = "UNREG"
        readings["fanSpeed"] = (response[9] >> 4) & 0x07
        readings["remoteCtl"] = (response[9] & 0x80) >> 7
        readings["C_set"] = (response[10] + (response[11] << 8)) / 1000
        readings["V_max"] = (response[12] + (response[13] << 8) + (response[14] << 16) + (response[15] << 24)) / 1000
        readings["V_set"] = (response[16] + (response[17] << 8) + (response[18] << 16) + (response[19] << 24)) / 1000
        return readings

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> dict[str, str | int]:
        """Return model, software version and serial number as the keys 'model', 'sw' and 'sn'."""
        response = self._query_frame(self._new_frame(0x31))
        return {
            "model": "".join(chr(byte) for byte in response[3:6]),
            "sw": response[8] + (response[9] << 8),
            "sn": "".join(chr(byte) for byte in response[10:19]),
        }

    @command
    def restore_factory_calibration(self) -> None:
        """Restore the factory calibration values."""
        self._send_frame(self._new_frame(0x32))

    @command
    def set_local_key(self, local_key: bool) -> None:
        """Enable or disable the Local key of the front panel."""
        frame = self._new_frame(0x37)
        frame[3] = 1 if local_key else 0
        self._send_frame(frame)
