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
# * Module: Logger
# * Instrument: Inficon SQC-310C

# Concept for a future support of tooling, density and z-factor (not used yet; only rate, thickness and crystal life
# are read):
# - For each sensor a tooling is set
# - For each sensor a material is defined with density and z-factor
# - For each sensor a film is created
# - To use each sensor independently, the sensors, the films and the materials are connected:
#   Sensor 1 - Film 1 - Material 1, ..., Sensor 4 - Film 4 - Material 4

from __future__ import annotations

import time
from typing import Annotated, Any

from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# the sensor input of the controller, 1 to 4 (1 and 2 for a SQC-310)
Sensor = Annotated[int, Selector()]
# a material, film or process of the controller, by its number
Material = Annotated[int, Selector()]
Film = Annotated[int, Selector()]
Process = Annotated[int, Selector()]
Nanometers = Annotated[float, Unit("nm")]
AngstromPerSecond = Annotated[float, Unit("A/s")]
Hertz = Annotated[float, Unit("Hz")]
Percent = Annotated[float, Unit("%")]
GramsPerCubicCentimeter = Annotated[float, Unit("g/cm^3")]

SENSORS = [1, 2, 3, 4]
# a SQC-310 has two channels and can only read sensor 1 and 2
TWO_CHANNELS = 2
SYNC_CHARACTER = "!"
# testing mode: the CRC characters are sent as chr(0), which makes the SQC-310C ignore the checksum
CRC_IGNORED = (chr(0), chr(0))
RESPONSE_CHARACTERS = {
    "A": "Command understood, normal response",
    "C": "Invalid command",
    "D": "Problem with data in command",
    "E": "SQC-310 in wrong mode for this command",
    "F": "Invalid CRC",
    "G": "Response length exceeds 221 characters",
}


