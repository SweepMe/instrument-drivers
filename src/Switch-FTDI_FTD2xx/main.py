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
# * Instrument: FTDI FT2xx boards (D2XX driver)

"""SweepMe! Switch driver that sends byte strings to FTDI boards such as the FT245R through the FTDI D2XX driver."""

from __future__ import annotations

import binascii
from typing import Annotated, Any

import ftd2xx as ftd
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Milliseconds = Annotated[int, Unit("ms")]
BaudRate = Annotated[int, Unit("Bd")]
Byte = Annotated[int, Range(0, 0xFF)]
NumberOfBytes = Annotated[int, Range(0, None)]

ENCODINGS: list[str] = ["HEX", "ASCII"]
"""Encodings of the commands: HEX commands are hex digits (spaces allowed), ASCII commands are sent as UTF-8."""

# GUI label -> mode argument of FT_SetBitMode
BIT_MODES: dict[str, int] = {
    "Reset": 0x00,
    "Asynchronous Bit Bang": 0x01,
    "MPSSE": 0x02,
    "Sync Bit Bang": 0x04,
    "MCU Host Bus Emulation Mode": 0x08,
    "Fast Opto-Isolated Serial Mode": 0x10,
    "CBUS Bit Bang Mode": 0x20,
    "Single Channel Synchronous 245 FIFO Mode": 0x40,
}

