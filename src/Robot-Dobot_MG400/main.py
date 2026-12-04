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
# * Module: Robot
# * Instrument: Dobot MG400

"""SweepMe! driver for the Dobot MG400 robot arm, controlled over its TCP/IP remote interface."""

from __future__ import annotations

import importlib
import json
import select
import socket
import time
from typing import Annotated, Any, ClassVar

from pysweepme import EmptyDevice, addFolderToPATH, debug
from pysweepme.commands import CommandError, Range, Unit, command

addFolderToPATH()

import dobot_alarms  # noqa: E402 - found through the libs folder added to the path above
import dobot_api  # noqa: E402 - found through the libs folder added to the path above

# SweepMe! reloads this file automatically when it changes, but modules from the libs folder stay cached in
# sys.modules. Reload them here so that a driver update does not run with stale library code.
importlib.reload(dobot_alarms)
importlib.reload(dobot_api)

# Log every command sent to and every reply received from the robot.
DEBUG_MODE: bool = False

Millimetres = Annotated[float, Unit("mm")]
Degrees = Annotated[float, Unit("°")]
Kilograms = Annotated[float, Unit("kg")]
Seconds = Annotated[float, Unit("s")]
Percent = Annotated[int, Unit("%")]
CollisionLevel = Annotated[int, Range(0, 5)]

# The home position of the 'Go home' movement, fixed in the driver: x, y, z in mm and r in deg
HOME_POSITION: tuple[float, float, float, float] = (350.0, 0.0, 0.0, 0.0)


class DobotConnectionError(Exception):
    """Raised when the TCP connection to the robot cannot be established or is lost."""


class DobotTimeoutError(Exception):
    """Raised when the robot does not reply to a command within the timeout."""


class DobotResponseError(CommandError):
    """Raised when the robot replies to a command with a non-zero error code, which is kept in `code`."""


class DobotMotionError(Exception):
    """Raised when a movement fails or is interrupted, e.g. by a collision or an alarm."""


