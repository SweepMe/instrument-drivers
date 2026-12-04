# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2018-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Sycon STM-100

from __future__ import annotations

from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

STX = chr(0x02)
CHANNELS = ["9", "8", "7", "6", "5", "4", "3", "2", "1", "As is"]
# success characters of a write command that was accepted
ACCEPTED = ["A", "B"]
# answer to "M" when a crystal is in use; otherwise the crystal failed
CRYSTAL_OK = "@"


def calculate_checksum(text: str) -> str:
    """Return the checksum character of a message: the sum of its character codes modulo 256."""
    return chr(sum(ord(character) for character in text) % 256)


def to_float(text: str) -> float:
    """Return the number of an answer, or NaN if it is no number."""
    try:
        return float(text)
    except ValueError:
        return float("nan")


class Device(EmptyDevice):
    """Driver for the Sycon STM-100 thickness and rate monitor."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "STM100"

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 2,
            "baudrate": 9600,
            "bytesize": 8,
            "stopbits": 1,
            "raw_read": True,
            "raw_write": True,
            "rstrip": False,
        }

        self.variables = ["Thickness", "Rate", "Tooling", "Density", "XTAL life"]
        self.units = ["nm", "A/s", "%", "g/cm^3", "%"]
        self.plottype = [True, True, False, False, True]
        self.savetype = [True, True, True, True, True]

        self.STX = STX

        self.ResetThickness: bool = False  # existing attribute names
        self.ResetTime: bool = False
        self.Channel: str = "9"
        self.SetDensity: bool = False
        self.SetTooling: bool = False
        self.Tooling: str = "32.2"
        self.Density: str = "1.35"

        self.model: str = ""
        self.t: float = float("nan")
        self.e: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            # resetting is opt-in to avoid an accidental reset of an ongoing deposition
            "Reset thickness": False,
            "Reset time": False,
            "Channel": CHANNELS,
            "Set Density": False,
            "Density in g/cm^3": "1.35",
            "Set Tooling": False,
            "Tooling in %": "32.2",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters."""
        self.ResetThickness = bool(parameters.get("Reset thickness", False))
        self.ResetTime = bool(parameters.get("Reset time", False))
        self.Channel = str(parameters.get("Channel", "9"))
        self.SetDensity = bool(parameters.get("Set Density", False))
        self.SetTooling = bool(parameters.get("Set Tooling", False))
        self.Tooling = str(parameters.get("Tooling in %", "32.2"))
        self.Density = str(parameters.get("Density in g/cm^3", "1.35"))

    def initialize(self) -> None:
        """Read the model."""
        self.model = self.get_model()

    def configure(self) -> None:
        """Select the channel, reset thickness and time if selected, set density and tooling, then read them."""
        if self.Channel != "As is":
            self.set_active_channel(int(self.Channel))

        if self.ResetThickness:
            self.reset_thickness()

        if self.ResetTime:
            self.reset_timer()

        if self.SetDensity:
            self.set_density(self.Density)

        if self.SetTooling:
            self.set_tooling(self.Tooling)

        self.t = self.get_tooling()
        self.e = self.get_density()

    def call(self) -> list[float]:
        """Return thickness, rate, tooling, density and crystal life."""
        return [self.get_thickness(), self.get_rate(), self.t, self.e, self.get_crystal_life()]

    # --- Communication ---

    def _write_command(self, cmd: str) -> None:
        """Send a command framed as STX, length, command and checksum."""
        self.port.write((STX + chr(len(cmd)) + cmd + calculate_checksum(cmd)).encode("latin1"))

    def _read_answer(self) -> tuple[str, str]:
        """Return answer and success character of a frame: STX, length, success character, answer, checksum."""
        first = self.port.read(1)
        if not first or first[0] != ord(STX):
            msg = f"Sycon STM-100: The answer does not start with STX but with {first!r}."
            raise ConnectionError(msg)

        length = self.port.read(1)[0]
        success = self.port.read(1).decode("latin-1")
        answer = self.port.read(length - 1).decode("latin-1") if length > 1 else ""
        checksum = self.port.read(1).decode("latin-1")

        if checksum != calculate_checksum(success + answer):
            self.message_box("Sycon STM-100: Incorrect checksum. Please check whether you have a proper connection!")

        return answer, success

    def _write_value(self, cmd: str, name: str) -> None:
        """Send a write command and raise if the monitor does not accept it."""
        self._write_command(cmd)
        answer = self._read_answer()
        if answer[1] not in ACCEPTED:
            msg = f"Sycon STM-100: There was an error while writing {name} - check the format, see description."
            raise ValueError(msg)

    # --- Commands ---

    @command(returns=("model",), reads="state")
    def get_model(self) -> str:
        """Return the model and firmware version."""
        self._write_command("@")
        return self._read_answer()[0]

    @command
    def set_active_channel(self, active_channel: int) -> None:
        """Select the channel (film) 1 to 9 that is measured."""
        self._write_command(f"i{int(active_channel)}")
        self._read_answer()

    @command(kind="run")
    def reset_thickness(self) -> None:
        """Reset the thickness to zero."""
        self._write_command("C")
        self._read_answer()

    @command(kind="run")
    def reset_timer(self) -> None:
        """Reset the timer to zero."""
        self._write_command("D")
        self._read_answer()

    @command
    def set_density(self, density: str) -> None:
        """Set the density in g/cm^3, 0.500 to 99.99, as text, e.g. '1.35'."""
        self._write_value(f"E={density}", "density")

    @command(returns=("density",), reads="setpoint")
    def get_density(self) -> float:
        """Return the density in g/cm^3."""
        self._write_command("E?")
        return float(self._read_answer()[0])

    @command
    def set_tooling(self, tooling: str) -> None:
        """Set the tooling in %, 10.0 to 399, as text, e.g. '32.2'."""
        self._write_value(f"J={tooling}", "tooling")

    @command(returns=("tooling",), reads="setpoint")
    def get_tooling(self) -> float:
        """Return the tooling in %."""
        self._write_command("J?")
        return float(self._read_answer()[0])

    @command(returns=("thickness",), reads="measurement")
    def get_thickness(self) -> float:
        """Return the thickness in nm, or NaN if the answer is no number."""
        self._write_command("S")
        return to_float(self._read_answer()[0]) / 10  # the answer is in Å

    @command(returns=("rate",), reads="measurement")
    def get_rate(self) -> float:
        """Return the rate in A/s, or NaN if the answer is no number."""
        self._write_command("T")
        return to_float(self._read_answer()[0])

    @command(returns=("crystal_life",), reads="measurement")
    def get_crystal_life(self) -> float:
        """Return the crystal life in %: 100 is fresh, 0 is dead; NaN if the crystal failed."""
        self._write_command("M")
        if self._read_answer()[0] != CRYSTAL_OK:
            return float("nan")
        self._write_command("V")
        return float(self._read_answer()[0])
