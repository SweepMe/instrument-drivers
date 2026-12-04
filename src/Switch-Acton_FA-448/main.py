# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2024-2026 SweepMe! GmbH (sweep-me.net)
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

# Contribution: We like to thank TU Dresden/Jakob Wolansky for providing the initial version of this driver.

# SweepMe! driver
# * Module: Switch
# * Instrument: Acton FA-448

"""SweepMe! driver for the Acton FA-448 six position filter wheel."""

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# Filter positions 1 to 6 (manual, FILTER command)
FilterPosition = Annotated[int, Unit("#"), Range(1, 6)]

# The filter positions as offered in the GUI
POSITIONS: list[str] = ["1", "2", "3", "4", "5", "6"]

# SweepMode options
POSITION = "Position"
NO_SWEEP = "None"
WAVELENGTH = "Wavelength in nm"
ENERGY = "Energy in eV"

# Sweep values below this wavelength in nm or above this energy in eV are probably of the other quantity
WAVELENGTH_ENERGY_LIMIT = 10

# Constants to convert a photon energy in eV into a wavelength in nm
SPEED_OF_LIGHT = 2.99792e8  # in m/s
PLANCK_CONSTANT = 4.135667e-15  # in eV s


def parse_filter_position(filter_position: str) -> tuple[list[int], list[float]]:
    """Return the filter slots and the wavelengths in nm between them of a 'Filter position' option.

    Args:
        filter_position: A single slot such as '3', or slots and wavelengths such as '3 <- 680 nm -> 2 <- 1030 nm -> 4'.

    Returns:
        The filter slots and the wavelengths at which the slot changes.
    """
    fields = filter_position.replace("<", "").replace(">", "").replace("nm", "").replace(" ", "").split("-")
    try:
        slots = [int(field) for field in fields[::2]]
        wavelengths = [float(field) for field in fields[1::2]]
    except ValueError as e:
        msg = (
            f"Filter position '{filter_position}' is neither a filter position nor of the form "
            f"'slot <- wavelength nm -> slot', e.g. '3 <- 680 nm -> 2'."
        )
        raise ValueError(msg) from e
    return slots, wavelengths


