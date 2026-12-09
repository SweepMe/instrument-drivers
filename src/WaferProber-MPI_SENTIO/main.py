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
# * Instrument: MPI Corporation SENTIO

"""SweepMe! driver for wafer probers controlled by the MPI SENTIO software."""

from __future__ import annotations

import importlib
import socket
from typing import Annotated, Any

from pysweepme import EmptyDevice, debug
from pysweepme.commands import Selector, command
from pysweepme.FolderManager import addFolderToPATH

addFolderToPATH()

import sentio  # noqa: E402

importlib.reload(sentio)

# GUI option -> argument of setup:remote:light_off_at_contact (None: the setting is not sent)
LIGHT_OFF_AT_CONTACT: dict[str, bool | None] = {"As is": None, "On": False, "Off": True}

# GUI option -> argument of setup:remote:light_on_at_separation (None: the setting is not sent)
LIGHT_ON_AT_SEPARATION: dict[str, bool | None] = {"As is": None, "On": True, "Off": False}

END_POSITIONS: list[str] = ["None", "Home", "Center"]

# Auto: move the SiPh positioners if the station has them, Off: never move them
SIPH_MODES: list[str] = ["Auto", "Off"]

# The SiPh positioners lifted to separation height before the chuck moves to the next die
SIPH_POSITIONERS: tuple[str, ...] = ("West", "East")

# Error codes (SENTIO Remote Commands REV2.1 and REV3.0) that say a station does not know a siph command or
# positioner: 3 CommandHandlerNotFound, 4 InvalidCommand, 6 InvalidParameter, 13 NotSupported.
# SENTIO has no command that tells whether the SiPh option is installed, so the first move finds it out.
# A SiPh failure such as 301 SiPhMoveSeparationFail is not among them: the fiber may still be down.
SIPH_NOT_AVAILABLE_CODES: tuple[int, ...] = (3, 4, 6, 13)

# TCP port of the SENTIO remote interface if the Port field gives no port
DEFAULT_SOCKET_PORT = 35555

# SiPh positioner the command acts on, e.g. "West" or "East"
Positioner = Annotated[str, Selector()]


