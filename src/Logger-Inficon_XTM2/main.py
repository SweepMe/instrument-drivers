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

# SweepMe! driver
# * Module: Logger
# * Instrument: Inficon XTM/2

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# a film (process) of the monitor, 1 to 9
Film = Annotated[int, Selector()]
FilmNumber = Annotated[int, Range(1, 9)]
Nanometers = Annotated[float, Unit("nm")]
AngstromPerSecond = Annotated[float, Unit("A/s")]
Percent = Annotated[float, Unit("%")]
GramsPerCubicCentimeter = Annotated[float, Unit("g/cm^3")]

FILMS = ["As is"] + [f"{i}" for i in range(1, 10)]


class Device(EmptyDevice):
    """Driver for the Inficon XTM/2 deposition monitor: thickness, rate, tooling, density and crystal life."""

    def __init__(self) -> None:
        """Define the port and the returned variables."""
        super().__init__()

        self.shortname = "XTM2"

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 1,
            "baudrate": 9600,
            "bytesize": 8,
            "stopbits": 1,
            "EOL": chr(6),
        }

        self.variables = ["Thickness", "Rate", "Tooling", "Density", "Xtal life"]
        self.units = ["nm", "A/s", "%", "g/cm^3", "%"]
        self.plottype = [True] * 5
        self.savetype = [True] * 5

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.init_reset_thickness: bool = True
        self.film: str = "As is"
        self.set_density: bool = False
        self.density: float = 1.3
        self.set_tooling: bool = False
        self.tooling: float = 100.0
        self.active_film: int = 1

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Reset thickness": True,
            "Channel": FILMS,
            "Set density": False,
            "Density in g/cm³": "1.3",
            "Set tooling": False,
            "Tooling in %": "100.0",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts them."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.init_reset_thickness = bool(parameters.get("Reset thickness", True))
        self.film = str(parameters.get("Channel", "As is"))
        self.set_density = bool(parameters.get("Set density", False))
        self.set_tooling = bool(parameters.get("Set tooling", False))

    def initialize(self) -> None:
        """Check that the monitor answers."""
        self.get_identification()

    def configure(self) -> None:
        """Reset the thickness, select the film and set its density and tooling if selected."""
        if self.film not in FILMS:
            msg = f"Channel '{self.film}' is not supported. Use one of {FILMS}."
            raise ValueError(msg)
        self.density = float(self.gui_parameters.get("Density in g/cm³", "1.3"))
        self.tooling = float(self.gui_parameters.get("Tooling in %", "100.0"))

        # Without the reset, a running experiment can be observed without resetting the values
        if self.init_reset_thickness:
            self.reset_thickness()

        # the active film is read once and must not be changed during the run
        if self.film != "As is":
            self.set_active_film(int(self.film))
        self.active_film = self.get_active_film()

        if self.set_density:
            self.set_film_density(self.active_film, self.density)
        if self.set_tooling:
            self.set_film_tooling(self.active_film, self.tooling)

    def call(self) -> list[float]:
        """Return thickness, rate, tooling, density and crystal life."""
        return [
            self.get_thickness(),
            self.get_rate(),
            self.get_film_tooling(self.active_film),
            self.get_film_density(self.active_film),
            self.get_xtal(),
        ]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the model of the monitor (hello command H), e.g. XTM/2."""
        return self.port.query("H")

    @command(returns=("active_film",), reads="setpoint")
    def get_active_film(self) -> int:
        """Return the number of the active film."""
        return int(self.port.query("Q 6"))

    @command
    def set_active_film(self, active_film: FilmNumber) -> None:
        """Set the active film."""
        self.port.query(f"U 6 {active_film}")

    @command
    def set_shutter(self, shutter_open: bool) -> None:
        """Open or close the shutter."""
        self.port.write("R0" if shutter_open else "R1")
        self.port.read(1)

    @command(kind="run")
    def reset_thickness(self) -> None:
        """Set the thickness to zero."""
        self.port.write("R4")
        self.port.read(1)

    @command(kind="run")
    def reset_timer(self) -> None:
        """Set the timer to zero."""
        self.port.write("R5")
        self.port.read(1)

    @command(returns=("thickness",), reads="measurement")
    def get_thickness(self) -> Nanometers:
        """Return the thickness in nm (the monitor returns kÅ)."""
        return float(self.port.query("S2")) * 100

    @command(returns=("rate",), reads="measurement")
    def get_rate(self) -> AngstromPerSecond:
        """Return the deposition rate in Å/s."""
        return float(self.port.query("S1"))

    @command(returns=("crystal_life",), reads="measurement")
    def get_xtal(self) -> Percent:
        """Return the crystal life in %, where 100 % is fresh and 0 % is dead, as in the other QCM drivers."""
        return 100 - float(self.port.query("S5"))

    @command(returns=("tooling",), reads="setpoint")
    def get_film_tooling(self, film: Film) -> Percent:
        """Return the tooling of a film in %."""
        return float(self.port.query(f"Q 0 {film}"))

    @command
    def set_film_tooling(self, film: Film, tooling: Percent) -> None:
        """Set the tooling of a film in %."""
        self.port.query(f"U 0 {film} {tooling}")

    @command(returns=("density",), reads="setpoint")
    def get_film_density(self, film: Film) -> GramsPerCubicCentimeter:
        """Return the density of a film in g/cm³."""
        return float(self.port.query(f"Q 3 {film}"))

    @command
    def set_film_density(self, film: Film, density: GramsPerCubicCentimeter) -> None:
        """Set the density of a film in g/cm³."""
        self.port.query(f"U 3 {film} {density}")
