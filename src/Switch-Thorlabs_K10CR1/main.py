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
# * Instrument: Thorlabs Kinesis K10CR1

from __future__ import annotations

import sys
import time
from typing import Annotated, Any

import clr
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

clr.AddReference("System")
from System import Decimal, Int32  # noqa: E402

KINESIS_PATH = (
    "C:\\Program Files\\Thorlabs\\Kinesis" if sys.maxsize > 2**32 else "C:\\Program Files (x86)\\Thorlabs\\Kinesis"
)
if KINESIS_PATH not in sys.path:
    sys.path.insert(0, KINESIS_PATH)

Degrees = Annotated[float, Unit("deg")]
# the xml configuration of Thorlabs motion is wrong and does not reject bad values, which leads to erratic or skipped
# movements, so the limits of the K10CR1 are checked here
Velocity = Annotated[float, Unit("deg/s"), Range(0, 10)]
Acceleration = Annotated[float, Unit("deg/s^2"), Range(0, 20)]

NO_DEVICES = "No devices found!"
HOMING_TIMEOUT_S = 40.0
POLLING_RATE_MS = 100
SETTINGS_TIMEOUT_MS = 10000
CONNECT_TIMEOUT_S = 5
MAX_VELOCITY = 10.0
MAX_ACCELERATION = 20.0


def add_dotnet_references() -> tuple[Any, Any, Any]:
    """Import the Kinesis .NET libraries."""
    clr.AddReference("Thorlabs.MotionControl.DeviceManagerCLI")
    clr.AddReference("Thorlabs.MotionControl.GenericMotorCLI")
    clr.AddReference("Thorlabs.MotionControl.IntegratedStepperMotorsCLI")

    from Thorlabs.MotionControl import (  # noqa: PLC0415
        DeviceManagerCLI,
        GenericMotorCLI,
        IntegratedStepperMotorsCLI,
    )

    return DeviceManagerCLI, IntegratedStepperMotorsCLI, GenericMotorCLI


