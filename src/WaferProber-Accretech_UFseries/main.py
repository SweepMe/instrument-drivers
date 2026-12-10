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
# * Module: WaferProber
# * Instrument: Accretech UF series

from __future__ import annotations

import os
from typing import Any

import numpy as np
from pysweepme import load_source
from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from pysweepme.FolderManager import addFolderToPATH

addFolderToPATH()

# direct import by path via pysweepme's load_source helper
_driver_folder = os.path.dirname(os.path.abspath(__file__))  # noqa: PTH100, PTH120
_accretech_uf_path = _driver_folder + os.sep + r"libs\accretech_uf.py"
accretech_uf = load_source("accretech_uf", _accretech_uf_path)

# the wafer status code of a wafer that is on the chuck ("During probing")
WAFER_ON_CHUCK_STATUS = 3

# the largest distance in µm between the requested and the reached subsite position
SUBSITE_POSITION_TOLERANCE = 5

# the status byte "Abnormal end of commands", with which a movement can end instead of its normal status byte
ABNORMAL_END_STATUS = 99


class Device(EmptyDevice):
    """Driver for the Accretech UF series wafer probers, controlled via GPIB."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Accretech"
        # the unit of X and Y is either µm or 1e-4 inch, depending on the system settings of the prober
        self.variables = ["Wafer ID", "Wafer", "Die x", "Die y", "X", "Y"]
        self.units = ["", "", "", "", "", ""]
        self.plottype = [False, True, True, True, True, True]
        self.savetype = [True, True, True, True, True, True]

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "timeout": 5,  # only for write&read messages, SRQ&STB commands have own timeout
            "GPIB_EOLwrite": "\r\n",
            "GPIB_EOLread": "\r\n",
        }

        # the AccretechProber instance of the libs helper that handles all communication, created in connect()
        self.prober: Any = None
        self.verbosemode: bool = True
        self.unique_identifier: str = ""

        # GUI parameters
        self.port_str: str = ""
        self.sweep_value_wafer: str = "Wafer table"
        self.sweep_value_die: str = "Die table"
        self.sweep_value_subsite: str = "Subsite table"

        # set by the WaferProber module when the user clicks "Go to next wafer" or "Go to next die"
        self.skip_wafer: bool = False
        self.skip_die: bool = False

        # state of the run
        self.last_wafer: list[str] | None = None
        self.last_wafer_str: str = ""
        self.last_wafer_id: str = ""
        self.last_die: list[str] | None = None
        self.last_die_str: str = ""
        self.last_sub: tuple[int, int] = (0, 0)
        self.last_sub_str: str = ""
        # absolute position of the start position of the current die
        self.current_die_position: tuple[Any, Any] = (None, None)
        # last absolute position
        self.last_position: tuple[Any, Any] = (None, None)
        self.die_x: int | float = float("nan")
        self.die_y: int | float = float("nan")

        # Set != "" in case an exception happens in the apply phase. In this case, the wafer is not unloaded and the
        # exception step tells the user whether the exception happened when the wafer, the die, or the subsite was
        # changed.
        self.exception_step_during_apply: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults; the WaferProber module provides the fields."""
        return {
            "SweepValueWafer": "Wafer table",
            "SweepValueDie": "Die table",
            "SweepValueSubsite": "Subsite table",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters."""
        self.port_str = parameters.get("Port", "")
        self.sweep_value_wafer = parameters.get("SweepValueWafer", "Wafer table")
        self.sweep_value_die = parameters.get("SweepValueDie", "Die table")
        self.sweep_value_subsite = parameters.get("SweepValueSubsite", "Subsite table")

    def connect(self) -> None:
        """Create the AccretechProber instance that handles all communication and registers the SRQ events."""
        self.prober = accretech_uf.AccretechProber(self.port)
        self.prober.set_verbose(self.verbosemode)

        # This identifier must be equal with the identifier used by the Temperature-Accretech_UFseries driver
        self.unique_identifier = "Driver_Accretech_UFseries_" + self.port_str
        if self.unique_identifier not in self.device_communication:
            self.device_communication[self.unique_identifier] = None

    def disconnect(self) -> None:
        """Disable the SRQ event mechanism, unless the Temperature driver on the same port did it already."""
        if self.prober is not None and self.unique_identifier in self.device_communication:
            self.prober.unregister_srq_event()
            del self.device_communication[self.unique_identifier]
        self.prober = None

    def initialize(self) -> None:
        """Check the sweep value selection against the prober state and sense the wafers if needed."""
        self.print_info()

        self.print_status()

        self.reset_alarm()

        if self.sweep_value_wafer == "Current wafer":
            if not self.is_wafer_on_chuck():
                msg = "There is no wafer on the chuck, although 'Current wafer' is selected as sweep value."
                raise ValueError(msg)
        else:
            if self.sweep_value_die == "Current die":
                msg = (
                    "Performing a wafer variation for the current die is not possible as the current die is not "
                    "defined for a wafer variation."
                )
                raise ValueError(msg)

            if self.is_wafer_on_chuck():
                self.unload_all_wafers()

            self.check_and_sense_wafers()

        if self.sweep_value_subsite == "Current subsite":
            msg = "The sweep value 'Current subsite' is not supported by this driver."
            raise ValueError(msg)

    def configure(self) -> None:
        """Reset the remembered wafer, die and subsite."""
        self.last_wafer = None
        self.last_wafer_str = ""
        self.last_wafer_id = ""

        self.last_die = None
        self.last_die_str = ""

        self.last_sub = (0, 0)
        self.last_sub_str = ""

        # absolute position of the current die starting position
        self.current_die_position = (None, None)

        # last absolute position
        self.last_position = (None, None)

    def unconfigure(self) -> None:
        """Separate the chuck and, unless 'Current wafer' is used, terminate the lot process."""
        self.separate()

        # After the run, the chuck can be moved by hand, so step_to_subsite must find the die start position again
        self.current_die_position = (None, None)

        if self.sweep_value_wafer != "Current wafer":
            if self.exception_step_during_apply != "":
                self.message_box(
                    f"Accretech wafer prober failed to change to the next {self.exception_step_during_apply.lower()}. "
                    "Wafer remains on the chuck.",
                    blocking=False,
                )
            else:
                # Terminating the lot process bringing all wafers back to cassette
                if self.is_run_stopped():
                    self.message_box(
                        "Lot process will be finished which takes 1-2 minutes.\n\n"
                        "Do not terminate the run and please wait until the program finishes."
                        "You can close this message when the run has completed normally.",
                        blocking=False,
                    )

                self.preload_wafer_from_slot(9, 99)

    def apply(self) -> None:
        """Apply the new wafer, die or subsite.

        The function takes the self.sweepvalues dictionary and checks whether wafer, die, or subsite have changed by
        comparing with the last wafer, last die, or last subsite.

        It starts with processing the wafer, then the die and at the end the subsite.

        In case a wafer is changed, the last die is reset.
        In case a die is changed, the last subsite is reset.

        The driver supports preloading the next wafer. Because of preloading, different commands need to be used for
        loading the first wafer, loading the last wafer, or loading a wafer in between.
        """
        # Wafer
        try:
            # self.skip_wafer handed over from WaferProber module when user clicks "Go to next wafer"
            if self.skip_wafer:
                return

            wafer_str, die_str, subsite_str, preload_wafer_str = self.unpack_sweepvalues()

            # only if we vary the wafer, we need to load it. Otherwise, we just need to go the die
            if self.sweep_value_wafer != "Current wafer":
                self.change_wafer(wafer_str, preload_wafer_str)

            self.last_wafer_id = self.get_wafer_id()

            self.print_status()

        except Exception:
            self.exception_step_during_apply = "Wafer"
            raise

        # Die
        try:
            # self.skip_die is handed over from the WaferProber module when the user clicks "Go to next die"
            if self.skip_die:
                return

            if self.sweep_value_die != "Current die":
                self.change_die(die_str)

        except Exception:
            self.exception_step_during_apply = "Die"
            raise

        # Subsite
        try:
            if subsite_str is not None:
                self.change_subsite(subsite_str)

        except Exception:
            self.exception_step_during_apply = "Subsite"
            raise

        self.last_position = self.get_position()

        self.die_x, self.die_y = self.get_die_coordinates()

        # We always get in contact if not done already
        if not self.is_chuck_contacted():
            self.contact()

        # Check whether dies are correct
        self.print_die_info()

    def call(self) -> list[Any]:
        """Return wafer ID, wafer, die coordinates and the absolute position."""
        return [
            self.last_wafer_id,
            self.last_wafer_str,
            self.die_x,
            self.die_y,
            self.last_position[0],
            self.last_position[1],
        ]

    # --- Hooks of the WaferProber module ---

    # check_driver: ignore DC004 - a hook of the WaferProber module (Update button), which opens a file dialog
    def get_probeplan(self, probeplan_path: str) -> tuple[list[str], list[str], list[str], str]:
        """Return the wafers in the cassettes, the dies to probe of the given control map file and a name."""
        # Wafers
        self.get_wafer_status()

        self.check_and_sense_wafers()

        wafer_status = self.get_wafer_status()
        # a list of tuples containing cassette and wafer id
        wafer_list = self.prober.get_waferlist_from_status(wafer_status)

        if len(wafer_list) == 0:
            if self.is_wafer_on_chuck():
                wafers = ["inspection tray"]
            else:
                debug(
                    "Empty wafer list, please make sure the cassette is filled and "
                    "you have sensed the wafer before you try again.",
                )
                wafers = []
        else:
            wafers = [f"C{i}W{j}" for i, j, _ in wafer_list]

        # Dies
        dies = self.read_controlmap(probeplan_path)

        # Subsites
        subsites: list[str] = []  # Subsites cannot be defined via file or loaded from the wafer

        # Name
        probeplan_name = "..." + probeplan_path[-15:]

        return wafers, dies, subsites, probeplan_name

    @command(returns=("wafer",), reads="setpoint", composite=True)
    def get_current_wafer(self) -> str:
        """Return the wafer on the chuck as 'C<cassette>W<slot>', or an empty string if there is none."""
        if self.is_wafer_on_chuck():
            cassette, slot = self.get_cassette_slot()
            return f"C{cassette}W{slot}"
        return ""

    @command(returns=("die",), reads="setpoint", composite=True)
    def get_current_die(self) -> str:
        """Return the current die as 'x,y', or an empty string if there is no wafer on the chuck."""
        if self.is_wafer_on_chuck():
            die_x, die_y = self.get_die_coordinates()
            return f"{die_x},{die_y}"
        return ""

    @command(returns=("subsite",), reads="setpoint")
    def get_current_subsite(self) -> str:
        """Return an empty string, as the current subsite is not known to the prober."""
        return ""

    @command(composite=True)
    def load_wafer(self, wafer: str) -> None:
        """Load the given wafer 'C<cassette>W<slot>' onto the chuck, unloading a wafer that is on the chuck."""
        # The start position of a die on the previous wafer does not hold for the new one
        self.current_die_position = (None, None)

        self.print_info()

        self.print_status()

        self.reset_alarm()

        self.check_and_sense_wafers()

        wafer_status = self.get_wafer_status()
        # a list of tuples containing cassette and wafer id
        wafer_list = self.prober.get_waferlist_from_status(wafer_status)

        cassette, slot = (int(x) for x in wafer.replace("C", "").split("W"))

        # adding the status 3 (wafer on chuck) to cassette and slot
        if (cassette, slot, WAFER_ON_CHUCK_STATUS) not in wafer_list:
            # independent whether there is a wafer on the chuck we can use
            # load_wafer_from_slot after check for sensed wafers
            # If there is a wafer on the chuck, it will automatically be unloaded
            self.load_wafer_from_slot(cassette, slot)
        else:
            self.message_box(f"Wafer {wafer} is already on the chuck.", blocking=False)

    @command(composite=True)
    def unload_wafer(self) -> None:
        """Unload the wafer on the chuck and terminate the lot process."""
        # Without a wafer, there is no die start position
        self.current_die_position = (None, None)

        self.print_info()

        self.print_status()

        self.reset_alarm()

        if self.is_wafer_on_chuck():
            self.preload_wafer_from_slot(9, 99)
        else:
            self.message_box("There is no wafer on the chuck that can be unloaded.", blocking=False)

    @command(composite=True)
    def step_to_die(self, die: str) -> None:
        """Separate the chuck, move to the die 'x,y' and remember the start position of the die.

        The WaferProber module calls it for 'Step to die' of the die table and the wafer map, and apply() when the die
        changes.
        """
        try:
            die_x, die_y = (int(index) for index in die.split(","))
        except ValueError:
            msg = f"Die '{die}' is not given as 'x,y' with the integer x and y index of the die."
            raise ValueError(msg) from None

        # We always separate if not already the case
        if self.is_chuck_contacted():
            self.separate()

        # Forget the start position of the previous die first, so a failed move cannot leave it behind
        self.current_die_position = (None, None)

        self.move_to_die(die_x, die_y)

        # we reset the last subsite position as the position always starts at (0,0) after going to the die
        self.last_sub = (0, 0)
        self.last_position = (None, None)

        self.last_die = die.split(",")
        self.last_die_str = die

        # once we approach a die, we save the current absolute position at the start position of the die
        # This position is then used to navigate to the correct subsite
        self.current_die_position = self.get_position()

    @command(composite=True)
    def step_to_subsite(self, subsite: str) -> None:
        """Separate the chuck and move to the subsite 'A<x>,<y>', given relative to the start position of the die.

        The WaferProber module calls it for 'Step to subsite' of the subsite table, and apply() when the subsite
        changes. If the start position of the die is not known, e.g. outside a run or with 'Current die', the chuck
        steps to the current die first.
        """
        new_sub = self.parse_subsite(subsite)

        # We always separate if not already the case
        if self.is_chuck_contacted():
            self.separate()

        if self.current_die_position == (None, None):
            current_die = self.get_current_die()
            if not current_die:
                msg = f"There is no wafer on the chuck, so the prober cannot step to subsite '{subsite}'."
                raise ValueError(msg)
            self.step_to_die(current_die)

        self.move_to_subsite(subsite, new_sub)

    # --- Communication commands ---
    # Each command wraps one method of the AccretechProber of libs/accretech_uf.py, which sends one GPIB command and,
    # for the commands that move something, waits for the status byte of the service request.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the prober ID (B)."""
        return self.prober.request_prober_id()

    @command(returns=("prober_type",), reads="state")
    def get_prober_type(self) -> str:
        """Return the prober type (PV)."""
        return self.prober.request_prober_type()

    @command(returns=("system_version",), reads="state")
    def get_system_version(self) -> str:
        """Return the system version (PV)."""
        return self.prober.request_system_version()

    @command(returns=("wafer_id",), reads="state")
    def get_wafer_id(self) -> str:
        """Return the ID of the wafer on the chuck (b)."""
        return self.prober.request_wafer_id()

    @command(returns=("wafer_status",), reads="state")
    def get_wafer_status(self) -> str:
        """Return the status of both cassettes and their wafers as 53 characters (w)."""
        return self.prober.request_wafer_status()

    @command(returns=("cassette_status",), reads="state")
    def get_cassette_status(self) -> str:
        """Return the slot of the wafer on the chuck, the wafers to probe and the status of both cassettes (x)."""
        return self.prober.request_cassette_status()

    @command(returns=("prober_status",), reads="state")
    def get_prober_status(self) -> str:
        """Return the prober status: I waiting, C card change, R lot process, E error (ms)."""
        return self.prober.request_prober_status()

    @command(returns=("cassette_lock_status",), reads="state")
    def get_cassette_lock_status(self) -> int:
        """Return 1 if the cassette is locked, else 0 (cls)."""
        return self.prober.request_cassette_lock_status()

    @command(returns=("chuck_contacted",), reads="state")
    def is_chuck_contacted(self) -> bool:
        """Return whether the chuck is in contact position (S1)."""
        return self.prober.is_chuck_contacted()

    @command(returns=("wafer_on_chuck",), reads="state")
    def is_wafer_on_chuck(self) -> bool:
        """Return whether there is a wafer on the chuck (S1)."""
        return self.prober.is_wafer_on_chuck()

    @command(returns=("alarm",), reads="state")
    def is_alarm(self) -> bool:
        """Return whether an alarm is occurring (S1)."""
        return self.prober.is_alarm()

    @command(returns=("error_code",), reads="state")
    def get_error_code(self) -> str:
        """Return the code of the current error, a status letter and four digits (E)."""
        return self.prober.request_error_code()

    @command(returns=("error_message",), reads="state")
    def get_error_message(self) -> str:
        """Return the message of the current error (e)."""
        return self.prober.request_error_message()

    @command(returns=("cassette", "slot"), reads="state")
    def get_cassette_slot(self) -> tuple[int, int]:
        """Return cassette and slot of the wafer on the chuck (X)."""
        return self.prober.request_cassette_slot()

    @command(returns=("die_x", "die_y"), reads="setpoint")
    def get_die_coordinates(self) -> tuple[int, int]:
        """Return the x and y index of the current die (Q)."""
        return self.prober.request_die_coordinate()

    @command(returns=("onwafer_info",), reads="state")
    def get_onwafer_info(self) -> tuple[int, ...]:
        """Return for the sites 1 to 8 whether they are on the wafer (1) or not (0) (O)."""
        return self.prober.request_onwafer_info()

    @command(returns=("x_position", "y_position"), reads="state")
    def get_position(self) -> tuple[float, float]:
        """Return the absolute chuck position in µm or 1e-4 inch, depending on the system settings (R)."""
        return self.prober.request_position()

    @command
    def reset_alarm(self) -> None:
        """Erase the error message and clear the alarm status (es)."""
        self.prober.reset_alarm()

    @command
    def sense_wafers(self) -> None:
        """Sense the wafers in all cassettes (jw)."""
        self.prober.sense_wafers()

    @command(kind="run")
    def load_wafer_from_slot(self, cassette: int, slot: int) -> None:
        """Load the wafer of a cassette and slot onto the chuck, which starts a lot process (j2).

        Cassette 1 or 2 with slot 1 to 25, 5 (inspection tray) with slot 0, 6 (fixed tray) with slot 0 to 2, or 9 with
        slot 99 to terminate the lot process.
        """
        self.prober.load_specified_wafer(cassette, slot)

    @command(kind="run")
    def preload_wafer_from_slot(self, cassette: int, slot: int) -> None:
        """Preload the wafer of a cassette and slot onto the subchuck (j3).

        A wafer on the chuck is unloaded and a wafer on the subchuck is loaded onto the chuck. Cassette 0 with slot 0
        brings the wafer on the chuck back to the subchuck, cassette 9 with slot 99 terminates the lot process.
        """
        self.prober.preload_specified_wafer(cassette, slot)

    @command(kind="run")
    def load_and_preload_wafers(self, cassette: int, slot: int, preload_cassette: int, preload_slot: int) -> None:
        """Load a wafer onto the chuck and preload another one onto the subchuck at the start of a lot process (j4)."""
        self.prober.load_and_preload_specified_wafers(cassette, slot, preload_cassette, preload_slot)

    @command
    def unload_all_wafers(self) -> None:
        """Unload all wafers to their cassettes (U0)."""
        self.prober.unload_all_wafers()

    @command
    def move_to_die(self, die_x: int, die_y: int) -> None:
        """Move to the die with the given x and y index (JY..X..)."""
        status_byte = self.prober.move_specified_die(die_x, die_y)
        if status_byte == ABNORMAL_END_STATUS:
            self.prober.raise_error(status_byte)

    @command(kind="run")
    def move_relative(self, x_distance: int, y_distance: int) -> None:
        """Move the chuck relative to the current position, in µm or 0.1 mil depending on the system settings (A)."""
        status_byte = self.prober.move_position(x_distance, y_distance)
        if status_byte == ABNORMAL_END_STATUS:
            self.prober.raise_error(status_byte)

    @command
    def contact(self) -> None:
        """Raise the chuck to contact the wafer (Z)."""
        self.prober.z_up()

    @command
    def separate(self) -> None:
        """Lower the chuck, so the probes come off the wafer (D)."""
        self.prober.z_down()

    @command(returns=("cassette", "slot"), reads="state", composite=True)
    def get_wafer_on_chuck(self) -> tuple[int | None, int | None]:
        """Return cassette and slot of the wafer on the chuck, (None, None) if there is no wafer on the chuck."""
        wafer: tuple[int | None, int | None] = (None, None)
        if self.is_wafer_on_chuck():
            # Get cassettes and wafers
            wafer_status = self.get_wafer_status()
            # a list of tuples containing cassette and wafer id
            wafer_list = self.prober.get_waferlist_from_status(wafer_status)

            for wafer_ in wafer_list:
                if wafer_[2] == WAFER_ON_CHUCK_STATUS:  # wafer during testing -> wafer on chuck
                    wafer = (wafer_[0], wafer_[1])
                    break

        return wafer

    # --- Helpers ---

    def unpack_sweepvalues(self) -> tuple[str, str, str | None, str | None]:
        """Return wafer, die, subsite and next wafer of the sweep values the WaferProber module handed over."""
        wafer_str = self.sweepvalues["Wafer"]
        die_str = self.sweepvalues["Die"]
        subsite_str = self.sweepvalues["Subsite"]
        preload_wafer_str = self.sweepvalues["NextWafer"]

        if wafer_str is None:
            msg = "You need to specify at least one wafer or use 'Current wafer' as sweep value."
            raise ValueError(msg)

        if die_str is None:
            msg = "You need to specify at least one die or use 'Current die' as sweep value."
            raise ValueError(msg)

        # We do not check whether subsites are None because in that case no subsite was defined and the prober
        # stays at the start position of the die

        return wafer_str, die_str, subsite_str, preload_wafer_str

    def change_wafer(self, wafer_str: str, preload_wafer_str: str | None) -> None:
        """Load the wafer 'C<cassette>W<slot>' onto the chuck if it changed and preload the next one."""
        wafer = wafer_str.replace("C", "").split("W")  # creates a list, e.g. ["1", "3"]

        if wafer == self.last_wafer:
            return

        # We always separate if not already the case
        if self.is_chuck_contacted():
            self.separate()

        # this can be the case if only one wafer has to be tested or we reached the last one
        if preload_wafer_str is None:
            # it must be the first wafer and the only one
            if self.last_wafer is None:
                self.load_wafer_from_slot(int(wafer[0]), int(wafer[1]))

            # it must be the last wafer of multiple wafers
            else:
                # command to transfer last wafer from subchuck to chuck
                self.preload_wafer_from_slot(0, 0)

        # this is the case if there is a next wafer
        else:
            # creates a list, e.g. ["1", "3"]
            preload_wafer = preload_wafer_str.replace("C", "").split("W")

            # if there is a iteration of a higher module in the sequencer
            # it can happen that the wafer on the chuck needs to be preloaded
            # in this case, we need to bring back the wafer on the chuck first.
            if preload_wafer == self.last_wafer:
                self.unload_all_wafers()
                # we set last wafer to None because in this case the preload and chuck wafer
                # are loaded in the code below
                self.last_wafer = None
                self.last_wafer_str = ""
                self.last_wafer_id = ""

            # must be the first wafer of several, so need to load and preload ("j4" command)
            if self.last_wafer is None:
                self.load_and_preload_wafers(
                    int(wafer[0]),
                    int(wafer[1]),
                    int(preload_wafer[0]),
                    int(preload_wafer[1]),
                )
            else:
                # we only need to preload the next wafer, the current wafer on the subchuck is automatically
                # forwarded to the main chuck according to command "j3"
                self.preload_wafer_from_slot(int(preload_wafer[0]), int(preload_wafer[1]))

        self.last_position = (None, None)

        self.last_wafer = wafer
        self.last_wafer_str = wafer_str

        # we need to set back the last die information in case to trigger a new move to
        # the first requested die of this new wafer even if the die is the same like
        # the last one of the previous wafer
        self.last_die = None
        self.last_die_str = ""
        self.current_die_position = (None, None)

    def change_die(self, die_str: str) -> None:
        """Move to the die 'x,y' if it changed and remember its start position."""
        die = die_str.split(",")  # create a list of x and y coordinates, e.g "1,3" -> ["1", "3"]

        if die == self.last_die:
            return

        # In any case, the die must have changed, and we need to move to it
        self.step_to_die(die_str)

    def change_subsite(self, subsite_str: str) -> None:
        """Separate the chuck and move to the subsite if it is given as 'A<x>,<y>'."""
        if subsite_str.startswith("A"):
            self.step_to_subsite(subsite_str)

        # Any other subsite only names the measurement; the chuck stays at its position, but separated
        elif self.is_chuck_contacted():
            self.separate()

    @staticmethod
    def parse_subsite(subsite: str) -> tuple[int, int]:
        """Return x and y of a subsite 'A<x>,<y>', or raise a ValueError for any other text."""
        coordinates = subsite[1:].split(",") if subsite.startswith("A") else []
        try:
            sub_x, sub_y = (int(coordinate) for coordinate in coordinates)
        except ValueError:
            msg = f"Subsite '{subsite}' is not given as 'A<x>,<y>', the position relative to the start of the die."
            raise ValueError(msg) from None
        return sub_x, sub_y

    def move_to_subsite(self, subsite_str: str, new_sub: tuple[int, int]) -> None:
        """Move to the subsite 'A<x>,<y>' given relative to the start position of the die and check the position."""
        # The subsite position is defined with respect to the start position of the die.
        # xy_move is the relative move from the current position to the next subsite position.
        xy_move = np.array(new_sub) - np.array(self.last_sub)

        try:
            self.move_relative(int(xy_move[0]), int(xy_move[1]))

            position = self.get_position()

            # we subtract the position from the origin to invert the sign of the rel_sub
            # this way the difference can directly be compared with new_sub
            # Please note that A command (new_sub) has opposite coordinate system than
            # R command (rel_sub)
            # A command is a relative move towards while R command returns a global
            rel_sub = tuple(np.array(self.current_die_position) - np.array(position))

            # Check whether new position is not more than 5 µm away in each coordinate direction from the requested
            # move
            if (
                abs(new_sub[0] - rel_sub[0]) > SUBSITE_POSITION_TOLERANCE
                or abs(new_sub[1] - rel_sub[1]) > SUBSITE_POSITION_TOLERANCE
            ):
                msg = (
                    f"Relative subsite position after move {rel_sub} is not in "
                    f"agreement with requested subsite position {new_sub}."
                )
                raise RuntimeError(msg)

        except Exception:
            # The reached position is not confirmed, so the next subsite step finds the start of the die again
            self.current_die_position = (None, None)
            raise

        self.last_sub_str = subsite_str
        self.last_sub = new_sub

    def print_info(self) -> None:
        """Write the prober ID, type and system version to the debug log."""
        debug("**** Info ****")
        debug(f"Prober ID: {self.get_identification()}")
        debug(f"Prober type: {self.get_prober_type()}")
        debug(f"System version: {self.get_system_version()}")

    def print_status(self) -> None:
        """Write the current status of the prober to the debug log."""
        debug("**** Status ****")
        debug(f"Wafer ID: {self.get_wafer_id()}")
        debug(f"Wafer status: {self.get_wafer_status()}")
        debug(f"Cassette status: {self.get_cassette_status()}")
        prober_status = self.get_prober_status()
        debug(f"Prober status: {prober_status} {self.prober.get_prober_status_message(prober_status)}")
        debug(f"Cassette lock status: {self.get_cassette_lock_status()}")
        debug(f"Chuck in contact: {self.is_chuck_contacted()}")
        debug(f"Wafer on chuck: {self.is_wafer_on_chuck()}")
        debug(f"Alarm: {self.is_alarm()}")
        debug(f"Error code: {self.get_error_code()}")
        debug(f"Error message: {self.get_error_message()}")

    def print_die_info(self) -> None:
        """Write the current wafer, die and position to the debug log."""
        debug("**** Die info ****")
        cassette, wafer = self.get_cassette_slot()
        debug(f"Cassette - Wafer: {cassette} {wafer}")
        x_real, y_real = self.get_die_coordinates()
        debug(f"Current die x y: {x_real} {y_real}")
        debug(f"On wafer info: {self.get_onwafer_info()}")
        debug(f"Chuck in contact: {self.is_chuck_contacted()}")
        debug(f"Absolute position: {self.get_position()}")

    def check_and_sense_wafers(self) -> None:
        """Sense the wafers if there is no wafer on the chuck and none of the two cassettes has a status yet."""
        # in case of an inspection wafer on the chuck or a lot process was already started,
        # there is no need to sense the wafers
        if not self.is_wafer_on_chuck():
            cassette_status = self.get_cassette_status()

            # if none of the two cassettes has a status yet
            if cassette_status[-2:] == "00":
                self.sense_wafers()  # Wafer sensing "jw" command

    # check_driver: ignore DC004 - reads a control map file, not the instrument
    def read_controlmap(self, controlmap: str) -> list[str]:
        """Read a control map .MDF file, which can be exported with the Device Commander software.

        Args:
            controlmap: path to the control map .MDF file.

        Returns:
            List of strings with the x and y index of each die to probe (PROB) "<x>,<y>"
        """
        with open(controlmap) as mdf_file:  # noqa: PTH123
            die_assignment: dict[str, list[str]] = {
                "MARK": [],
                "PROB": [],
                "SKIP": [],
                "INSP": [],
            }

            last_section = None
            for raw_line in mdf_file.readlines():
                line = raw_line.strip()

                # Comments
                if line.startswith("#"):
                    continue

                splitted = line.split("=")

                # Sections
                if len(splitted) == 1:
                    last_section = line
                    continue

                # Dies
                if last_section == "[DIEINFO]" and splitted[0] in die_assignment:
                    die_assignment[splitted[0]].append(splitted[1])

            return die_assignment["PROB"]

    # check_driver: ignore DC004 - reads a control map file, not the instrument
    def read_controlmap_as_tuples(self, controlmap: str) -> list[tuple[int, ...]]:
        """Return the x and y index of each die to probe of a control map .MDF file as [(x, y), ...]."""
        xy_die_positions = self.read_controlmap(controlmap)
        return [tuple(int(val) for val in pos.split(",")) for pos in xy_die_positions]
