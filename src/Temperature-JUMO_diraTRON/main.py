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
#
# SweepMe! driver
# * Module: Temperature
# * Instrument: JUMO diraTRON

"""SweepMe! Temperature driver for the JUMO diraTRON compact controllers via Modbus RTU."""

from __future__ import annotations

import struct
from typing import Annotated, Any

from pysweepme.commands import CommandError, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from pysweepme.Ports import IncompleteMessageError

Celsius = Annotated[float, Unit("°C")]
Kelvin = Annotated[float, Unit("K")]
Percent = Annotated[float, Unit("%")]

MIN_MODBUS_ADDRESS = 1
MAX_MODBUS_ADDRESS = 254
ModbusAddress = Annotated[int, Selector(), Range(MIN_MODBUS_ADDRESS, MAX_MODBUS_ADDRESS)]
"""The Modbus device address of the controller (1 to 254), the GUI field 'Channel'."""

# GUI label of the SweepMode -> quantity that the sweep value sets
SWEEP_MODES: dict[str, str] = {
    "None": "None",
    "Temperature in °C": "Temperature",
    "Output in %": "Output",
}

# Modbus function codes
FUNCTION_READ_WORDS = 0x03
FUNCTION_WRITE_WORD = 0x06
FUNCTION_WRITE_WORDS = 0x10

# Modbus registers of the diraTRON
REGISTER_SETPOINT = 0x2114  # 8468, setpoint value 1 (float)
REGISTER_MANUAL_MODE = 0x5352  # 21330, change to manual mode (bool)
REGISTER_AUTOMATIC_MODE = 0x5353  # 21331, change to automatic mode (bool)
REGISTER_MANUAL_OUTPUT = 0x5354  # 21332, manual output level (float)
REGISTER_PROCESS_VALUES = 0x7010  # 28688, setpoint, actual value, control deviation and output level (4 floats)
PROCESS_VALUES_REGISTER_COUNT = 8  # 2 registers per float

# Lengths of the replies in bytes
WRITE_REPLY_LENGTH = 8  # address, function, register (2), value or count (2), CRC (2)
PROCESS_VALUES_REPLY_LENGTH = 21  # address, function, byte count, 16 data bytes, CRC (2)
ERROR_REPLY_LENGTH = 5  # address, function | 0x80, error code, CRC (2)
MODBUS_ATTEMPTS = 3  # number of times a request is sent when the reply does not arrive in time