class Device(EmptyDevice):
    """Driver for the Thorlabs K10CR1 rotation stage, controlled with the Thorlabs Kinesis .NET libraries."""

    def __init__(self) -> None:
        """Define the variables and the defaults."""
        super().__init__()

        self.shortname = "K10CR1"

        self.variables = ["Position"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]

        self.DeviceManagerCLI: Any = None
        self.GenericMotorCLI: Any = None
        self.IntegratedStepperMotorsCLI: Any = None
        self.dotnet_added = False

        self.kinesis_device: Any = None
        self.kinesis_device_info: Any = None
        self.homing_timeout_s = HOMING_TIMEOUT_S

        self.serial_num: str = ""
        self.is_simulation = False
        self.home_on_start = True
        self.home_on_end = False
        self.gui_parameters: dict[str, Any] = {}
        self.timeout_ms: float = 40000.0
        self.acceleration: float = 20.0
        self.max_velocity: float = 10.0
        self.backlash_correction: float = 0.1

    def _add_references(self) -> None:
        """Load the Kinesis .NET libraries once."""
        if not self.dotnet_added:
            self.DeviceManagerCLI, self.IntegratedStepperMotorsCLI, self.GenericMotorCLI = add_dotnet_references()
            self.dotnet_added = True

    def find_ports(self) -> list[str]:
        """Return the serial numbers of the connected devices, or of simulated devices if no real one is found."""
        self._add_references()

        device_list = self.list_devices()

        # Searching for simulated devices if there are no real devices found
        if len(device_list) == 0:
            self.DeviceManagerCLI.SimulationManager.Instance.InitializeSimulations()
            device_list = self.list_devices()
            self.DeviceManagerCLI.SimulationManager.Instance.UninitializeSimulations()

        if len(device_list) == 0:
            device_list = [NO_DEVICES]

        return device_list

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["Position"],
            "Go home at start": True,
            "Go home at end": False,
            " ": None,
            "Timeout in s": 40.0,
            "Acceleration": 20.0,
            "Max velocity": 10.0,
            "Backlash correction": 0.1,
            "": None,
            "Kinesis simulator": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts the numbers."""
        self.gui_parameters = parameters
        self.serial_num = str(parameters.get("Port", ""))
        self.is_simulation = bool(parameters.get("Kinesis simulator", False))
        self.home_on_start = bool(parameters.get("Go home at start", True))
        self.home_on_end = bool(parameters.get("Go home at end", False))

    def connect(self) -> None:
        """Load the Kinesis libraries and connect to the stage with the selected serial number."""
        if self.serial_num == NO_DEVICES:
            msg = "No device was found. Please use 'Find ports' and select a serial number."
            raise ValueError(msg)

        self._add_references()

        if self.is_simulation:
            self.DeviceManagerCLI.SimulationManager.Instance.InitializeSimulations()

        device_list = self.list_devices()

        if self.serial_num not in device_list:
            msg = f"Device {self.serial_num} not found in SN l {device_list}"
            raise ValueError(msg)

        # since pythonnet 3.0.0 (Python 3.14 runs 3.1), CreateDevice returns an interface; __implementation__ gives
        # the CageRotator object
        device = self.IntegratedStepperMotorsCLI.CageRotator.CreateDevice(self.serial_num)
        self.kinesis_device = device.__implementation__

        self.kinesis_device.ClearDeviceExceptions()

        start_time = time.time()
        while not self.kinesis_device.IsConnected:
            try:
                self.kinesis_device.Connect(self.serial_num)
                time.sleep(0.2)
            except self.DeviceManagerCLI.DeviceNotReadyException:
                pass
            if time.time() - start_time > CONNECT_TIMEOUT_S:
                msg = f"Could not connect to {self.serial_num}"
                raise TimeoutError(msg)

        self.kinesis_device_info = self.kinesis_device.GetDeviceInfo()

    def disconnect(self) -> None:
        """Stop the stage and shut the connection down."""
        if not self.kinesis_device:
            return

        self.kinesis_device.StopImmediate()
        self._wait(timeout_ms=500, task="stop", allow_user_stop=False)

        self.kinesis_device.StopPolling()
        # disconnect and disable are buggy but shutdown works
        self.kinesis_device.ShutDown()
        if self.is_simulation:
            self.DeviceManagerCLI.SimulationManager.Instance.UninitializeSimulations()

    def initialize(self) -> None:
        """Start polling, enable the stage, load its motor configuration and home it if needed or selected."""
        if not self.kinesis_device.IsSettingsInitialized():
            self.kinesis_device.WaitForSettingsInitialized(SETTINGS_TIMEOUT_MS)

        self.kinesis_device.StartPolling(POLLING_RATE_MS)

        self._enable_device(timeout=20)
        self.kinesis_device.LoadMotorConfiguration(self.serial_num)
        self._enable_device(timeout=2)

        if self.kinesis_device.NeedsHoming or self.home_on_start:
            self.home()

    def configure(self) -> None:
        """Check the GUI numbers and set velocity, acceleration and backlash correction."""
        self.timeout_ms = self._float_parameter("Timeout in s", 40.0) * 1000
        self.acceleration = self._float_parameter("Acceleration", MAX_ACCELERATION)
        self.max_velocity = self._float_parameter("Max velocity", MAX_VELOCITY)
        self.backlash_correction = self._float_parameter("Backlash correction", 0.1)

        if self.max_velocity > MAX_VELOCITY:
            msg = f"max velocity cannot not exceed {MAX_VELOCITY:g} degree/s"
            raise ValueError(msg)
        if self.acceleration > MAX_ACCELERATION:
            msg = f"max acceleration cannot not exceed {MAX_ACCELERATION:g} degree/s/s"
            raise ValueError(msg)

        self.set_velocity_parameters(self.max_velocity, self.acceleration)
        self.set_backlash(self.backlash_correction)

    def unconfigure(self) -> None:
        """Home the stage if selected."""
        if self.home_on_end:
            self.home()

    def apply(self) -> None:
        """Move to the new sweep value in degree."""
        self.move(float(self.value))

    def call(self) -> list[float]:
        """Return the position in degree."""
        return [self.get_position()]

    # --- Helpers ---

    def _float_parameter(self, key: str, default: float) -> float:
        """Return a GUI parameter as number."""
        value = self.gui_parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number, not '{value}'."
            raise ValueError(msg) from None

    def _enable_device(self, timeout: float) -> None:
        """Enable the stage, retrying until the timeout in s."""
        start_time = time.time()
        while not self.kinesis_device.IsEnabled:
            try:
                self.kinesis_device.Enable()
                time.sleep(0.2)
            except self.DeviceManagerCLI.DeviceNotReadyException:
                pass
            if time.time() - start_time > timeout:
                msg = "Could not enabled device"
                raise TimeoutError(msg)

    def _wait(self, timeout_ms: float, task: str = "unknown command", *, allow_user_stop: bool = True) -> None:
        """Wait until the stage is not busy; stop it if the run is stopped or the timeout is reached."""
        start_time = time.time()
        time.sleep(0.1)  # wait for IsDeviceBusy to update
        while self.kinesis_device.IsDeviceBusy:
            time.sleep(0.1)
            if allow_user_stop and self.is_run_stopped():
                self.kinesis_device.StopImmediate()
            if time.time() - start_time > timeout_ms / 1000:
                self.kinesis_device.StopImmediate()
                msg = f"{task} timed out after {timeout_ms / 1000}s"
                raise TimeoutError(msg)

    def list_devices(self) -> list[str]:
        """Return the serial numbers of all devices.

        Once the simulation mode was switched on, simulated devices are listed even after the simulation mode is
        uninitialized.
        """
        self.DeviceManagerCLI.DeviceManagerCLI.BuildDeviceList()
        return [str(ser_n) for ser_n in self.DeviceManagerCLI.DeviceManagerCLI.GetDeviceList()]

    # --- Commands ---

    @command(kind="run")
    def home(self) -> None:
        """Home the stage, which moves it to 0 degree; afterwards the positions are correct."""
        self.kinesis_device.Home(Int32(0))
        self._wait(timeout_ms=self.homing_timeout_s * 1000, task="home")

    @command(returns=("position",), reads="measurement")
    def get_position(self) -> Degrees:
        """Return the position of the rotator in degree; it is updated by polling."""
        return float(Decimal.ToDouble(self.kinesis_device.DevicePosition))

    @command
    def move(self, position: Degrees) -> None:
        """Move to an absolute position in degree and wait until it is reached or the timeout is over."""
        self.kinesis_device.MoveTo(Decimal(position), Int32(0))
        self._wait(timeout_ms=self.timeout_ms, task="move")

    @command
    def set_velocity_parameters(self, max_velocity: Velocity, acceleration: Acceleration) -> None:
        """Set the maximum velocity in degree/s and the acceleration in degree/s²."""
        self.kinesis_device.SetVelocityParams(Decimal(max_velocity), Decimal(acceleration))

    @command
    def set_backlash(self, backlash: Degrees) -> None:
        """Set the backlash correction for negative moves in degree."""
        self.kinesis_device.SetBacklash(Decimal(backlash))
