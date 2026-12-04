# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2025-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: FormFactor Velox

"""SweepMe! driver for FormFactor Velox wafer probers."""

from __future__ import annotations

import contextlib
from typing import Annotated, Any, ClassVar, Literal

import velox
from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# SetExternalMode: R = remote control, which disables most of the Velox UI, L = local control
ExternalMode = Literal["R", "L"]

Degrees = Annotated[float, Unit("deg")]


class Device(EmptyDevice):
    """Driver for FormFactor Velox wafer probers."""

    NOTCH_DIRECTIONS: ClassVar[dict[int, str]] = {0: "down", 90: "left", 180: "up", 270: "right"}
    """Flat/notch orientation. Velox documents this under ':prob:waf:ori' as "0 is bottom, 90 equals left,
    180 equals top, 270 equals right"; GetWaferMapParams*.FlatAngle uses the same encoding."""

    MAP_ORIGINS: ClassVar[dict[int, str]] = {1: "upper_left", 2: "upper_right", 3: "lower_left", 4: "lower_right"}
    """Corner that die coordinates are counted from, as returned by GetMapOrientation."""

    CONTACT_HEIGHTS: ClassVar[tuple[str, ...]] = ("C", "O")
    """Chuck Z heights of ReadChuckStatus().PresetHeight that mean the probes are touching the wafer:
    C = Contact, O = Overtravel (contact, pressed in further). The others are 0 = Variable,
    S = Separation, A = Align and T = Search."""

    def __init__(self) -> None:
        """Define the returned variables and the default connection."""
        super().__init__()

        self.shortname = "Velox"
        self.variables = ["Wafer", "Die", "Subsite"]
        self.units = ["", "", ""]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        # Device communication
        self.ip_address: str = "localhost"
        self.target_socket: int = 1412
        self.msg_server: velox.MessageServerInterface | None = None

        # GUI parameters as given by the user
        self.load_angle_label: Any = 0.0

        # Position parameters
        self.loader_is_connected: bool = False
        self.load_angle: float = 0.0
        """Angle in degrees to rotate the wafer during loading, converted in configure()."""

        self.subsites: dict[str, int] = {}
        """Subsite labels and their subsite numbers."""

        self.sweep_mode_wafer: str = "Wafer table"
        self.current_wafer: str = ""
        self.current_die: str = ""
        self.current_subsite: str = ""

    def __del__(self) -> None:
        """Close the connection to Velox before the instance is deleted."""
        self.disconnect_from_velox()

    @staticmethod
    def find_ports() -> list[str]:
        """Return a placeholder to enter an IP address and socket."""
        return ["localhost", "IP:xxx.xxx.xxx.xxx; Port:xxxx"]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Load angle": 0.0,
            "SweepValueWafer": ["Wafer table"],  # filled by the module
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections."""
        # Read with fallbacks: this also runs before the user has picked a port, and from pysweepme
        # scripts that hand over only some of the parameters.
        self.handle_port_string(parameters.get("Port", ""))
        self.load_angle_label = parameters.get("Load angle", 0.0)
        self.sweep_mode_wafer = parameters.get("SweepValueWafer", "Wafer table")

    def handle_port_string(self, port_string: str) -> None:
        """Extract IP address and socket from the port string."""
        port_string = port_string.strip().lower()
        self.target_socket = 1412

        if not port_string:
            # No port chosen yet. Reporting it here would mean raising from apply_gui_parameters, which runs
            # on every parameter edit; connect_to_velox raises a readable error when it is actually needed.
            self.ip_address = ""
        elif "localhost" in port_string:
            self.ip_address = "localhost"
        elif "port" in port_string:
            self.ip_address = port_string.split(";")[0].split(":")[1].strip()
            self.target_socket = int(port_string.split(";")[1].split(":")[1].strip())
        elif "ip" in port_string:
            self.ip_address = port_string.split("ip:")[1].strip()
        else:
            # Try to interpret the port string as an IP address
            self.ip_address = port_string.strip()

    def connect(self) -> None:
        """Connect to the Velox message server and check for a loader."""
        self.connect_to_velox()
        self.loader_is_connected = self.check_loader_status()

    def disconnect(self) -> None:
        """Disconnect from the Velox message server."""
        self.disconnect_from_velox()

    def configure(self) -> None:
        """Check the load angle, switch the loader to remote control and read the position."""
        try:
            self.load_angle = float(self.load_angle_label)
        except (TypeError, ValueError):
            msg = f"Load angle must be a number of degrees, not '{self.load_angle_label}'."
            raise ValueError(msg) from None

        if self.loader_is_connected:
            self.set_external_mode("R")

        self.update_current_position()

    def unconfigure(self) -> None:
        """Move to separation or unload the wafer, and give the loader back to local control."""
        # If no wafer sweep was done or no loader is connected, move to separation without unload
        if self.sweep_mode_wafer == "Current wafer" or not self.loader_is_connected:
            self.separate()
        else:
            self.unload_wafer()

        if self.loader_is_connected:
            self.set_external_mode("L")

    def apply(self) -> None:
        """Move to the next selected wafer, die, and subsite."""
        next_wafer = self.sweepvalues["Wafer"]
        next_die = self.sweepvalues["Die"]
        subsite = self.sweepvalues["Subsite"]

        self.update_current_position()

        # Must not move to Separation before unloading / loading wafer as this will throw an error if the last action
        # was to unload a wafer.
        if self.loader_is_connected and self.current_wafer != next_wafer:
            self.unload_wafer()
            self.load_wafer(next_wafer, self.load_angle)

        self.separate()
        if self.current_die != next_die:
            self.step_to_die(next_die)

        if subsite is not None:
            self.step_to_subsite(subsite)

        self.contact()

    def call(self) -> tuple[str, str, str]:
        """Return the current wafer, die, and subsite."""
        self.update_current_position()
        return self.current_wafer, self.current_die, self.current_subsite

    # --- Module hooks of the WaferProber module ---

    # check_driver: ignore DC004 - a hook of the WaferProber module
    def get_probeplan(self) -> tuple[list[str], list[str], list[str]] | tuple[list[str], list[str]]:
        """Return selected wafers, dies, and subsites. The currently loaded wafermap in VeloxPro is used."""
        self.connect_to_velox()

        wafer = self.get_wafer_list()
        dies = self.get_die_list()
        subsites = self.get_subsite_list()

        self.disconnect_from_velox()

        if wafer:
            return wafer, dies, subsites

        # If only a single wafer is loaded, return only dies and subsites to avoid displaying an empty wafer label
        return dies, subsites

    # check_driver: ignore DC004 - a hook of the WaferProber module
    def get_wafer_geometry(self) -> dict[str, Any]:
        """Return the physical geometry of the wafer map currently loaded in Velox.

        Lets the wafer map take diameter, die pitch and orientation from the prober instead of having them
        typed in by hand. Every entry is optional: a value whose command is unsupported by this Velox
        version, or which the loaded map does not carry, is returned as None instead of raising, so a
        partial answer is still usable.

        Returns:
            Dictionary with the keys:
                diameter_mm:    Wafer diameter in mm. None for a rectangular map.
                pitch_x_mm:     Die pitch in X (horizontal) in mm.
                pitch_y_mm:     Die pitch in Y (vertical) in mm.
                columns:        Number of dies across.
                rows:           Number of dies down.
                map_type:       "wafer" for a round wafer, "rectangle" for a rectangular map.
                notch:          Notch/flat position: "down", "up", "left" or "right". None for a
                                rectangular map.
                flat_length_mm: Length of the flat in mm. 0.0 on a wafer that has a notch instead.
                origin:         Corner the die coordinates count from, e.g. "upper_left".
        """
        opened_here = self.msg_server is None
        self.connect_to_velox()
        try:
            geometry: dict[str, Any] = {
                "diameter_mm": None,
                "pitch_x_mm": None,
                "pitch_y_mm": None,
                "columns": None,
                "rows": None,
                "map_type": None,
                "notch": None,
                "flat_length_mm": None,
                "origin": None,
            }

            # The hook answers the module's dict, so it reads the Velox structures itself instead of through commands
            with contextlib.suppress(velox.SciException):
                dims = velox.GetMapDims()
                geometry["map_type"] = "wafer" if str(dims.MapType).upper().startswith("W") else "rectangle"
                # Velox reports the die index in micrometers.
                geometry["pitch_x_mm"] = float(dims.XIndex) / 1000.0
                geometry["pitch_y_mm"] = float(dims.YIndex) / 1000.0
                geometry["columns"] = int(dims.Columns)
                geometry["rows"] = int(dims.Rows)

            if geometry["map_type"] != "rectangle":
                with contextlib.suppress(velox.SciException):
                    # GetWaferMapParams2 differs from GetWaferMapParams only in the units of the X/Y offsets,
                    # which are not used here - so the older command is a fine fallback on older Velox.
                    params_command = getattr(velox, "GetWaferMapParams2", velox.GetWaferMapParams)
                    params = params_command()
                    geometry["diameter_mm"] = float(params.Diameter)
                    geometry["flat_length_mm"] = float(params.FlatLength)
                    geometry["notch"] = self.NOTCH_DIRECTIONS.get(int(params.FlatAngle), None)
                    if geometry["pitch_x_mm"] is None:
                        geometry["pitch_x_mm"] = float(params.DieWidth) / 1000.0
                        geometry["pitch_y_mm"] = float(params.DieHeight) / 1000.0

            with contextlib.suppress(velox.SciException):
                geometry["origin"] = self.MAP_ORIGINS.get(int(velox.GetMapOrientation().Orientation))

            if all(value is None for value in geometry.values()):
                msg = "Could not read any wafer map geometry from Velox."
                raise RuntimeError(msg)

            return geometry
        finally:
            # Only hand back the connection if this call was the one that opened it, so calling this
            # during a run does not tear down the session the measurement is using.
            if opened_here:
                self.disconnect_from_velox()

    # check_driver: ignore DC004 - a hook of the WaferProber module
    def get_contact_state(self) -> bool:
        """Return whether the probes are currently in contact with the wafer.

        Implementing this function enables the contact-state indicator in the wafer-map panel.

        Read from the chuck's preset Z height, not from the 'IsContactSet' bit of ReadChuckStatus's
        FlagsMode: that bit only says a contact height has been taught, not that the chuck is at it.
        """
        opened_here = self.msg_server is None
        self.connect_to_velox()
        try:
            return str(velox.ReadChuckStatus().PresetHeight).upper() in self.CONTACT_HEIGHTS
        finally:
            if opened_here:
                self.disconnect_from_velox()

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the version of the Velox software."""
        return str(velox.ReportSoftwareVersion())

    @command
    def set_external_mode(self, external_mode: ExternalMode) -> None:
        """Switch Velox to remote control (R), which disables most of its UI, or back to local control (L)."""
        velox.SetExternalMode(external_mode)

    @command(returns=("probing_status",), reads="state")
    def get_probing_status(self) -> str:
        """Read the probing status of the station, e.g. AtFirstDie or Error."""
        return str(velox.GetProbingStatus())

    @command(returns=("cassette_status",), reads="state")
    def get_cassette_status(self) -> str:
        """Read cassette, slot, status and ID of every wafer in the cassettes, one entry per wafer separated by ';'."""
        return str(velox.GetCassetteStatus())

    @command(returns=("wafer",), reads="setpoint")
    def get_current_wafer(self) -> str:
        """Return the ID of the wafer on the chuck."""
        return str(velox.GetWaferID())

    @command(returns=("selected_dies",), reads="state")
    def get_number_of_selected_dies(self) -> int:
        """Read the number of dies of the wafer map that are selected for probing."""
        return int(velox.GetNumSelectedDies())

    @command(returns=("die_x", "die_y"), reads="state")
    def get_die_coordinates(self, die_index: int) -> tuple[int, int]:
        """Read column and row of a die of the wafer map by its index, counted from 1."""
        die_data = velox.GetDieDataAsNum(die_index)
        return int(die_data[1]), int(die_data[2])

    @command(returns=("subsite_label",), reads="state")
    def get_subsite_label(self, subsite_number: int) -> str:
        """Read the label of a subsite, counted from 0; raises IndexError if the subsite has no label."""
        return str(velox.GetSubDieData(subsite_number)[3])

    @command(returns=("subsite_status",), reads="state")
    def get_subsite_status(self, subsite_number: int) -> str:
        """Read the status of a subsite, counted from 0: E enabled, D disabled."""
        return str(velox.GetSubDieStatus(subsite_number))

    @command(returns=("die_x", "die_y", "subsite_number"), reads="setpoint")
    def get_map_position(self) -> tuple[int, int, int]:
        """Read column and row of the current die and the current subsite (-1 if none is selected)."""
        position = velox.ReadMapPosition2()
        return int(position[0]), int(position[1]), int(position[4])

    @command(kind="run")
    def load_wafer_from_slot(self, loadport: int, slot: int, alignment_angle: Degrees) -> None:
        """Load the wafer of a loadport and slot onto the chuck, rotated by the alignment angle."""
        velox.LoadWafer(loadport, slot, str(alignment_angle))

    @command
    def process_wafer(self) -> None:
        """Run the current recipe of the prober on the wafer, e.g. the wafer alignment."""
        velox.ProcessWafer("Prober")

    @command
    def unload_wafer_to_slot(self) -> None:
        """Unload the wafer from the chuck to the slot it came from."""
        velox.UnloadWafer()

    @command
    def step_to_die(self, die: str) -> None:
        """Move to the die with the coordinates 'x,y'."""
        x, y = die.split(",")
        position = velox.StepNextDie(int(x), int(y))
        self.current_die = f"{position[0]},{position[1]}"
        self.current_subsite = str(position[2])

    @command
    def step_to_subsite(self, subsite: str) -> None:
        """Move to a subsite of the current die by its label of the probe plan, e.g. '#1 Subdie A'."""
        if subsite not in self.subsites:
            msg = f"Subsite '{subsite}' is not in the probe plan. Update the probe plan from Velox first."
            raise ValueError(msg)
        self.current_subsite = str(velox.StepNextSubDie(self.subsites[subsite])[0])

    @command
    def contact(self) -> None:
        """Raise the chuck to contact height, so the probes touch the wafer.

        Implementing this function enables the 'Contact' button in the wafer-map panel.
        """
        velox.MoveChuckContact()

    @command
    def separate(self) -> None:
        """Lower the chuck to separation height, so the probes come off the wafer.

        Implementing this function enables the 'Separate' button in the wafer-map panel.
        """
        velox.MoveChuckSeparation()

    @command(returns=("loader_connected",), reads="state", composite=True)
    def check_loader_status(self) -> bool:
        """Return whether a loader is connected to Velox."""
        try:
            return bool(self.get_probing_status() != "Error")
        except velox.SciException:
            return False

    @command(returns=("wafers",), reads="state", composite=True)
    def get_wafer_list(self) -> list[str]:
        """Return the IDs of the wafers in the loader cassette, or of the loaded wafer if the cassette is empty."""
        wafers: list[str] = []
        if not self.check_loader_status():
            return wafers

        for status_string in self.get_cassette_status().split(";"):
            # status_string: [0] Cassette, [1] Slot, [2] SlotStatus, [3] WaferIDStatus, [4] WaferID (if present)
            slot_status = status_string.split(" ")[2]
            if slot_status in ("Testing", "Present"):
                wafers.append(status_string.split(" ")[4])  # an empty slot has no wafer ID

        if not wafers:  # Cassette is empty, get only currently loaded wafer
            wafers = [self.get_current_wafer()]

        return wafers

    @command(returns=("dies",), reads="state", composite=True)
    def get_die_list(self) -> list[str]:
        """Return all selected dies of the current wafer in the format 'x,y'."""
        dies = []
        for die_index in range(1, self.get_number_of_selected_dies() + 1):
            x, y = self.get_die_coordinates(die_index)
            dies.append(f"{x},{y}")
        return dies

    @command(returns=("subsites",), reads="state", composite=True)
    def get_subsite_list(self) -> list[str]:
        """Return the labels of all enabled subsites and keep them for step_to_subsite."""
        self.subsites = {}
        subsite_number = 0
        # GetDieInfo returns only the number of selected subsites, not the total number of subsites
        while True:
            try:
                label = self.get_subsite_label(subsite_number)
            except IndexError:
                # Velox answers without a label if none is defined. Use the subsite number as placeholder label.
                label = str(subsite_number)
            except velox.SciException:
                # End of subdie list reached
                break

            if self.get_subsite_status(subsite_number) == "E":
                # Add the number to the label to ensure uniqueness, as Velox allows several subsites with the same
                # label. If no label is given, strip the whitespace.
                self.subsites[f"#{subsite_number} {label}".strip()] = subsite_number

            subsite_number += 1

        return list(self.subsites)

    @command(returns=("die",), reads="setpoint", composite=True)
    def get_current_die(self) -> str:
        """Return the current die position in the format 'x,y'."""
        self.update_current_position()
        return self.current_die

    @command(returns=("subsite",), reads="setpoint", composite=True)
    def get_current_subsite(self) -> str:
        """Return the current subsite number."""
        self.update_current_position()
        return self.current_subsite

    @command(composite=True)
    def load_wafer(self, wafer: str, alignment_angle: Degrees = 0.0) -> None:
        """Load the wafer with the given ID from the cassette onto the chuck and align it."""
        loadport = -1
        slot = -1

        # Find the slot of the wafer
        for status_string in self.get_cassette_status().split(";"):
            if status_string.split(" ")[2] == "Present" and status_string.split(" ")[4] == wafer:
                loadport = int(status_string.split(" ")[0])
                slot = int(status_string.split(" ")[1])
                break

        if slot < 0:
            msg = f"Wafer '{wafer}' is not in the cassette. Check the cassette status in Velox."
            raise ValueError(msg)

        # With two cassettes, the loadport found here may not be the intended one
        self.load_wafer_from_slot(loadport, slot, alignment_angle)
        # Perform wafer alignment on chuck
        self.process_wafer()

    @command(composite=True)
    def unload_wafer(self) -> None:
        """Unload the wafer from the chuck, if there is one and a loader is connected."""
        # Cannot unload if no wafer on chuck
        if self.get_current_wafer() == "" or not self.loader_is_connected:
            return

        try:
            self.unload_wafer_to_slot()
        except velox.SciException as e:
            # Velox may report a missing wafer although GetWaferID answered one, seen in demo mode
            if "does not have a wafer" not in str(e):
                raise

    # --- Helpers ---

    def update_current_position(self) -> None:
        """Read the current wafer, die position and subsite number."""
        self.current_wafer = self.get_current_wafer()
        die_x, die_y, subsite = self.get_map_position()
        self.current_die = f"{die_x},{die_y}"
        self.current_subsite = str(subsite)

    def connect_to_velox(self) -> None:
        """Open the connection to the Velox message server, if it is not open yet."""
        if self.msg_server is not None:
            return

        if not self.ip_address:
            msg = (
                "No port selected. Click 'Find Ports' and choose 'localhost' if Velox runs on this "
                "computer, or enter the address of the Velox PC as 'IP:xxx.xxx.xxx.xxx; Port:xxxx'."
            )
            raise ValueError(msg)

        try:
            self.msg_server = velox.MessageServerInterface(self.ip_address, self.target_socket).__enter__()
        except Exception as e:
            if "The connection to the Velox Message Server was refused." in str(e):
                msg = "Unable to connect to the Velox software. Start Velox and try again."
                raise ConnectionError(msg) from e

            if isinstance(e, OSError):
                # Any other socket error, e.g. WinError 10049 for an address that does not exist on this computer.
                msg = (
                    f"Unable to reach the Velox message server at '{self.ip_address}:{self.target_socket}'. "
                    "Check the Port field: use 'localhost' if Velox runs on this computer, or "
                    "'IP:xxx.xxx.xxx.xxx; Port:xxxx' for a remote Velox PC."
                )
                raise ConnectionError(msg) from e

            raise

    def disconnect_from_velox(self) -> None:
        """Close the connection to the Velox message server."""
        if self.msg_server is not None:
            self.msg_server.__exit__(None, None, None)
            self.msg_server = None