class Device(EmptyDevice):
    """Driver for the MPI SENTIO wafer prober software."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "SENTIO"
        self.variables = ["Die index", "Die x", "Die y", "Subsite index"]
        self.units = ["", "", "", ""]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        # A Port that is neither TCPIP nor GPIB is a socket address 'host' or 'host:port', see apply_gui_parameters
        self.port_manager = True
        self.port_types = ["TCPIP", "GPIB"]
        self.port_properties = {
            "timeout": 20.0,
            "TCPIP_EOLread": "\n",
            "TCPIP_EOLwrite": "\n",
            "GPIB_EOLread": "\n",
            "GPIB_EOLwrite": "\n",
        }

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.light_at_contact: str = "As is"
        self.light_at_separation: str = "As is"
        self.siph_mode: str = "Auto"
        self.end_position: str = "None"

        # per SiPh positioner: None = not tried yet in this run, True = moved, False = not available at this station
        self.siph_available: dict[str, bool | None] = {}

        self.light_off_at_contact: bool | None = None
        self.light_on_at_separation: bool | None = None

        self.prober: sentio.MPISentioProber | None = None
        self.client: socket.socket | None = None

        self.die_index: int = -1
        self.subsite_index: int | None = None
        self.die_x: int = 0
        self.die_y: int = 0
        self.stepped_die: tuple[int, int, int] | None = None

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Light at contact": ["As is", "On", "Off"],
            "Light at separation": ["As is", "On", "Off"],
            "SiPh positioners": list(SIPH_MODES),
            "": None,
            "End position": list(END_POSITIONS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and choose between the port manager and a socket connection."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.light_at_contact = parameters.get("Light at contact", "As is")
        self.light_at_separation = parameters.get("Light at separation", "As is")
        # sequences saved before this field existed keep the former behavior
        self.siph_mode = parameters.get("SiPh positioners", "Auto")
        self.end_position = parameters.get("End position", "None")

        # TCPIP and GPIB resources use the port manager, anything else is a socket address of SENTIO
        self.port_manager = self.port_string.startswith(("TCPIP", "GPIB"))

    def connect(self) -> None:
        """Create the SENTIO client on the port manager port or on a socket opened here."""
        if self.port_manager:
            self.prober = sentio.MPISentioProber(self.port)
            return

        if not self.port_string:
            msg = "Select a Port: a TCPIP or GPIB resource, or the socket address of SENTIO as 'host' or 'host:port'."
            raise ValueError(msg)

        if ":" in self.port_string:
            tcp_ip, tcp_port = self.port_string.split(":")
        else:
            tcp_ip, tcp_port = self.port_string, str(DEFAULT_SOCKET_PORT)

        try:
            port_number = int(tcp_port)
        except ValueError:
            msg = f"The socket port in '{self.port_string}' must be a number, e.g. '127.0.0.1:{DEFAULT_SOCKET_PORT}'."
            raise ValueError(msg) from None

        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.settimeout(self.port_properties["timeout"])
        try:
            client.connect((tcp_ip, port_number))
        except OSError:
            debug("Unable to create a socket connection.")
            client.close()
            raise

        self.client = client
        self.prober = sentio.MPISentioProber(client)

    def disconnect(self) -> None:
        """Release the SENTIO client and close the socket opened in connect()."""
        self.prober = None
        if self.client is not None:
            self.client.close()
            self.client = None

    def configure(self) -> None:
        """Separate the chuck and set the light behaviour of the remote mode."""
        if self.light_at_contact not in LIGHT_OFF_AT_CONTACT:
            msg = f"Light at contact '{self.light_at_contact}' is unknown. Choose one of {list(LIGHT_OFF_AT_CONTACT)}."
            raise ValueError(msg)
        self.light_off_at_contact = LIGHT_OFF_AT_CONTACT[self.light_at_contact]

        if self.light_at_separation not in LIGHT_ON_AT_SEPARATION:
            msg = (
                f"Light at separation '{self.light_at_separation}' is unknown. "
                f"Choose one of {list(LIGHT_ON_AT_SEPARATION)}."
            )
            raise ValueError(msg)
        self.light_on_at_separation = LIGHT_ON_AT_SEPARATION[self.light_at_separation]

        if self.siph_mode not in SIPH_MODES:
            msg = f"SiPh positioners '{self.siph_mode}' is unknown. Choose one of {SIPH_MODES}."
            raise ValueError(msg)

        if self.end_position not in END_POSITIONS:
            msg = f"End position '{self.end_position}' is unknown. Choose one of {END_POSITIONS}."
            raise ValueError(msg)

        # a station can be changed between runs, so the SiPh positioners are found again in each run
        self.siph_available = dict.fromkeys(SIPH_POSITIONERS)

        self.move_chuck_separation()

        if self.light_off_at_contact is not None:
            self.set_light_off_at_contact(self.light_off_at_contact)

        if self.light_on_at_separation is not None:
            self.set_light_on_at_separation(self.light_on_at_separation)

    def unconfigure(self) -> None:
        """Separate the chuck and move it to the selected end position."""
        self.move_chuck_separation()

        if self.end_position == "Home":
            self.move_chuck_home()
        elif self.end_position == "Center":
            self.move_chuck_center()

    def apply(self) -> None:
        """Separate, step to the die and subsite of the sweep values, and contact."""
        die = self.sweepvalues.get("Die")
        if die is None:
            msg = "No die is selected. Select dies in the Die table or use 'Current die'."
            raise ValueError(msg)
        try:
            self.die_index = int(str(die).split("#")[1])
        except (IndexError, ValueError):
            msg = f"Die '{die}' must be given as 'column,row#index', as listed by the probe plan."
            raise ValueError(msg) from None

        subsite = self.sweepvalues.get("Subsite")
        self.subsite_index = None if subsite is None else int(subsite)

        self._move_siph_separation()
        self.move_chuck_separation()

        # moving to new die and subsite
        self.step_to_die_index(self.die_index, self.subsite_index)
        self.die_x, self.die_y, _ = self.get_stepped_die()
        self.move_chuck_contact()

    def call(self) -> list[float]:
        """Return die index, die column and row, and subsite index (NaN without subsite)."""
        subsite_index = float("nan") if self.subsite_index is None else self.subsite_index

        return [self.die_index, self.die_x, self.die_y, subsite_index]

    # --- Hooks of the WaferProber module ---

    # check_driver: ignore DC004 - a hook of the WaferProber module (Update button)
    def get_probeplan(self) -> tuple[list[str], list[str], list[str]]:
        """Return the wafers, the dies as 'column,row#index' and the subsites to be tested."""
        wafers: list[str] = []

        dies = []
        for die_index in range(self.get_number_of_dies()):
            column, row = self.get_die_position(die_index)
            dies.append(f"{column},{row}#{die_index}")

        subsites = [str(subsite_index) for subsite_index in range(self.get_number_of_subsites())]

        return wafers, dies, subsites

    # check_driver: ignore DC004 - a hook of the WaferProber module ('Current wafer'), sends no command
    def get_current_wafer(self) -> str:
        """Return the current wafer, which SENTIO does not report, so always ''."""
        return ""

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the SENTIO software version (status:get_version)."""
        return self._sentio().status_get_version()

    @command(returns=("die",), reads="setpoint")
    def get_current_die(self) -> str:
        """Return the active die as 'column,row#index'; used by the 'Current die' sweep value."""
        die_index, column, row = self._sentio().map_die_get_current_index()
        return f"{column},{row}#{die_index}"

    @command(returns=("subsite",), reads="setpoint")
    def get_current_subsite(self) -> str:
        """Return the index of the active subsite; used by the 'Current subsite' sweep value."""
        return str(self._sentio().map_die_get_current_subsite())

    @command(returns=("number_of_dies",), reads="state")
    def get_number_of_dies(self) -> int:
        """Return the number of dies selected for test."""
        return self._sentio().map_get_num_dies()

    @command(returns=("column", "row"), reads="state")
    def get_die_position(self, die_index: int) -> tuple[int, int]:
        """Return column and row of a die of the routing sequence."""
        return self._sentio().map_path_get_die(die_index)

    @command(returns=("number_of_subsites",), reads="state")
    def get_number_of_subsites(self) -> int:
        """Return the number of global subsites."""
        return self._sentio().map_subsite_get_num()

    @command
    def step_to_die_index(self, die_index: int, subsite_index: int | None = None) -> None:
        """Step to a die of the routing sequence, and to one of its subsites if given; see get_stepped_die."""
        if subsite_index is None:
            self.stepped_die = self._sentio().map_step_die_seq(die_index)
        else:
            self.stepped_die = self._sentio().map_step_die_seq(die_index, subsite_index)

    @command(returns=("column", "row", "subsite_index"), reads="setpoint")
    def get_stepped_die(self) -> tuple[int, int, int]:
        """Return column, row and subsite index that the last step_to_die_index reached."""
        if self.stepped_die is None:
            msg = "No die was stepped to yet, call step_to_die_index first."
            raise RuntimeError(msg)
        return self.stepped_die

    @command
    def move_chuck_separation(self) -> None:
        """Lower the chuck to separation height."""
        self._sentio().move_chuck_separation()

    @command
    def move_chuck_contact(self) -> None:
        """Raise the chuck to contact height (overtravel height if enabled), so the probes touch the wafer."""
        self._sentio().move_chuck_contact()

    @command
    def move_chuck_home(self) -> None:
        """Move the chuck to the home position of the active site."""
        self._sentio().move_chuck_home()

    @command
    def move_chuck_center(self) -> None:
        """Move the chuck to the center position of the active site."""
        self._sentio().move_chuck_center()

    @command
    def move_siph_separation(self, positioner: Positioner) -> None:
        """Move a SiPh positioner to its separation height."""
        self._sentio().siph_move_separation(positioner)

    @command
    def set_light_off_at_contact(self, light_off_at_contact: bool) -> None:
        """Set whether the remote mode switches the light off when the chuck reaches contact height."""
        self._sentio().light_off_at_contact(light_off_at_contact)

    @command
    def set_light_on_at_separation(self, light_on_at_separation: bool) -> None:
        """Set whether the remote mode switches the light on when the chuck reaches separation height."""
        self._sentio().light_on_at_separation(light_on_at_separation)

    # --- Helpers ---

    def _move_siph_separation(self) -> None:
        """Lift the SiPh positioners to separation height, if the station has them.

        Stations without the Silicon Photonics option do not know the siph commands. Whether a positioner is
        available is found out by its first move in a run: an answer saying that the command or positioner does not
        exist marks it as not available, and it is skipped from then on. Any other error, or any error after a
        positioner has moved once, is raised, as the chuck must not move while a fiber might still be down.
        """
        if self.siph_mode == "Off":
            return

        for positioner in SIPH_POSITIONERS:
            available = self.siph_available.get(positioner)
            if available is False:
                continue
            try:
                self.move_siph_separation(positioner)
            except sentio.SentioError as error:
                if available is None and error.code in SIPH_NOT_AVAILABLE_CODES:
                    self.siph_available[positioner] = False
                    debug(f"MPI SENTIO: no SiPh positioner '{positioner}' at this station, moves skipped ({error})")
                    continue
                if available is None:
                    msg = (
                        f"{error} - the first move of SiPh positioner '{positioner}' failed. If this station has no "
                        "SiPh positioners, set 'SiPh positioners' to 'Off'."
                    )
                    raise sentio.SentioError(error.code, msg) from error
                raise
            self.siph_available[positioner] = True

    def _sentio(self) -> sentio.MPISentioProber:
        """Return the SENTIO client created in connect()."""
        if self.prober is None:
            msg = "SENTIO is not connected, call connect() first."
            raise RuntimeError(msg)
        return self.prober