BIT_MASK = 0xFF
"""Mask of FT_SetBitMode: all eight pins are outputs."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def to_int(number: Any, key: str) -> int:  # noqa: ANN401 - a GUI value of any type
    """Convert a GUI value to int, or raise a ValueError naming the parameter."""
    try:
        return int(number)
    except (TypeError, ValueError) as e:
        msg = f"{key} must be a whole number, not '{number}'."
        raise ValueError(msg) from e


class Device(EmptyDevice):
    """Driver for FTDI FT2xx boards, sending byte strings through the FTDI D2XX driver."""

    def __init__(self) -> None:
        """Define the returned variable and the default settings."""
        super().__init__()

        self.shortname = "FTD2xx"
        self.variables = ["Response"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]
        self.port_manager = False

        self.gui_parameters: dict[str, Any] = {}
        self.port_str: str = ""
        self.driver_name: str = "FTD2xx"
        self.instance_key: str = ""
        self.device: Any = None

        # FTDI parameters
        self.encoding: str = ""
        self.start_command: str = ""
        self.end_command: str = ""
        self.readout_length: int = 0
        self.timeout_ms: int = 5000  # Read and write timeout in ms
        self.baud_rate: int = 0
        self.bit_mode: int = 0x00

        self.verbose = False  # Set to True to write the sent and received strings to the debug log

    # check_driver: ignore DC004 - a hook of the Switch module
    @staticmethod
    def find_ports() -> list[str]:
        """Return the serial numbers of the connected FTDI devices."""
        return [dev.decode() for dev in ftd.listDevices() or []]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Encoding": list(ENCODINGS),
            "SweepMode": "Command",
            "Start command": "",
            "End command": "",
            "Readout length": 0,
            "Timeout in ms": 5000,
            "Bit mode": list(BIT_MODES),
            "Baud rate": "",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; they are converted and checked in configure()."""
        self.gui_parameters = parameters
        self.encoding = parameters.get("Encoding", "HEX")
        self.units = [self.encoding]
        self.port_str = str(self.handle_bytestring(parameters.get("Port", "")))
        self.driver_name = parameters.get("Device", "FTD2xx")

    def connect(self) -> None:
        """Open the FTDI device, or reuse it when another driver instance has opened it already."""
        # The driver name and the serial number identify the device
        self.instance_key = f"{self.driver_name}_{self.port_str}"

        if self.instance_key in self.device_communication:
            self.device = self.device_communication[self.instance_key]
        else:
            port_byte = self.port_str.encode()
            try:
                self.device = ftd.openEx(port_byte)
            except ftd.ftd2xx.DeviceError as e:
                msg = (
                    f"Cannot open the FTDI device with serial number '{self.port_str}'. "
                    f"Available devices: {self.find_ports()}"
                )
                raise ConnectionError(msg) from e

            self.device_communication[self.instance_key] = self.device

    def disconnect(self) -> None:
        """Close the FTDI device."""
        if self.device is not None:
            self.device.close()

        if self.instance_key in self.device_communication:
            self.device_communication.pop(self.instance_key)

    def configure(self) -> None:
        """Convert and check the GUI parameters, set timeouts, bit mode and baud rate, and send the start command."""
        self.convert_gui_parameters()

        self.set_timeouts(self.timeout_ms, self.timeout_ms)
        self.set_bit_mode(BIT_MASK, self.bit_mode)

        # Set the baud rate if given, otherwise the device keeps its default
        if self.baud_rate != 0:
            self.set_baud_rate(self.baud_rate)

        if self.start_command != "":
            self.send_command(self.start_command)

    def unconfigure(self) -> None:
        """Send the end command."""
        if self.end_command != "":
            self.send_command(self.end_command)

    def apply(self) -> None:
        """Send the sweep value as command."""
        self.send_command(str(self.value))

    def call(self) -> str:
        """Read the response: the given readout length, or everything in the receive queue."""
        if self.readout_length > 0:
            return self.read_response(self.readout_length)
        return self.read_response(self.get_queue_status())

    # --- Convenience functions ---

    def convert_gui_parameters(self) -> None:
        """Convert the GUI parameters and raise a ValueError naming the value for an invalid one."""
        parameters = self.gui_parameters

        if self.encoding not in ENCODINGS:
            msg = f"Encoding '{self.encoding}' is not supported. Choose one of {ENCODINGS}."
            raise ValueError(msg)

        self.start_command = str(self.handle_bytestring(parameters.get("Start command", "")))
        self.end_command = str(self.handle_bytestring(parameters.get("End command", "")))
        for key, command_string in (("Start command", self.start_command), ("End command", self.end_command)):
            try:
                self.encode_string(command_string)
            except ValueError as e:
                msg = f"{key} '{command_string}' is not a valid hex string with an even number of digits, e.g. '0F A0'."
                raise ValueError(msg) from e

        self.readout_length = to_int(parameters.get("Readout length", 0), "Readout length")
        if self.readout_length < 0:
            msg = (
                "Readout length must be 0 (read the full buffer) or a positive number of bytes, "
                f"not {self.readout_length}."
            )
            raise ValueError(msg)

        self.timeout_ms = to_int(parameters.get("Timeout in ms", 5000), "Timeout in ms")
        if self.timeout_ms < 0:
            msg = f"Timeout in ms must not be negative, not {self.timeout_ms}."
            raise ValueError(msg)

        self.bit_mode = lookup(BIT_MODES, "Bit mode", parameters.get("Bit mode", "Reset"))

        baud_rate = parameters.get("Baud rate", "")
        self.baud_rate = 0 if str(baud_rate).strip() == "" else to_int(baud_rate, "Baud rate")
        if self.baud_rate < 0:
            msg = f"Baud rate must be a positive number, or empty for the device default, not {self.baud_rate}."
            raise ValueError(msg)

    def encode_string(self, string: str) -> bytes:
        """Encode a command depending on the selected encoding."""
        if self.encoding == "HEX":
            return binascii.unhexlify(string.replace(" ", ""))
        return bytes(string, "utf-8")

    @staticmethod
    def handle_bytestring(bytestring: str | bytes) -> str | bytes:
        """Decode a bytestring to str; return the input unchanged if it is no bytes or cannot be decoded."""
        try:
            return bytestring.decode()  # type: ignore[union-attr]
        except (UnicodeDecodeError, AttributeError):
            return bytestring

    def print_verbose(self, string: str) -> None:
        """Write the string to the debug log if verbose is set to True."""
        if self.verbose:
            debug(string)

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the description and serial number of the FTDI device (FT_GetDeviceInfo)."""
        info = self.device.getDeviceInfo()
        description = self.handle_bytestring(info["description"])
        serial = self.handle_bytestring(info["serial"])
        return f"{description!s}, serial number {serial!s}"

    @command
    def set_timeouts(self, read_timeout: Milliseconds, write_timeout: Milliseconds) -> None:
        """Set the read and write timeouts."""
        self.device.setTimeouts(read_timeout, write_timeout)

    @command
    def set_bit_mode(self, mask: Byte, bit_mode: Byte) -> None:
        """Set the bit mode; each bit of the mask makes a pin an output (1) or an input (0)."""
        self.device.setBitMode(mask, bit_mode)

    @command
    def set_baud_rate(self, baud_rate: BaudRate) -> None:
        """Set the baud rate; in Asynchronous Bit Bang mode the clock is 16 times the baud rate."""
        self.device.setBaudRate(baud_rate)

    @command(kind="run")
    def send_command(self, command: str) -> None:
        """Encode the command with the selected encoding (HEX or ASCII) and send it."""
        encoded_string = self.encode_string(command)
        self.print_verbose(f"Sending: {command}, Converted: {encoded_string!r}")
        self.device.write(encoded_string)

    @command(returns=("queue_status",), reads="state")
    def get_queue_status(self) -> int:
        """Return the number of bytes in the receive queue."""
        return self.device.getQueueStatus()

    @command(returns=("response",), reads="last")
    def read_response(self, number_of_bytes: NumberOfBytes) -> str:
        """Read up to the given number of bytes and return them decoded as text."""
        answer = self.device.read(number_of_bytes)
        response = self.handle_bytestring(answer)
        self.print_verbose(f"Answer: {answer!r}, Converted: {response!r}")
        # Bytes that are no valid UTF-8 are returned as their Python representation, e.g. "b'\xff'"
        return response if isinstance(response, str) else str(response)
