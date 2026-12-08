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

# SweepMe! driver
# * Module: Switch
# * Instrument: Zaber Motion

"""SweepMe! Switch driver for motorized Zaber stages, using the Zaber Motion Library."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from zaber_motion import Library, Units
from zaber_motion.ascii import Connection

if TYPE_CHECKING:
    from zaber_motion.ascii import Axis
    from zaber_motion.ascii import Device as ZaberDevice

# GUI unit label -> unit of the Zaber Motion Library; the first key is the default of the dropdown
UNITS: dict[str, Units] = {
    "steps": Units.NATIVE,
    "m": Units.LENGTH_METRES,
    "cm": Units.LENGTH_CENTIMETRES,
    "mm": Units.LENGTH_MILLIMETRES,
    "µm": Units.LENGTH_MICROMETRES,
    "nm": Units.LENGTH_NANOMETRES,
    "inch": Units.LENGTH_INCHES,
    "deg": Units.ANGLE_DEGREES,
    "°": Units.ANGLE_DEGREES,
    "rad": Units.ANGLE_RADIANS,
}

PositionUnit = Literal["steps", "m", "cm", "mm", "µm", "nm", "inch", "deg", "°", "rad"]

CLOUD_ID_PARTS = 5
"""A Cloud ID of a Zaber Virtual Device has five parts separated by '-'."""

BUSY_POLL_INTERVAL_S = 0.05
"""Wait between two busy queries while the stage moves."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """SweepMe! Switch driver for motorized Zaber stages (ASCII protocol), using the Zaber Motion Library."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Zaber motion"
        self.variables = ["Position"]
        self.units = ["steps"]  # overwritten by the selected unit
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = False  # the Zaber Motion Library handles the communication
        self.port_types = ["COM"]  # still, the port manager finds the COM ports

        self.gui_parameters: dict[str, Any] = {}
        self.driver_name: str = ""
        self.port_string: str = ""

        # converted in connect(), as the connection needs them
        self.channel: int = 1
        self.axis_id: int = 1

        # GUI values converted in configure()
        self.unit: str = "steps"
        self.do_reach_position: bool = True
        self.go_home_after_run: bool = False

        self.connection: Connection | None = None
        self.zaber_device: ZaberDevice | None = None
        self.axis: Axis | None = None
        self.is_finding_reference: bool = False

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": ["Absolute position"],
            "Channel": list(range(1, 256, 1)),
            "Axis": list(range(1, 5, 1)),
            "Unit": list(UNITS),
            "Reach position": True,
            "Go home after run": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; the unit of the returned position follows the selected unit."""
        self.gui_parameters = parameters
        self.driver_name = parameters.get("Device", "")
        self.port_string = parameters.get("Port", "")
        self.units = [parameters.get("Unit", "steps")]

    def connect(self) -> None:
        """Open the connection, shared by all instances on the same port, and select the axis."""
        self._convert_connection_parameters()

        # The device database is stored in the public SweepMe! folder "DataDevices".
        # It is downloaded once from the Zaber server and then read locally.
        db_store = self.get_folder("DATADEVICES") + os.sep + self.driver_name
        if not Path(db_store).exists():
            Path(db_store).mkdir()
        Library.enable_device_db_store(db_store)

        connection_identifier = f"Zaber_motion_{self.port_string}"

        # The connection is created only once and shared with other driver instances
        # if several devices are interfaced via one communication port
        if connection_identifier in self.device_communication:
            self.connection = self.device_communication[connection_identifier]
        else:
            if self.port_string.startswith("COM"):
                self.connection = Connection.open_serial_port(self.port_string)
            # a connection to a Virtual Device using Zaber's web service, the Cloud ID is entered in the field 'Port'
            elif len(self.port_string.split("-")) == CLOUD_ID_PARTS:
                self.connection = Connection.open_iot(self.port_string)
            else:
                msg = (
                    f"Port '{self.port_string}' is not supported. Choose a COM port or enter the Cloud ID of a "
                    "Zaber Virtual Device."
                )
                raise ValueError(msg)

            self.device_communication[connection_identifier] = self.connection

        if self.channel not in self.get_device_addresses():
            msg = f"Channel (device address) {self.channel} is not used by any device found at {self.port_string}."
            raise ValueError(msg)

        self.zaber_device = self.connection.get_device(self.channel)

        axis_count = self.zaber_device.axis_count
        if self.axis_id > axis_count:
            msg = f"Axis {self.axis_id} is higher than the number of axes of device {self.channel} ({axis_count})."
            raise ValueError(msg)

        self.axis = self.zaber_device.get_axis(self.axis_id)

    def disconnect(self) -> None:
        """Close the connection if it is still open."""
        connection_identifier = f"Zaber_motion_{self.port_string}"
        if connection_identifier in self.device_communication:
            self.connection.close()
            del self.device_communication[connection_identifier]

    def initialize(self) -> None:
        """Unpark the axis and start homing if no reference position is known."""
        self.unpark()

        self.is_finding_reference = False
        if "WR" in self.get_warning_flags():
            self.home()
            self.is_finding_reference = True

    def deinitialize(self) -> None:
        """Go home after the run if selected."""
        if self.axis is None:
            return
        if self.go_home_after_run:
            self.home()

    def configure(self) -> None:
        """Convert the GUI parameters and wait for the homing started in initialize()."""
        self.unit = self.gui_parameters.get("Unit", "steps")
        lookup(UNITS, "Unit", self.unit)
        self.do_reach_position = bool(self.gui_parameters.get("Reach position", True))
        self.go_home_after_run = bool(self.gui_parameters.get("Go home after run", True))

        if self.is_finding_reference:
            self.reach_position()

    def unconfigure(self) -> None:
        """Wait for the last movement, stop and park the axis."""
        if self.axis is None:
            return
        self.reach_position()
        self.stop()
        self.park()

    def apply(self) -> None:
        """Start the movement to the new absolute position."""
        self.set_position(float(self.value), self.unit)

    def reach(self) -> None:
        """Wait until the position is reached, if selected."""
        if self.do_reach_position:
            self.reach_position()

    def call(self) -> list[float]:
        """Return the current position in the selected unit."""
        return [self.get_position(self.unit)]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Identify the device and return its product name, serial number and firmware version."""
        identity = self.zaber_device.identify()
        firmware = identity.firmware_version
        return (
            f"{identity.name}, serial number {identity.serial_number}, "
            f"firmware {firmware.major}.{firmware.minor}.{firmware.build}"
        )

    @command(returns=("device_addresses",), reads="state")
    def get_device_addresses(self) -> list[int]:
        """Detect the devices on the connection and return their device addresses."""
        return [device.device_address for device in self.connection.detect_devices()]

    @command
    def unpark(self) -> None:
        """Unpark the axis so that it can move again."""
        self.axis.unpark()

    @command
    def park(self) -> None:
        """Park the axis: it keeps its reference position while the device is switched off."""
        self.axis.park()

    @command
    def home(self) -> None:
        """Start moving the axis to its home position, without waiting."""
        self.axis.home(wait_until_idle=False)

    @command
    def stop(self) -> None:
        """Stop the axis and wait until it stands still."""
        self.axis.stop(wait_until_idle=True)

    @command(returns=("warning_flags",), reads="state")
    def get_warning_flags(self) -> list[str]:
        """Return the warning flags of the axis, e.g. 'WR' when no reference position is known."""
        return sorted(self.axis.warnings.get_flags())

    @command
    def set_position(self, position: float, unit: PositionUnit) -> None:
        """Start moving the axis to the absolute position in the given unit, without waiting."""
        self.axis.move_absolute(position, unit=UNITS[unit], wait_until_idle=False)

    @command(returns=("position",))
    def get_position(self, unit: PositionUnit) -> float:
        """Return the current position of the axis in the given unit."""
        return self.axis.get_position(unit=UNITS[unit])

    @command(returns=("busy",), reads="state")
    def is_busy(self) -> bool:
        """Return True while the axis is moving."""
        return self.axis.is_busy()

    @command(composite=True)
    def reach_position(self) -> None:
        """Wait until the axis stands still; stops waiting when the run is stopped."""
        while self.is_busy():
            if self.is_run_stopped():
                break
            time.sleep(BUSY_POLL_INTERVAL_S)

    # --- Helpers ---

    def _convert_connection_parameters(self) -> None:
        """Convert and check the channel (device address) and the axis."""
        channel = self.gui_parameters.get("Channel", 1)
        try:
            self.channel = int(channel)
        except (ValueError, TypeError) as e:
            msg = f"Channel (device address) must be an integer, not '{channel}'."
            raise ValueError(msg) from e

        axis = self.gui_parameters.get("Axis", 1)
        try:
            self.axis_id = int(axis)
        except (ValueError, TypeError) as e:
            msg = f"Axis must be an integer, not '{axis}'."
            raise ValueError(msg) from e
        if self.axis_id < 1:
            msg = f"Axis must be 1 or higher, not {self.axis_id}."
            raise ValueError(msg)
