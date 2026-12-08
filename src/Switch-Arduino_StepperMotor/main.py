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
# * Module: Switch
# * Instrument: Arduino StepperMotor

from __future__ import annotations

import time
from typing import Annotated, Any

from pysweepme.commands import CommandError, Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Steps = Annotated[int, Unit("steps")]
StepsPerSecond = Annotated[int, Unit("steps/s")]
StepsPerSecondSquared = Annotated[int, Unit("steps/s²")]

# GUI label -> motor type code sent with MT=
MOTOR_TYPES: dict[str, int] = {
    "Driver": 1,
    "Full 2 wire": 2,
    "Full 3 wire": 3,
    "Full 4 wire": 4,
    "Half 3 wire": 5,
    "Half 4 wire": 6,
}

HOME_AT_LOWER_SWITCH = "Home at the lower switch"
HOMING_OPTIONS = (HOME_AT_LOWER_SWITCH, "Home at the current position", "None")

# Interval in s between two R? queries while waiting for the motor to stop
POLL_INTERVAL = 0.05


class Device(EmptyDevice):
    """Driver for a stepper motor driven by an Arduino with the firmware Switch-Arduino_StepperMotor.ino."""

    actions = ["go_home"]  # noqa: RUF012 - the list SweepMe! reads to release methods to the ActionManager

    def __init__(self) -> None:
        """Define the returned variable and the port."""
        super().__init__()

        self.shortname = "Arduino StepperMotor"

        self.variables = ["Position"]
        self.units = ["Steps"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "EOL": "\n",
            "timeout": 15,
            "baudrate": 57600,
        }

        # GUI selections, stored by apply_gui_parameters
        self.gui_parameters: dict[str, Any] = {}
        self.motor_type: str = "Driver"
        self.homing: str = HOME_AT_LOWER_SWITCH
        self.activate_upper_limit_switch: bool = True
        self.activate_lower_limit_switch: bool = True
        self.reach_position: bool = True
        self.go_home_at_end: bool = True

        # converted in configure
        self.conversion_factor: float = 1.0
        self.offset: float = 0.0
        self.timeout: float = 30.0
        self.speed: int = 1000
        self.acceleration: int = 500

        self.position: int = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Motor type": list(MOTOR_TYPES),
            "SweepMode": ["Position"],
            "Position unit": ["Steps", "mm", "inch", "°"],
            "Conversion factor": 1.0,
            "Offset": 0.0,
            "Timeout in s": 30.0,
            "Speed": 1000,
            "Acceleration": 500,
            "Homing": list(HOMING_OPTIONS),
            "Upper limit switch": True,
            "Lower limit switch": True,
            "Reach position": True,
            "Go home at end": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections; the numbers are converted in configure."""
        self.gui_parameters = parameters
        self.units = [parameters.get("Position unit", "Steps")]

        self.motor_type = parameters.get("Motor type", "Driver")
        self.homing = parameters.get("Homing", HOME_AT_LOWER_SWITCH)
        self.activate_upper_limit_switch = parameters.get("Upper limit switch", True)
        self.activate_lower_limit_switch = parameters.get("Lower limit switch", True)
        self.reach_position = parameters.get("Reach position", True)
        self.go_home_at_end = parameters.get("Go home at end", True)

    def connect(self) -> None:
        """Wait for the message the firmware sends when it has started; opening the port resets the board."""
        self._read_start_message()

    def initialize(self) -> None:
        """Set the motor type, which the firmware accepts only as the first command, and the limit switches."""
        if self.motor_type not in MOTOR_TYPES:
            msg = f"Motor type '{self.motor_type}' is unknown. Choose one of: {', '.join(MOTOR_TYPES)}."
            raise ValueError(msg)
        self.set_motor_type(MOTOR_TYPES[self.motor_type])

        # 0: none, 1: lower only, 2: upper only, 3: both
        limit_switches_config = int(bool(self.activate_lower_limit_switch)) + 2 * int(
            bool(self.activate_upper_limit_switch),
        )
        self.set_limit_switches_config(limit_switches_config)

    def deinitialize(self) -> None:
        """Go to position 0 if selected, then stop the motor."""
        if self.go_home_at_end:
            self.set_target_position(0)
            # Not abortable: a stopped run still brings the motor back to 0
            self._wait_for_motor_stop(abortable=False)

        self.stop_movement()

    def configure(self) -> None:
        """Convert and check the GUI values, set speed and acceleration and home the motor if selected."""
        self.conversion_factor = self._gui_float("Conversion factor", 1.0)
        self.offset = self._gui_float("Offset", 0.0)
        self.timeout = self._gui_float("Timeout in s", 30.0)
        self.speed = int(self._gui_float("Speed", 1000))
        self.acceleration = int(self._gui_float("Acceleration", 500))

        if self.homing not in HOMING_OPTIONS:
            msg = f"Homing '{self.homing}' is unknown. Choose one of: {', '.join(HOMING_OPTIONS)}."
            raise ValueError(msg)
        if self.homing == HOME_AT_LOWER_SWITCH and not self.activate_lower_limit_switch:
            msg = "Homing at the lower switch needs the lower limit switch. Activate 'Lower limit switch'."
            raise ValueError(msg)

        self.set_speed(self.speed)
        self.set_acceleration(self.acceleration)
        if self.homing == HOME_AT_LOWER_SWITCH:
            self.go_home()

    def apply(self) -> None:
        """Move to the sweep value, converted to steps with conversion factor and offset."""
        target_position = int(self.conversion_factor * (float(self.value) + self.offset))

        # Calling moveTo of the AccelStepper library twice in a row makes the motor noisy,
        # so a running move in the opposite direction is stopped first.
        current_position = self.get_current_position()
        previous_target_position = self.get_target_position()
        if target_position < current_position < previous_target_position:
            self.stop_movement()
        if previous_target_position < current_position < target_position:
            self.stop_movement()

        self.set_target_position(target_position)

    def reach(self) -> None:
        """Wait until the motor stopped, if selected."""
        if self.reach_position:
            self.wait_until_reached()

    def measure(self) -> None:
        """Read the current position in steps."""
        self.position = self.get_current_position()

    def call(self) -> list[int]:
        """Return the current position in steps."""
        return [self.position]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification 'company,model,version'; firmware without IDN? answers 'Unknown command'."""
        self.port.write("IDN?")
        return self.port.read()

    @command
    def set_motor_type(self, motor_type: int) -> None:
        """Set how the motor is wired; the firmware accepts it only as the first command after the board starts.

        Changing the motor type rebuilds the stepper and drops speed, acceleration and the position reference, so
        the firmware refuses it once another command was handled. Reset the board (reopening the port does that) and
        send it first.
        """
        self.port.write(f"MT={motor_type}")
        answer = self.port.read()
        try:
            float(answer)
        except ValueError:
            msg = (
                f"Setting the motor type was refused: '{answer}'. It is only accepted as the first command after the "
                "board starts. Reset the board and send it before anything else."
            )
            raise CommandError(msg) from None

    @command(returns=("motor_type",), reads="setpoint")
    def get_motor_type(self) -> int:
        """Return the motor type code."""
        self.port.write("MT?")
        return int(float(self.port.read()))

    @command
    def set_target_position(self, target_position: Steps) -> None:
        """Move to the target position; with an active limit switch only moves away from it are accepted."""
        self.port.write(f"TP={target_position}")
        self._check_number(self.port.read(), "TP=")

    @command(returns=("target_position",), reads="setpoint")
    def get_target_position(self) -> Steps:
        """Return the target position."""
        self.port.write("TP?")
        return int(float(self.port.read()))

    @command
    def set_relative_position(self, relative_position: Steps) -> None:
        """Move by the relative position, counted from the current target position."""
        self.port.write(f"RP={relative_position}")
        self._check_number(self.port.read(), "RP=")

    @command
    def set_current_position(self, current_position: Steps) -> None:
        """Define the current position without moving the motor."""
        self.port.write(f"P={current_position}")
        self._check_number(self.port.read(), "P=")

    @command(returns=("current_position",))
    def get_current_position(self) -> Steps:
        """Return the current position."""
        self.port.write("P?")
        return int(float(self.port.read()))

    @command
    def set_speed(self, speed: StepsPerSecond) -> None:
        """Set the maximum speed."""
        self.port.write(f"S={speed}")
        self._check_number(self.port.read(), "S=")

    @command(returns=("speed",), reads="setpoint")
    def get_speed(self) -> StepsPerSecond:
        """Return the maximum speed."""
        self.port.write("S?")
        return int(float(self.port.read()))

    @command
    def set_acceleration(self, acceleration: StepsPerSecondSquared) -> None:
        """Set the acceleration."""
        self.port.write(f"A={acceleration}")
        self._check_number(self.port.read(), "A=")

    @command(returns=("acceleration",), reads="setpoint")
    def get_acceleration(self) -> StepsPerSecondSquared:
        """Return the acceleration."""
        self.port.write("A?")
        return int(float(self.port.read()))

    @command(returns=("running",), reads="state")
    def is_running(self) -> bool:
        """Return whether the motor is moving."""
        self.port.write("R?")
        return bool(float(self.port.read()))

    @command
    def stop_movement(self) -> None:
        """Stop the motor immediately."""
        self.port.write("STOP")
        self.port.read()

    @command
    def soft_stop(self) -> None:
        """Stop the motor with the set deceleration."""
        self.port.write("SOFTSTOP")
        self.port.read()

    @command
    def go_home(self) -> None:
        """Move to the lower limit switch, then out of it, and set that position to 0."""
        self.port.write("HOME")
        answer = self.port.read()
        if "Homing failed" in answer:
            msg = (
                "Homing failed: the motor did not leave the lower limit switch within the maximum number of homing "
                "steps. Increase max_homing_steps in the .ino file and upload it again."
            )
            raise CommandError(msg)

    @command
    def set_homing_speed(self, homing_speed: StepsPerSecond) -> None:
        """Set the speed used by go_home."""
        self.port.write(f"HS={homing_speed}")
        self._check_number(self.port.read(), "HS=")

    @command(returns=("homing_speed",), reads="setpoint")
    def get_homing_speed(self) -> StepsPerSecond:
        """Return the speed used by go_home."""
        self.port.write("HS?")
        return int(float(self.port.read()))

    @command(returns=("upper_limit_switch_state",), reads="state")
    def get_upper_limit_switch_state(self) -> bool:
        """Return whether the upper limit switch is pressed."""
        self.port.write("LU?")
        return bool(float(self.port.read()))

    @command(returns=("lower_limit_switch_state",), reads="state")
    def get_lower_limit_switch_state(self) -> bool:
        """Return whether the lower limit switch is pressed."""
        self.port.write("LL?")
        return bool(float(self.port.read()))

    @command
    def save_position(self) -> None:
        """Save the current position to the EEPROM of the Arduino."""
        self.port.write("SAVE")
        self._check_number(self.port.read(), "SAVE")

    @command
    def load_position(self) -> None:
        """Set the current position to the one saved in the EEPROM of the Arduino."""
        self.port.write("LOAD")
        self._check_number(self.port.read(), "LOAD")

    @command
    def set_limit_switches_config(self, limit_switches_config: Annotated[int, Range(0, 3)]) -> None:
        """Set the active limit switches: 0 none, 1 lower, 2 upper, 3 both."""
        self.port.write(f"SC={limit_switches_config}")
        self._check_number(self.port.read(), "SC=")

    @command(returns=("limit_switches_config",), reads="setpoint")
    def get_limit_switches_config(self) -> int:
        """Return the active limit switches: 0 none, 1 lower, 2 upper, 3 both."""
        self.port.write("SC?")
        return int(float(self.port.read()))

    @command(composite=True)
    def wait_until_reached(self) -> None:
        """Wait until the motor stopped, up to 'Timeout in s'; returns early when the run is stopped."""
        self._wait_for_motor_stop(abortable=True)

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _read_start_message(self) -> None:
        """Read the line the firmware sends at the end of its setup."""
        self.port.read()

    def _gui_float(self, key: str, default: float) -> float:
        """Return the GUI value of key as float, with a message naming the field if it is no number."""
        value = self.gui_parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number, not '{value}'."
            raise ValueError(msg) from None

    @staticmethod
    def _check_number(answer: str, command_name: str) -> None:
        """Raise if the answer to a command is not the number the firmware echoes."""
        try:
            float(answer)
        except ValueError:
            msg = f"The Arduino answered '{answer}' to {command_name}, expected a number."
            raise CommandError(msg) from None

    def _wait_for_motor_stop(self, *, abortable: bool) -> None:
        """Poll R? until the motor stopped; raise after the timeout, return early on a stopped run if abortable."""
        start_time = time.time()
        while True:
            time.sleep(POLL_INTERVAL)
            if not self.is_running():
                return
            if time.time() - start_time > self.timeout:
                msg = f"The motor did not stop within the timeout of {self.timeout} s."
                raise TimeoutError(msg)
            if abortable and self.is_run_stopped():
                return
