# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: Switch
# * Instrument: Thorlabs Stepper Motor

from __future__ import annotations

import contextlib
import sys
import time
from typing import Annotated, Any

import clr
from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from System import Action, Decimal, UInt64

# Import Kinesis dll
kinesis_imported = False

if sys.maxsize > 2**32:
    kinesis_path = "C:\\Program Files\\Thorlabs\\Kinesis"
else:
    kinesis_path = "C:\\Program Files (x86)\\Thorlabs\\Kinesis"
try:
    if kinesis_path not in sys.path:
        sys.path.insert(0, kinesis_path)

    clr.AddReference("Thorlabs.MotionControl.DeviceManagerCLI")
    clr.AddReference("Thorlabs.MotionControl.ModularRackCLI")
    clr.AddReference("Thorlabs.MotionControl.GenericMotorCLI")

    from Thorlabs.MotionControl import DeviceManagerCLI, GenericMotorCLI, ModularRackCLI
except Exception:  # noqa: S110
    # Silently ignore if the Kinesis dlls are not found, because the error would be raised whenever the driver is
    # selected. The error is raised when Find Ports is pressed or the measurement is started.
    pass
else:
    kinesis_imported = True

KINESIS_MISSING = (
    "Kinesis .NET dlls not found! Please install Kinesis to C:\\Program Files\\Thorlabs\\Kinesis, and ensure it is "
    "closed when running this driver."
)

Millimeters = Annotated[float, Unit("mm")]
MillimetersPerSecond = Annotated[float, Unit("mm/s")]
MillimetersPerSecondSquared = Annotated[float, Unit("mm/s²")]


def callback_function(_task_id: int) -> None:
    """Dummy callback function for the MoveTo command, which is called when the movement is completed.

    The function must take the return value of the MoveTo command as an argument.
    """


