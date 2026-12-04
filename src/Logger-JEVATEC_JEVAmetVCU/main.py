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
# * Instrument: JEVATEC JEVAmet VCU

"""SweepMe! Logger driver for the JEVATEC JEVAmet VCU vacuum controller."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# Measurement channel of the controller; types AM and BM have 3, type C 2, types A0 and B0 1
Channel = Annotated[int, Selector(), Range(1, 3)]
PressureUnit = Literal["mbar", "Pa", "Torr"]

# Highest RS485 address; FF addresses all devices
MAX_RS485_ADDRESS = 126

# Number of tab-separated parts of the RPV answer: '[Status],	[Pressure]' and, without a sensor, '?	S,	[Channel]'
STATUS_ANSWER_PARTS = 2
SENSOR_ERROR_ANSWER_PARTS = 3

# Pressure unit -> unit code of the SGP command (manual section 8.3.14); the first key is the GUI default
PRESSURE_UNIT_CODES: dict[str, int] = {
    "mbar": 0,
    "Pa": 1,
    "Torr": 2,
}

# Status code of the RPV answer -> message
STATUS_MESSAGES: dict[str, str] = {
    "0": "OK",
    "1": "Underrange (below measurement range)",
    "2": "Overrange (above measurement range)",
    "3": "Significantly below range (Err Lo)",
    "4": "Significantly above range (Err Hi)",
    "5": "Sensor off (OFF)",
    "6": "HV on (HU on)",
    "7": "Sensor error (Err S)",
    "8": "BA error (Err bA)",
    "9": "No sensor connected (no Sen)",
    "10": "No switchpoint configured (notrig)",
    "11": "Pressure limit exceeded (Err P)",
    "12": "ATMION® Pirani error (Err Pi)",
    "13": "Operating voltage failure (Err 24)",
    "15": "Filament defect (FiLbr)",
}


class Device(EmptyDevice):
    """Driver to read out the JEVATEC JEVAmet VCU vacuum controller."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "VCU"  # short name will be shown in the sequencer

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
            "EOL": "\x0d",
            "timeout": 2,
        }
        self.use_rs485: bool = False
        self.address: str = "FF"  # RS485 address, FF addresses all devices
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
            "Unit": list(PRESSURE_UNIT_CODES),
            "Communication": ["RS232", "RS485"],
        }

        if communication == "RS485":
            new_parameters["RS485 Address"] = "FF"

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.channel = parameters.get("Channel", 1)
        self.unit = parameters.get("Unit", "mbar")
        # The returned pressure has the unit selected in the GUI
        self.units = [self.unit]

        self.use_rs485 = parameters.get("Communication", "RS232") == "RS485"

        # Reset address
        self.address = "FF"
        if self.use_rs485:
            self.address = parameters.get("RS485 Address", "FF")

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

        if self.unit not in PRESSURE_UNIT_CODES:
            msg = f"Unit {self.unit} not supported. Choose from {list(PRESSURE_UNIT_CODES)}."
            raise ValueError(msg)

        self.set_general_parameter(self.unit)

    def call(self) -> float:
        """Return the pressure of the selected channel."""
        return self.get_pressure(self.channel_number)

    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the controller (RVN)."""
        self._write("RVN")
        return self.port.read()

    @command(
        warnings="Also sets 3 decimals, low display brightness and 38400 baud, and keeps the interface in use.",
    )
    def set_general_parameter(self, pressure_unit: PressureUnit) -> None:
        """Set the pressure unit of the controller (SGP, manual section 8.3.14)."""
        unit_code = PRESSURE_UNIT_CODES[pressure_unit]
        decimals = 1  # 3 Decimals
        display_brightness = 1  # low brightness
        baudrate = 2  # 38400 baud
        communication = 1 if self.use_rs485 else 0

        # unit, decimals, display brightness, baudrate, communication
        self._write(f"SGP{unit_code},{decimals},{display_brightness},{baudrate},{communication}")
        response = self.port.read()
        if response != "OK":
            msg = f"Device returned error during configuration: {response}"
            raise ValueError(msg)

    @command(returns=("pressure",))
    def get_pressure(self, channel: Channel) -> float:
        """Measure the pressure in the unit set on the controller; nan if the channel reports an error (RPV)."""
        self._write(f"RPV{channel}")
        response = self.port.read()

        split_response = response.split("\t")
        pressure = float("nan")
        if len(split_response) == STATUS_ANSWER_PARTS:
            # If the device is working correctly, it responds with '[Status],\t[Pressure]'
            status = self.handle_status(split_response[0].strip(","))
            pressure = float(split_response[1])
        elif len(split_response) == SENSOR_ERROR_ANSWER_PARTS:
            # If no sensor is connected, the device responds with '?\tS,\t[ChannelNum]' - Err S means sensor error
            # This is not denoted in the manual, but has been observed in practice
            status = f"Err {split_response[1].strip(',')}"
        else:
            # If the response is not in the expected format, handle it as an error
            status = "Unknown"

        if status != "OK":
            pressure = float("nan")
            if self.last_error != status:
                self.last_error = status
                debug(f"Error in pressure response: {status}")
        else:
            self.last_error = ""

        return pressure

    @command(returns=("rs485_address",), reads="setpoint")
    def get_rs485_address(self) -> str:
        """Return the RS485 address of the controller (RSA)."""
        self._write("RSA")
        return self.port.read()

    # Helpers

    def _write(self, command_string: str) -> None:
        """Write a command to the device, prefixed with the RS485 address when RS485 is used."""
        if self.use_rs485:
            address = self.create_rs485_address(self.address)
            command_string = f"{address}{command_string}"

        # No EOL character needed as the port manager appends it
        self.port.write(command_string)

    @staticmethod
    def handle_status(status: str) -> str:
        """Return the message of a status code of the RPV answer."""
        if status not in STATUS_MESSAGES:
            return f"Invalid status code: {status}"

        return STATUS_MESSAGES[status]

    @staticmethod
    def create_rs485_address(address_str: str) -> str:
        """Constructs the RS485 address as two ASCII characters representing a hexadecimal value."""
        if address_str == "FF":
            return address_str

        try:
            _address = int(address_str)
        except ValueError as e:
            msg = f"Cannot convert RS485 address {address_str} to integer."
            raise ValueError(msg) from e

        if not (1 <= _address <= MAX_RS485_ADDRESS):
            msg = f"Invalid RS485 address {address_str}. Address must be between 1 and 126."
            raise ValueError(msg)

        return f"{_address:02X}"
