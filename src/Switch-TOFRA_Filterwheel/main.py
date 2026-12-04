# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.

# MIT License

# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)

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

# Contribution: We like to thank TU Dresden/Fred Kretschmer for providing the initial version of this driver.

# SweepMe! driver
# * Module: Switch
# * Instrument: TOFRA Filterwheel (107 series and 109 series)

from __future__ import annotations

import time
from typing import Any

import numpy as np
from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import error

POSITIONS = [str(position) for position in range(1, 13)]  # 12 filter positions
SWEEP_MODES = ["Filter", "None", "Wavelength in nm", "Energy in eV"]
# one turn of the wheel has 16 microsteps x 200 steps and holds 12 filters
MICRO_STEPS = 16
BIG_STEPS = 200
NUMBER_OF_FILTERS = 12
MOVE_RETRIES = 3
POSITION_POLL_S = 0.02
REACH_TIMEOUT_S = 3
# Planck constant in eVs times speed of light in m/s
HC_EV_M = 4.135667e-15 * 2.99792e8

# Initialization of the filter wheel according to the manual
# http://www.allmotion.com/PDF_Datasheets/Command_Set_EZHR17EN.pdf
SETUP_COMMANDS = [
    "/1j16R",  # set number of microsteps to 1/16th of one step
    "/1h10R",  # set hold current to 10 % of max current (2A)
    "/1m75R",  # set run current to 75% of of max current (2A)
    "/1V1000R",  # set slew velocity
    "/1L12R",  # set acceleration/deceleration to 12
    "/1f0R",  # set flag polarity to 0
    "/1n0R",  # disable limits
]


