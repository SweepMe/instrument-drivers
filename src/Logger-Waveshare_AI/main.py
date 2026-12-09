# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Waveshare AI

"""SweepMe! driver for the Waveshare Modbus RTU analog input modules."""

from __future__ import annotations

from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

MODES: list[str] = ["Current in A", "Voltage in V"]

# Current in A per measured voltage in V of the current mode: 20 A at 5 V
CURRENT_PER_VOLTAGE = 20 / 5

READ_INPUT_REGISTERS = 0x04
"""Modbus function code to read input registers (FC04)."""

RESPONSE_HEAD_LENGTH = 5
"""Bytes that every answer has: address, function code, byte count (or exception code), then 2 data or CRC bytes."""

RESPONSE_LENGTH = 7
"""Bytes of the answer to reading one register: address, function code, byte count, 2 data bytes, 2 CRC bytes."""

MODBUS_ATTEMPTS = 3
"""Number of times a request is sent when the module's answer does not arrive in time."""

EXCEPTION_FLAG = 0x80
"""Set in the function code of an exception answer, whose third byte is the exception code."""


def calculate_crc16(data: bytes) -> bytes:
    """Return the Modbus RTU CRC16 of data, low byte first."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return bytes([crc & 0xFF, (crc >> 8) & 0xFF])


def parse_channels(channels: str) -> list[int]:
    """Return the channel numbers of a comma-separated string such as '1,2,3,4'."""
    return [int(channel.strip()) for channel in str(channels).split(",")]


class Device(EmptyDevice):
    """Driver for the Waveshare Modbus RTU analog input modules."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "AI"  # short name will be shown in the sequencer

        # SweepMe! parameters
        self.variables = ["Voltage"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        # Communication Parameters
        self.port_manager = True
        self.port_types = ["COM"]

        # Modbus RTU configuration
        self.port_properties = {
            "timeout": 1,
            "baudrate": 38400,
            "stopbits": 1,
            "parity": "N",
            "bytesize": 8,
        }

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.modbus_address: int = 1
        self.mode: str = "Voltage in V"
        self.channels: list[int] = [1, 2, 3, 4]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Modbus address": 1,
            "Channel": "1,2,3,4",
            "Mode": MODES,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters

        # One variable per channel; invalid channels give no variables here and are refused in configure
        try:
            channels = parse_channels(parameters.get("Channel", "1,2,3,4"))
        except ValueError:
            channels = []
        mode = parameters.get("Mode", "Voltage in V")

        self.variables = [f"Ch {channel}" for channel in channels]
        self.units = ["V" if mode == "Voltage in V" else "A"] * len(channels)
        self.plottype = [True] * len(channels)
        self.savetype = [True] * len(channels)

    def configure(self) -> None:
        """Check the Modbus address, the channels and the mode."""
        parameters = self.gui_parameters

        address = parameters.get("Modbus address", 1)
        try:
            self.modbus_address = int(address)
        except (TypeError, ValueError):
            msg = f"Modbus address must be a whole number from 1 to 247, not '{address}'."
            raise ValueError(msg) from None
        if not 1 <= self.modbus_address <= 247:  # noqa: PLR2004 - Modbus slave addresses
            msg = f"Modbus address must be from 1 to 247, not {self.modbus_address}."
            raise ValueError(msg)

        channels = parameters.get("Channel", "1,2,3,4")
        try:
            self.channels = parse_channels(channels)
        except ValueError:
            msg = f"Channel must be a comma-separated list of channel numbers such as '1,2,3,4', not '{channels}'."
            raise ValueError(msg) from None
        if any(channel < 1 for channel in self.channels):
            msg = f"Channel numbers start at 1, not {self.channels}."
            raise ValueError(msg)

        self.mode = parameters.get("Mode", "Voltage in V")
        if self.mode not in MODES:
            msg = f"Mode '{self.mode}' is not supported. Choose one of {MODES}."
            raise ValueError(msg)

    def call(self) -> list[float]:
        """Return the voltage, or the current of the current mode, of each channel."""
        results = []
        for channel in self.channels:
            voltage = self.get_voltage(channel)
            results.append(voltage * CURRENT_PER_VOLTAGE if self.mode == "Current in A" else voltage)
        return results

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("voltage",))
    def get_voltage(self, channel: int) -> float:
        """Return the voltage of a channel in V, measured with 1 mV resolution; channel 1 is register 0."""
        request = bytes([self.modbus_address, READ_INPUT_REGISTERS])
        request += (channel - 1).to_bytes(2, byteorder="big")
        request += (1).to_bytes(2, byteorder="big")  # number of registers
        request += calculate_crc16(request)
        response = self._transact(request, channel)
        if calculate_crc16(response[:5]) != response[5:7]:
            debug(f"Waveshare AI: CRC mismatch in the answer {response.hex(' ')}.")

        return int.from_bytes(response[3:5], byteorder="big") / 1000  # mV to V

    # --- helpers ---

    def _transact(self, request: bytes, channel: int) -> bytes:
        """Send a read request and return the 7-byte answer; send it again if the answer does not arrive in time."""
        for attempt in range(1, MODBUS_ATTEMPTS + 1):
            self.port.clear()
            self.port.write_raw(request)
            try:
                # [address][0x04][byte count][high byte][low byte][CRC low][CRC high]
                # An exception answer has only the 5 bytes of the head
                response = self.port.read_bytes(RESPONSE_HEAD_LENGTH)
                if response[1] & EXCEPTION_FLAG:
                    msg = f"Modbus exception code {response[2]} in the answer to reading channel {channel}."
                    raise ValueError(msg)
                return response + self.port.read_bytes(RESPONSE_LENGTH - RESPONSE_HEAD_LENGTH)
            except TimeoutError:
                if attempt == MODBUS_ATTEMPTS:
                    raise
                debug(f"Waveshare AI: no complete answer for channel {channel}, sending the request again.")
        msg = "unreachable"  # the loop returns or raises
        raise AssertionError(msg)
