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

# Contribution: We like to thank TU Dresden/Jakob Wolansky for providing the initial version of this driver.

# SweepMe! driver
# * Module: Switch
# * Instrument: Thorlabs FW102C

from __future__ import annotations

import re
from typing import Annotated, Any

from pysweepme.commands import Range, command
from pysweepme.EmptyDeviceClass import EmptyDevice

FilterPosition = Annotated[int, Range(1, 12)]

FILTER_POSITIONS = [str(i) for i in range(1, 13)]
SWEEP_MODES = ["Position", "None", "Wavelength in nm", "Energy in eV"]
# Planck constant in eVs times speed of light in m/s, to convert a photon energy in eV to a wavelength
PLANCK_TIMES_LIGHT_SPEED = 4.135667e-15 * 2.99792e8


class Device(EmptyDevice):
    """Driver for the Thorlabs FW102C motorized filter wheel, selecting filters by position, wavelength or energy."""

    def __init__(self) -> None:
        """Define the port, the variables and load filter configurations from the configuration file."""
        super().__init__()

        self.shortname = "FW102C"

        self.variables = ["Position"]
        self.units = ["#"]
        self.plottype = [True]
        self.savetype = [True]

        self.filter_positions = FILTER_POSITIONS
        # further filter configurations from Switch-Thorlabs_FW102C.ini that is expected in the folder "CustomFiles"
        self.positions_to_add = list(self.get_configoptions("Filter").values())

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "EOLwrite": "\r",
            "timeout": 2,
            "baudrate": 115200,
        }

        self.sweepmode: str = "Position"
        self.pos: Any = "1"
        self.end_position: str = "None"
        self.pos_list: list[int] = []
        self.filter_wavelengths: list[float] = []
        self.positions: list[int] = list(range(1, 13))
        self.last_position: int = 0
        self.wavelength_to_set: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the filter positions, including those of the configuration file, home position and sweep modes."""
        return {
            "Filter position": self.filter_positions + self.positions_to_add,
            "Home position": ["None", *self.filter_positions],
            "SweepMode": SWEEP_MODES,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode, filter position or filter configuration and home position."""
        self.sweepmode = str(parameters.get("SweepMode", "Position"))
        self.pos = parameters.get("Filter position", "1")
        self.end_position = str(parameters.get("Home position", "None"))

    def initialize(self) -> None:
        """Read the number of filter positions and check the home position."""
        number_filters = self.get_position_count()
        self.positions = list(range(1, number_filters + 1))

        if self.end_position != "None" and int(self.end_position) not in self.positions:
            msg = f"Filter end position {int(self.end_position)} must be in range 1-{self.positions[-1]}"
            raise ValueError(msg)

    def configure(self) -> None:
        """Parse the filter configuration, read the position and set the filter position if Sweep mode is None."""
        if self.sweepmode not in SWEEP_MODES:
            msg = f"Sweep mode '{self.sweepmode}' is not supported. Use one of {SWEEP_MODES}."
            raise ValueError(msg)

        # a filter configuration like '3 <- 680 nm -> 2 <- 1030 nm -> 4': slots and the wavelengths between them
        filter_readout = str(self.pos).replace("<", "").replace(">", "").replace("nm", "").replace(" ", "").split("-")
        try:
            self.pos_list = [int(slot) for slot in filter_readout[::2]]
            self.filter_wavelengths = [float(wavelength) for wavelength in filter_readout[1::2]]
        except ValueError:
            msg = f"Filter position '{self.pos}' is neither a position nor a filter configuration."
            raise ValueError(msg) from None

        self.last_position = self.get_position()

        if self.sweepmode == "None":
            self.pos = int(self.pos)
            if self.pos not in self.positions:
                msg = f"Filter position {self.pos} not in range 1-{self.positions[-1]}"
                raise ValueError(msg)
            self.set_position(self.pos)

    def unconfigure(self) -> None:
        """Move to the home position if one is selected."""
        if self.end_position != "None":
            self.set_position(int(self.end_position))

    def apply(self) -> None:
        """Set the filter position, directly or as the filter of the wavelength or energy to set."""
        # This can happen if the Configuration field is used.
        if self.value == "":
            msg = "Empty string received. Probably you need to enter a value in the Test section of the module."
            raise ValueError(msg)

        self.value = float(self.value)

        if self.sweepmode in ["Position", "None"]:
            self.value = int(self.value)
            if self.value not in self.positions:
                msg = f"Filter position {self.value} not in range 1-{self.positions[-1]}"
                raise ValueError(msg)
            self.set_position(self.value)

        elif self.sweepmode == "Wavelength in nm":
            # do not send more than three digits after decimal separator
            self.wavelength_to_set = round(float(self.value), 3)
            filter_to_set = self._filter_for_wavelength(self.wavelength_to_set)
            # if apply is pressed and not run, then value in "configuration box" is set, otherwise the filter in
            # accordance to the "filter position box" is set
            if int(self.value) in self.positions:
                self.set_position(int(self.value))
            else:
                self.set_position(filter_to_set)

        elif self.sweepmode == "Energy in eV":
            # if apply is pressed and not run, then value in "Values" is not set, if "Energy in eV" is selected
            # change eV into nm, with not more than three digits after decimal separator
            self.wavelength_to_set = round(float(PLANCK_TIMES_LIGHT_SPEED / (float(self.value) * 1e-9)), 3)
            self.set_position(self._filter_for_wavelength(self.wavelength_to_set))

        # The position is queried as the instrument answers when the new position is reached. The answer is read in
        # reach().
        self._request_position()

    def reach(self) -> None:
        """Read the answer of the position query sent in apply(), which arrives when the position is reached."""
        # reach() is only performed if apply() is called, so an answer is expected in the buffer
        self.last_position = self._parse_answer(self.port.read(), "pos?")

    def call(self) -> list[int]:
        """Return the filter position."""
        return [self.last_position]

    # --- Helpers ---

    def _filter_for_wavelength(self, wavelength: float) -> int:
        """Return the filter slot of a wavelength: the slot after the last configured wavelength below it."""
        index = sum(1 for filter_wavelength in self.filter_wavelengths if filter_wavelength < wavelength)
        return self.pos_list[index]

    def _request_position(self) -> None:
        """Send the position query whose answer is read in reach()."""
        self.port.write("pos?")

    @staticmethod
    def _parse_answer(answer: str, query: str) -> int:
        """Return the number in an answer that echoes the query first, e.g. 3 for the echo 'pos?' and '3'."""
        start = answer.find(query)
        rest = answer[start + len(query) :] if start >= 0 else answer
        match = re.search(r"\d+", rest)
        if match is None:
            msg = f"FW102C: no number in the answer '{answer}' to '{query}'."
            raise ValueError(msg)
        return int(match.group())

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the filter wheel."""
        return self.port.query("*idn?")

    @command(returns=("position_count",), reads="state")
    def get_position_count(self) -> int:
        """Return the number of filter positions, 6 or 12."""
        return self._parse_answer(self.port.query("pcount?"), "pcount?")

    @command
    def set_position(self, position: FilterPosition) -> None:
        """Move the filter wheel to a position."""
        self.port.write(f"pos={int(position)}")

    @command(returns=("position",), reads="setpoint")
    def get_position(self) -> int:
        """Return the filter position."""
        return self._parse_answer(self.port.query("pos?"), "pos?")