MODBUS_ERROR_CODES: dict[int, str] = {
    1: "invalid function",
    2: "invalid address or too many words",
    8: "value is write-protected",
}


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the JUMO diraTRON."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "diraTRON"  # short name will be shown in the sequencer

        # SweepMe! parameters
        self.variables = [
            "Temperature",
            "Setpoint",
            "Deviation",
            "Output Level",
        ]
        self.units = ["°C", "°C", "K", "%"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

        # Communication Parameters
        self.port_string: str = ""
        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 38400,
            "bytesize": 8,
            "parity": "N",
            "stopbits": 1,
            "timeout": 1,
        }

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "None"  # "None", "Temperature" or "Output", see SWEEP_MODES
        self.modbus_address: int = 1

        self.temperature_setpoint: float = 0.0
        self.current_temperature: float = 0.0
        self.temperature_difference: float = 0.0
        self.output_power_percent: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        del parameters
        return {
            "SweepMode": list(SWEEP_MODES),
            "Channel": 1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")

    def configure(self) -> None:
        """Convert and check the GUI values, then enter manual mode when sweeping the output level."""
        parameters = self.gui_parameters
        self.sweep_mode = lookup(SWEEP_MODES, "SweepMode", parameters.get("SweepMode", "None"))

        channel = parameters.get("Channel", 1)
        try:
            self.modbus_address = int(channel)
        except (TypeError, ValueError) as e:
            msg = f"Channel must be the Modbus device address of the controller, a whole number, not '{channel}'."
            raise ValueError(msg) from e
        if not MIN_MODBUS_ADDRESS <= self.modbus_address <= MAX_MODBUS_ADDRESS:
            msg = (
                f"Channel must be the Modbus device address of the controller, from {MIN_MODBUS_ADDRESS} to "
                f"{MAX_MODBUS_ADDRESS}, not {self.modbus_address}."
            )
            raise ValueError(msg)

        if self.sweep_mode == "Output":
            self.set_manual_mode(self.modbus_address, True)

    def unconfigure(self) -> None:
        """Return the controller to automatic mode after sweeping the output level."""
        if self.sweep_mode == "Output":
            self.set_manual_mode(self.modbus_address, False)

    def apply(self) -> None:
        """Set the new sweep value 'self.value' as setpoint or as manual output level."""
        if self.sweep_mode == "Temperature":
            self.set_setpoint(self.modbus_address, float(self.value))

        elif self.sweep_mode == "Output":
            self.set_output_percent(self.modbus_address, float(self.value))

    def call(self) -> list[float]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        self._read_process_values()
        return [
            self.current_temperature,
            self.temperature_setpoint,
            self.temperature_difference,
            self.output_power_percent,
        ]

    # check_driver: ignore DC004 - a hook of the Temperature module, which polls it against the setpoint
    def measure_temperature(self) -> float:
        """Measure the current temperature from the device."""
        self._read_process_values()
        return self.current_temperature

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def set_manual_mode(self, channel: ModbusAddress, manual_mode: bool) -> None:
        """Switch the controller to manual mode (True) or to automatic mode (False)."""
        register = REGISTER_MANUAL_MODE if manual_mode else REGISTER_AUTOMATIC_MODE
        cmd = self.generate_write_register_command(channel, register, 1)
        self._transact(cmd, WRITE_REPLY_LENGTH)

    @command
    def set_output_percent(self, channel: ModbusAddress, output_level: Percent) -> None:
        """Set the manual output level in %, which the controller uses in manual mode."""
        cmd = self.generate_set_register_command(
            slave_address=channel,
            register_address=REGISTER_MANUAL_OUTPUT,
            register_value=output_level,
        )
        self._transact(cmd, WRITE_REPLY_LENGTH)

    @command
    def set_setpoint(self, channel: ModbusAddress, temperature_setpoint: Celsius) -> None:
        """Set the temperature setpoint (setpoint value 1) of the controller."""
        cmd = self.generate_set_register_command(
            slave_address=channel,
            register_address=REGISTER_SETPOINT,
            register_value=temperature_setpoint,
        )
        self._transact(cmd, WRITE_REPLY_LENGTH)

    @command(returns=("temperature", "temperature_setpoint", "temperature_deviation", "output_level"))
    def get_process_values(self, channel: ModbusAddress) -> tuple[Celsius, Celsius, Kelvin, Percent]:
        """Read the actual temperature, the setpoint, the control deviation and the output level in one request."""
        cmd = self.generate_read_command(
            slave_address=channel,
            function_code=FUNCTION_READ_WORDS,
            register_address=REGISTER_PROCESS_VALUES,  # setpoint, the other values follow
            num_registers=PROCESS_VALUES_REGISTER_COUNT,
        )
        # the CRC of the response is not checked
        response = self._transact(cmd, PROCESS_VALUES_REPLY_LENGTH)

        # Extract the data payload (skip address, function code, byte count)
        data_start = 3

        # Parse 4 float32 values with word-swapped byte order
        # Each float32 is 4 bytes, but words (2-byte pairs) are swapped
        values = []
        for i in range(4):
            offset = data_start + (i * 4)
            # Get 4 bytes: [0, 1, 2, 3] but they're stored as [2, 3, 0, 1] -> swap the word order: read bytes 2,3,0,1
            word1 = response[offset + 2 : offset + 4]  # bytes 2,3
            word0 = response[offset : offset + 2]  # bytes 0,1
            # Reconstruct in correct order: word0, word1 (which is bytes 2,3,0,1)
            float_bytes = word1 + word0
            # Unpack as big-endian float
            value = struct.unpack(">f", float_bytes)[0]
            values.append(value)

        setpoint, temperature, deviation, output_level = values
        return temperature, setpoint, deviation, output_level

    # --- helpers ---

    def _read_process_values(self) -> None:
        """Read the process values of the controller and store them for call() and measure_temperature()."""
        (
            self.current_temperature,
            self.temperature_setpoint,
            self.temperature_difference,
            self.output_power_percent,
        ) = self.get_process_values(self.modbus_address)

    def _transact(self, cmd: bytes, count: int) -> bytes:
        """Send a request and return its reply of count bytes; send it again if the reply does not arrive in time.

        All requests of the driver set or read registers, so sending one again changes nothing else.
        """
        for attempt in range(1, MODBUS_ATTEMPTS + 1):
            self.port.clear()
            self.port.write_raw(cmd)
            try:
                return self._read_reply(count)
            except TimeoutError:
                if attempt == MODBUS_ATTEMPTS:
                    raise
                debug("JUMO diraTRON: no complete reply, sending the request again.")
        msg = "unreachable"  # the loop returns or raises
        raise AssertionError(msg)

    def _read_reply(self, count: int) -> bytes:
        """Read a Modbus reply of count bytes; raise a CommandError if the controller answers an error code."""
        try:
            return self.port.read_bytes(count)
        except IncompleteMessageError as e:
            received = e.received
            if len(received) >= ERROR_REPLY_LENGTH and received[1] & 0x80:
                code = received[2]
                msg = f"The diraTRON answered Modbus error code {code} ({MODBUS_ERROR_CODES.get(code, 'unknown')})."
                raise CommandError(msg, code=code) from e
            raise

    def generate_write_register_command(self, slave_address: int, register_address: int, register_value: int) -> bytes:
        """Generate a Modbus FC 0x06 write single register command for BOOL16/INT16/UINT16 values."""
        command = bytes([slave_address, FUNCTION_WRITE_WORD])
        command += register_address.to_bytes(2, byteorder="big")
        command += register_value.to_bytes(2, byteorder="big")
        command += self.calculate_crc16(command)
        return command

    def generate_read_command(
        self,
        slave_address: int,
        function_code: int,
        register_address: int,
        num_registers: int,
    ) -> bytes:
        """Generate a Modbus RTU command for reading registers.

        Args:
            slave_address: Modbus slave address (1-254), the channel
            function_code: Modbus function code (e.g., 0x03 for read holding registers)
            register_address: Starting register address to read from
            num_registers: Number of registers to read
        """
        command = bytes([slave_address, function_code])
        command += register_address.to_bytes(2, byteorder="big")
        command += num_registers.to_bytes(2, byteorder="big")
        command += self.calculate_crc16(command)
        return command

    @staticmethod
    def calculate_crc16(data: bytes) -> bytes:
        """Calculate CRC16 for Modbus RTU."""
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 1:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
        # Return as bytes (low byte first, high byte second - little endian)
        return bytes([crc & 0xFF, (crc >> 8) & 0xFF])

    def generate_set_register_command(
        self,
        slave_address: int,
        register_address: int,
        register_value: float,
    ) -> bytes:
        """Generate a Modbus RTU command for setting a single register to a float value."""
        num_registers = 0x0002  # 2 for float32
        byte_count = num_registers * 2  # 4 bytes for 2 registers

        # The JUMO device uses word-swapped byte order for float values
        # Bytes come in as [0, 1, 2, 3] but need to be sent as [2, 3, 0, 1]
        float_bytes = struct.pack(">f", register_value)
        swapped_float_bytes = self.swap_bytes(float_bytes)

        # Build the command payload
        command = bytes([slave_address, FUNCTION_WRITE_WORDS])
        command += register_address.to_bytes(2, byteorder="big")  # Register address 0x2114 -> 21 14
        command += num_registers.to_bytes(2, byteorder="big")
        command += byte_count.to_bytes(1, byteorder="big")
        command += swapped_float_bytes

        # Calculate CRC16
        crc = self.calculate_crc16(command)

        # Append CRC
        command += crc

        return command

    @staticmethod
    def swap_bytes(data: bytes) -> bytes:
        """Swap bytes in pairs for word-swapped order.

        The input [0, 1, 2, 3] becomes [2, 3, 0, 1].
        """
        if len(data) != 4:  # noqa: PLR2004 - a float32 has 4 bytes
            msg = "Data must be exactly 4 bytes for float32 swapping"
            raise ValueError(msg)

        swapped = bytearray(4)
        swapped[0] = data[2]  # byte 2 goes to position 0
        swapped[1] = data[3]  # byte 3 goes to position 1
        swapped[2] = data[0]  # byte 0 goes to position 2
        swapped[3] = data[1]  # byte 1 goes to position 3

        return bytes(swapped)