def calculate_crc(message: str) -> tuple[str, str]:
    """Return the two CRC characters of a message (length character and command); currently not sent."""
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
    """Driver for the Inficon SQC-310C deposition controller, read out like a rate monitor with up to 4 sensors."""

    def __init__(self) -> None:
        """Define the port and the default variables."""
        super().__init__()

        self.shortname = "SQC-310C"

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 2,
            "baudrate": 19200,  # 19200 (default), 115200
            "bytesize": 8,
            "stopbits": 1,
            "xonxoff": True,
            "raw_read": True,
            "raw_write": True,
        }

        self.sync_character = SYNC_CHARACTER
        self.response_characters = RESPONSE_CHARACTERS
        self.reading_timeout = 2

        self.variables = ["Thickness1", "Rate1", "Xtal1 life"]
        self.units = ["nm", "A/s", "%"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        self.sensors: list[int] = [1]
        self.init_reset_thickness: bool = False
        self.last_message: str = ""
        self.return_values: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the reset option and one check box per sensor."""
        return {
            "Reset thickness": False,
            "": None,  # Empty line
            "Sensor1": True,
            " ": None,  # Empty line
            "Sensor2": False,
            "  ": None,  # Empty line
            "Sensor3": False,
            "   ": None,  # Empty line
            "Sensor4": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Set thickness, rate and crystal life per selected sensor."""
        self.init_reset_thickness = bool(parameters.get("Reset thickness", False))
        self.sensors = [i for i in SENSORS if parameters.get(f"Sensor{i}", i == 1)]

        self.variables = []
        self.units = []
        for i in self.sensors:
            self.variables += [f"Thickness{i}", f"Rate{i}", f"Xtal{i} life"]
            self.units += ["nm", "A/s", "%"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def initialize(self) -> None:
        """Read the identification and check that the selected sensors exist."""
        self.get_identification()

        if self.get_channel_count() == TWO_CHANNELS:
            for i in self.sensors:
                if i > TWO_CHANNELS:
                    msg = f"Sensor {i} cannot be used as the SQC-310 can only readout 2 sensors."
                    raise ValueError(msg)

    def configure(self) -> None:
        """Reset the thickness if selected."""
        if self.init_reset_thickness:
            self.reset_thickness()

    def measure(self) -> None:
        """Read thickness, rate and crystal life of the selected sensors."""
        self.return_values = []
        for i in self.sensors:
            thickness = self.get_thickness(i)
            rate = self.get_rate(i)
            try:
                _, _, crystal_life = self.get_crystal_life(i)
            except ValueError:
                crystal_life = float("nan")
            self.return_values += [thickness, rate, crystal_life]

    def call(self) -> list[float]:
        """Return thickness, rate and crystal life of the selected sensors."""
        return self.return_values

    # --- Helpers ---

    @staticmethod
    def _length_character(message: str, *, received: bool = False) -> str:
        """Return the length character of a message: 34 (sent) or 35 (received) is added to its length."""
        # 34 is always added to be not accidentally the sync character "!"
        return chr(len(message) + (35 if received else 34))

    def _send_message(self, message: str) -> None:
        """Send a message framed with sync character, length character and CRC."""
        message = message.replace(".", "").replace(",", "")  # decimal points are removed
        crc1, crc2 = CRC_IGNORED
        frame = self.sync_character + self._length_character(message) + message + crc1 + crc2
        self.port.write(frame.encode("latin1"))
        self.last_message = message

    def _receive_message(self) -> str:
        """Read a framed answer and return its text; raise if the controller does not accept the message."""
        # 1. read until sync_character !
        start_time = time.perf_counter()
        while self.port.read(1) != self.sync_character.encode():
            if time.perf_counter() - start_time > self.reading_timeout:
                msg = f"{self.shortname}: no answer to '{self.last_message}'."
                raise TimeoutError(msg)

        # 2. read the length character; the length includes the response character and the message
        length_message = ord(self.port.read(1)) - 35  # a byte, can be 128 or above for long replies

        # 3. read the message: response character and reply
        message = self.port.read(length_message)
        response_character = chr(message[0])
        reply = message[1:]

        # 4. read crc1 and crc2; checksums are not checked yet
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
        """Return the version of the controller."""
        return self._query("@")

    @command(returns=("channel_count",), reads="state")
    def get_channel_count(self) -> int:
        """Return the number of sensor channels: 2 for a SQC-310, 4 for a SQC-310C."""
        return int(self._query("J"))

    @command(kind="run")
    def reset_thickness(self) -> None:
        """Reset the thickness to zero."""
        self._query("U32")

    @command(kind="run")
    def reset_time(self) -> None:
        """Reset the time to zero."""
        self._query("U33")

    @command(returns=("thickness",), reads="measurement")
    def get_thickness(self, sensor: Sensor) -> Nanometers:
        """Return the thickness of a sensor in nm (the controller returns kÅ)."""
        return float(self._query(f"N{sensor}")) * 100

    @command(returns=("rate",), reads="measurement")
    def get_rate(self, sensor: Sensor) -> AngstromPerSecond:
        """Return the deposition rate of a sensor in Å/s."""
        return float(self._query(f"L{sensor}"))

    @command(returns=("status", "frequency", "crystal_life"), reads="measurement")
    def get_crystal_life(self, sensor: Sensor) -> tuple[str, Hertz, Percent]:
        """Return status, frequency and crystal life of a sensor; the life is 100 % for a new crystal, 0 % if dead."""
        answer = self._query(f"PA{sensor}").split(" ")
        status = answer[0] if answer else "Status fail"
        values = []
        for index in [1, 2]:
            try:
                values.append(float(answer[index]))
            except (IndexError, ValueError):
                values.append(float("nan"))
        return status, values[0], values[1]

    @command
    def set_sensor_tooling(self, sensor: Sensor, tooling: Percent) -> None:
        """Set the tooling of a sensor in %."""
        self._query(f"HA{sensor} 1 {tooling}")

    @command(returns=("tooling",), reads="setpoint")
    def get_sensor_tooling(self, sensor: Sensor) -> Percent:
        """Return the tooling of a sensor in %."""
        return float(self._query(f"HA{sensor}? 1"))

    @command
    def set_film_material(self, film: Film, material_number: int) -> None:
        """Set which material is used for a film."""
        self._query(f"A2 {film} 4 {material_number}")

    @command
    def set_material_name(self, material: Material, name: str) -> None:
        """Set the name of a material, at most 16 characters."""
        self._query(f"F{material} 1 {name[0:16]}")

    @command(returns=("name",), reads="setpoint")
    def get_material_name(self, material: Material) -> str:
        """Return the name of a material."""
        return self._query(f"F{material}? 1")

    @command
    def set_material_density(self, material: Material, density: GramsPerCubicCentimeter) -> None:
        """Set the density of a material in g/cm³."""
        self._query(f"F{material} 2 {density}")

    @command(returns=("density",), reads="setpoint")
    def get_material_density(self, material: Material) -> GramsPerCubicCentimeter:
        """Return the density of a material in g/cm³."""
        return float(self._query(f"F{material}? 2"))

    @command
    def set_material_zfactor(self, material: Material, zfactor: int) -> None:
        """Set the z-factor of a material."""
        self._query(f"F{material} 3 {zfactor}")

    @command(returns=("zfactor",), reads="setpoint")
    def get_material_zfactor(self, material: Material) -> float:
        """Return the z-factor of a material."""
        return float(self._query(f"F{material}? 3"))

    @command
    def set_active_process(self, active_process: int) -> None:
        """Set the active process by its number."""
        self._query(f"T{active_process}")

    @command(kind="run")
    def stop_active_process(self) -> None:
        """Stop the active process."""
        self._query("U1")

    @command(kind="run")
    def delete_process(self, process: Process) -> None:
        """Delete a process."""
        self._query(f"CA{process}? 2")

    @command(kind="run")
    def delete_all_layer_in_process(self, process: Process) -> None:
        """Delete all layers of a process."""
        self._query(f"CA{process}? 3")

    @command(kind="run")
    def add_layer_to_process(self, process: Process, layer_number: int, film_number: int, codep: bool) -> None:
        """Add a layer with a film to a process, as codeposition layer or not."""
        self._query(f"CC{process} {layer_number} {film_number}? {int(codep) + 1}")
