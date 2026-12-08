# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2023-2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: WaferProber
# * Instrument: Cascade Nucleus

"""SweepMe! driver for wafer probers controlled by the Cascade Microtech Nucleus software."""

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import CommandError, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug, error

# What the communication commands take and answer
Millimeters = Annotated[float, Unit("mm")]


class Device(EmptyDevice):
    """Driver for wafer probers controlled by the Cascade Microtech Nucleus software."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Nucleus"
        self.variables = ["Die", "Die x", "Die y", "Subsite", "x", "y", "z"]
        self.units = ["", "", "", "", "mm", "mm", "mm"]
        self.plottype = [True, True, True, True, True, True, True]
        self.savetype = [True, True, True, True, True, True, True]

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "timeout": 10,  # 10 s should be enough to reach a new die or subsite
        }

        # Device ID of the chuck on Elite Series, Summit 12000-Series, S300 and Alessi 6100
        self.DevID = "2"

        self.port_string: str = ""

        # handed over by the WaferProber module before apply(): "Wafer", "Die", "Subsite", "NextWafer", ...
        self.sweepvalues: dict[str, Any] = {}

        # position reached in apply()
        self.die_real_index: int = 0
        self.die_x: int = 0
        self.die_y: int = 0
        self.current_subsite_index: int = 0
        self.current_x: float = float("nan")
        self.current_y: float = float("nan")
        self.current_z: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI parameters; the WaferProber module provides all fields itself."""
        del parameters
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the values of the GUI parameters."""
        self.port_string = parameters.get("Port", "")

    def connect(self) -> None:
        """Select the SUMMIT command set and the 'COMPLETE' response after each operation."""
        self.enable_summit_mode()
        self.enable_completion_response()

    def initialize(self) -> None:
        """Query the identification of the prober.

        *rst is not sent: it is unclear which parameters it resets, in the worst case the whole probe plan.
        """
        identification = self.get_identification()
        debug(f"Identification nucleus: {identification}")

    def configure(self) -> None:
        """Separate the contacts if needed and write the loaded probe plan file to the logbook."""
        self._separate_if_contacted()

        probeplan_file = self.get_probeplan_file()
        self.message_log(f"Wafer map {probeplan_file} loaded")

    def unconfigure(self) -> None:
        """Separate the contacts if they are still in contact."""
        self._separate_if_contacted()

    def apply(self) -> None:
        """Separate, move to the new die and subsite, contact, and read the position reached."""
        die_x, die_y, subsite_index = self._target_from_sweep_values()
        self.current_subsite_index = subsite_index

        self._separate_if_contacted()
        self.move_to_location(die_x, die_y, subsite_index)
        self.move_to_contact()

        self.message_log(f"Position {self.value} reached")

        self.die_x, self.die_y = self.get_die_coordinates()
        self.die_real_index = self.get_die_index()
        # shown as coordinates in the GUI of the WaferProber module
        self.current_x, self.current_y, self.current_z = self.get_position()

    def call(self) -> list[int | float]:
        """Return die index, die coordinates, subsite index and chuck position."""
        return [
            int(self.die_real_index),
            int(self.die_x),
            int(self.die_y),
            int(self.current_subsite_index),
            self.current_x,
            self.current_y,
            self.current_z,
        ]

    # --- Hooks of the WaferProber module ---

    # check_driver: ignore DC004 - a hook of the WaferProber module (Update button)
    def get_probeplan(self) -> tuple[list[str], list[str], list[str]]:
        """Return the wafers, the dies marked for testing as 'x,y' and the active subsites as 'index#label'."""
        wafers: list[str] = []
        dies: list[str] = []
        subsites: list[str] = []

        try:
            number_dies = self.get_number_of_test_dies()
        except ValueError as exc:
            # without a loaded probe plan, the answer is empty or 'None' and no die is added
            error(f"No dies have been found. {exc} Please check whether dies are selected.")
            number_dies = 0

        dies.extend(self.get_die_location(die_index) for die_index in range(1, number_dies + 1))

        try:
            number_subsites = self.get_number_of_subsites()
        except ValueError as exc:
            # the answer without a loaded probe plan is not described in the manual; no subsite is added
            error(f"No subsites have been found. {exc} Please check whether subsites are selected.")
            number_subsites = 0

        for subsite_index in range(number_subsites):
            if self.is_subsite_active(subsite_index):
                label = self.get_subsite_label(subsite_index)
                # 'COMPLETE' means the subsite has no label
                subsites.append(f"{subsite_index}#{label}" if label != "COMPLETE" else f"{subsite_index}")

        return wafers, dies, subsites

    # check_driver: ignore DC004 - a hook of the WaferProber module ('Current wafer')
    def get_current_wafer(self) -> str:
        """Return the current wafer; empty, as the driver does not handle wafers."""
        return ""

    # check_driver: ignore DC004 - a hook of the WaferProber module ('Current die')
    def get_current_die(self) -> str:
        """Return the current die as 'x,y'."""
        die_test_index = self.get_die_test_index()
        return self.get_die_location(die_test_index)

    # check_driver: ignore DC004 - a hook of the WaferProber module ('Current subsite')
    def get_current_subsite(self) -> str:
        """Return the current subsite as 'index#label', or 'index' if it has no label."""
        subsite_index = self.get_subsite_index()
        label = self.get_subsite_label(subsite_index)
        # 'COMPLETE' means the subsite has no label
        return f"{subsite_index}#{label}" if label != "COMPLETE" else f"{subsite_index}"

    # --- Communication commands ---

    @command
    def enable_summit_mode(self) -> None:
        """Select the SUMMIT command set, the standard SCPI command set of Nucleus."""
        self.port.write("$:set:mode summit")

    @command
    def enable_completion_response(self) -> None:
        """Let Nucleus send 'COMPLETE' after each operation that completed without error."""
        self.port.write("$:set:resp ON")

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the prober."""
        self.port.write("*idn?")
        return self.port.read()

    @command(returns=("probeplan_file",), reads="state")
    def get_probeplan_file(self) -> str:
        """Return the file name of the loaded probe plan."""
        self.port.write(f":prob:load? {self.DevID}")
        return self.port.read()

    @command(returns=("number_of_test_dies",), reads="state")
    def get_number_of_test_dies(self) -> int:
        """Return the number of dies marked for testing in the active probe plan."""
        self.port.write(f":prob:ntes? {self.DevID}")
        answer = self.port.read()
        try:
            return int(answer)
        except ValueError:
            msg = f"Response was '{answer}' which cannot be interpreted as integer."
            raise ValueError(msg) from None

    @command(returns=("die_location",), reads="state")
    def get_die_location(self, die_index: int) -> str:
        """Return the location of the die with the given test index as 'x,y'."""
        self.port.write(f":prob:die:loc? {die_index}")
        return self.port.read().replace(" ", ",")

    @command(returns=("number_of_subsites",), reads="state")
    def get_number_of_subsites(self) -> int:
        """Return the total number of subsites, active or not."""
        self.port.write(":prob:subs:tot?")
        answer = self.port.read()
        try:
            return int(answer)
        except ValueError:
            msg = f"Response was '{answer}' which cannot be interpreted as integer."
            raise ValueError(msg) from None

    @command(returns=("subsite_active",), reads="state")
    def is_subsite_active(self, subsite_index: int) -> bool:
        """Return whether the subsite with the given index is marked for testing."""
        self.port.write(f":prob:set:subs:lab:act? {subsite_index}")
        return self.port.read() == "ON"

    @command(returns=("subsite_label",), reads="state")
    def get_subsite_label(self, subsite_index: int) -> str:
        """Return the label of the subsite with the given index; 'COMPLETE' if it has none."""
        self.port.write(f":prob:subs:lab? {subsite_index}")
        return self.port.read()

    @command(returns=("die_test_index",), reads="state")
    def get_die_test_index(self) -> int:
        """Return the test index of the current die (:mov:prob:abs:ind?)."""
        self.port.write(":mov:prob:abs:ind?")
        return int(self.port.read())

    @command(returns=("die_index",), reads="state")
    def get_die_index(self) -> int:
        """Return the index of the current die (:mov:prob:abs:index?)."""
        self.port.write(":mov:prob:abs:index?")
        return int(self.port.read())

    @command(returns=("subsite_index",), reads="setpoint")
    def get_subsite_index(self) -> int:
        """Return the index of the current subsite."""
        self.port.write(":mov:prob:abs:subs?")
        return int(self.port.read())

    @command(returns=("die_x", "die_y"), reads="setpoint")
    def get_die_coordinates(self) -> tuple[int, int]:
        """Return the x and y index of the current die."""
        self.port.write(":mov:prob:abs:die?")
        die_xy = self.port.read().split()
        return int(die_xy[0]), int(die_xy[1])

    @command(returns=("x", "y", "z"), reads="state")
    def get_position(self) -> tuple[Millimeters, Millimeters, Millimeters]:
        """Return the absolute chuck position."""
        self.port.write(f":mov:abs? {self.DevID}")
        coordinates = self.port.read().split()
        # the prober answers in um
        return float(coordinates[0]) / 1000.0, float(coordinates[1]) / 1000.0, float(coordinates[2]) / 1000.0

    @command(returns=("contacted",), reads="state")
    def is_contacted(self) -> bool:
        """Return whether the probes are in contact with the wafer."""
        self.port.write(f":move:cont? {self.DevID}")
        return self.port.read() == "TRUE"

    @command
    def move_to_separation(self) -> None:
        """Lower the chuck to separation height and check that the contacts are separated."""
        self.port.write(f":mov:sep {self.DevID}")
        self._read_complete()
        self.port.write(f":move:cont? {self.DevID}")
        if self.port.read() == "TRUE":
            msg = "Separation did not succeed. Please take care to separate the contacts before you continue."
            raise CommandError(msg)

    @command
    def move_to_contact(self) -> None:
        """Raise the chuck to contact height and check that the contacts are made."""
        self.port.write(f":mov:cont {self.DevID}")
        self._read_complete()
        self.port.write(f":mov:cont? {self.DevID}")
        if self.port.read() != "TRUE":
            msg = "Contacting did not succeed. Please take care to separate the contacts before you continue."
            raise CommandError(msg)

    @command
    def move_to_location(self, die_x: int, die_y: int, subsite_index: int) -> None:
        """Move to the die with the given x and y index and to the subsite with the given index."""
        self.port.write(f":mov:prob:abs:loc {die_x} {die_y} {subsite_index}")
        self._read_complete()

    # --- Helpers ---

    def _read_complete(self) -> None:
        """Read the answer of an operation and raise if it is not 'COMPLETE'."""
        status = self.port.read()
        if status != "COMPLETE":
            msg = f"Nucleus answered '{status}' instead of 'COMPLETE'."
            raise CommandError(msg, code=status)

    def _separate_if_contacted(self) -> None:
        """Separate the contacts if the probes are in contact."""
        if self.is_contacted():
            self.move_to_separation()

    def _target_from_sweep_values(self) -> tuple[int, int, int]:
        """Return die x, die y and subsite index of the next position.

        The WaferProber module hands them over in self.sweepvalues ('Die' as 'x,y', 'Subsite' as 'index#label').
        Without it, as in a script, self.value is parsed in the form 'Die[<x>,<y>]_Sub[<subsite index>#<label>]'.
        """
        die = self.sweepvalues.get("Die") if isinstance(self.sweepvalues, dict) else None
        subsite = self.sweepvalues.get("Subsite") if isinstance(self.sweepvalues, dict) else None

        if die is not None or subsite is not None:
            if die is None or subsite is None:
                msg = (
                    "Each position needs a die and a subsite. Select dies and subsites in the probe plan tables, or "
                    "'Current die' and 'Current subsite'."
                )
                raise ValueError(msg)
            die_x, die_y = str(die).split(",")
            subsite_index = str(subsite).split("#")[0]
        else:
            if not isinstance(self.value, str):
                msg = "Sweep value must be a string of the form 'Die[<x>,<y>]_Sub[<subsite index>#<label>]'."
                raise ValueError(msg)
            split_index = self.value.find("_Sub")
            die_x, die_y = self.value[:split_index][4:-1].split(",")
            subsite_index = self.value[split_index + 1 :][4:-1].split("#")[0]

        return int(die_x), int(die_y), int(subsite_index)
