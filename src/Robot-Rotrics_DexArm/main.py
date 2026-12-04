# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2021-2026 SweepMe! GmbH (sweep-me.net)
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
#
# SweepMe! driver
# * Module: Robot
# * Instrument: Rotrics DexArm

from __future__ import annotations

import importlib
import re
from typing import Annotated, Any, ClassVar, Literal

import pydexarm  # vendored in libs/, formats the G-code; all I/O goes through the port manager
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

importlib.reload(pydexarm)

Degrees = Annotated[float, Unit("°")]
LaserPower = Annotated[int, Range(0, 255)]
LengthUnit = Literal["mm", "inch"]
ModuleType = Literal["Pen", "Laser", "Pump", "Printing", "Rotation"]

# GUI option -> parameter of M888 P<n>
MODULE_TYPES: dict[str, int] = {
    "Pen": 0,
    "Laser": 1,
    "Pump": 2,
    "Printing": 3,
    "Rotation": 6,
}

# GUI option -> G-code selecting the length unit
LENGTH_UNIT_CODES: dict[str, str] = {
    "mm": "G21",
    "inch": "G20",
}

# Accelerations of M204 that the GUI does not offer
PRINTING_ACCELERATION = 100
RETRACT_ACCELERATION = 60


class Device(EmptyDevice):
    """Driver for the Rotrics DexArm robot arm: moves to x, y, z coordinates and controls the end effector."""

    axes: ClassVar[dict[str, dict[str, float]]] = {
        "x": {"Value": 0.0},
        "y": {"Value": 300.0},
        "z": {"Value": 0.0},
        "Pump state": {"Value": 0.0},
        "Laser state": {"Value": 0},
        "Rotation angle in °": {"Value": 0.0},
    }

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "DexArm"

        self.variables = ["x", "y", "z"]
        self.units = ["mm", "mm", "mm"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 115200,
            "timeout": 5,
        }

        # pydexarm.Dexarm, created in connect(); it formats the G-code and sends it through _send_command
        self.dexarm: Any = None

        # GUI values as entered; configure() converts them
        self.length_unit: str = "mm"
        self.speed_text: Any = "1000"
        self.acceleration_text: Any = "120"
        self.module_type: str = "Pen"
        self.reach_position: bool = True
        self.go_home_start: bool = True
        self.go_home_end: bool = True
        self.use_jump_mode: bool = False
        self.movement_height_text: Any = "0.0"

        # numbers converted from the GUI values by configure()
        self.speed: float = 1000.0
        self.acceleration: float = 120.0
        self.movement_height: float = 0.0

        # last values sent, to skip unchanged ones
        self._last_pump_state: bool = False
        self._last_laser_state: bool | int = False
        self._last_rotation_angle: float | None = None
        self._last_xyze: tuple[float | None, float | None, float | None, bool | None] = (None, None, None, False)

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Unit": list(LENGTH_UNIT_CODES),
            "Speed in unit/s": "1000",
            "Acceleration": "120",
            "Module type": list(MODULE_TYPES),
            "Reach position": True,
            "GoHomeStart": True,
            "GoHomeEnd": True,
            "": None,
            "Jump": None,
            "Use jump mode": False,
            "Movement height": "0.0",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections; configure() converts them."""
        self.speed_text = parameters.get("Speed in unit/s", "1000")
        self.length_unit = parameters.get("Unit", "mm")
        self.acceleration_text = parameters.get("Acceleration", "120")
        self.module_type = parameters.get("Module type", "Pen")
        self.use_jump_mode = parameters.get("Use jump mode", False)
        self.movement_height_text = parameters.get("Movement height", "0.0")

        self.reach_position = parameters.get("Reach position", True)
        self.go_home_start = parameters.get("GoHomeStart", True)
        self.go_home_end = parameters.get("GoHomeEnd", True)

        self.variables = ["x", "y", "z"]
        self.units = [self.length_unit] * 3
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

    def connect(self) -> None:
        """Create the pydexarm object that formats the G-code and route its commands to the port manager."""
        self.dexarm = pydexarm.Dexarm(None)  # no port is handed over: the port manager handles the port
        self.dexarm._send_cmd = self._send_command  # noqa: SLF001 - pydexarm sends everything through _send_cmd

    def initialize(self) -> None:
        """Set the module type and go home if selected."""
        self.set_module_type(self.module_type)

        if self.go_home_start:
            self.go_home()

    def deinitialize(self) -> None:
        """Go home if selected and stop the movement."""
        if self.go_home_end:
            self.go_home()

        self.pause_movement()

    def configure(self) -> None:
        """Convert the GUI values, set unit and acceleration, and lift the arm in jump mode."""
        self.speed = self._to_float(self.speed_text, "Speed in unit/s")
        self.acceleration = self._to_float(self.acceleration_text, "Acceleration")

        if self.length_unit in LENGTH_UNIT_CODES:
            self.set_length_unit(self.length_unit)

        self.set_acceleration(
            acceleration=PRINTING_ACCELERATION,
            travel_acceleration=self.acceleration,
            retract_acceleration=RETRACT_ACCELERATION,
        )

        self._last_pump_state = False
        self._last_laser_state = False
        self._last_rotation_angle = None
        self._last_xyze = (None, None, None, False)

        if self.use_jump_mode:
            self.movement_height = self._to_float(self.movement_height_text, "Movement height")
            self.move_to(z=self.movement_height, extrusion=False, speed=self.speed, wait=self.reach_position)

    def unconfigure(self) -> None:
        """Switch the laser off, lift the arm in jump mode and wait until all movements are completed."""
        if self.module_type == "Laser":
            self.set_laser_power(0)
            self.switch_laser_off()

        if self.use_jump_mode:
            self.move_to(z=self.movement_height, extrusion=False, speed=self.speed, wait=self.reach_position)

        self.wait_for_movements()

    def apply(self) -> None:
        """Move to the new position and set the state of the end effector."""
        self._apply_position()

        if self.module_type == "Rotation":
            self._apply_rotation_angle()
        elif self.module_type == "Pump":
            self._apply_pump_state()
        elif self.module_type == "Laser":
            self._apply_laser_state()

        if self.reach_position:
            self.wait_for_movements()

    def call(self) -> list[float]:
        """Return the position x, y, z."""
        x, y, z = self.get_position()
        return [x, y, z]

    # --- Communication commands ---

    @command
    def go_home(self) -> None:
        """Go to the home position and enable the motors (M1112); needed after each power-on."""
        self.dexarm.go_home()

    @command
    def set_module_type(self, module_type: ModuleType) -> None:
        """Set the type of the end effector (M888 P<n>)."""
        self.dexarm.set_module_type(MODULE_TYPES[module_type])

    @command(returns=("module_type",), reads="setpoint")
    def get_module_type(self) -> str:
        """Return the type of the end effector (M888): PEN, LASER, PUMP, 3D, ROTARY, or NA if not reported."""
        self.port.clear()
        self.port.write("M888\r")
        module_type = "NA"  # not available
        while True:
            serial_str = self.port.read()
            if len(serial_str) > 0:
                if serial_str.find("PEN") > -1:
                    module_type = "PEN"
                elif serial_str.find("LASER") > -1:
                    module_type = "LASER"
                elif serial_str.find("PUMP") > -1:
                    module_type = "PUMP"
                elif serial_str.find("3D") > -1:
                    module_type = "3D"
                elif serial_str.find("ROTARY") > -1:
                    module_type = "ROTARY"
                if serial_str.find("ok") > -1:
                    return module_type

    @command
    def set_length_unit(self, length_unit: LengthUnit) -> None:
        """Set the length unit of all coordinates: mm (G21) or inch (G20)."""
        self._send_command(LENGTH_UNIT_CODES[length_unit])

    @command
    def set_acceleration(
        self,
        acceleration: float,
        travel_acceleration: float,
        retract_acceleration: float,
    ) -> None:
        """Set the accelerations of printing, travel and retract moves (M204 P<..> T<..> R<..>)."""
        self.dexarm.set_acceleration(
            acceleration=self._as_sent(acceleration),
            travel_acceleration=self._as_sent(travel_acceleration),
            retract_acceleration=self._as_sent(retract_acceleration),
        )

    # check_driver: ignore DC020 - x, y and z are the coordinates get_position returns
    @command
    def move_to(  # noqa: PLR0913 - one argument per G-code field
        self,
        x: float | None = None,
        y: float | None = None,
        z: float | None = None,
        extrusion: bool | None = None,
        speed: float = 1000.0,
        wait: bool = True,
    ) -> None:
        """Move fast (G0) to a position in the selected length unit; an axis left out keeps its position.

        Args:
            x: Target x coordinate, None to keep it.
            y: Target y coordinate, None to keep it.
            z: Target z coordinate, None to keep it.
            extrusion: Extrude while moving (3D printing module), None to leave it out.
            speed: Feed rate in the selected length unit per time.
            wait: Wait until the arm acknowledges the command with 'ok'.
        """
        self.dexarm.move_to(
            x=x,
            y=y,
            z=z,
            e=extrusion,
            feedrate=self._as_sent(speed),
            mode="G0",  # G0 = fast, G1 = normal
            wait=wait,
        )

    @command(returns=("x", "y", "z"))
    def get_position(self) -> tuple[float, float, float]:
        """Return the position x, y, z (M114); firmware older than v2.3.5 answers only the setpoint."""
        self.port.clear()
        self.port.write("M114\r")

        x, y, z = [float("nan")] * 3

        # Even though the input buffer is cleared at the beginning, 'ok' can arrive before the answer to M114.
        # Wait until a position is read, otherwise no position values are returned.
        is_position_read = False

        while True:
            serial_str = self.port.read()

            if "X:" in serial_str:
                temp = re.findall(r"[-+]?\d*\.\d+|\d+", serial_str)
                x = float(temp[0])
                y = float(temp[1])
                z = float(temp[2])
                is_position_read = True

            elif "DEXARM Theta" in serial_str or ("ok" in serial_str and is_position_read):
                return x, y, z

    @command
    def wait_for_movements(self) -> None:
        """Wait until all queued movements are completed (M400)."""
        self._send_command("M400")

    @command
    def pause_movement(self) -> None:
        """Stop the movement (M410); needs the latest firmware."""
        self._send_command("M410")

    @command
    def rotate_to(self, rotation_angle: Degrees) -> None:
        """Rotate the rotary module to an angle in degrees, truncated to an integer (M2101 P <angle>)."""
        self._send_command(f"M2101 P {int(rotation_angle)}")

    @command(returns=("rotation_angle",))
    def get_angle(self) -> Degrees:
        """Return the angle of the rotary module in degrees (M2101), NaN if the module answers 'wait'."""
        self._send_command("M2101")

        while True:
            serial_str = self.port.read()

            # checking for 'current posit' as the firmware answers with the typo 'current positon'
            if "current posit" in serial_str:
                return float(serial_str.split(" = ")[1])

            if "wait" in serial_str:
                return float("nan")

    @command
    def set_laser_power(self, laser_power: LaserPower) -> None:
        """Switch the laser on with a power from 0 to 255 (M3 S<power>)."""
        self.dexarm.laser_on(laser_power)

    @command
    def switch_laser_off(self) -> None:
        """Switch the laser off (M5)."""
        self.dexarm.laser_off()

    @command
    def open_soft_gripper(self) -> None:
        """Open the soft gripper wide (M1000), sent for 'Pump state' 1."""
        self.dexarm.soft_gripper_place()

    @command
    def release_soft_gripper(self) -> None:
        """Release the soft gripper to its natural state (M1002), sent for 'Pump state' 0."""
        self.dexarm.soft_gripper_nature()

    # --- Helpers ---

    def _send_command(self, data: str, wait: bool = True) -> None:
        """Send a command and, if wait is True, read until the arm answers 'ok'.

        It replaces _send_cmd of pydexarm, so that all commands go through the port manager.
        """
        self.port.clear()
        self.port.write(data)

        if wait:
            while True:
                serial_str = self.port.read()
                if len(serial_str) > 0:
                    if "ok" in serial_str:
                        break
                    if "HOME" in serial_str:
                        # the arm answers "Send M1112 or click HOME to initialize DexArm first before any motion."
                        msg = (
                            "The DexArm is not initialized. Select 'GoHomeStart' or press 'Go home' before the first "
                            "movement."
                        )
                        raise RuntimeError(msg)

    def _apply_position(self) -> None:
        """Move to the x, y, z sweep values if they or the extrusion changed, via the movement height in jump mode."""
        x = self._axis_value("x")
        y = self._axis_value("y")
        z = self._axis_value("z")
        e = None

        if self.module_type == "Printing" and "tool" in self.sweepvalues:
            feed = int(float(self.sweepvalues["tool"]))
            e = feed > 0

        if self._last_xyze != (x, y, z, e):
            self._last_xyze = (x, y, z, e)

            if self.use_jump_mode:
                # lift to the movement height, then move laterally
                self.move_to(z=self.movement_height, extrusion=False, speed=self.speed, wait=self.reach_position)
                self.move_to(x=x, y=y, extrusion=False, speed=self.speed, wait=self.reach_position)

            # this step is always done, independent of the jump mode
            self.move_to(x=x, y=y, z=z, extrusion=e, speed=self.speed, wait=self.reach_position)

    def _apply_rotation_angle(self) -> None:
        """Rotate the rotary module to the sweep value 'Rotation angle in °' if it changed."""
        if "Rotation angle in °" in self.sweepvalues:
            angle = float(self.sweepvalues["Rotation angle in °"])
            if self._last_rotation_angle != angle:
                self._last_rotation_angle = angle
                self.rotate_to(angle)

    def _apply_pump_state(self) -> None:
        """Open or release the soft gripper for the sweep value 'Pump state' if it changed."""
        if "Pump state" in self.sweepvalues:
            pump_state = self.sweepvalues["Pump state"] in ("1", 1, "True", True)

            if self._last_pump_state != pump_state:
                self._last_pump_state = pump_state

                if pump_state:
                    self.open_soft_gripper()
                else:
                    self.release_soft_gripper()

    def _apply_laser_state(self) -> None:
        """Set the laser power to the sweep value 'Laser state' if it changed; 0 switches the laser off."""
        if "Laser state" in self.sweepvalues:
            laser_power = int(float(self.sweepvalues["Laser state"]))

            if self._last_laser_state != laser_power:
                self._last_laser_state = laser_power

                if laser_power > 0:
                    self.set_laser_power(laser_power)
                else:
                    self.set_laser_power(0)
                    self.switch_laser_off()

    def _axis_value(self, axis: str) -> float | None:
        """Return the sweep value of an axis, or None if it is missing, empty or NaN, so that the axis is kept."""
        if axis not in self.sweepvalues:
            return None
        text = str(self.sweepvalues[axis]).strip()
        if text.lower() in ("", "nan", "none"):
            return None
        return float(text)

    @staticmethod
    def _to_float(text: Any, name: str) -> float:  # noqa: ANN401 - a GUI value of any type
        """Convert a GUI value to a float, raising a message for the user if it is no number."""
        try:
            return float(text)
        except (TypeError, ValueError):
            msg = f"{name} must be a number, not '{text}'."
            raise ValueError(msg) from None

    @staticmethod
    def _as_sent(number: float) -> float:
        """Return a whole number as int, so that it is sent without a trailing '.0', as entered in the GUI."""
        number = float(number)
        if number.is_integer():
            return int(number)
        return number