class Device(EmptyDevice):
    """Driver for the Acton FA-448 filter wheel with its filter controller.

    The user documentation is in doc/description.md.
    """

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "FA-448"

        self.variables = ["Position"]
        self.units = ["#"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB", "COM"]
        self.port_properties = {
            "GPIB_EOLwrite": "\r",
            "timeout": 10.0,
        }

        # GUI parameters as chosen by the user, converted in 'configure'
        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = POSITION
        self.filter_position: str = "1"
        self.home_position: str = "None"
        self.apply_value: str = ""

        # Converted in 'configure': the filter slots and the wavelengths in nm at which the slot changes
        self.filter_slots: list[int] = [1]
        self.filter_wavelengths: list[float] = []

        # Answer of the controller to the last '?Filter' of the measure phase
        self.answer: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the fields that are shown in the graphical user interface.

        Further 'Filter position' options are read from the section [Filter] of the file Switch-Acton_FA-448.ini in
        the folder 'CustomFiles' of the public SweepMe! folder.
        """
        del parameters
        configured_positions = list(self.get_configoptions("Filter").values())
        return {
            "Filter position": POSITIONS + configured_positions,
            "Home position": ["None", *POSITIONS],
            "SweepMode": [POSITION, NO_SWEEP, WAVELENGTH, ENERGY],
            "Configuration": "",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; they are converted in 'configure'."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", POSITION)
        self.filter_position = parameters.get("Filter position", "1")
        self.home_position = parameters.get("Home position", "None")
        # The field 'Value' of the Test section of the Switch module
        self.apply_value = parameters.get("Configuration", "")

    def connect(self) -> None:
        """Ask for the filter position to find out early whether the controller answers."""
        self.get_filter_position()

    def disconnect(self) -> None:
        """Nothing to do, the port manager closes the port."""

    def initialize(self) -> None:
        """Nothing to do, the controller keeps track of the filter position."""

    def deinitialize(self) -> None:
        """Move the filter wheel to the home position, if one is selected."""
        self._go_to_home_position()

    def configure(self) -> None:
        """Convert and check the GUI parameters."""
        self.filter_slots, self.filter_wavelengths = parse_filter_position(str(self.filter_position))

        if len(str(self.apply_value)) > 1:
            msg = (
                f"Please enter a single filter position in the field 'Value' of the Test section, "
                f"not '{self.apply_value}'."
            )
            raise ValueError(msg)

        if self.sweep_mode == NO_SWEEP and len(self.filter_slots) > 1:
            msg = (
                f"Please select a single filter in the field 'Filter position' if Sweep mode is None, "
                f"not '{self.filter_position}'."
            )
            raise ValueError(msg)

    def unconfigure(self) -> None:
        """Move the filter wheel to the home position, if one is selected."""
        self._go_to_home_position()

    def apply(self) -> None:
        """Move the filter wheel to the position that belongs to the sweep value."""
        if self.sweep_mode == WAVELENGTH:
            self.set_filter_position(self._get_filter_for_wavelength())

        elif self.sweep_mode == ENERGY:
            self.set_filter_position(self._get_filter_for_energy())

        else:
            filter_position = self._get_position_from_value()
            if self.sweep_mode in (POSITION, NO_SWEEP):
                self.set_filter_position(filter_position)

        # confirm the latest command
        self.get_filter_position()

    def reach(self) -> None:
        """Make sure that the new filter is reached before the next measurement is done."""
        self.get_filter_position()

    def measure(self) -> None:
        """Ask for the filter position."""
        self.answer = self.get_filter_position()

    def call(self) -> str:
        """Return the answer of the controller to '?Filter'."""
        return self.answer

    # Helpers of the semantic functions

    def _go_to_home_position(self) -> None:
        """Initialize the filter wheel, then move it to the home position, unless the home position is 'None'."""
        if self.home_position == "None":
            return

        # FHOME moves to the first filter position and initializes the position counter of the controller
        self.home_filter_wheel()
        self.get_filter_position()

        self.set_filter_position(int(self.home_position))
        self.get_filter_position()

    def _get_position_from_value(self) -> int:
        """Return the sweep value as filter position, raising if it is not one of 1 to 6."""
        try:
            filter_position = int(self.value)
        except (TypeError, ValueError) as e:
            msg = f"Filter position {self.value!r} is not a whole number in the range 1 to 6."
            raise ValueError(msg) from e

        if str(filter_position) not in POSITIONS:
            msg = f"Filter position {filter_position} not in 1-6 range."
            raise ValueError(msg)

        return filter_position

    def _get_filter_for_wavelength(self) -> int:
        """Return the filter slot for the sweep value in nm, or the position entered for the Apply button."""
        # The Apply button hands over the text of the field 'Value', which is a filter position
        if self.value in POSITIONS:
            return int(self.value)

        wavelength = float(self.value)
        if wavelength < WAVELENGTH_ENERGY_LIMIT:
            msg = "Check sweepmode. Wavelength expected, but probably energy or position received."
            raise ValueError(msg)

        # do not use more than three digits after the decimal separator
        return self._get_slot(round(wavelength, 3))

    def _get_filter_for_energy(self) -> int:
        """Return the filter slot for the sweep value in eV."""
        energy = float(self.value)
        if energy > WAVELENGTH_ENERGY_LIMIT:
            msg = "Check sweepmode. Energy expected, but probably wavelength received."
            raise ValueError(msg)

        # convert eV into nm, using not more than three digits after the decimal separator
        wavelength = round(float(PLANCK_CONSTANT * SPEED_OF_LIGHT / (energy * 1e-9)), 3)
        return self._get_slot(wavelength)

    def _get_slot(self, wavelength: float) -> int:
        """Return the filter slot of the wavelength in nm, from the wavelengths at which the slot changes."""
        index = sum(1 for limit in self.filter_wavelengths if limit < wavelength)
        return self.filter_slots[index]

    # Communication commands

    @command
    def set_filter_position(self, filter_position: FilterPosition) -> None:
        """Move the filter wheel to the given filter position along the shortest way."""
        self.port.write(f"{filter_position} Filter")

    @command(returns=("filter_position",), reads="setpoint")
    def get_filter_position(self) -> str:
        """Return the answer of the controller to '?Filter', which holds the current filter position."""
        return self.port.query("?Filter")

    @command
    def home_filter_wheel(self) -> None:
        """Move the filter wheel to the first filter position and initialize the position counter (FHOME)."""
        self.port.write("FHOME")
