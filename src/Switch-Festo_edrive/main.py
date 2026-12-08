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
# * Module: Switch
# * Instrument: Festo edrive controller

"""SweepMe! driver for Festo edrive motor controllers via Modbus TCP and the festo-edcon library."""

from __future__ import annotations

from typing import Annotated, Any

from edcon.edrive.com_modbus import ComModbus
from edcon.edrive.motion_handler import MotionHandler
from edcon.utils.logging import Logging
from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Micrometers = Annotated[float, Unit("µm")]

SWEEP_MODES: list[str] = ["Absolute position in µm"]

VERBOSE_MODE = False
"""Switch on the logging of the festo-edcon library; once switched on, it cannot be stopped."""


class Device(EmptyDevice):
    """Switch driver for Festo edrive motor controllers: moves to the absolute position of the sweep value."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "Festo edrive"

        self.variables = ["Position", "Set position"]
        self.units = ["µm", "µm"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Communication Parameters
        self.port_manager = False  # the festo-edcon library handles the communication
        self.port_types = ["SOCKET"]  # the port manager still finds possible TCPIP ports

        # Measurement Parameters
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.sweep_mode: str = "Absolute position in µm"
        self.velocity: int | None = None  # set in configure
        self.go_home_after_run: bool = True
        self.do_reach_position: bool = True

        self.com: Any = None
        self.edrive: Any = None

        if VERBOSE_MODE:
            Logging()

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": SWEEP_MODES,
            "Velocity": "5000",
            "Reach position": True,
            "Go home after run": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")

    def connect(self) -> None:
        """Open the Modbus connection and acknowledge pending faults."""
        self.com = ComModbus(self.port_string)
        self.edrive = MotionHandler(self.com)
        self.acknowledge_faults()

    def disconnect(self) -> None:
        """Close the Modbus connection."""
        if self.com is not None:
            self.com.shutdown()
        self.edrive = None
        self.com = None

    def initialize(self) -> None:
        """Enable the power stage, run the referencing if needed and switch on the continuous update."""
        self.enable_power_stage()

        if not self.is_referenced():
            self.run_referencing()

        self.set_continuous_update(True)

    def deinitialize(self) -> None:
        """Optionally move to position 0, then shut down the power stage."""
        if self.go_home_after_run and self.velocity is not None:
            self.move_to_position(0, self.velocity)

        self.shutdown()

    def configure(self) -> None:
        """Convert and check the GUI parameters."""
        parameters = self.gui_parameters
        self.sweep_mode = parameters.get("SweepMode", "Absolute position in µm")
        if self.sweep_mode not in SWEEP_MODES:
            msg = f"SweepMode '{self.sweep_mode}' is not supported. Choose one of {SWEEP_MODES}."
            raise ValueError(msg)

        velocity = parameters.get("Velocity", "5000")
        try:
            self.velocity = int(float(velocity))
        except (TypeError, ValueError):
            msg = f"Velocity must be a number, not '{velocity}'."
            raise ValueError(msg) from None

        self.go_home_after_run = bool(parameters.get("Go home after run", True))
        self.do_reach_position = bool(parameters.get("Reach position", True))

    def unconfigure(self) -> None:
        """Stop a running motion."""
        self.stop_motion()

    def apply(self) -> None:
        """Start the motion to the absolute position of the sweep value in µm without waiting."""
        self.move_to_position(int(float(self.value)), self.velocity, wait=False)

    def reach(self) -> None:
        """Wait until the target position is reached, if 'Reach position' is selected."""
        if self.do_reach_position and not self.is_target_position_reached():
            self.wait_for_target_position()

    def call(self) -> list[float]:
        """Return the current position and the set position in µm."""
        set_position = self.get_set_position()
        # The current position of the position info string is not always up to date: read it separately
        position = self.get_position()
        return [position, set_position]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def acknowledge_faults(self) -> None:
        """Acknowledge the pending faults of the controller."""
        self.edrive.acknowledge_faults()

    @command
    def enable_power_stage(self) -> None:
        """Enable the power stage."""
        self.edrive.enable_powerstage()

    @command
    def shutdown(self) -> None:
        """Shut down the power stage."""
        self.edrive.shutdown()

    @command(returns=("referenced",), reads="state")
    def is_referenced(self) -> bool:
        """Return whether the axis is referenced."""
        return bool(self.edrive.referenced())

    @command
    def run_referencing(self) -> None:
        """Run the referencing and wait until it is done."""
        self.edrive.referencing_task()

    @command
    def set_continuous_update(self, continuous_update: bool) -> None:
        """Switch the continuous update of the motion task on or off."""
        self.edrive.configure_continuous_update(continuous_update)

    @command
    def move_to_position(self, position: Micrometers, velocity: int, wait: bool = True) -> None:
        """Move to an absolute position with the given velocity, optionally waiting until it is reached."""
        self.edrive.position_task(int(position), int(velocity), absolute=True, nonblocking=not wait)

    @command
    def stop_motion(self) -> None:
        """Stop the running motion task."""
        self.edrive.stop_motion_task()

    @command(returns=("target_position_reached",), reads="state")
    def is_target_position_reached(self) -> bool:
        """Return whether the target position is reached."""
        return bool(self.edrive.target_position_reached())

    @command
    def wait_for_target_position(self) -> None:
        """Wait until the target position is reached."""
        self.edrive.wait_for_target_position()

    @command(returns=("set_position",), reads="setpoint")
    def get_set_position(self) -> Micrometers:
        """Return the set position from the position info of the controller."""
        position_string = self.edrive.position_info_string()
        values = position_string.split(": ")[1].replace("[", "").replace("]", "").split(",")
        set_position, _current_position = map(float, values)
        return set_position

    @command(returns=("position",))
    def get_position(self) -> Micrometers:
        """Return the current position."""
        return float(self.edrive.current_position())