class Device(EmptyDevice):
    """Driver to control a Dobot MG400 robotic arm."""

    # the axes of the Robot module with their default values
    axes: ClassVar[dict[str, dict[str, float]]] = {
        "x": {"Value": 350.0},
        "y": {"Value": 0.0},
        "z": {"Value": 0.0},
        "r": {"Value": 0.0},
    }

    actions: ClassVar[list[str]] = ["go_home"]

    def __init__(self) -> None:
        """Define the returned variables and the default settings."""
        super().__init__()

        self.shortname = "MG400"  # short name will be shown in the sequencer

        self.variables = ["x", "y", "z", "r"]
        self.units = ["mm", "mm", "mm", "°"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        # the driver opens its own TCP connections to the dashboard (29999) and motion (30003) ports
        self.port_manager = False

        self.reach_position_timeout: float = 30.0

        self._last_xyzr: tuple[float | None, float | None, float | None, float | None] = (None, None, None, None)

        # Set when a movement fails (collision, timeout, alarm). Used to skip the 'go home at end' movement,
        # so that the robot pauses where it stopped instead of moving through a possibly blocked path.
        self._motion_error: bool = False

        # Target of the last movement command. sync() verifies that this position is actually reached,
        # because the Sync() reply of the robot can arrive while the robot is still moving.
        self._last_target: tuple[float, float, float, float] | None = None

        # set by the Robot module before apply(): axis -> new value
        self.sweepvalues: dict[str, Any] = {}

        # Communication
        self.port_string: str = ""
        self.api_dashboard: DobotDashboard | None = None
        self.api_move: DobotMove | None = None

        # GUI parameters as handed over, and the values converted from them in configure()
        self.gui_parameters: dict[str, Any] = {}
        self.length_unit: str = "mm"
        self.go_home_start: bool = False
        self.go_home_end: bool = False

        self.payload_weight: float = 0.0
        self.payload_x_offset: float = 0.0
        self.payload_y_offset: float = 0.0
        self.collision_level: int = 5

        self.acceleration_factor: int = 10
        self.global_speed_factor: int = 100
        self.speed_factor: int = 10

        self.use_jump_mode: bool = False
        self.movement_height: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Port": "192.168.1.6",  # Standard IP of first Ethernet port
            "Unit": ["mm"],
            "Collision level": ["5", "4", "3", "2", "1", "0"],
            "Acceleration factor": 10,
            "Global speed factor": 100,
            "Speed factor": "10",
            "": None,  # Empty line
            "Payload": None,  # Section label
            "Payload weight in kg": 0.0,
            "Payload x offset": 0.0,
            "Payload y offset": 0.0,
            " ": None,  # Another empty line with a different empty key
            "Jump": None,  # Section label
            "Use jump mode": False,
            "Movement height": 0.0,
            "  ": None,  # Another empty line with a different empty key
            "GoHomeStart": True,
            "GoHomeEnd": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI values; they are converted in configure()."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "192.168.1.6")

        self.length_unit = parameters.get("Unit", "mm")
        self.go_home_start = bool(parameters.get("GoHomeStart", True))
        self.go_home_end = bool(parameters.get("GoHomeEnd", True))

        self.variables = ["x", "y", "z", "r"]
        self.units = [self.length_unit] * 3 + ["°"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def connect(self) -> None:
        """Open the TCP connections to the dashboard and the motion port and check that the robot answers."""
        port_api_dashboard = 29999
        port_api_move = 30003

        # If anything fails during connect, close the sockets that were already opened. Otherwise, a stale
        # connection stays open in the SweepMe! process and the robot rejects the next run as second client.
        try:
            self.api_dashboard = DobotDashboard(self.port_string, port_api_dashboard)
            self.api_move = DobotMove(self.port_string, port_api_move)

            # A robot that is not in remote control mode accepts the TCP connection but does not answer
            # commands. Check the communication here to give a clear message instead of a timeout at the
            # first real command.
            try:
                mode = self.get_robot_mode()
            except DobotTimeoutError as exc:
                msg = (
                    f"The robot at {self.port_string} accepted the TCP connection but does not answer "
                    "commands. Connect to the robot with DobotStudioPro and set 'Configuration -> Remote "
                    "Control -> Current Mode' to 'TCP/IP Secondary Development'. If the mode is already set, "
                    "another program might be blocking the robot or the controller needs a restart."
                )
                raise DobotConnectionError(msg) from exc
        except Exception:
            self.disconnect()
            raise

        if DEBUG_MODE:
            mode_name = dobot_alarms.ROBOT_MODES.get(mode, "unknown")
            debug(f"MG400: connected, robot mode is {mode} ({mode_name})")

    def disconnect(self) -> None:
        """Close the TCP connections."""
        if self.api_dashboard is not None:
            self.api_dashboard.close()
        if self.api_move is not None:
            self.api_move.close()

    def initialize(self) -> None:
        """Clear the alarms, enable the robot with the payload, set the collision handling and go home if wanted."""
        # initialize() runs before configure() and needs the payload and the collision level
        self._convert_gui_parameters()

        self._motion_error = False
        self.clear_error()
        self.reset_robot()

        # first without any parameters. Otherwise, the robot tends to throw error 105 "Servo on failed"
        self.enable_robot()
        self.enable_robot(self.payload_weight, self.payload_x_offset, self.payload_y_offset, 0.0)

        self.set_collision_level(self.collision_level)
        self.set_collision_response_pause()

        # set_payload() should be used to set the payload properties. However, the command did not work correctly
        # and now the payload properties are handed over with enable_robot().

        if self.go_home_start:
            self.go_home()

    def deinitialize(self) -> None:
        """Go home if wanted and no movement failed, then disable the robot."""
        if self.api_dashboard is None:
            return  # connect() failed - there is nothing to move or to disable

        try:
            if self.go_home_end:
                try:
                    has_alarm, alarm_message = self.read_alarms()
                except Exception:  # robot state unknown: do not risk a movement
                    has_alarm = True
                    alarm_message = "The robot alarms could not be read."
                if self._motion_error or has_alarm:
                    # Safety: after a collision or failed movement the robot must pause where it stopped
                    # instead of moving to the home position through a possibly blocked path.
                    debug(
                        "MG400: skipping 'go home at end' because a movement failed or the robot has alarms. "
                        "The robot stays at its current position.\n" + alarm_message,
                    )
                else:
                    self.go_home()
        finally:
            # disabling must not raise a secondary error during shutdown, e.g. when the connection was lost
            try:
                self.disable_robot()
            except Exception as exc:  # shutdown continues, the reason goes to the debug log
                debug(f"MG400: could not disable the robot during shutdown: {exc}")

    def configure(self) -> None:
        """Convert and check the GUI values, then set accelerations and speeds and read the start position."""
        self._convert_gui_parameters()
        self.set_acceleration_linear(self.acceleration_factor)
        self.set_speed_global(self.global_speed_factor)
        self.set_speed_linear(self.speed_factor)
        self._last_xyzr = self.get_position()

    def unconfigure(self) -> None:
        """Move up to the movement height in jump mode, unless a movement failed."""
        if self.api_move is None:
            return  # connect() failed - there is nothing to move
        if self.use_jump_mode and not self._motion_error:
            self.move_linear(self._last_xyzr[0], self._last_xyzr[1], self.movement_height, self._last_xyzr[3])
            self.sync(self.reach_position_timeout)

    def reconfigure(self, parameters: dict[str, Any] | None = None, keys: list[str] | None = None) -> None:
        """Apply a changed speed factor; other GUI values changed by the {...} parameter system are not applied."""
        parameters = parameters or {}
        if "Speed factor" in (keys or []):
            self.gui_parameters = {**self.gui_parameters, "Speed factor": parameters.get("Speed factor", "10")}
            self.speed_factor = self._to_int(self.gui_parameters["Speed factor"], "Speed factor", 1, 100)
            self.set_speed_linear(self.speed_factor)  # Linear speed factor 1-100

    def apply(self) -> None:
        """Move to the new position of the axes; axes without a new value keep their position."""
        x = self._sweep_value("x", self._last_xyzr[0])
        y = self._sweep_value("y", self._last_xyzr[1])
        z = self._sweep_value("z", self._last_xyzr[2])
        r = self._sweep_value("r", self._last_xyzr[3])

        if self._last_xyzr != (x, y, z, r):
            # we only move to movement height if x, y, or r change
            # in case of a z scan, we do not need to go back to movement height
            if self.use_jump_mode and (self._last_xyzr[0:2] != (x, y) or self._last_xyzr[3] != r):
                # vertical move to movement height
                self.move_linear(self._last_xyzr[0], self._last_xyzr[1], self.movement_height, self._last_xyzr[3])
                self.sync(self.reach_position_timeout)

                # lateral move at movement height
                self.move_linear(x, y, self.movement_height, r)
                self.sync(self.reach_position_timeout)

            self.move_linear(x, y, z, r)
            self._last_xyzr = (x, y, z, r)

    def reach(self) -> None:
        """Wait until the position set in apply() is reached."""
        self.sync(self.reach_position_timeout)  # wait to finish all commands in queue

    def call(self) -> tuple[float, float, float, float]:
        """Return the current position x, y, z and r."""
        x, y, z, r = self.get_position()
        return x, y, z, r

    # --- communication commands ------------------------------------------------------------------------------------
    # Positions are Cartesian coordinates in mm, r is the rotation in deg. Commands to the robot go to the dashboard
    # port 29999, movements to the motion port 30003; both need an open connection (connect).

    @command
    def enable_robot(
        self,
        payload_weight: Kilograms | None = None,
        payload_x_offset: Millimetres | None = None,
        payload_y_offset: Millimetres | None = None,
        payload_z_offset: Millimetres | None = None,
    ) -> None:
        """Enable the robot, without payload values, with the payload weight alone, or with weight and offsets."""
        offsets = (payload_x_offset, payload_y_offset, payload_z_offset)
        if payload_weight is None and all(offset is None for offset in offsets):
            payload: tuple[float, ...] = ()
        elif payload_weight is not None and all(offset is None for offset in offsets):
            payload = (payload_weight,)
        elif payload_weight is not None and all(offset is not None for offset in offsets):
            payload = (payload_weight, *offsets)  # type: ignore[arg-type]  # checked above: no offset is None
        else:
            msg = (
                "EnableRobot() requires 0, 1, or 4 parameters: no payload values, the payload weight alone, or the "
                "payload weight with all three offsets."
            )
            raise ValueError(msg)

        response = self._dashboard().EnableRobot(*payload)
        try:
            status = int(response.split(",")[0])
        except ValueError:
            msg = f"EnableRobot() returned an unreadable response: {response}"
            raise DobotResponseError(msg) from None
        if status != 0:
            msg = (
                f"EnableRobot() failed with error code {status}: {dobot_alarms.describe_response_error(status)} "
                "Check if 'Remote Control - Mode' was set to 'TCP/IP Secondary Development' in DobotStudioPro "
                "and that no emergency stop is active."
            )
            try:
                has_alarm, alarm_message = self._read_alarms()
            except Exception:  # the alarms only add detail to the error raised below
                has_alarm = False
                alarm_message = ""
            if has_alarm:
                msg += f"\nActive robot alarms:\n{alarm_message}"
            raise DobotResponseError(msg, code=status)

    @command
    def disable_robot(self) -> None:
        """Disable the robot (servos off)."""
        self._dashboard().DisableRobot()

    @command
    def clear_error(self) -> None:
        """Clear the controller alarms."""
        self._dashboard().ClearError()

    @command
    def reset_robot(self) -> None:
        """Stop the robot."""
        self._dashboard().ResetRobot()

    # check_driver: ignore DC010 - the same payload weight that enable_robot hands over
    @command
    def set_payload(self, payload_weight: Kilograms, payload_inertia: float) -> None:
        """Set the payload weight and inertia; did not work as expected, initialize uses enable_robot instead."""
        self._dashboard().PayLoad(float(payload_weight), float(payload_inertia))

    @command
    def set_collision_level(self, collision_level: CollisionLevel) -> None:
        """Set the collision detection level: 0 switches it off, 1 to 5 are increasingly sensitive."""
        self._dashboard().SetCollisionLevel(collision_level)

    @command
    def set_collision_response_pause(self) -> None:
        """Set the robot to pause at its current position after detecting a collision.

        Older firmware versions may not support the SetPostCollisionMode command. In that case a note is
        written to the debug log and the response configured in DobotStudioPro applies - set it to 'pause' there.
        """
        try:
            self._dashboard().SetPostCollisionMode(1)  # 1: pause status after a collision
        except DobotResponseError as exc:
            if exc.code == -10000:  # noqa: PLR2004 - the command does not exist on this firmware
                debug(
                    "MG400: this firmware does not support setting the collision response via TCP. The "
                    "response configured in DobotStudioPro applies - set it to 'pause' there, or update "
                    "the robot firmware.",
                )
            else:
                raise

    @command
    def set_speed_global(self, global_speed_factor: Annotated[Percent, Range(1, 100)]) -> None:
        """Set the global speed factor that scales all movements."""
        self._dashboard().SpeedFactor(global_speed_factor)

    @command
    def set_speed_linear(self, speed_factor: Annotated[Percent, Range(1, 100)]) -> None:
        """Set the speed factor of linear movements."""
        self._dashboard().SpeedL(speed_factor)

    @command
    def set_acceleration_linear(self, acceleration_factor: Annotated[Percent, Range(1, 100)]) -> None:
        """Set the acceleration factor of linear movements."""
        self._dashboard().AccL(acceleration_factor)

    @command(returns=("robot_mode",), reads="state")
    def get_robot_mode(self) -> int:
        """Return the robot mode, e.g. 4 disabled, 5 enabled, 7 running, 9 error, 10 pause."""
        response = self._dashboard().RobotMode()
        return int(self.get_response_data(response)[0])

    @command
    def move_linear(self, x: Millimetres, y: Millimetres, z: Millimetres, r: Degrees) -> None:
        """Start a linear movement to the given Cartesian position; sync() waits until it is reached.

        If the position is out of the robot's working range, the robot will beep and go into error state.
        When the robot is controlled remotely, this is only noticed when the next move command is sent and results in a
        timeout. To prevent the timeout, the error state is checked after each movement.
        """
        self._move().MovL(x, y, z, r)
        self._last_target = (float(x), float(y), float(z), float(r))
        has_alarm, alarm_message = self._read_alarms()
        if has_alarm:
            self._motion_error = True
            msg = (
                f"MovL({x}, {y}, {z}, {r}) failed. Check if the position is within the robot's working range.\n"
                f"Robot alarms:\n{alarm_message}"
            )
            raise DobotMotionError(msg)

    @command(returns=("has_alarm", "alarm_message"), reads="state")
    def read_alarms(self) -> tuple[bool, str]:
        """Return whether an alarm is active and a description of all active alarms, one per line."""
        return self._read_alarms()

    @command(returns=("has_error",), reads="state")
    def has_error(self) -> bool:
        """Return True if at least one robot alarm is active."""
        has_alarm, _ = self._read_alarms()
        return has_alarm

    @command(composite=True)
    def go_home(self) -> None:
        """Move the robot to the fixed home position x = 350 mm, y = 0 mm, z = 0 mm, r = 0 deg.

        Besides being called during initialize/deinitialize, this method is triggered by the 'Go home' button
        of the Robot module, which connects to the robot but skips the initialization, and by driver actions,
        which do not even connect. The robot state is therefore checked first to give a readable message
        instead of running into a Sync timeout on a robot that cannot move. A disabled robot is enabled for the
        movement and disabled again afterwards; a robot with active alarms does not move.
        """
        if self.api_dashboard is None:
            msg = (
                "Cannot go home: the driver is not connected to the robot. "
                "This can happen when 'go_home' is triggered as a driver action outside of a run."
            )
            raise DobotConnectionError(msg)

        mode = self.get_robot_mode()
        if mode == dobot_alarms.ROBOT_MODE_ERROR:
            msg = "Cannot go home: the robot is in an error state. Clear the error first, e.g. by starting a run."
            has_alarm, alarm_message = self.read_alarms()
            if has_alarm:
                msg += f"\nRobot alarms:\n{alarm_message}"
            raise DobotMotionError(msg)

        # A collision stop can leave the robot enabled (mode 5) with the alarm still pending, so the alarms
        # must be checked in addition to the mode before moving through a possibly blocked path.
        has_alarm, alarm_message = self.read_alarms()
        if has_alarm:
            msg = (
                "Cannot go home: the robot has active alarms and might move through a blocked path. "
                f"Clear the error first, e.g. by starting a run.\nRobot alarms:\n{alarm_message}"
            )
            raise DobotMotionError(msg)

        was_disabled = mode == dobot_alarms.ROBOT_MODE_DISABLED
        if was_disabled:
            # convenience for the 'Go home' button: enable a disabled robot temporarily for the homing move
            self._convert_gui_parameters()  # the button does not run initialize, which converts the payload
            self.enable_robot()  # first without parameters to avoid error 105 "Servo on failed"
            self.enable_robot(self.payload_weight, self.payload_x_offset, self.payload_y_offset, 0.0)
        elif mode not in (dobot_alarms.ROBOT_MODE_ENABLED, dobot_alarms.ROBOT_MODE_RUNNING):
            mode_name = dobot_alarms.ROBOT_MODES.get(mode, "unknown")
            msg = (
                f"Cannot go home: the robot is '{mode_name}' (mode {mode}) and will not execute movements. "
                "Enable the robot first, e.g. with the 'Apply' button, by starting a run, or in DobotStudioPro."
            )
            raise DobotMotionError(msg)

        try:
            self.move_linear(*HOME_POSITION)  # linear move to home position
            self.sync(self.reach_position_timeout)
            self._last_xyzr = self.get_position()
        finally:
            if was_disabled:
                self.disable_robot()  # restore the state the robot was found in

    @command(composite=True, kind="run")
    def sync(self, timeout: Seconds = 10.0) -> None:
        """Wait until the robot has reached the target of the last movement command.

        The Sync() reply of the robot is not reliable: it can arrive while the robot is still moving
        (observed with the go-home movement). Therefore, the position is polled until the target of the
        last movement command is reached. While waiting, alarms, the robot mode, and a standstill of the
        robot are checked, so that an interrupted movement (e.g. a collision pause, which old firmware does
        not report at all) is detected within about two seconds.
        """
        target = self._last_target
        # sent without waiting for the reply: it is consumed by the polling loop below whenever it arrives
        self._move().send_data("Sync()")
        sync_replied = False
        end_time = time.time() + timeout
        standstill_polls = 0  # consecutive polls in which the robot position did not change
        last_pose: tuple[float, float, float, float] | None = None

        while True:
            sync_replied = self._wait_poll_interval(sync_replied)

            # user pressed stop: end the wait, stop the robot, and let SweepMe! shut down regularly
            if self.is_run_stopped():
                self.reset_robot()
                return

            self._abort_if_alarms(
                "The movement was interrupted - the robot reported alarms and pauses at its current position:",
            )
            self._abort_if_pause_or_error_mode()

            pose = self.get_position()
            if self._is_target_reached(pose, target):
                break
            if target is None and sync_replied:
                break  # no movement command sent before: the Sync reply is the only signal available

            standstill_polls = standstill_polls + 1 if self._is_standstill(pose, last_pose) else 0
            last_pose = pose
            if standstill_polls >= 3:  # noqa: PLR2004 - about 1.5 s without movement
                self._motion_error = True
                msg = (
                    "The movement was interrupted - the robot has not moved for about 2 seconds without "
                    f"reaching the target position {target}, it stands at {pose}. Most likely a collision "
                    "paused the movement. The robot stays at its current position. Remove the obstacle and "
                    "start a new run to clear the state."
                )
                raise DobotMotionError(msg)

            if time.time() > end_time:
                self._motion_error = True
                msg = (
                    f"The robot did not reach the target position within {timeout} s. Possible reasons: the "
                    "movement is slow (low speed factor) and needs a larger timeout, or the motion queue is "
                    "blocked. To recover a blocked queue, start a new run or restart the robot."
                )
                raise DobotMotionError(msg)

        # an alarm can also appear right at the end of the movement, e.g. when stopping at the target
        self._abort_if_alarms(
            "The robot reported alarms during the movement and may have stopped short of the target position:",
        )

    @command(returns=("x", "y", "z", "r"))
    def get_pose(self) -> tuple[Millimetres, Millimetres, Millimetres, Degrees]:
        """Return the current Cartesian position x, y, z and the rotation r."""
        answer = self._dashboard().GetPose()
        x, y, z, r = tuple(map(float, self.get_response_data(answer)[0:4]))
        return x, y, z, r

    @command(returns=("x", "y", "z", "r"), composite=True)
    def get_position(self) -> tuple[Millimetres, Millimetres, Millimetres, Degrees]:
        """Return the current Cartesian position x, y, z and the rotation r, the same as get_pose."""
        return self.get_pose()

    @command(returns=("j1", "j2", "j3", "j4"))
    def get_angles(self) -> tuple[Degrees, Degrees, Degrees, Degrees]:
        """Return the angles of the four joints."""
        answer = self._dashboard().GetAngle()
        # Kept from the original driver: the reply is a string such as '0,{j1,j2,j3,j4},GetAngle();' and is not
        # parsed, so the unpacking below fails for every real reply.
        a, b, c, r = answer
        return a, b, c, r

    # --- helpers -----------------------------------------------------------------------------------------------------

    # check_driver: ignore DC004 - a parser of the replies, not an instrument command
    @staticmethod
    def get_response_data(msg: str) -> list[str]:
        """Return the comma-separated values between the curly brackets of a reply."""
        lindex = msg.find("{") + 1
        rindex = msg.find("}")
        data_string = msg[lindex:rindex]
        return data_string.split(",")

    def _dashboard(self) -> DobotDashboard:
        """Return the connection to the dashboard port, or raise if the driver is not connected."""
        if self.api_dashboard is None:
            msg = "The driver is not connected to the robot."
            raise DobotConnectionError(msg)
        return self.api_dashboard

    def _move(self) -> DobotMove:
        """Return the connection to the motion port, or raise if the driver is not connected."""
        if self.api_move is None:
            msg = "The driver is not connected to the robot."
            raise DobotConnectionError(msg)
        return self.api_move

    def _convert_gui_parameters(self) -> None:
        """Convert the GUI values into typed attributes and check them."""
        parameters = self.gui_parameters
        self.payload_weight = self._to_float(parameters.get("Payload weight in kg", 0.0), "Payload weight in kg")
        self.payload_x_offset = self._to_float(parameters.get("Payload x offset", 0.0), "Payload x offset")
        self.payload_y_offset = self._to_float(parameters.get("Payload y offset", 0.0), "Payload y offset")
        self.collision_level = self._to_int(parameters.get("Collision level", "5"), "Collision level", 0, 5)

        self.acceleration_factor = self._to_int(
            parameters.get("Acceleration factor", 10),
            "Acceleration factor",
            1,
            100,
        )
        self.global_speed_factor = self._to_int(
            parameters.get("Global speed factor", 100),
            "Global speed factor",
            1,
            100,
        )
        self.speed_factor = self._to_int(parameters.get("Speed factor", "10"), "Speed factor", 1, 100)

        self.use_jump_mode = bool(parameters.get("Use jump mode", False))  # Activates jump mode
        # Lateral movement height in jump mode
        self.movement_height = self._to_float(parameters.get("Movement height", 0.0), "Movement height")

    @staticmethod
    def _to_float(raw: object, name: str) -> float:
        """Convert a GUI value into a float, with a message naming the field if it is not a number."""
        try:
            return float(raw)  # type: ignore[arg-type]  # any GUI value; what float() refuses raises below
        except (TypeError, ValueError):
            msg = f"{name} must be a number, not '{raw}'."
            raise ValueError(msg) from None

    @staticmethod
    def _to_int(raw: object, name: str, minimum: int, maximum: int) -> int:
        """Convert a GUI value into an integer (decimals are cut off) and check its range."""
        try:
            value = int(float(raw))  # type: ignore[arg-type]  # any GUI value; what float() refuses raises below
        except (TypeError, ValueError):
            msg = f"{name} must be a number from {minimum} to {maximum}, not '{raw}'."
            raise ValueError(msg) from None
        if not minimum <= value <= maximum:
            msg = f"{name} must be from {minimum} to {maximum}, not {value}."
            raise ValueError(msg)
        return value

    def _sweep_value(self, axis: str, last: float | None) -> float | None:
        """Return the new value of an axis, or its last value if the Robot module hands over none (empty or nan)."""
        value = self.sweepvalues.get(axis)
        if value is None:
            return last
        text = str(value).strip()
        if text.lower() in ("", "nan"):
            return last
        return float(text)

    def _read_alarms(self) -> tuple[bool, str]:
        """Read the robot alarms via GetErrorID() and return them as human-readable text.

        Returns:
            Tuple of a bool indicating whether at least one alarm is active and a string describing all active
            alarms, one per line.
        """
        response = self._dashboard().GetErrorID()
        # The response has the format "ErrorID,{[[id,...], [id], ...]},GetErrorID();". The first inner list holds
        # the controller/algorithm alarms, the following lists hold the servo alarms of the individual joints.
        try:
            alarm_lists = json.loads(response[response.find("{") + 1 : response.rfind("}")])
        except (ValueError, json.JSONDecodeError):
            # Fallback for unknown response formats: a response longer than the empty alarm structure indicates
            # an alarm, but the ids cannot be extracted.
            return len(response) > 51, f"The robot alarm response could not be parsed: {response}"  # noqa: PLR2004
        has_alarm = any(alarm_id != 0 for alarms in alarm_lists for alarm_id in alarms)
        return has_alarm, dobot_alarms.describe_alarms(alarm_lists)

    def _wait_poll_interval(self, sync_replied: bool) -> bool:
        """Wait one polling interval of 0.5 s and consume the Sync reply when it arrives.

        The reply only signals that the motion queue was processed - it can arrive while the robot is still
        moving, so it is no proof that the movement is finished.
        """
        if sync_replied:
            time.sleep(0.5)
            return True
        if self._move().is_package_ready(timeout=0.5):
            self._move().wait_reply(timeout=1.0)
            return True
        return False

    def _abort_if_alarms(self, description: str) -> None:
        """Read the robot alarms and raise an exception with the given description if one is active."""
        has_alarm, alarm_message = self.read_alarms()
        if has_alarm:
            self._motion_error = True
            msg = f"{description}\n{alarm_message}"
            raise DobotMotionError(msg)

    def _abort_if_pause_or_error_mode(self) -> None:
        """Raise an exception if the robot changed to the pause or error mode, e.g. after a collision.

        A collision with response 'pause' interrupts the movement without reporting an alarm - newer
        firmware at least changes to the pause mode.
        """
        mode = self.get_robot_mode()
        if mode in (dobot_alarms.ROBOT_MODE_PAUSE, dobot_alarms.ROBOT_MODE_ERROR):
            self._motion_error = True
            mode_name = dobot_alarms.ROBOT_MODES.get(mode, "unknown")
            msg = (
                f"The movement was interrupted - the robot is '{mode_name}' (mode {mode}), most likely "
                "because a collision was detected. The robot stays at its current position. Remove the "
                "obstacle and start a new run to clear the state."
            )
            raise DobotMotionError(msg)

    @staticmethod
    def _is_target_reached(
        pose: tuple[float, float, float, float],
        target: tuple[float, float, float, float] | None,
        tolerance: float = 0.1,
    ) -> bool:
        """Check whether the position matches the movement target within the tolerance (in mm and deg)."""
        return target is not None and all(abs(a - b) <= tolerance for a, b in zip(pose, target, strict=True))

    @staticmethod
    def _is_standstill(
        pose: tuple[float, float, float, float],
        last_pose: tuple[float, float, float, float] | None,
        tolerance: float = 0.01,
    ) -> bool:
        """Check whether the position did not change since the last poll (within the tolerance in mm/deg).

        A robot that stands still away from the target has been stopped, most likely by a collision - old
        firmware reports neither an alarm nor the pause mode in this case, but DobotStudioPro shows the
        warning.
        """
        return last_pose is not None and all(abs(a - b) <= tolerance for a, b in zip(pose, last_pose, strict=True))


class DobotSocket:
    """Mixin that replaces the connection and reply handling of dobot_api with detailed error messages."""

    connect_timeout: float = 5.0

    def __init__(self, ip: str, port: int) -> None:
        """Open the TCP connection to the given port of the robot."""
        self.ip = ip
        self.port = port
        self.socket_dobot: Any = 0
        self.text_log = None
        self.last_command = ""
        try:
            self.socket_dobot = socket.create_connection((ip, port), timeout=self.connect_timeout)
        except TimeoutError as exc:
            msg = (
                f"Connecting to the robot at {ip}:{port} timed out after {self.connect_timeout} s. "
                "Check that the robot is powered on and has finished booting (takes about 1 minute), that the "
                "Ethernet cable is connected, and that this PC uses a static IP address in the subnet of the "
                "robot, e.g. 192.168.1.5 with subnet mask 255.255.255.0 when using the first Ethernet port of "
                "the robot (192.168.1.6)."
            )
            raise DobotConnectionError(msg) from exc
        except ConnectionRefusedError as exc:
            msg = (
                f"The robot at {ip}:{port} refused the connection. Possible reasons: another program is "
                "blocking the port, a previous connection was not closed yet, or the controller firmware is "
                "older than 1.6.0.0, which has a known issue with TCP connections (update the robot firmware "
                "in this case). Restarting the robot can also help."
            )
            raise DobotConnectionError(msg) from exc
        except OSError as exc:
            msg = (
                f"Could not connect to the robot at {ip}:{port} ({exc}). Check the network configuration: this "
                "PC needs a static IP address in the subnet of the robot, e.g. 192.168.1.5 with subnet mask "
                "255.255.255.0 when using the first Ethernet port of the robot (192.168.1.6)."
            )
            raise DobotConnectionError(msg) from exc

    # check_driver: ignore DC004 - a method of the socket helper, not a driver command
    def is_package_ready(self, timeout: float = 0.0) -> bool:
        """Return True if a reply can be read within the timeout in s."""
        ready, _, _ = select.select([self.socket_dobot], [], [], timeout)
        return bool(ready)

    def raise_connection_closed(self) -> None:
        """Raise an error explaining that the robot closed the connection.

        A closed socket stays readable in select() and recv() returns empty bytes, which must not be mistaken
        for a reply. The MG400 only serves the first client that connects to each port: further connections are
        accepted on TCP level but closed again without ever answering a command.
        """
        msg = (
            f"The robot at {self.ip}:{self.port} closed the connection. The MG400 only serves the first "
            "client on each TCP port, so most likely another program or PC is already connected to the robot "
            "(e.g. another SweepMe! instance, a Python script, or a stale connection of a crashed run or "
            "another PC). DobotStudioPro uses a separate channel and does not block these ports. "
            "Close the other connection or restart the robot to free the port."
        )
        raise DobotConnectionError(msg)

    def send_data(self, string: str) -> None:
        """Send a command, after discarding stale replies of earlier commands."""
        # Discard stale replies of earlier commands that ran into a timeout, so that the next reply that is
        # read belongs to the command sent here.
        while self.is_package_ready():
            stale = self.socket_dobot.recv(1024)
            if not stale:
                self.raise_connection_closed()
            if DEBUG_MODE:
                debug(f"Discard stale reply: {str(stale, encoding='utf-8')}")

        self.last_command = string
        if DEBUG_MODE:
            debug(f"Send to {self.ip}:{self.port}: {string}")
        try:
            self.socket_dobot.send(str.encode(string, "utf-8"))
        except OSError as exc:
            msg = (
                f"Sending '{string}' to the robot at {self.ip}:{self.port} failed ({exc}). "
                "The connection to the robot was probably lost."
            )
            raise DobotConnectionError(msg) from exc

    def wait_reply(self, timeout: float = 3.0, check: bool = True) -> str:
        """Read the reply of the last sent command and check its error code."""
        if not self.is_package_ready(timeout=timeout):
            msg = (
                f"The robot did not reply to '{self.last_command}' within {timeout} s. Possible reasons: "
                "the remote control mode is not set to 'TCP/IP Secondary Development' in DobotStudioPro, "
                "the robot is in an alarm state, or the motion queue is blocked."
            )
            raise DobotTimeoutError(msg)
        data = self.socket_dobot.recv(1024)
        if not data:
            self.raise_connection_closed()
        data_str = str(data, encoding="utf-8")
        if DEBUG_MODE:
            debug(f"Receive from {self.ip}:{self.port}: {data_str}")
        if check:
            self.check_response(data_str)
        return data_str

    def check_response(self, response: str) -> None:
        """Raise a readable exception if the leading ErrorID of a command response is non-zero."""
        try:
            error_id = int(response.split(",", 1)[0])
        except ValueError:
            return  # the response does not follow the "ErrorID,{...},Command();" format
        if error_id != 0:
            msg = (
                f"The robot answered '{self.last_command}' with error code {error_id}: "
                f"{dobot_alarms.describe_response_error(error_id)}"
            )
            raise DobotResponseError(msg, code=error_id)


class DobotDashboard(DobotSocket, dobot_api.DobotApiDashboard):
    """Connection to the dashboard port 29999, with the commands this driver adds or changes."""

    def ClearError(self) -> str:  # noqa: N802 - the name of the dobot_api method it replaces
        """Clear controller alarms. Not checked because it is used to recover from alarm states."""
        self.send_data("ClearError()")
        return self.wait_reply(check=False)

    def ResetRobot(self) -> str:  # noqa: N802 - the name of the dobot_api method it replaces
        """Stop the robot. Not checked because it is used to recover from alarm states."""
        self.send_data("ResetRobot()")
        return self.wait_reply(check=False)

    def DisableRobot(self) -> str:  # noqa: N802 - the name of the dobot_api method it replaces
        """Disable the robot. Not checked because it is called during shutdown."""
        self.send_data("DisableRobot()")
        return self.wait_reply(check=False)

    def EnableRobot(self, *args: float) -> str:  # noqa: N802 - the name of the dobot_api method it replaces
        """Enable the robot with 0, 1 (payload weight) or 4 (weight and x, y, z offset) parameters."""
        if len(args) == 0:
            string = "EnableRobot()"
        elif len(args) == 1:
            string = f"EnableRobot({float(args[0]):f})"
        elif len(args) == 4:  # noqa: PLR2004 - payload weight and its three offsets
            string = "EnableRobot({:f},{:f},{:f},{:f})".format(*map(float, args))
        else:
            msg = "EnableRobot() requires 0, 1, or 4 parameters"
            raise ValueError(msg)

        self.send_data(string)
        return self.wait_reply(check=False)  # the error code is evaluated in Device.enable_robot

    def GetPose(self) -> str:  # noqa: N802 - named like the other dobot_api methods
        """Retrieve the position in Cartesian coordinates."""
        self.send_data("GetPose()")
        return self.wait_reply()

    def GetAngle(self) -> str:  # noqa: N802 - named like the other dobot_api methods
        """Retrieve the angles of all joints."""
        self.send_data("GetAngle()")
        return self.wait_reply()

    def SetCollisionLevel(self, level: int) -> str:  # noqa: N802 - named like the other dobot_api methods
        """Set the collision level: 0 switches the collision detection off, 1 to 5 are more sensitive."""
        string = f"SetCollisionLevel({int(level):d})"
        self.send_data(string)
        return self.wait_reply()

    def SetPostCollisionMode(self, mode: int) -> str:  # noqa: N802 - named like the other dobot_api methods
        """Set the status the robot enters after detecting a collision: 0 stop, 1 pause."""
        string = f"SetPostCollisionMode({int(mode):d})"
        self.send_data(string)
        return self.wait_reply()

    def ToolDO(self, index: int, status: int) -> str:  # noqa: N802 - named like the other dobot_api methods
        """Set a digital output at the robot arm (queue instruction), index 1 or 2, status 0 low or 1 high.

        For the digital outputs at the back panel of the robot, use DO(index, status).
        """
        string = f"ToolDO({index:d},{status:d})"
        self.send_data(string)
        return self.wait_reply()


class DobotMove(DobotSocket, dobot_api.DobotApiMove):
    """Connection to the motion port 30003."""

    def Sync(self, timeout: float = 10.0) -> str:  # noqa: N802 - the name of the dobot_api method it replaces
        """Block until all queued instructions are executed; the reply can come before the movement ends."""
        string = "Sync()"
        self.send_data(string)
        return self.wait_reply(timeout)
