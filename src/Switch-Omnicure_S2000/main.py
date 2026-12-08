# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.

# MIT License

# Copyright (c) 2020-2026 SweepMe! GmbH (sweep-me.net)

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.


# SweepMe! driver
# * Module: Switch
# * Instrument: Omnicure S2000

from __future__ import annotations

import time
from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

COMMAND_ATTEMPTS = 5
READ_ATTEMPTS = 3
IRIS_WAIT_S = 0.2
COMMAND_WAIT_S = 0.02
LAMP_POLL_S = 1
# the iris level must be sent 10 times to change the initial properties
IRIS_RESET_REPEATS = 10
MAXIMUM_IRIS_LEVEL = 100

# Expected answer of each command; "integer" means any integer. A command is checked against the first key that it
# contains, so the order matters.
COMMAND_ANSWERS = {
    "CONN": "READY",  # connect
    "DCON": "CLOSED",  # disconnect
    "LOC": "Received",  # lock
    "ULOC": "Received",  # unlock
    "CLR": "Received",
    "GUS": "integer",  # get status
    "RUN": "Received",
    "OPN": "Received",  # open shutter
    "CLS": "Received",  # close shutter
    "TON": "Received",  # turn on lamp
    "TOF": "Received",  # turn off lamp
    "GLH": "integer",
    "CLH": "integer",
    "GIL": "integer",  # get iris level (0% - 100%)
    "CLC": "Done",
    "GTM": "integer",
    "VEB": "integer",  # software version of the mainboard
    "VIO": "integer",  # software version of the i/o board
    "GSN": "integer",  # serial number
    "GLG": "integer",  # light guide diameter
    "GPW": "integer",
    "GIR": "integer",
    "GIM": "integer",
    "GMP": "integer",
    "SIL": "Received",  # set iris level n, an integer with 0 < n <= 100
    "STM": "Received",
    "SPW": "Received",
    "SIR": "Received",
    "GPM": "integer",
    "SPM": "integer",
}

# bits of the status answer to GUS, from the least significant bit
STATUS_BITS = [
    "AlarmOn",
    "LampOn",
    "ShutterOpen",
    "ShutterFault",
    "LampReady",
    "LockOn",
    "Calibration",
    "ExposureFault",
]


def _crc8_maxim_table() -> tuple[int, ...]:
    """Return the lookup table of the reflected CRC-8/MAXIM checksum that the Omnicure S2000 uses."""
    table = []
    for index in range(256):
        crc = index
        for _ in range(8):
            crc = (crc >> 1) ^ 0x8C if crc & 1 else crc >> 1
        table.append(crc)
    return tuple(table)


CRC_TABLE = _crc8_maxim_table()


def calculate_crc(message: str) -> str:
    """Return the checksum of a message as two hexadecimal digits."""
    checksum = 0x00
    for character in message:
        checksum = CRC_TABLE[checksum & 0xFF ^ ord(character) & 0xFF]
    return f"{checksum:02X}"