class Device(EmptyDevice):
    """Driver for the Thorlabs Stepper Motor."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "Stepper Motor"  # short name will be shown in the sequencer

        # SweepMe! parameters
        self.variables = ["Position"]
        self.units = ["mm"]
        self.plottype = [True]
        self.savetype = [True]

        # Communication Parameters
        self.idn: str = ""  # e.g. "Thorlabs stepper 123456781", key of the shared objects in self.device_communication
        self.use_simulation_mode: bool = False
        self.serial_number: str = ""
        self.rack: Any = None
        self.stepper: Any = None
        self.stepper_motor: Any = None

        # Measurement parameters, as set in the GUI
        self.channel: str = "1"
        self.sweep_mode: str = "Position"
        self.timeout_text: str = "60"
        self.max_velocity: str = "1.0"
        self.acceleration: str = "1.0"
        self.home_at_start: bool = False
        self.home_velocity: str = "1.0"

        # GUI values converted in configure()
        self.timeout_ms: int = 60000  # timeout of the homing, and of moves if no maximum velocity is given, in ms
        self.max_velocity_value: float | None = 1.0  # in mm/s, None to keep the setting of the device
        self.acceleration_value: float | None = 1.0  # in mm/s², None to keep the setting of the device
        self.home_velocity_value: float = 1.0  # in mm/s

        self.move_timeout_ms: int = 60000  # timeout of the latest move in ms, calculated in apply()
        self.relative_movement_done: bool = False  # whether the relative movement was already performed in apply()

    def find_ports(self) -> list[str]:
        """Returns the serial numbers of all devices connected via Kinesis."""
        if self.use_simulation_mode:
            self.set_simulation_mode(True)

        device_list = self._list_devices()

        if not device_list:
            device_list = ["No devices found!"]

        return device_list

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        new_parameters = {
            "Channel": "1",
            "SweepMode": ["Position", "Relative Position", "None"],
            "Max Velocity in mm/s": "1.0",
            "Acceleration in mm/s²": "1.0",
            "Timeout in s": "60",
            "Simulation Mode": False,
            "Home at start": False,
        }
        if parameters.get("Home at start", False):
            new_parameters["Home velocity"] = "1.0"

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.serial_number = parameters.get("Port", "")
        self.channel = str(parameters.get("Channel", "1"))
        self.sweep_mode = parameters.get("SweepMode", "Position")
        self.max_velocity = parameters.get("Max Velocity in mm/s", "1.0")
        self.acceleration = parameters.get("Acceleration in mm/s²", "1.0")
        self.timeout_text = parameters.get("Timeout in s", "60")
        self.use_simulation_mode = parameters.get("Simulation Mode", False)
        self.home_at_start = parameters.get("Home at start", False)
        self.home_velocity = parameters.get("Home velocity", "1.0")

    def connect(self) -> None:
        """Connect to the device. This function is called only once at the start of the measurement."""
        if not kinesis_imported:
            raise ImportError(KINESIS_MISSING)

        if self.serial_number in ["No devices found!", ""]:
            msg = "No device connected! Please connect a Thorlabs StepperMotor device."
            raise ValueError(msg)

        try:
            channel = int(self.channel)
        except ValueError:
            msg = f"Invalid channel '{self.channel}'. Enter the bay number of the stepper module, e.g. 1."
            raise ValueError(msg) from None

        if self.use_simulation_mode:
            self.set_simulation_mode(True)

        # Reuse the connection if another instance (e.g. the same module in another branch) already opened it
        self.idn = f"Thorlabs stepper {self.serial_number}{self.channel}"
        if self.idn in self.device_communication:
            communication_dict = self.device_communication[self.idn]
            self.rack = communication_dict["rack"]
            self.stepper = communication_dict["stepper"]
            self.stepper_motor = communication_dict["stepper_motor"]

        else:
            self._open_connection(channel)

    def disconnect(self) -> None:
        """Disconnect from the device. This function is called only once at the end of the measurement."""
        if self.idn in self.device_communication:
            self.stepper.StopPolling()
            self.rack.Disconnect(True)
            self.stepper_motor.Disconnect(True)

            if self.use_simulation_mode:
                self.set_simulation_mode(False)

            del self.device_communication[self.idn]

    def configure(self) -> None:
        """Configure the device. This function is called every time the device is used in the sequencer."""
        self.timeout_ms = int(self._to_float(self.timeout_text, "timeout") * 1000)
        self.max_velocity_value = self._to_float(self.max_velocity, "maximum velocity") if self.max_velocity else None
        self.acceleration_value = self._to_float(self.acceleration, "acceleration") if self.acceleration else None
        if self.home_at_start:
            self.home_velocity_value = self._to_float(self.home_velocity, "home velocity")

        self.stepper_motor.LoadMotorConfiguration(self.stepper.DeviceID)
        _ = self.stepper_motor.MotorDeviceSettings  # read as before, Kinesis may fetch the settings with it

        if self.acceleration_value is not None or self.max_velocity_value is not None:
            self.set_velocity_parameters(self.max_velocity_value, self.acceleration_value)

        if self.home_at_start:
            self.set_homing_velocity(self.home_velocity_value)
            self.home()

    def start(self) -> None:
        """Preparation before applying a new value."""
        # Reset the flag for performing the relative movement in adapt()
        self.relative_movement_done = False

    def apply(self) -> None:
        """'apply' is used to set the new setvalue that is always available as 'self.value'."""
        if self.sweep_mode == "None":
            return

        try:
            value = float(self.value)
        except ValueError as e:
            msg = f"Invalid position '{self.value}'. Expected a number."
            raise ValueError(msg) from e

        if self.sweep_mode.startswith("Relative"):
            self.move_timeout_ms = self._calculate_timeout(value, relative_move=True)
            self.move_relative(value)
            self.relative_movement_done = True

        elif self.sweep_mode == "Position":
            self.move_timeout_ms = self._calculate_timeout(value)
            self.move_to(value)

        # Wait either 1s or until the status shows that the movement has started
        for _ in range(10):
            if self.is_moving():
                break

            time.sleep(0.1)

    def reach(self) -> None:
        """Wait until the device has reached the target position."""
        time_start = time.time()
        while not self.is_run_stopped():
            if time.time() - time_start > self.move_timeout_ms / 1000:
                msg = (
                    f"Failed to reach the target position within the timeout period of {self.move_timeout_ms / 1000} "
                    "seconds."
                )
                raise TimeoutError(msg)

            if self.is_moving():
                time.sleep(0.1)
            else:
                break

    def adapt(self) -> None:
        """Perform relative movements, as they are skipped in the apply() function.

        SweepMe! ignores relative movements if the SweepValue stays the same as in the previous run, which is the case
        for example when running multiple cycles of the same sequence. In this case, we perform the relative movement
        here in adapt(), which is called every time a sequence is run, even if the SweepValue does not change.
        """
        # Only move if apply() did not already perform the relative movement, i.e. the SweepValue did not change.
        if self.sweep_mode.startswith("Relative") and not self.relative_movement_done:
            self.apply()
            self.reach()

    def call(self) -> float:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        return self.get_position_mm()

    # --- Helpers ------------------------------------------------------------------------------------------------

    @staticmethod
    def _list_devices() -> list[str]:
        """Lists all devices.

        Bug: Once Simulation mode is switched on, GetDeviceList will also find simulated devices even when simulation
        mode is uninitialized.
        """
        if not kinesis_imported:
            raise ImportError(KINESIS_MISSING)

        DeviceManagerCLI.DeviceManagerCLI.BuildDeviceList()
        device_list = DeviceManagerCLI.DeviceManagerCLI.GetDeviceList()

        return [str(serial_num) for serial_num in device_list]

    def _open_connection(self, channel: int) -> None:
        """Connect to the rack, start polling, enable the channel and share the connection objects."""
        available_devices = self._list_devices()
        if self.serial_number not in available_devices:
            msg = (
                f"Device with serial number {self.serial_number} not found in the list of available devices: "
                f"{available_devices}"
            )
            raise ValueError(msg)

        device_info = DeviceManagerCLI.DeviceFactory.GetDeviceInfo(self.serial_number)
        self.rack = ModularRackCLI.Rack.ModularRack.CreateModularRack(device_info.GetTypeID(), self.serial_number)

        self.stepper = self.rack[channel]

        # Connect to the device
        number_of_retries = 2
        while number_of_retries > 0:
            try:
                self._device_manager_connect(timeout_s=2)
            except TimeoutError:
                number_of_retries -= 1
                if number_of_retries == 0:
                    raise
                debug(f"Retrying to connect to device {self.serial_number}, {number_of_retries} attempts left...")
            else:
                break

        # pass if the device is already initialized
        if not self.stepper.IsSettingsInitialized():
            with contextlib.suppress(Exception):
                self.stepper.WaitForSettingsInitialized(5000)

        # The polling loop requests regular status updates from the motor to keep track of the device.
        self.stepper.StartPolling(250)
        time.sleep(0.5)

        # Enable the channel otherwise any move is ignored
        self.stepper.EnableDevice()
        time.sleep(0.5)

        # The stepper channel object, not rack[channel], is used for all motor commands
        self.stepper_motor = self.rack.GetStepperChannel(channel)

        # Store the communication objects to reuse them if the device is used again
        self.device_communication[self.idn] = {
            "rack": self.rack,
            "stepper": self.stepper,
            "stepper_motor": self.stepper_motor,
        }

    def _device_manager_connect(self, timeout_s: float = 10) -> None:
        """Connect to the device manager with a timeout."""
        starting_time = time.time()
        while not self.rack.IsConnected and not self.is_run_stopped():
            try:
                self.rack.Connect(str(self.serial_number))
            except DeviceManagerCLI.DeviceNotReadyException:
                debug("DeviceNotReadyException: Device is not ready yet, retrying...")
                time.sleep(0.5)

            if time.time() - starting_time > timeout_s:
                msg = f"Failed to connect to the device {self.serial_number} within the timeout period."
                raise TimeoutError(msg)

    @staticmethod
    def _to_float(value: Any, name: str) -> float:  # noqa: ANN401 - a GUI value
        """Convert a GUI value to float."""
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"Invalid {name} '{value}'. Enter a number."
            raise ValueError(msg) from None

    def _calculate_timeout(self, new_position: float, *, relative_move: bool = False) -> int:
        """Return the timeout of a move in ms: twice the expected travel time, at least 60 s.

        Without a maximum velocity in the GUI, the travel time is unknown and the timeout of the GUI is used.
        """
        if self.max_velocity_value is None:
            return self.timeout_ms

        if relative_move:
            distance = abs(new_position)
        else:
            current_position = self.get_position_mm()
            distance = abs(new_position - current_position)

        expected_travel_time = distance / self.max_velocity_value
        return max(60, int(expected_travel_time * 2)) * 1000

    # --- Communication commands ---------------------------------------------------------------------------------

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the description and the serial number the stepper channel reports."""
        device_info = self.stepper_motor.GetDeviceInfo()
        return f"{device_info.Description}, {device_info.SerialNumber}"

    @command
    def set_simulation_mode(self, simulation_mode: bool) -> None:
        """Initialize or uninitialize the Kinesis simulations for devices of the Kinesis Simulator."""
        if simulation_mode:
            DeviceManagerCLI.SimulationManager.Instance.InitializeSimulations()

        else:
            DeviceManagerCLI.SimulationManager.Instance.UninitializeSimulations()

    @command
    def set_velocity_parameters(
        self,
        max_velocity: MillimetersPerSecond | None,
        acceleration: MillimetersPerSecondSquared | None,
    ) -> None:
        """Set the maximum velocity and the acceleration of moves; None keeps the value of the device."""
        velocity_parameters = self.stepper_motor.GetVelocityParams()
        if acceleration is not None:
            velocity_parameters.Acceleration = Decimal(acceleration)
        if max_velocity is not None:
            velocity_parameters.MaxVelocity = Decimal(max_velocity)
        self.stepper_motor.SetVelocityParams(velocity_parameters)

    @command
    def set_homing_velocity(self, homing_velocity: MillimetersPerSecond) -> None:
        """Set the homing velocity of the motor."""
        motor_device_settings = self.stepper_motor.MotorDeviceSettings
        motor_device_settings.Home.set_HomeVel(Decimal(homing_velocity))
        self.stepper_motor.SetSettings(motor_device_settings, False)

    @command
    def home(self) -> None:
        """Home the motor and wait until it is done, at most the timeout of the GUI."""
        self.stepper_motor.Home(self.timeout_ms)

    @command
    def move_to(self, position: Millimeters) -> None:
        """Start a move to the absolute position without waiting; is_moving tells when it is done."""
        # The callback makes MoveTo non-blocking
        self.stepper_motor.MoveTo(Decimal(position), Action[UInt64](callback_function))

    @command(kind="run")
    def move_relative(self, distance: Millimeters) -> None:
        """Start a move by a distance, forward if positive, without waiting; is_moving tells when it is done."""
        direction = GenericMotorCLI.MotorDirection.Forward if distance > 0 else GenericMotorCLI.MotorDirection.Backward
        self.stepper_motor.MoveRelative(direction, Decimal(abs(distance)), Action[UInt64](callback_function))

    @command(returns=("moving",), reads="state")
    def is_moving(self) -> bool:
        """Return whether the motor is moving."""
        status = self.stepper_motor.Status
        return bool(status.IsInMotion or status.IsMoving)

    @command(returns=("position",))
    def get_position_mm(self) -> Millimeters:
        """Get the current position of the motor in mm."""
        return float(str(self.stepper_motor.Position).replace(",", "."))
