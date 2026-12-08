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

# Contribution: We like to thank Shayan Miri A. S. for providing the initial version of this driver.

# SweepMe! driver
# * Module: Logger
# * Instrument: Inficon SQM-160

from __future__ import annotations

import time
from typing import Annotated, Any

from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# the sensor input of the rate monitor, 1 to 6
Sensor = Annotated[int, Selector()]
Nanometers = Annotated[float, Unit("nm")]
AngstromPerSecond = Annotated[float, Unit("A/s")]
Percent = Annotated[float, Unit("%")]

SENSORS = [1, 2, 3, 4, 5, 6]
# the sensors selected by default
DEFAULT_SENSORS = [1, 2]
SYNC_CHARACTER = "!"
RESPONSE_CHARACTERS = {
    "A": "Command understood, normal response",
    "C": "Invalid command",
    "D": "Problem with data in command",
}


def checksum(message: str) -> tuple[str, str]:
    """Return the two CRC characters of a message (length character and command)."""
    crc = 0x3FFF  # crc always starts with 0x3fff
    for char in message:
        crc ^= ord(char)  # exclusive OR with crc
        for _ in range(8):
            if crc % 2 == 1:  # if bit position 0 has a value of 1
                crc >>= 1  # 1 bit shifted to the right
                crc ^= 0x2001  # OR'd with 0x2001
            else:
                crc >>= 1  # 1 bit shifted to the right
    crc &= 0x3FFF  # the final crc is masked with 0x3fff using logical AND

    bits = f"{crc:014b}"  # string of the 14 significant bits
    crc1 = int(bits[7:14], 2)  # crc1 are the first seven bits
    crc2 = int(bits[0:7], 2)  # crc2 are the last seven bits

    # 34 is added to make sure the synchronization character "!" is not returned
    return chr(crc1 + 34), chr(crc2 + 34)


class Device(EmptyDevice):
    """Driver for the Inficon SQM-160 rate/thickness monitor with up to 6 quartz crystal sensors."""

    def __init__(self) -> None:
        """Define the port and the default variables."""
        super().__init__()

        self.shortname = "SQM-160"

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 1,
            "baudrate": 115200,
            "bytesize": 8,
            "xonxoff": True,
            "raw_read": True,
            "raw_write": True,
        }

        self.sync_character = SYNC_CHARACTER
        self.response_characters = RESPONSE_CHARACTERS
        self.reading_timeout = 2

        self.variables = ["Thickness1", "Rate1", "Xtal1 life", "Thickness2", "Rate2", "Xtal2 life"]
        self.units = ["nm", "A/s", "%", "nm", "A/s", "%"]
        self.plottype = [True] * 6
        self.savetype = [True] * 6

        self.sensors: list[int] = [1, 2]
        self.init_reset_thickness: bool = False
        self.number_channels: int = 0
        self.last_message: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the reset option and one check box per sensor."""
        return {
            "Reset thickness": False,
            "Sensor1": True,
            "Sensor2": True,
            "Sensor3": False,
            "Sensor4": False,
            "Sensor5": False,
            "Sensor6": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Set thickness, rate and crystal life per selected sensor."""
        self.init_reset_thickness = bool(parameters.get("Reset thickness", False))
        self.sensors = [i for i in SENSORS if parameters.get(f"Sensor{i}", i in DEFAULT_SENSORS)]

        self.variables = []
        self.units = []
        for i in self.sensors:
            self.variables += [f"Thickness{i}", f"Rate{i}", f"Xtal{i} life"]
            self.units += ["nm", "A/s", "%"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def initialize(self) -> None:
        """Read the number of channels of the monitor."""
        self.number_channels = self.get_channel_count()

    def configure(self) -> None:
        """Reset the thickness if selected."""
        if self.init_reset_thickness:
            self.reset_thickness()

    def call(self) -> list[float]:
        """Return thickness, rate and crystal life of the selected sensors."""
        values = []
        for i in self.sensors:
            thickness = self.get_thickness(i)
            rate = self.get_rate(i)
            try:
                crystal_life = self.get_crystal_life(i)
            except ValueError:
                crystal_life = float("nan")
            values += [thickness, rate, crystal_life]
        return values

    # --- Helpers ---

    @staticmethod
    def _length_character(message: str, *, received: bool = False) -> str:
        """Return the length character of a message: 34 (sent) or 35 (received) is added to its length."""
        # 34 is always added to be not accidentally the sync character "!"
        return chr(len(message) + (35 if received else 34))

    def _send_message(self, message: str) -> None:
        """Send a message framed with sync character, length character and CRC."""
        message = message.replace(".", "").replace(",", "")  # decimal points are removed
        length_character = self._length_character(message)
        crc1, crc2 = checksum(length_character + message)
        frame = self.sync_character + length_character + message + crc1 + crc2
        self.port.write(frame.encode("latin1"))
        self.last_message = message

    def _receive_message(self) -> str:
        """Read a framed answer and return its text; raise if the monitor does not understand the message."""
        # 1. read until sync_character !
        start_time = time.perf_counter()
        while self.port.read(1) != self.sync_character.encode():
            if time.perf_counter() - start_time > self.reading_timeout:
                msg = f"{self.shortname}: no answer to '{self.last_message}'."
                raise TimeoutError(msg)

        # 2. read the length character; the length includes the response character and the message
        length_message = ord(self.port.read(1)) - 35

        # 3. read the message: response character and reply
        message = self.port.read(length_message)
        response_character = chr(message[0])
        reply = message[1:]

        # 4. read crc1 and crc2; they are not checked
        self.port.read(1)
        self.port.read(1)

        if response_character != "A":
            meaning = self.response_characters.get(response_character, "Unknown response character")
            msg = f"{self.shortname}: answer '{response_character}' to '{self.last_message}': {meaning}."
            raise ValueError(msg)

        return reply.decode()

    def _query(self, message: str) -> str:
        """Send a message and return the answer."""
        self._send_message(message)
        return self._receive_message()

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the version of the rate monitor."""
        return self._query("@")

    @command(returns=("channel_count",), reads="state")
    def get_channel_count(self) -> int:
        """Return the number of sensor channels."""
        return int(self._query("J"))

    @command(kind="run")
    def reset_thickness(self) -> None:
        """Reset the thickness to zero."""
        self._query("S")

    @command(returns=("thickness",), reads="measurement")
    def get_thickness(self, sensor: Sensor) -> Nanometers:
        """Return the thickness of a sensor in nm (the monitor returns kÅ)."""
        return float(self._query(f"N{sensor}")) * 100.0

    @command(returns=("rate",), reads="measurement")
    def get_rate(self, sensor: Sensor) -> AngstromPerSecond:
        """Return the deposition rate of a sensor in Å/s."""
        return float(self._query(f"L{sensor}?"))

    @command(returns=("crystal_life",), reads="measurement")
    def get_crystal_life(self, sensor: Sensor) -> Percent:
        """Return the used life of the crystal of a sensor in %."""
        return float(self._query(f"R{sensor}?"))