class Device(EmptyDevice):
    """Driver for the Omnicure S2000 UV curing lamp; the sweep value is the iris level in %."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "S2000"
        self.command_attempts = COMMAND_ATTEMPTS
        self.variables = ["Intensity"]
        self.units = ["%"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 1,
            "baudrate": 19200,
            "EOL": "\r",
            "Exception": False,
        }

        self.command_dictionary = COMMAND_ANSWERS

        self.port_str: str = ""
        self.shutdown_lamp: bool = False
        self.iris_level: int = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["Intensity in %"],
            "Shutdown lamp": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the port and whether the lamp is turned off at the end."""
        self.port_str = str(parameters.get("Port", ""))
        self.shutdown_lamp = bool(parameters.get("Shutdown lamp", False))

    @property
    def _connection_key(self) -> str:
        """Return the key under which the connection state is shared with other instances on the same port."""
        return "OmnicureS2000" + self.port_str

    def connect(self) -> None:
        """Connect, unless another instance on the same port is connected already."""
        if not self.device_communication.get(self._connection_key, False):
            self._send_command("CONN")
            self.device_communication[self._connection_key] = True

    def initialize(self) -> None:
        """Read versions and serial number, turn the lamp on and wait until it is ready."""
        self._send_command("VEB")
        self._send_command("VIO")
        self._send_command("GSN")

        while not self._status()["LampOn"]:
            self._send_command("TON")
            debug("Omnicure S2000: turn on lamp.")
            time.sleep(LAMP_POLL_S)

        debug("Omnicure S2000: waiting for lamp.")
        while not self._status()["LampReady"]:
            time.sleep(LAMP_POLL_S)

    def deinitialize(self) -> None:
        """Reset the iris level, close the shutter, turn the lamp off if selected and disconnect."""
        if self._connection_key not in self.device_communication:
            debug("Omnicure S2000 not found in ports.")
            return
        if not self.device_communication[self._connection_key]:
            return

        for _ in range(IRIS_RESET_REPEATS):
            self._send_command("SIL1")

        if self._status()["ShutterOpen"]:
            self._send_command("CLS")
            if self._status()["ShutterOpen"]:
                debug("Omnicure S2000: shutter still open.")

        if self._status()["LampOn"] and self.shutdown_lamp:
            self._send_command("TOF")
            if self._status()["LampOn"]:
                debug("Omnicure S2000: lamp still on.")

        self._send_command("DCON")
        self.device_communication[self._connection_key] = False

    def apply(self) -> None:
        """Set the iris level."""
        self.iris_level = int(self.value)
        self.set_iris(self.iris_level)

    def call(self) -> list[int]:
        """Return the iris level."""
        return [self.iris_level]

    # --- Internal helpers ---

    def _write_and_read(self, message: str, wait_time: float) -> str:
        """Send a message and return the answer without its checksum; on a failed read the message is sent again."""
        for _ in range(READ_ATTEMPTS):
            self.port.write(message)
            time.sleep(wait_time)
            try:
                return self.port.read()[:-2]
            except Exception:  # noqa: S112
                continue
        msg = "Not able to send/read commands to/from Omnicure S2000."
        raise ConnectionError(msg)

    def _is_answer_valid(self, cmd: str, answer: str) -> bool:
        """Return whether the answer is the one expected for the command."""
        for key, expected in self.command_dictionary.items():
            if key in cmd:
                if expected == "integer":
                    try:
                        int(answer)
                    except ValueError:
                        debug(f"Omnicure S2000: wrong answer received, expected integer, got: {answer}")
                        return False
                    return True
                if answer == expected:
                    return True
                debug(f"Omnicure S2000: wrong answer received. Expected: {expected} Got: {answer}")
                return False
        return False

    def _send_command(self, cmd: str) -> str:
        """Send a command with checksum until the expected answer is received, at most command_attempts times."""
        message = cmd + calculate_crc(cmd)
        wait_time = IRIS_WAIT_S if "SIL" in cmd else COMMAND_WAIT_S
        answer = ""
        for attempt in range(self.command_attempts):
            answer = self._write_and_read(message, wait_time)
            if self._is_answer_valid(cmd, answer):
                break
            if attempt == self.command_attempts - 1:
                debug("Omnicure S2000: not able to receive correct answer.")
        return answer

    def _status(self) -> dict[str, bool]:
        """Return the status bits by name."""
        bits = f"{int(self._send_command('GUS')[:2]):08b}"[::-1]
        return {name: bits[index] == "1" for index, name in enumerate(STATUS_BITS)}

    # --- Commands ---

    @command(returns=("status",), reads="state")
    def get_status(self) -> dict[str, bool]:
        """Return the status bits by name, e.g. LampOn, ShutterOpen and LampReady; see STATUS_BITS."""
        return self._status()

    @command
    def set_iris(self, iris_level: int) -> None:
        """Set the iris level in % and open the shutter; 0 closes the shutter instead. Values are limited to 0-100."""
        level = min(max(int(iris_level), 0), MAXIMUM_IRIS_LEVEL)

        if level == 0:
            if self._status()["ShutterOpen"]:
                self._send_command("CLS")
            return

        if int(self._send_command("GIL")) != level:
            self._send_command(f"SIL{level}")

        if not self._status()["ShutterOpen"]:
            self._send_command("OPN")
