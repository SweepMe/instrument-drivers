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
# * Module: Switch
# * Instrument: Coherent Chameleon

"""SweepMe! driver for the Coherent Chameleon Ti:sapphire lasers."""

from __future__ import annotations

import time
from typing import Annotated, Any

from pysweepme.commands import CommandError, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from pysweepme.FolderManager import addFolderToPATH

addFolderToPATH()

from coherent_errors import LASER_ERROR_CODES  # noqa: E402

# What the communication commands take and answer
Nanometers = Annotated[int, Unit("nm")]
Milliwatts = Annotated[float, Unit("mW")]

# The only SweepMode of the driver
WAVELENGTH = "Wavelength in nm"


class ChameleonError(Exception):
    """The laser is in a state that does not allow the run to continue."""


class Device(EmptyDevice):
    """Driver for the Coherent Chameleon Ti:sapphire lasers, developed for the Chameleon Ultra II.

    The user documentation is in doc/description.md.
    """

    # Methods offered to SweepMe!'s ActionManager; a class attribute like in EmptyDevice
    actions = ["close_shutter", "open_shutter", "set_laser_on", "set_laser_on_standby"]  # noqa: RUF012

    # Waiting for the tuning to finish after a wavelength change, in s
    TUNING_POLL_INTERVAL = 0.1
    TUNING_TIMEOUT = 30

    # Interval in s between the queries of the modelock status
    MODELOCK_POLL_INTERVAL = 0.3

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Chameleon"

        self.variables = ["Wavelength", "Shutter open", "Power", "Mode locked"]
        self.units = ["nm", "", "mW", ""]
        self.plottype = [True, True, True, False]
        self.savetype = [True, True, True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {"timeout": 10, "baudrate": 19200, "EOL": "\r\n"}

        # GUI parameters as chosen by the user, converted in 'configure'
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.sweepmode: str = WAVELENGTH

        # Converted in 'configure'
        self._auto_shutter: bool = True
        """Close the shutter while the laser tunes to a new wavelength."""
        self._open_shutter_on_start: bool = True
        self._close_shutter_at_end: bool = True
        self.alignment_mode: bool = False
        self.modelock_timeout: float = 10.0

        # State of the laser as last sent or read
        self._is_shutter_open: bool = False
        self.wln: int = 690
        self._is_mode_locked: bool | None = None

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the fields that are shown in the graphical user interface."""
        del parameters
        return {
            "Close shutter while tuning": True,
            "Open shutter at start": True,
            "Close shutter at end": True,
            "": None,
            "Modelock search timeout in s": 10.0,
            "Alignment mode": False,
            "SweepMode": [WAVELENGTH],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the parameters of the graphical user interface; they are converted in 'configure'."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.sweepmode = parameters.get("SweepMode", WAVELENGTH)

    def disconnect(self) -> None:
        """Close the shutter at the end of the run."""
        self.set_shutter_state(False)

    def initialize(self) -> None:
        """Switch off echo and prompt, and check the faults, the key switch and the laser state."""
        self.set_echo(False)
        # The prompt may have been turned on by the Chameleon software of Coherent
        self.set_prompt(False)

        faults = self.check_errors()
        if faults:
            debug(f"Faults of the Chameleon laser: {faults}")

        if not self.check_key_turned():
            msg = "The key switch of the Chameleon laser is off. Turn it on and start the run again."
            raise ChameleonError(msg)

        if not self.get_laser_status():
            msg = "The Chameleon laser is in standby. Switch it on and start the run again."
            raise ChameleonError(msg)

        self.get_shutter_state()

    def deinitialize(self) -> None:
        """Report the faults of the laser after the run."""
        faults = self.check_errors()
        if faults:
            debug(f"Faults of the Chameleon laser after the run: {faults}")

    def configure(self) -> None:
        """Convert the GUI parameters, set the alignment mode and open the shutter if selected."""
        parameters = self.gui_parameters
        self._open_shutter_on_start = bool(parameters.get("Open shutter at start", True))
        self._close_shutter_at_end = bool(parameters.get("Close shutter at end", True))
        self._auto_shutter = bool(parameters.get("Close shutter while tuning", True))
        self.alignment_mode = bool(parameters.get("Alignment mode", False))
        # For safety, the alignment mode is left during a wavelength change, which increases the power: the shutter
        # is then always closed while tuning
        if self.alignment_mode:
            self._auto_shutter = True
            debug("Chameleon: 'Close shutter while tuning' is used because the alignment mode is selected.")

        self.modelock_timeout = float(parameters.get("Modelock search timeout in s", 10.0))
        if self.modelock_timeout < 0:
            msg = f"Modelock search timeout in s must be 0 or more, not {self.modelock_timeout}."
            raise ValueError(msg)

        if self.sweepmode != WAVELENGTH:
            msg = f"SweepMode '{self.sweepmode}' is not supported, use '{WAVELENGTH}'."
            raise ValueError(msg)

        self._apply_alignment_mode(self.alignment_mode)

        if self._open_shutter_on_start:
            self.set_shutter_state(True)

    def poweron(self) -> None:
        """Switch the laser on."""
        self.set_laser_on()

    def poweroff(self) -> None:
        """Close the shutter if selected."""
        if self._close_shutter_at_end:
            self.set_shutter_state(False)

    def apply(self) -> None:
        """Set the new wavelength, leaving the alignment mode for the change if it is used."""
        if self._auto_shutter:
            self.close_shutter()

        if self.alignment_mode:
            debug("Chameleon: leaving the alignment mode to change the wavelength.")
            self._apply_alignment_mode(False)

        if not self.is_in_alignment_mode():
            self.set_wavelength(float(self.value))

        if self.alignment_mode:
            self._apply_alignment_mode(True)

    def reach(self) -> None:
        """Wait until the laser is tuned and mode-locked, then open the shutter if it was closed while tuning."""
        self._is_mode_locked = False

        if not self._wait_for_tuning():
            return

        self._is_mode_locked = self._wait_for_modelock()
        if self.is_run_stopped():
            return
        if not self._is_mode_locked:
            debug(f"Warning: the Chameleon laser did not modelock within the timeout of {self.modelock_timeout} s.")

        if self._auto_shutter:
            self.open_shutter()

    def call(self) -> list[Any]:
        """Return wavelength, shutter state, power and whether the laser is mode-locked."""
        return [
            self.get_wavelength(),
            self.get_shutter_state(),
            self.get_power(),
            self._is_mode_locked,
        ]

    # ----- Communication commands -----

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the serial number of the laser."""
        return self.query_port("?SN")

    @command
    def set_echo(self, echo: bool) -> None:
        """Switch the echo of the characters sent to the laser on or off."""
        self.write_port(f"ECHO={int(echo)}")

    @command
    def set_prompt(self, prompt: bool) -> None:
        """Switch the prompt that the laser sends after each command on or off."""
        self.write_port(f"PROMPT={int(prompt)}")

    @command(returns=("faults",), reads="state")
    def check_errors(self) -> str:
        """Return the active faults as text separated by commas, or an empty text if there are none."""
        errors = self.query_port("?F")
        if errors == "System OK":
            return ""

        errors_list = [int(err) for err in errors.split("&")]
        return ",".join([LASER_ERROR_CODES.get(err, f"Unknown fault {err}") for err in errors_list])

    @command(returns=("key_switch_on",), reads="state")
    def check_key_turned(self) -> bool:
        """Return whether the key switch of the laser is on."""
        return bool(int(self.query_port("?K")))

    @command(returns=("laser_status",), reads="state")
    def get_laser_status(self) -> int:
        """Return the laser status, 0 for standby and 1 for on; a laser that is off due to a fault raises."""
        answer = int(self.query_port("?L"))
        if answer == 2:  # noqa: PLR2004 - status code of the manual
            msg = "The Chameleon laser is off due to a fault. Check the faults on the power supply."
            raise ChameleonError(msg)
        return answer

    @command
    def set_laser_on(self) -> None:
        """Reset the faults and switch the laser on; the key switch must be on."""
        self.write_port("Laser=1")

    @command
    def set_laser_on_standby(self) -> None:
        """Put the laser in standby; turning the key switch to standby and back to on overrides it."""
        self.write_port("Laser=0")

    @command
    def set_shutter_state(self, shutter_open: bool) -> None:
        """Open or close the external shutter."""
        self.write_port(f"SHUTTER={int(shutter_open)}")
        self._is_shutter_open = shutter_open

    @command(returns=("shutter_open",), reads="setpoint")
    def get_shutter_state(self) -> bool:
        """Return whether the external shutter is open."""
        self._is_shutter_open = bool(int(self.query_port("?S")))
        return self._is_shutter_open

    @command(composite=True, kind="run")
    def open_shutter(self, check_laser_on: bool = True) -> None:
        """Open the external shutter and, if check_laser_on, raise if the laser is not on."""
        self.set_shutter_state(True)
        if check_laser_on and not self.get_laser_status():
            msg = "The Chameleon laser is not on."
            raise ChameleonError(msg)

    @command(composite=True)
    def close_shutter(self) -> None:
        """Close the external shutter."""
        self.set_shutter_state(False)

    @command(composite=True)
    def toggle_shutter(self) -> None:
        """Close the external shutter if it is open, else open it."""
        self.set_shutter_state(not self.get_shutter_state())

    @command
    def set_wavelength(self, wavelength: Nanometers) -> None:
        """Set the wavelength; the laser limits a value beyond its tuning range to the range."""
        self.write_port(f"WAVELENGTH={wavelength:03d}")
        self.wln = wavelength

    @command(returns=("wavelength",), reads="setpoint")
    def get_wavelength(self) -> Nanometers:
        """Return the last commanded wavelength."""
        self.wln = int(self.query_port("?VW"))
        return self.wln

    @command(returns=("tuning_status",), reads="state")
    def get_tuning_status(self) -> int:
        """Return the tuning status: 0 ready, 1 tuning, 2 searching modelock, 3 recovery in progress."""
        return int(self.query_port("?TS"))

    @command(returns=("modelock_status",), reads="state")
    def get_modelock_status(self) -> int:
        """Return the modelock status: 0 off (standby), 1 mode-locked, 2 CW."""
        return int(self.query_port("?MDLK"))

    @command
    def set_alignment_mode(self, alignment_mode: bool) -> None:
        """Enter or leave the alignment mode, in which the wavelength cannot be changed."""
        self.write_port(f"ALIGN={int(alignment_mode)}")

    @command(returns=("alignment_mode",), reads="setpoint")
    def is_in_alignment_mode(self) -> bool:
        """Return whether the laser is in the alignment mode."""
        return bool(int(self.query_port("?ALIGN")))

    @command
    def home(self) -> None:
        """Home the tuning motor, which takes 3 s to 30 s."""
        self.write_port("HM=1")

    @command(returns=("power",))
    def get_power(self) -> Milliwatts:
        """Return the output power."""
        return float(self.query_port("PRINT UF POWER"))

    # ----- Helpers -----

    def _apply_alignment_mode(self, alignment_mode: bool) -> None:
        """Enter or leave the alignment mode unless the laser is already in the requested mode."""
        if self.is_in_alignment_mode() == alignment_mode:
            debug("Chameleon: the alignment mode is already as requested.")
            return
        debug(f"Chameleon: switching the alignment mode {'on' if alignment_mode else 'off'}.")
        self.set_alignment_mode(alignment_mode)

    def _wait_for_tuning(self) -> bool:
        """Wait until the laser has finished tuning; False if the run was stopped meanwhile."""
        attempts = int(self.TUNING_TIMEOUT / self.TUNING_POLL_INTERVAL) + 1
        for _ in range(attempts):
            time.sleep(self.TUNING_POLL_INTERVAL)
            if self.is_run_stopped():
                return False
            if self.get_tuning_status() == 0:
                return True

        msg = f"The Chameleon laser did not finish tuning within {self.TUNING_TIMEOUT} s."
        raise TimeoutError(msg)

    def _wait_for_modelock(self) -> bool:
        """Wait until the laser is mode-locked; False if it is not within the timeout or the run was stopped."""
        attempts = int(self.modelock_timeout / self.MODELOCK_POLL_INTERVAL) + 1
        for _ in range(attempts):
            time.sleep(self.MODELOCK_POLL_INTERVAL)
            if self.is_run_stopped():
                return False
            if self.get_modelock_status() == 1:
                return True
        return False

    # check_driver: ignore DC004 - a helper of the commands, kept public for existing scripts
    def query_port(self, query: str = "") -> str:
        """Send a query and return the answer of the laser."""
        self.port.write(query)
        return self.port.read()

    # check_driver: ignore DC004 - a helper of the commands, kept public for existing scripts
    def write_port(self, command: str) -> None:
        """Send a command and read the empty line the laser answers; raise if the laser refuses it."""
        self.port.write(command)
        reply = self.port.read()
        if "ERROR" in reply.upper():
            msg = f"The Chameleon laser refused '{command}': {reply}"
            raise CommandError(msg)
