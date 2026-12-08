# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2020-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Inficon STM-2XM

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# the sensor of the monitor, 1 or 2
Sensor = Annotated[int, Selector()]
# a film of the monitor, 1 to 15
Film = Annotated[int, Selector()]
FilmNumber = Annotated[int, Range(1, 15)]
Nanometers = Annotated[float, Unit("nm")]
AngstromPerSecond = Annotated[float, Unit("A/s")]
Percent = Annotated[float, Unit("%")]
GramsPerCubicCentimeter = Annotated[float, Unit("g/cm^3")]

SENSORS = [1, 2]
FILMS = ["As is"] + [f"{i}" for i in range(1, 16)]
STX = chr(0x02)


class Device(EmptyDevice):
    """Driver for the Inficon STM-2XM rate/thickness monitor with two sensors (Sycon protocol)."""

    def __init__(self) -> None:
        """Define the port and the default variables."""
        super().__init__()

        self.shortname = "STM-2XM"

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 1,
            # So far only the 'Sycon protocol' is supported; it uses baudrate 9600 and SMDP address 16
            "baudrate": 9600,
            "bytesize": 8,
            "stopbits": 1,
            "raw_read": True,
            "raw_write": True,
        }

        self.STX = STX

        self.variables = ["Thickness1", "Rate1", "XTAL1 life"]
        self.units = ["nm", "A/s", "%"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        self.gui_parameters: dict[str, Any] = {}
        self.sensors: list[int] = [1]
        # per sensor: film as selected in the GUI ("As is" or a number), and the film number used
        self.films: dict[int, str] = {}
        self.active_films: dict[int, int] = {}
        self.model: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return per sensor: selection, film, thickness reset, density and tooling."""
        return {
            "Sensor1": True,
            "Film1": FILMS,
            "Reset thickness1": False,  # To avoid accidental resetting when recording
            "Set Density1": False,
            "Density1 in g/cm^3": "1.3",
            "Set Tooling1": False,
            "Tooling1 in %": "100.0",
            "": None,
            "Sensor2": False,
            "Film2": FILMS,
            "Reset thickness2": False,  # To avoid accidental resetting when recording
            "Set Density2": False,
            "Density2 in g/cm^3": "1.3",
            "Set Tooling2": False,
            "Tooling2 in %": "100.0",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Set thickness, rate and crystal life per selected sensor."""
        self.gui_parameters = parameters
        self.sensors = [i for i in SENSORS if parameters.get(f"Sensor{i}", i == 1)]
        self.films = {i: str(parameters.get(f"Film{i}", "As is")) for i in SENSORS}

        self.variables = []
        self.units = []
        for i in self.sensors:
            self.variables += [f"Thickness{i}", f"Rate{i}", f"XTAL{i} life"]
            self.units += ["nm", "A/s", "%"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def initialize(self) -> None:
        """Check the parameters, read the model and select or read the film of each sensor."""
        for i in self.sensors:
            if self.films[i] not in FILMS:
                msg = f"Film{i} '{self.films[i]}' is not supported. Use one of {FILMS}."
                raise ValueError(msg)
            for key in ["Density", "Tooling"]:
                if self.gui_parameters.get(f"Set {key}{i}", False):
                    self._float_parameter(i, key)

        self.model = self.get_identification()

        for i in self.sensors:
            if self.films[i] != "As is":
                self.set_film(i, int(self.films[i]))
                self.active_films[i] = int(self.films[i])
            else:
                self.active_films[i] = self.get_film(i)

    def configure(self) -> None:
        """Reset the thickness and set density and tooling of the films if selected."""
        for i in self.sensors:
            if self.gui_parameters.get(f"Reset thickness{i}", False):
                self.reset_thickness(i)
            if self.gui_parameters.get(f"Set Density{i}", False):
                self.set_film_density(self.active_films[i], self._float_parameter(i, "Density"))
            if self.gui_parameters.get(f"Set Tooling{i}", False):
                self.set_film_tooling(self.active_films[i], self._float_parameter(i, "Tooling"))

    def call(self) -> list[float]:
        """Return thickness, rate and crystal life of the selected sensors."""
        values = []
        for i in self.sensors:
            thickness = self.get_thickness(i)
            rate = self.get_rate(i)
            try:
                crystal_life = self.get_crystal_life(i)
            except ValueError:
                crystal_life = float("nan")  # returned if XTAL FAIL
            values += [thickness, rate, crystal_life]
        return values

    # --- Helpers ---

    def _float_parameter(self, sensor: int, key: str) -> float:
        """Return the density or tooling value of a sensor from the GUI as number."""
        name = f"{key}{sensor} in g/cm^3" if key == "Density" else f"{key}{sensor} in %"
        value = str(self.gui_parameters.get(name, "")).strip()
        try:
            return float(value)
        except ValueError:
            msg = f"{name} must be a number, not '{value}'."
            raise ValueError(msg) from None

    def _write_message(self, message: str) -> None:
        """Send a message framed with STX, length and checksum (Sycon protocol)."""
        length = chr(len(message))
        checksum = chr(sum(ord(char) for char in message) % 256)
        self.port.write((STX + length + message + checksum).encode("latin1"))

    def _read_answer(self) -> str:
        """Read a framed answer and return its text without the leading error code byte."""
        start = self.port.read(1)
        if start[0] != ord(STX):
            # one byte can precede the answer
            start = self.port.read(1)
            if start[0] != ord(STX):
                msg = f"{self.shortname}: the answer does not start with STX."
                raise ValueError(msg)
        length = self.port.read(1)[0]
        answer = self.port.read(length)
        self.port.read(1)  # checksum, not checked
        return answer[1:].decode("latin1")

    def _query(self, message: str) -> str:
        """Send a message and return the answer."""
        self._write_message(message)
        return self._read_answer()

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the model and version of the monitor."""
        return self._query("@")

    @command
    def set_film(self, sensor: Sensor, film: FilmNumber) -> None:
        """Set the film of a sensor."""
        self._query(f"H1,{sensor - 1}={film}")

    @command(returns=("film",), reads="setpoint")
    def get_film(self, sensor: Sensor) -> int:
        """Return the film of a sensor."""
        return int(self._query(f"G1,{sensor - 1}"))

    @command
    def set_film_density(self, film: Film, density: GramsPerCubicCentimeter) -> None:
        """Set the density of a film, 0.40 to 99.99 g/cm³."""
        self._query(f"J{film},2 = {density}")

    @command
    def set_film_tooling(self, film: Film, tooling: Percent) -> None:
        """Set the tooling of a film, 10.0 to 999.9 %."""
        self._query(f"J{film},4 = {tooling}")

    @command(kind="run")
    def reset_thickness(self, sensor: Sensor) -> None:
        """Set the thickness of a sensor to zero."""
        self._query(f"O{sensor + 1}")

    @command(returns=("thickness",), reads="measurement")
    def get_thickness(self, sensor: Sensor) -> Nanometers:
        """Return the thickness of a sensor in nm (the monitor returns kÅ)."""
        return float(self._query(f"Q2,{sensor - 1}")) * 100.0

    @command(returns=("rate",), reads="measurement")
    def get_rate(self, sensor: Sensor) -> AngstromPerSecond:
        """Return the deposition rate of a sensor in Å/s."""
        return float(self._query(f"Q17,{sensor - 1}"))

    @command(returns=("crystal_life",), reads="measurement")
    def get_crystal_life(self, sensor: Sensor) -> Percent:
        """Return the used life of the crystal of a sensor in %: 0 % is fresh, 100 % is dead."""
        return float(self._query(f"Q5,{sensor - 1}"))