class Device(EmptyDevice):
    """Driver for the TOFRA filter wheels of the 107 and 109 series.

    In the sweep modes 'Wavelength in nm' and 'Energy in eV', the filter is chosen with the wavelength map selected in
    'Filter position', e.g. '3 <- 400 nm -> 2 <- 600 nm -> 4', defined in the .ini file of the driver.
    """

    def __init__(self) -> None:
        """Define the port, the variables and the filter positions, including those of the .ini file."""
        super().__init__()

        self.shortname = "TOFRA filterwheel"

        self.variables = ["Filter"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]

        self.positions = POSITIONS

        # loads from further Filter configurations from .ini that is expected in public folder "CustomFiles"
        self.positions_to_add = list(self.get_configoptions("Filter").values())

        self.port_manager = True
        self.port_types = ["COM"]

        self.port_properties = {
            "EOL": "\r\n",
            "timeout": 1.0,
            "baudrate": 9600,
        }

        self.sweepmode: str = "Filter"
        self.pos: str = "1"
        self.end_position: str = "None"
        self.pos_list: Any = np.array([1], dtype=int)
        self.filter_wavelengths: Any = np.array([], dtype=float)
        self.wavelength_to_set: float = float("nan")
        self._current_filter_position: Any = None

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Filter position": self.positions + self.positions_to_add,
            "End position": ["None", *self.positions],
            "SweepMode": SWEEP_MODES,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode, filter position or wavelength map, and end position."""
        self.sweepmode = str(parameters.get("SweepMode", "Filter"))
        self.pos = str(parameters.get("Filter position", "1"))
        self.end_position = str(parameters.get("End position", "None"))

    def connect(self) -> None:
        """Check that the motor is connected."""
        self.get_identification()

    def initialize(self) -> None:
        """Read the filter position or the wavelength map."""
        filter_readout = self.pos.replace("<", "").replace(">", "").replace("nm", "").replace(" ", "").split("-")
        try:
            self.pos_list = np.array(filter_readout[::2], dtype=int)
            self.filter_wavelengths = np.array(filter_readout[1::2], dtype=float)
        except ValueError:
            msg = f"Filter position '{self.pos}' is no filter and no map like '3 <- 400 nm -> 2'."
            raise ValueError(msg) from None

        if self.sweepmode == "None" and len(self.pos_list) > 1:
            msg = "Please use a single filter in field 'Filter position' if Sweep mode is None."
            raise ValueError(msg)

    def configure(self) -> None:
        """Set up the motor, go to the home position and, without sweep, to the value."""
        for cmd in SETUP_COMMANDS:
            self.port.write(cmd)
            self.port.read()

        self.go_home()

        if self.sweepmode == "None":  # case for set value
            self.move_to_filter(int(self.value))

        self._current_filter_position = None

    def unconfigure(self) -> None:
        """Move to the end position, unless it is 'None'."""
        if self.end_position != "None":
            self.move_to_filter(self.end_position)

    def apply(self) -> None:
        """Move to the filter of the sweep value."""
        if self.sweepmode not in ("Wavelength in nm", "Energy in eV") and str(int(self.value)) not in self.positions:
            msg = f"Filter position {int(self.value)} not in 1-12 range"
            raise ValueError(msg)

        if self.sweepmode in ("Filter", "None"):
            self.move_to_filter(int(self.value))

        elif self.sweepmode == "Wavelength in nm":
            # do not send more than three digits after decimal separator
            self.wavelength_to_set = round(float(self.value), 3)
            # the filter is the one of the wavelength interval in which the wavelength lies
            filter_to_set = self.pos_list[
                np.sum(np.array(self.filter_wavelengths, dtype=float) < self.wavelength_to_set)
            ]

            # if apply is pressed and not run, then value in "configuration box" is set,
            # otherwise the filter in accordance to the "filter position box" is set
            if self.value in self.positions:
                self.move_to_filter(int(self.value))
            else:
                self.move_to_filter(int(filter_to_set))

        elif self.sweepmode == "Energy in eV":
            # if apply is pressed and not run, then value in "Values" is not set, if "Energy in eV" is selected
            # change eV into nm and do not send more than three digits after decimal separator
            self.wavelength_to_set = round(float(HC_EV_M / (float(self.value) * 1e-9)), 3)
            filter_to_set = self.pos_list[
                np.sum(np.array(self.filter_wavelengths, dtype=float) < self.wavelength_to_set)
            ]
            self.move_to_filter(int(filter_to_set))

    def call(self) -> list[Any]:
        """Return the filter position."""
        return [self._current_filter_position]

    # --- Internal helpers ---

    def _write_position(self, motor_position: int) -> None:
        """Send the motor position in steps and read the answer."""
        self.port.write(f"/1A{motor_position}R")
        time.sleep(POSITION_POLL_S)
        self.port.read()

    def _read_position(self) -> int:
        """Return the motor position in steps."""
        self.port.write("/1?0")
        answer = self.port.read()
        return int(answer[4:-1])

    def _reach_position(self, motor_position: int) -> None:
        """Wait until the motor reaches a position in steps."""
        start_time = time.time()
        while self._read_position() != motor_position:
            time.sleep(POSITION_POLL_S)
            if time.time() - start_time > REACH_TIMEOUT_S:
                msg = "Unable to reach new filter position within timeout"
                raise TimeoutError(msg)

    def _set_filter(self, filter_number: int | str) -> int:
        """Move to a filter and return its motor position in steps."""
        motor_position = int(MICRO_STEPS * BIG_STEPS / NUMBER_OF_FILTERS * (int(filter_number) - 1))
        self._write_position(motor_position)
        return motor_position

    # --- Commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the motor identity."""
        self.port.write("/1&")
        return self.port.read()

    @command
    def move_to_filter(self, filter_number: int) -> None:
        """Move to a filter, 1 to 12; the move is retried up to three times if the position is not reached."""
        for _ in range(MOVE_RETRIES):
            motor_position = self._set_filter(filter_number)
            try:
                self._reach_position(motor_position)
                break
            except Exception:  # the move is retried
                error("Unable to reach new filter position")

        self._current_filter_position = filter_number

    @command(kind="run")
    def go_home(self) -> None:
        """Move to the home position, which is filter 1."""
        self.port.write("/1Z30000R")
        self.port.read()
        self._reach_position(0)
        time.sleep(POSITION_POLL_S)

    @command
    def set_position(self, motor_position: int) -> None:
        """Move the motor to a position in steps."""
        self._write_position(int(motor_position))

    @command(returns=("motor_position",), reads="measurement")
    def get_position(self) -> int:
        """Return the motor position in steps."""
        return self._read_position()
