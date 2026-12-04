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
#
# SweepMe! driver
# * Module: Logger
# * Instrument: JEVATEC JEVAmet VCU active

"""SweepMe! Logger driver for the JEVATEC JEVAmet VCU active vacuum controller."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# Measurement channel of the controller, sent as the parameter group of the read command
Channel = Annotated[int, Selector(), Range(1, 3)]
PressureUnit = Literal["mbar", "Torr", "Pa", "Micron", "psi"]

# Pressure units the controller accepts, sent as written; the first one is the GUI default
SUPPORTED_UNITS: list[str] = ["mbar", "Torr", "Pa", "Micron", "psi"]

# Control characters of the protocol (manual section 8.2.2)
READ_BIT = "\x0f"
WRITE_BIT = "\x0e"
ACK = "\x06"

# Highest RS485 address
MAX_RS485_ADDRESS = 126

# A checksum below this value would be a control character and is shifted up by it (manual section 8.2.2.4)
CHECKSUM_CONTROL_CHARACTER_LIMIT = 32


class Device(EmptyDevice):
    """Driver to read out the JEVATEC JEVAmet VCU active vacuum controller."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "VCU active"  # short name will be shown in the sequencer

        # SweepMe! parameters
        self.variables = ["Pressure"]
        self.units = ["mbar"]
        self.plottype = [True]
        self.savetype = [True]

        # Communication Parameters
        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 38400,
            "EOL": "\x04",
            "timeout": 2,
        }
        self.use_rs485: bool = False
        self.address: str = "-1"  # handle as string to enable parameter syntax in GUI parameters

        self.last_error: str = ""
        """Save the last error message to display it in the GUI only if it changes."""

        # Measurement parameters, as set in the GUI
        self.channel: Any = 1
        self.unit: str = "mbar"

        # Measurement parameters, converted in configure()
        self.channel_number: int = 1

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields with their defaults; the RS485 address is shown only for RS485."""
        communication = parameters.get("Communication", "RS232")

        new_parameters: dict[str, Any] = {
            "Channel": [1, 2, 3],
            "Unit": list(SUPPORTED_UNITS),
            "Communication": ["RS232", "RS485"],
        }

        if communication == "RS485":
            new_parameters["RS485 Address"] = "1"

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.channel = parameters.get("Channel", 1)
        self.unit = parameters.get("Unit", "mbar")
        # The returned pressure has the unit selected in the GUI
        self.units = [self.unit]

        self.use_rs485 = parameters.get("Communication", "RS232") == "RS485"

        # Reset address
        self.address = "-1"
        if self.use_rs485:
            self.address = parameters.get("RS485 Address", "-1")

    def configure(self) -> None:
        """Check the GUI values and set the pressure unit of the controller."""
        try:
            self.channel_number = int(self.channel)
        except (TypeError, ValueError) as e:
            msg = f"Channel must be 1, 2 or 3, not {self.channel!r}."
            raise ValueError(msg) from e
        if self.channel_number not in (1, 2, 3):
            msg = f"Channel must be 1, 2 or 3, not {self.channel_number}."
            raise ValueError(msg)

        if self.unit not in SUPPORTED_UNITS:
            msg = f"Unit {self.unit} not supported. Choose from {SUPPORTED_UNITS}."
            raise ValueError(msg)

        self.set_unit(self.unit)

    def call(self) -> float:
        """Return the pressure of the selected channel."""
        return self.get_pressure(self.channel_number)

    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the controller (parameter 5;2)."""
        self.port.write(self.build_read_command(5, 2))
        return self._read_response()

    @command
    def set_unit(self, pressure_unit: PressureUnit) -> None:
        """Set the pressure unit of the controller (parameter 5;4)."""
        response = self.port.query(self.build_write_command(5, 4, pressure_unit))
        if response[:1] != ACK:
            msg = f"Device NACKed or returned error on set_unit: {response}"
            raise ValueError(msg)

    @command(returns=("pressure",))
    def get_pressure(self, channel: Channel) -> float:
        """Measure the pressure in the unit set on the controller; nan if the channel reports an error."""
        self.port.write(self.build_read_command(channel, 29))
        response = self._read_response()
        try:
            pressure = float(response)
        except ValueError:
            pressure = float("nan")
            if self.last_error != response:
                self.last_error = response
                debug(f"Error in pressure response: {response}")
        else:
            self.last_error = ""

        return pressure

    # Helpers

    def build_read_command(self, parameter_group: int, parameter_number: int) -> str:
        """Builds a read command string with checksum."""
        base = f"{READ_BIT}{parameter_group};{parameter_number}"
        checksum = self.calculate_checksum(base)

        if self.use_rs485:
            address = self.create_rs485_address(self.address)
            base = f"{address}{base}"

        # No EOL character needed as the port manager appends it
        return f"{base}{checksum}"

    def _read_response(self) -> str:
        """Read the response from the device and handle command structure."""
        response = self.port.read()
        if self.use_rs485:
            # remove the leading address
            response = response[2:]

        if response[:1] != ACK:
            msg = f"Device returned NACK or invalid data: {response}"
            raise ValueError(msg)

        # Remove the ACK and CRC characters
        return response[1:-1].strip()

    def build_write_command(self, parameter_group: int, parameter_number: int, value: str) -> str:
        """Builds a write command string with checksum."""
        base = f"{WRITE_BIT}{parameter_group};{parameter_number};{value} "  # trailing space is mandatory
        checksum = self.calculate_checksum(base)
        if self.use_rs485:
            address = self.create_rs485_address(self.address)
            base = f"{address}{base}"

        return f"{base}{checksum}"

    @staticmethod
    def create_rs485_address(address_str: str) -> str:
        """Constructs the RS485 address as two ASCII characters representing a hexadecimal value."""
        try:
            _address = int(address_str)
        except ValueError as e:
            msg = f"Cannot convert RS485 address {address_str} to integer."
            raise ValueError(msg) from e

        if not (1 <= _address <= MAX_RS485_ADDRESS):
            msg = f"Invalid RS485 address {address_str}. Address must be between 1 and 126."
            raise ValueError(msg)

        return f"{_address:02X}"

    @staticmethod
    def calculate_checksum(message: str) -> str:
        """Calculates the CRC as defined in manual 8.2.2.4.

        CRC = 255 - (sum of bytes % 256)
        If result < 32 (control char range), add 32
        Returns the ASCII character representation of the CRC.
        """
        checksum = 255 - (sum(ord(c) for c in message) % 256)
        if checksum < CHECKSUM_CONTROL_CHARACTER_LIMIT:
            checksum += CHECKSUM_CONTROL_CHARACTER_LIMIT
        return chr(checksum)
