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


# SweepMe! driver
# * Module: WaferProber
# * Instrument: SemiProbe PILOT / SP Map

"""SweepMe! driver for SemiProbe probe stations controlled by the PILOT software."""

from __future__ import annotations

import socket
import time
from typing import Annotated, Any

import numpy as np
from pysweepme import EmptyDevice, debug
from pysweepme.commands import Range, command

# Port field entries and the TCP port of the PILOT 'Communications Controller' they lead to
PLACEHOLDER_IP = "xxx.xxx.xxx.xxx"
LOCALHOST = "localhost"
LOCALHOST_ADDRESS = ("127.0.0.1", 5050)
REMOTE_TCP_PORT = 4000

EOL = "\n"  # selectable in the PILOT Communications Controller
ENCODING = "latin-1"
RECEIVE_SIZE = 1024
ANSWER_SUFFIX_LENGTH = 3  # characters cut from the end of every answer

READ_TIMEOUT_S = 10.0  # default wait for an answer
MOVE_TIMEOUT_S = 300.0  # wait for the answer of a movement command

FEATURE_FOUND_TEXT = "Executed!"

# VSetGetScore accepts scores between 20 and 100; the driver has always refused both ends
Score = Annotated[int, Range(21, 99)]


class Device(EmptyDevice):
    """Driver for SemiProbe probe stations controlled by the PILOT software (SP Map)."""

    def __init__(self) -> None:
        """Define the returned variables and the defaults of every attribute."""
        super().__init__()

        self.shortname = "PILOT"  # short name will be shown in the sequencer
        self.variables = ["Die index", "Die x", "Die y"]
        self.units = ["", "", ""]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        # The driver opens its own TCP socket to the PILOT Communications Controller
        self.port_manager = False
        self.timeout = 1  # socket timeout in s of a single receive

        self.verbose = False

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.is_contact_wafer: bool = False
        self.find_feature_retries: int = 0
        self.feature_found: bool = False

        self.client: socket.socket | None = None
        self.last_answer: str = ""

        self.index: str = ""
        self.die_x: str = ""
        self.die_y: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Contact wafer": False,
            "": None,
            "Find feature": None,
            "Retries": 0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and add the 'Feature found' variable when find feature is used."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.is_contact_wafer = parameters.get("Contact wafer", False)

        try:
            use_find_feature = int(parameters.get("Retries", 0)) > 0
        except (TypeError, ValueError):
            use_find_feature = False  # validated in configure()

        if use_find_feature:
            self.variables = ["Die index", "Die x", "Die y", "Feature found"]
            self.units = ["", "", "", ""]
            self.plottype = [True, True, True, True]
            self.savetype = [True, True, True, True]
        else:
            self.variables = ["Die index", "Die x", "Die y"]
            self.units = ["", "", ""]
            self.plottype = [True, True, True]
            self.savetype = [True, True, True]

    def find_ports(self) -> list[str]:
        """Return the entries of the Port field: the IP address placeholder and localhost."""
        return [PLACEHOLDER_IP, LOCALHOST]

    # --- semantic functions ---

    def connect(self) -> None:
        """Open the TCP connection to the PILOT Communications Controller."""
        if self.port_string == PLACEHOLDER_IP:
            msg = "Please enter the IP address of the SemiProbe PILOT computer as Port."
            raise ValueError(msg)
        if self.port_string == LOCALHOST:
            ip, port = LOCALHOST_ADDRESS
        else:
            ip, port = self.port_string, REMOTE_TCP_PORT

        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.settimeout(self.timeout)
        try:
            client.connect((ip, port))
        except TimeoutError:
            debug("Connection timed out. Please check the IP/port and network connectivity.")
            client.close()
            raise
        except ConnectionRefusedError:
            debug(
                "Connection refused. Please ensure the PILOT 'Communications Controller' is running and accessible.",
            )
            client.close()
            raise
        except OSError as e:
            debug(f"Socket error during connection: {e}. Please check network configuration.")
            client.close()
            raise
        except Exception as e:
            debug(f"An unexpected error occurred during connection: {e}")
            client.close()
            raise
        self.client = client

    def disconnect(self) -> None:
        """Release the PILOT connection and close the socket."""
        if self.client is None:
            return
        try:
            self.reset_connection()
        finally:
            self.client.close()
            self.client = None

    def configure(self) -> None:
        """Convert the GUI parameters, switch the motors on and move the chuck to separation height."""
        try:
            self.find_feature_retries = int(self.gui_parameters.get("Retries", 0))
        except (TypeError, ValueError):
            retries = self.gui_parameters.get("Retries")
            msg = f"Retries must be a whole number of find feature attempts, not '{retries}'."
            raise ValueError(msg) from None

        self.switch_motor(True)
        self.move_z_separation()

    def unconfigure(self) -> None:
        """Move the chuck to separation height."""
        if self.client is None:
            return  # the connection failed, there is nothing to move
        self.move_z_separation()

    def apply(self) -> None:
        """Separate, move to the new die, run find feature if selected and go to contact if selected."""
        if self.verbose:
            debug(f"PILOT new setvalue: {self.value}")
        die_str = self.sweepvalues["Die"]
        xy, self.index = die_str.split("#")
        self.die_x, self.die_y = xy.split(",")
        if not isinstance(self.value, str):
            msg = "Sweep value must be a string of the 'Die[<x>,<y>]_Sub[<subsite index>#<Label>]'"
            raise TypeError(msg)

        self.move_z_separation()

        # move to new die xy and subsite
        self.move_die(int(self.die_x), int(self.die_y))
        for _ in range(self.find_feature_retries):  # if self.find_feature_retries is 0, the loop does not run.
            self.find_feature()
            answer = self.get_last_answer()
            debug(f"Find feature: {answer}")
            self.feature_found = FEATURE_FOUND_TEXT in answer

        # without a found feature, the chuck stays at separation height
        if self.is_contact_wafer and not (self.find_feature_retries > 0 and not self.feature_found):
            self.move_z_contact()

    def call(self) -> list[Any]:
        """Return die index, die x, die y and, with find feature, whether the feature was found."""
        if self.find_feature_retries > 0:
            return [self.index, int(self.die_x), int(self.die_y), self.feature_found]
        return [self.index, int(self.die_x), int(self.die_y)]

    # --- hooks of the WaferProber module ---

    # check_driver: ignore DC004 - a hook of the WaferProber module (Update button opens a file dialog)
    def get_probeplan(self, path: str) -> tuple[list[str], list[str], list[str]]:
        """Read the dies of the wafer map from an .smt file of SP Map.

        The dies are returned as '<x>,<y>#<index>'. Wafers and subsites are not supported.
        """
        navigation_array = self.load_smt_file(path)
        dies = [
            f"{int(navigation_array[i, 1])},{int(navigation_array[i, 2])}#{int(navigation_array[i, 0])}"
            for i in range(navigation_array.shape[0])
        ]
        subsites: list[str] = []
        wafers: list[str] = []
        return wafers, dies, subsites

    def load_smt_file(self, path: str) -> np.ndarray:
        """Load the wafer navigation map from an .smt file. Only the die coordinates are supported."""
        return np.genfromtxt(path, delimiter=",", skip_header=16, skip_footer=1)

    # --- communication commands ---
    # The docstrings are taken from the SemiProbe PILOT user manual (Rev 072616).
    # The commands that move or switch something keep the answer of the prober for get_last_answer().

    @command(returns=("answer",), reads="state")
    def get_last_answer(self) -> str:
        """Return the last answer of the prober, e.g. to check the result of a movement."""
        return self.last_answer

    @command
    def initialize_system(self) -> None:
        """PIInitialize - Initialize the probing/inspection system."""
        self._write_message("21")
        self._read_message()

    @command
    def reset_connection(self) -> None:
        """Release the connection to the PILOT Communications Controller (command 1, no answer)."""
        self._write_message("1")

    @command(returns=("x_position", "y_position"), reads="setpoint")
    def get_xy_position(self) -> tuple[float, float]:
        """PIGetXYPosition - Get the current X and Y position index of the stage."""
        self._write_message("24")
        answer_splitted = self._read_message().split(" ")
        return float(answer_splitted[-1]), float(answer_splitted[-2])

    @command(returns=("z_position", "theta_position"), reads="setpoint")
    def get_zt_position(self) -> tuple[str, str]:
        """PIGetZTPosition - Get the current Z and T position of the stage, as the prober answers them."""
        self._write_message("25")
        answer_splitted = self._read_message().split(" ")
        return answer_splitted[-1], answer_splitted[-2]

    @command
    def stop(self) -> None:
        """PIEMO - Stop all movement of the prober."""
        self._write_message("35")
        self._read_message()

    @command
    def move_load_position(self) -> None:
        """PIMoveToLoad - Move the chuck to the load position."""
        self._write_message("19")
        self._read_message(MOVE_TIMEOUT_S)

    @command
    def move_z_contact(self) -> None:
        """PIMoveZContact - Raise the chuck to the contact position, so the probes touch the wafer."""
        self._write_message("15")
        self._read_message(MOVE_TIMEOUT_S)

    @command
    def move_z_separation(self) -> None:
        """PIMoveZSeparation - Lower the chuck to the separation position."""
        self._write_message("16")
        self._read_message(MOVE_TIMEOUT_S)

    @command
    def move_xy_absolute(self, x_position: float, y_position: float, xy_speed: int) -> None:
        """PIMoveXYAbsolute - Move X and Y to the location specified."""
        self._write_message(f"13 {x_position} {y_position} {xy_speed}")
        self._read_message(MOVE_TIMEOUT_S)

    @command
    def move_z_absolute(self, z_position: float, z_speed: int) -> None:
        """PIMoveZAbsolute - Move Z to the location specified."""
        self._write_message(f"14 {z_position} {z_speed}")
        self._read_message(MOVE_TIMEOUT_S)

    @command
    def move_theta_absolute(self, theta_position: float, theta_speed: int) -> None:
        """PIMoveThetaAbsolute - Move Theta to the specified location."""
        self._write_message(f"17 {theta_position} {theta_speed}")
        self._read_message(MOVE_TIMEOUT_S)

    @command
    def move_die(self, die_x: int, die_y: int) -> None:
        """SPMMove - Move the map to a specific die location (index)."""
        self._write_message(f"4000 MoveState= L, X= {die_x}, Y= {die_y}")
        self._read_message(MOVE_TIMEOUT_S)

    @command
    def move_die_next(self) -> None:
        """SPMMove - Move the map to the next die location (index)."""
        self._write_message("4000 MoveState= N")
        self._read_message(MOVE_TIMEOUT_S)

    @command
    def move_die_previous(self) -> None:
        """SPMMove - Move the map to the previous die location (index)."""
        self._write_message("4000 MoveState= P")
        self._read_message(MOVE_TIMEOUT_S)

    @command
    def set_die_home(self) -> None:
        """SPMSetHome - Set the home die position to the current prober position."""
        self._write_message("4002")
        self._read_message()

    @command(returns=("die_state",), reads="state")
    def die_state(self) -> str:
        """SPMDieState - Inquire probable status of the current die location (X= -1, Y= -1)."""
        self._write_message("4007 X= -1, Y= -1")
        return self._read_message()

    @command
    def switch_motor(self, motors_on: bool) -> None:
        """PIMotorsOnOff - Turn the motors of the XYZ and theta axis on or off."""
        self._write_message(f"70 MotorState= {int(motors_on)}")
        self._read_message()

    @command
    def find_feature(self) -> None:
        """VFindFeature - Find feature in current die and move to its location; the answer says whether it worked."""
        self._write_message("331")
        self._read_message()

    @command
    def align_wafer(self) -> None:
        """VAlignWafer - Align the Wafer."""
        self._write_message("329")
        self._read_message()

    @command
    def go_home(self) -> None:
        """VFindHome - Go to the home position."""
        self._write_message("330")
        self._read_message(MOVE_TIMEOUT_S)

    @command(returns=("score",), reads="last")
    def get_score(self) -> int:
        """VSetGetScore - Retrieve the previous score result from the last attempt to find a model."""
        self._write_message("343 Type= G")
        return int(self._read_message().split(" ")[-1])

    @command
    def set_score(self, minimum_score: Score) -> None:
        """VSetGetScore - Set the score to use when looking for a model."""
        self._write_message(f"343 Type= S: Score= {minimum_score}:")
        self._read_message()

    @command
    def switch_light(self, light_on: bool) -> None:
        """PILightSource - Turn the microscope illuminator on or off."""
        self._write_message(f"53 {int(light_on)}")
        self._read_message()

    # --- socket helpers: all traffic with the prober goes through these two ---

    def _write_message(self, cmd: str) -> None:
        """Send a command over the socket, terminated by the EOL selected in the PILOT Communications Controller."""
        if self.client is None:
            msg = "Not connected to the PILOT Communications Controller, call connect() first."
            raise ConnectionError(msg)
        if self.verbose:
            debug(f"PILOT command: {cmd}")
        self.client.send((cmd + EOL).encode(ENCODING))

    def _read_message(self, timeout: float = READ_TIMEOUT_S) -> str:
        """Receive one answer and keep it for get_last_answer().

        Single receives time out after self.timeout; they are repeated until an answer arrives, the timeout in s has
        passed (TimeoutError) or the run is stopped (empty answer).
        """
        if self.client is None:
            msg = "Not connected to the PILOT Communications Controller, call connect() first."
            raise ConnectionError(msg)
        start_time = time.time()
        while True:
            try:
                answer = self.client.recv(RECEIVE_SIZE).decode(ENCODING)
            except TimeoutError:
                pass
            else:
                if self.verbose:
                    debug(f"PILOT response: {answer}")
                self.last_answer = answer[:-ANSWER_SUFFIX_LENGTH]
                return self.last_answer

            if time.time() - start_time > timeout:
                msg = f"No answer from the PILOT software within {timeout} s."
                raise TimeoutError(msg)

            if self.is_run_stopped():
                self.last_answer = ""
                return self.last_answer
