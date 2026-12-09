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

# SweepMe! driver
# * Module: Robot
# * Instrument: Thorlabs NanoTrak

from __future__ import annotations

import contextlib
import math
import sys
import time
from typing import Annotated, Any, ClassVar, Literal

import clr
from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# Import Kinesis dll
kinesis_imported = False

kinesis_path = "C:\\Program Files\\Thorlabs\\Kinesis"
try:
    if kinesis_path not in sys.path:
        sys.path.insert(0, kinesis_path)

    clr.AddReference("Thorlabs.MotionControl.DeviceManagerCLI")
    clr.AddReference("Thorlabs.MotionControl.GenericNanoTrakCLI")

    from Thorlabs.MotionControl import DeviceManagerCLI, GenericNanoTrakCLI
except Exception:  # noqa: S110
    # Silently ignore if the Kinesis dlls are not found, the error is raised when the driver is used.
    pass
else:
    kinesis_imported = True

KINESIS_MISSING = (
    "Kinesis .NET dlls not found! Please install Kinesis to C:\\Program Files\\Thorlabs\\Kinesis, and ensure it is "
    "closed when running this driver."
)

DEVICE_PREFIXES: dict[str, int] = {
    "benchtop": 22,  # BenchtopNanoTrakCLI.BenchtopNanoTrak.DevicePrefix
    "tcube": 82,  # TCubeNanoTrakCLI.TCubeNanoTrak.DevicePrefix
    "kcube": 57,  # KCubeNanoTrakCLI.KCubeNanoTrak.DevicePrefix
    "modular_rack": 52,  # Not been tested, but could be NanoTrak in a Modular Rack
}
"""Serial number prefixes of the NanoTrak types.

They can be loaded from the corresponding CLI modules, e.g. BenchtopNanoTrakCLI.BenchtopNanoTrak.DevicePrefix after
clr.AddReference("Thorlabs.MotionControl.Benchtop.NanoTrakCLI"); for ease of use they are written out here.
"""

FEEDBACK_SOURCE_LABELS = ("10V BNC", "5V BNC", "2V BNC", "1V BNC", "TIA")
CONTROL_MODES: dict[str, bool] = {"Open Loop": True, "Closed Loop": False}  # GUI label -> open loop
POSITION_MIN = 0.0
POSITION_MAX = 10.0  # in NT units; sweep values outside keep the current position

Degrees = Annotated[float, Unit("°")]
Channel = Annotated[Literal[1, 2], Selector()]
FeedbackSource = Literal["10V BNC", "5V BNC", "2V BNC", "1V BNC", "TIA"]


class Device(EmptyDevice):
    """Device class to implement functionalities of Thorlabs NanoTrak via Kinesis."""

    actions: ClassVar[list[str]] = ["latch", "track"]  # Enables the latch and track actions in the GUI

    axes: ClassVar[dict[str, dict[str, float]]] = {
        "Horizontal": {
            "Value": 0.0,
        },
        "Vertical": {
            "Value": 0.0,
        },
    }

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "Nanotrak"  # short name will be shown in the sequencer

        # Define the variables that can be measured by the device and that are returned by the 'call' function
        self.variables = ["Horizontal Position", "Vertical Position", "Reading"]
        self.units = ["m", "m", ""]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        # Imported Kinesis .NET dlls
        self.kinesis_client: Any = None
        """The device specific NanoTrak CLI module, e.g. BenchtopNanoTrakCLI, TCubeNanoTrakCLI, or KCubeNanoTrakCLI."""

        # Communication parameters
        self.serial_number: str = ""  # Serial number of the device
        self.nanotrak: Any = None
        self.nanotrak_channel: Any = None  # the NanoTrak element, or its channel when using a modular rack
        self.rack: Any = None  # When using a rack, the rack element contains the self.nanotrak element
        self.is_simulation = False

        self.nanotrak_type: str = "Unknown"  # Will be set in the connect() function
        self.is_modular_rack: bool = False  # True if the device is a modular rack device
        self.bay_string: str = "1"  # Bay number for modular rack devices as set in the GUI
        self.bay: int = 1  # Bay number for modular rack devices

        self.sweepvalues: dict[str, Any] = {}  # set by the Robot module before apply()

        # Measurement parameters as set in the GUI
        self.feedback_source: str = "10V BNC"
        self.channel = "1"  # Can be "1", "2", or "1,2"
        self.tracking_mode: str = "Tracking"  # Can be "Tracking", "Latch after Tracking", or "Latch without Tracking"
        self.home_position_string: str = "1.0,1.0"
        self.go_home_at_start: bool = False
        self.circle_diameter_string: str = "1"
        self.frequency: str = "100"
        self.gain: str = "1"
        self.control_mode_label: str = "Open Loop"
        self.horizontal_phase_compensation: str = "0"  # in deg
        self.vertical_phase_compensation: str = "0"  # in deg
        self.tracking_axis: str = "Both"
        self.tracking_time_string: str = "10"
        self.debug_while_tracking: bool = False

        # GUI values converted in configure()
        self.control_mode: bool = True  # True for open loop, False for closed loop
        self.tracking_time: float = 10.0  # in s
        self.tracking_start_time: float = 0.0

    def find_ports(self) -> list[str]:
        """Returns the serial numbers of all devices connected via Kinesis."""
        device_list = self._list_devices()
        self.is_simulation = False

        # Searching for simulated devices if there are no real devices found
        if not device_list:
            self._debug_tracking("-> No devices found, initializing simulations...")
            self.set_simulation_mode(True)
            device_list = self._list_devices()
            self.is_simulation = True
            self.set_simulation_mode(False)

        if not device_list:
            device_list = ["No devices found!"]

        return device_list

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        new_parameters = {
            "Channel": ["1", "2", "1,2"],
            "GoHomeStart": False,
            "Mode": ["Tracking", "Latch after Tracking", "Latch without Tracking"],
            "Tracking axis": ["Horizontal", "Vertical", "Both"],
            "Tracking time in s": "10",
            "Circle diameter in NT": "1",
            "Home position": "1.0,1.0",
            "": None,  # Separator
            "Feedback Source": list(FEEDBACK_SOURCE_LABELS),
            "Frequency in samples/rev": 100.0,
            "Gain": 1,
            "Control mode": list(CONTROL_MODES),
            "Horizontal phase compensation in °": 0.0,
            "Vertical phase compensation in °": 0.0,
            " ": None,  # Separator
            "Modular Rack": False,
            "Debug while Tracking": False,
            "Simulation": False,
        }

        if parameters.get("Modular Rack", False):
            new_parameters["Bay"] = 1

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Apply the parameters received from the SweepMe GUI or the pysweepme instance to the driver instance."""
        self.serial_number = parameters.get("Port", "")
        self.channel = parameters.get("Channel", "1")
        self.go_home_at_start = parameters.get("GoHomeStart", False)

        self.tracking_mode = parameters.get("Mode", "Tracking")
        self.tracking_axis = parameters.get("Tracking axis", "Both")
        self.tracking_time_string = parameters.get("Tracking time in s", 10)
        self.circle_diameter_string = parameters.get("Circle diameter in NT", "1")
        self.home_position_string = parameters.get("Home position", "1.0,1.0")

        self.feedback_source = parameters.get("Feedback Source", "10V BNC")
        self.frequency = parameters.get("Frequency in samples/rev", "100")
        self.gain = parameters.get("Gain", "1.0")
        self.control_mode_label = parameters.get("Control mode", "Open Loop")
        self.horizontal_phase_compensation = parameters.get("Horizontal phase compensation in °", "0.")
        self.vertical_phase_compensation = parameters.get("Vertical phase compensation in °", "0.")

        self.is_modular_rack = parameters.get("Modular Rack", False)
        if self.is_modular_rack:
            self.bay_string = parameters.get("Bay", 1)
        self.debug_while_tracking = parameters.get("Debug while Tracking", False)
        self.is_simulation = parameters.get("Simulation", False)

    def connect(self) -> None:
        """Connect to the device. This function is called only once at the start of the measurement."""
        if not kinesis_imported:
            raise ImportError(KINESIS_MISSING)

        if self.is_modular_rack:
            self.bay = int(self._to_float(self.bay_string, "bay"))

        if self.is_simulation:
            self.set_simulation_mode(True)

        available_devices = self._list_devices()
        if self.serial_number in ["No devices found!", ""]:
            msg = "No device connected! Please connect a Thorlabs NanoTrak device."
            raise ValueError(msg)

        if self.serial_number not in available_devices:
            msg = (
                f"Device with serial number {self.serial_number} not found in the list of available devices: "
                f"{available_devices}"
            )
            raise ValueError(msg)

        # Determine device type based on the serial number prefix
        self.nanotrak_type = self._determine_nanotrak_type(self.serial_number)
        self._import_device_dlls(self.nanotrak_type)

        number_of_retries = 2
        while number_of_retries > 0:
            self.nanotrak = self._create_nanotrak(self.serial_number, self.nanotrak_type)

            # Connect to device / rack
            connecting_element = self.nanotrak if not self.is_modular_rack else self.rack
            try:
                # This function seems to work only every other time, so we retry multiple times on timeout
                self._device_manager_connect(connecting_element, timeout_s=2)
            except TimeoutError as e:
                number_of_retries -= 1
                if number_of_retries == 0:
                    raise
                self._debug_tracking(f"TimeoutError: {e}. Retrying connection... ({number_of_retries} retries left)")
            else:
                break

    def disconnect(self) -> None:
        """Disconnect from the device. This function is called only once at the end of the measurement."""
        if not self.nanotrak:
            return

        self.nanotrak.StopPolling()
        # self.nanotrak.DisableDevice() is not sent: it seems to have no effect, but sometimes results in an error
        if self.is_modular_rack:
            self.rack.Disconnect(True)
        else:
            self.nanotrak.Disconnect(True)

        if self.is_simulation:
            self.set_simulation_mode(False)

    def initialize(self) -> None:
        """Initialize the device. This function is called only once at the start of the measurement."""
        if not self.nanotrak.IsSettingsInitialized():
            # If the device is already initialized, this would raise an exception.
            with contextlib.suppress(Exception):
                self.nanotrak.WaitForSettingsInitialized(5000)  # ms

        # Start polling
        polling_rate = 250
        self.nanotrak.StartPolling(polling_rate)
        time.sleep(0.5)

        # Enable the device
        self.nanotrak.EnableDevice()
        time.sleep(0.5)

        # Unsure why, but with a modular rack there is a difference between rack.GetNanoTrakChannel and rack[bay].
        if self.is_modular_rack:
            self.nanotrak_channel = self.rack.GetNanoTrakChannel(self.bay)
        else:
            self.nanotrak_channel = self.nanotrak

        # Start in latch mode before changing any configuration to avoid unwanted movements
        self.latch()

    def configure(self) -> None:
        """Configure the device. This function is called only once at the start of the measurement."""
        frequency = self._to_float(self.frequency, "frequency")
        circle_diameter = self._to_float(self.circle_diameter_string, "circle diameter")
        self.tracking_time = self._to_float(self.tracking_time_string, "tracking time")
        if self.control_mode_label not in CONTROL_MODES:
            msg = f"Unknown control mode '{self.control_mode_label}'. Use one of {list(CONTROL_MODES)}."
            raise ValueError(msg)
        self.control_mode = CONTROL_MODES[self.control_mode_label]

        device_settings_use_option_type = DeviceManagerCLI.DeviceConfiguration.DeviceSettingsUseOptionType
        self.nanotrak_channel.GetNanoTrakConfiguration(
            self.serial_number,
            device_settings_use_option_type.UseConfiguredSettings,
        )

        if self.horizontal_phase_compensation:
            horizontal_phase = self._to_float(self.horizontal_phase_compensation, "horizontal phase compensation")
            self.set_horizontal_phase_compensation(horizontal_phase)

        if self.vertical_phase_compensation:
            vertical_phase = self._to_float(self.vertical_phase_compensation, "vertical phase compensation")
            self.set_vertical_phase_compensation(vertical_phase)

        self.set_control_mode(self.control_mode)

        for channel in (1, 2):
            self.enable_channel(channel, str(channel) in self.channel)

        self.set_frequency(frequency)

        # If the gain is empty, do not update the gain
        if self.gain:
            try:
                gain = int(float(self.gain))
            except ValueError as e:
                msg = f"Invalid gain: {self.gain}. Expected an integer value."
                raise ValueError(msg) from e
            self.set_gain(gain)

        self.nanotrak_channel.SetSettings(self.nanotrak_channel.NanoTrakDeviceSettings, False)

        # Set feedback source. This has to be done after all other settings are applied
        self.set_feedback_source(self.feedback_source)

        self.set_circle_diameter(circle_diameter)

        # Home Position. If none is given, do not update the home position
        if self.go_home_at_start:
            if self.home_position_string:
                try:
                    home_pos1, home_pos2 = map(float, self.home_position_string.split(","))
                except ValueError:
                    msg = (
                        f"Invalid home position: {self.home_position_string}. Expected two float values separated "
                        f"by a comma, e.g. '1.0,1.0'."
                    )
                    raise ValueError(msg) from None
                self.set_home_and_go_home(home_pos1, home_pos2)
            else:
                self.go_home()

    def apply(self) -> None:
        """Move the axes unless a value is out of range (0-10), then start tracking if activated."""
        current_horizontal_position, current_vertical_position = self.get_current_position()
        horizontal_value = self._target_position("Horizontal", current_horizontal_position)
        vertical_value = self._target_position("Vertical", current_vertical_position)

        if (horizontal_value != current_horizontal_position) or (vertical_value != current_vertical_position):
            self.set_home_and_go_home(horizontal_value, vertical_value)

        if self.tracking_mode in ["Tracking", "Latch after Tracking"]:
            self.tracking_start_time = time.time()
            self.track()  # either horizontal, vertical, or both depending on the settings

    def reach(self) -> None:
        """Wait for tracking to finish if activated."""
        if self.tracking_mode in ["Tracking", "Latch after Tracking"]:
            self._wait_for_finish_tracking()

        if self.tracking_mode in ["Latch after Tracking", "Latch without Tracking"]:
            self.latch()

        self._debug_tracking("NanoTrak finished configuration.")

    def call(self) -> list[float]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        horizontal, vertical = self.get_current_position()
        reading = self.get_reading()
        return [horizontal, vertical, reading]

    # check_driver: ignore DC004 - a hook of the Robot module, the "Go home" button
    def go_home(self) -> None:
        """Go to the home position. This function enables the 'Go home' button in the GUI.

        With Kinesis Simulator, HomeCircle() only works in Tracking mode.
        However, moving in Latch mode is also possible according to the manual.
        For now, do not switch to Tracking mode if already in Latch mode.
        """
        if not self.nanotrak_channel:
            self.connect()
            self.initialize()

        self.home_circle()
        # Need to wait until the movement is finished
        time.sleep(1)

    # --- Helpers ------------------------------------------------------------------------------------------------

    def _list_devices(self, nanotrak_type: str = "") -> list[str]:
        """Lists all devices.

        nanotrak_type: either empty, 'benchtop', 'kcube', 'tcube' or 'modular_rack'.

        Bug: Once Simulation mode is switched on, GetDeviceList will also find simulated devices even when simulation
        mode is uninitialized.
        """
        if not kinesis_imported:
            raise ImportError(KINESIS_MISSING)

        DeviceManagerCLI.DeviceManagerCLI.BuildDeviceList()

        if not nanotrak_type:
            device_list = DeviceManagerCLI.DeviceManagerCLI.GetDeviceList()
        elif nanotrak_type.lower() in DEVICE_PREFIXES:
            prefix = DEVICE_PREFIXES[nanotrak_type.lower()]
            device_list = DeviceManagerCLI.DeviceManagerCLI.GetDeviceList(prefix)
        else:
            msg = (
                f"Unknown filter '{nanotrak_type}'. Valid filters are: {', '.join(DEVICE_PREFIXES)} or an empty string."
            )
            raise ValueError(msg)

        return [str(serial_num) for serial_num in device_list]

    def _device_manager_connect(self, connecting_element: Any, timeout_s: float = 10) -> None:  # noqa: ANN401
        """Connect to the device manager with a timeout.

        The connecting_element is either the nanotrak or the rack element.
        """
        starting_time = time.time()
        while not connecting_element.IsConnected and not self.is_run_stopped():
            try:
                connecting_element.Connect(str(self.serial_number))
            except DeviceManagerCLI.DeviceNotReadyException:
                self._debug_tracking("DeviceNotReadyException: Device is not ready yet, retrying...")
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
            msg = f"Invalid {name}: {value}. Expected a float value."
            raise ValueError(msg) from None

    def _target_position(self, axis: str, current_position: float) -> float:
        """Return the sweep value of an axis, or the current position if it is empty, NaN or outside 0 to 10."""
        value = self.sweepvalues.get(axis)
        if value is None or value == "":
            return current_position

        position = float(value)
        if math.isnan(position) or position < POSITION_MIN or position > POSITION_MAX:
            return current_position

        return position

    def _wait_for_finish_tracking(self) -> None:
        """Wait for the given time until the tracking is finished."""
        while (time.time() - self.tracking_start_time) < self.tracking_time and not self.is_run_stopped():
            if self.debug_while_tracking:
                # Check position
                horizontal_position, vertical_position = self.get_current_position()
                self._debug_tracking(f"{horizontal_position}, {vertical_position}")

            elapsed_time = time.time() - self.tracking_start_time
            remaining_time = self.tracking_time - elapsed_time
            wait_time = min(max(remaining_time, 0), 0.5)
            time.sleep(wait_time)

    def _import_device_dlls(self, nanotrak_type: str) -> None:
        """Import the device specific Kinesis .NET dll based on the device type."""
        if nanotrak_type == "benchtop":
            clr.AddReference("Thorlabs.MotionControl.Benchtop.NanoTrakCLI")
            import Thorlabs.MotionControl.Benchtop.NanoTrakCLI as BenchtopNanoTrakCLI  # noqa: PLC0415

            self.kinesis_client = BenchtopNanoTrakCLI

        elif nanotrak_type == "tcube":
            clr.AddReference("Thorlabs.MotionControl.TCube.NanoTrakCLI")
            import Thorlabs.MotionControl.TCube.NanoTrakCLI as TCubeNanoTrakCLI  # noqa: PLC0415

            self.kinesis_client = TCubeNanoTrakCLI

        elif nanotrak_type == "kcube":
            clr.AddReference("Thorlabs.MotionControl.KCube.NanoTrakCLI")
            import Thorlabs.MotionControl.KCube.NanoTrakCLI as KCubeNanoTrakCLI  # noqa: PLC0415

            self.kinesis_client = KCubeNanoTrakCLI

        elif nanotrak_type == "modular_rack":
            # Modular Rack does not require a specific CLI module, it uses the ModularRackCLI
            clr.AddReference("Thorlabs.MotionControl.ModularRackCLI")
            import Thorlabs.MotionControl.ModularRackCLI as ModularRackCLI  # noqa: PLC0415, PLR0402

            self.kinesis_client = ModularRackCLI

        else:
            prefixes = ", ".join(str(prefix) for prefix in DEVICE_PREFIXES.values())
            msg = f"Unknown device type: {nanotrak_type}. Supported prefixes (first two numbers) are: {prefixes}."
            raise ValueError(msg)

    def _create_nanotrak(self, serial_number: str, nanotrak_type: str) -> Any:  # noqa: ANN401 - a .NET object
        """Create a nanotrak instance based on the serial number and device type."""
        if nanotrak_type == "benchtop":
            self.nanotrak = self.kinesis_client.BenchtopNanoTrak.CreateBenchtopNanoTrak(serial_number)
        elif nanotrak_type == "tcube":
            self.nanotrak = self.kinesis_client.TCubeNanoTrak.CreateTCubeNanoTrak(serial_number)
        elif nanotrak_type == "kcube":
            self.nanotrak = self.kinesis_client.KCubeNanoTrak.CreateKCubeNanoTrak(serial_number)

        elif nanotrak_type == "modular_rack":
            # Create a modular rack instance
            device_factory = DeviceManagerCLI.DeviceFactory
            device_info = device_factory.GetDeviceInfo(serial_number)
            type_id = device_info.GetTypeID()
            modular_rack = self.kinesis_client.Rack.ModularRack
            self.rack = modular_rack.CreateModularRack(type_id, serial_number)

            # Unsure why, but with a modular rack there is a difference between rack.GetNanoTrakChannel and rack[bay].
            # rack[bay] works more reliably
            self.nanotrak = self.rack[self.bay]

        else:
            prefixes = ", ".join(str(prefix) for prefix in DEVICE_PREFIXES.values())
            msg = (
                f"Unknown nanotrak type for serial number {self.serial_number}. Supported prefixes (first two "
                f"numbers) are: {prefixes}."
            )
            raise ValueError(msg)

        return self.nanotrak

    def _determine_nanotrak_type(self, serial_number: str) -> str:
        """Determine the device type based on the serial number prefix."""
        if self.is_modular_rack:
            return "modular_rack"

        for supported_type, prefix in DEVICE_PREFIXES.items():
            if serial_number.startswith(str(prefix)):
                return supported_type

        return "Unknown"

    def _check_connected(self) -> None:
        """Raise an error if the NanoTrak is not connected and initialized."""
        if not self.nanotrak_channel:
            msg = "NanoTrak not connected. Connect and initialize the driver first."
            raise ConnectionError(msg)

    def _debug_tracking(self, message: str) -> None:
        """Print the message if 'debug while tracking' is activated."""
        if self.debug_while_tracking:
            print(message)  # noqa: T201 - shown in the Debug widget

    # --- Communication commands ---------------------------------------------------------------------------------

    @command
    def set_simulation_mode(self, simulation_mode: bool) -> None:
        """Initialize or uninitialize the Kinesis simulations for devices of the Kinesis Simulator."""
        if simulation_mode:
            DeviceManagerCLI.SimulationManager.Instance.InitializeSimulations()

        else:
            DeviceManagerCLI.SimulationManager.Instance.UninitializeSimulations()

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Returns the serial number the device reports."""
        if not self.nanotrak:
            msg = "NanoTrak not connected. Connect the driver first."
            raise ConnectionError(msg)

        return self.nanotrak.GetDeviceInfo().SerialNumber

    @command(returns=("horizontal_position", "vertical_position"))
    def get_current_position(self) -> tuple[float, float]:
        """Get the current horizontal and vertical circle position in NT units."""
        self._check_connected()
        position = self.nanotrak_channel.GetCirclePosition()
        return position.HPosition, position.VPosition

    @command
    def set_home(self, horizontal_home_position: float, vertical_home_position: float) -> None:
        """Set the home position in NT units without moving there."""
        position = GenericNanoTrakCLI.HVPosition(horizontal_home_position, vertical_home_position)
        self.nanotrak_channel.SetCircleHomePosition(position)
        time.sleep(0.5)  # Optional: wait for device to update

    @command
    def home_circle(self) -> None:
        """Move the circle to the home position."""
        self.nanotrak_channel.HomeCircle()

    @command(composite=True)
    def set_home_and_go_home(self, horizontal_home_position: float, vertical_home_position: float) -> None:
        """Latch, set the home position in NT units and go there."""
        self.latch()
        self.set_home(horizontal_home_position, vertical_home_position)
        self.go_home()

    @command(composite=True)
    def latch(self) -> None:
        """Set the mode to latch and the TIA range mode to auto range at the selected range."""
        # Two Kinesis calls that are always sent together: the latch mode and the TIA range mode
        self.nanotrak_channel.SetMode(GenericNanoTrakCLI.NanoTrakStatusBase.OperatingModes.Latch)
        tia_odd_or_even = GenericNanoTrakCLI.TIAOddOrEven
        tia_range_modes = GenericNanoTrakCLI.TIARangeModes
        self.nanotrak_channel.SetTIARangeMode(tia_range_modes.AutoRangeAtSelected, tia_odd_or_even.All)
        time.sleep(0.5)
        self._debug_tracking("NanoTrak latched")

    @command
    def track(self) -> None:
        """Set the mode to tracking of the tracking axis selected in the GUI."""
        operating_modes = GenericNanoTrakCLI.NanoTrakStatusBase.OperatingModes
        if self.tracking_axis == "Both":
            self.nanotrak_channel.SetMode(operating_modes.Tracking)
        elif self.tracking_axis == "Horizontal":
            self.nanotrak_channel.SetMode(operating_modes.HorizontalTracking)
        elif self.tracking_axis == "Vertical":
            self.nanotrak_channel.SetMode(operating_modes.VerticalTracking)
        self._debug_tracking("NanoTrak set to Tracking mode.")

    @command
    def set_circle_diameter(self, circle_diameter: float) -> None:
        """Set the circle diameter in NT units and wait."""
        self.nanotrak_channel.SetCircleDiameter(circle_diameter)
        self._debug_tracking(f"Set circle diameter to {circle_diameter}")
        time.sleep(0.5)  # Optional: wait for device to update

    @command
    def set_horizontal_phase_compensation(self, horizontal_phase_compensation: Degrees) -> None:
        """Set the horizontal phase compensation in the device settings; configure() sends the settings."""
        tracking = self.nanotrak_channel.NanoTrakDeviceSettings.Tracking
        tracking.set_HorizontalPhaseCompensation(horizontal_phase_compensation)

    @command
    def set_vertical_phase_compensation(self, vertical_phase_compensation: Degrees) -> None:
        """Set the vertical phase compensation in the device settings; configure() sends the settings."""
        self.nanotrak_channel.NanoTrakDeviceSettings.Tracking.set_VerticalPhaseCompensation(vertical_phase_compensation)

    @command
    def set_frequency(self, frequency: float) -> None:
        """Set the circle frequency in samples per revolution in the device settings; configure() sends the settings.

        Alternative way, but SamplesPerRev might not be the same as CircleOscFrequency:
        circle_parameter = self.nanotrak_channel.GetCircleParams()
        circle_parameter.set_SamplesPerRev(frequency)
        self.nanotrak_channel.SetCircleParams(circle_parameter)
        """
        self.nanotrak_channel.NanoTrakDeviceSettings.Tracking.set_CircleOscFrequency(frequency)

    @command
    def set_gain(self, gain: int) -> None:
        """Set the loop gain in the device settings; configure() sends the settings.

        This works but unsure if it is correct: self.nanotrak_channel.set_Gain(gain)
        """
        self.nanotrak_channel.NanoTrakDeviceSettings.Tracking.set_LoopGain(gain)

    @command(returns=("reading",))
    def get_reading(self) -> float:
        """Get the absolute reading from the device.

        Could be extended to return relative reading or UnderOrOverRead.
        """
        reading = self.nanotrak_channel.GetReading()
        return reading.AbsoluteReading

    @command
    def enable_channel(self, channel: Channel, channel_enabled: bool) -> None:
        """Enable or disable a channel in the device settings; configure() sends the settings."""
        control_mode = self.nanotrak_channel.NanoTrakDeviceSettings.ControlMode
        if channel == 1:
            control_mode.set_Chan1Enable(channel_enabled)
        else:
            control_mode.set_Chan2Enable(channel_enabled)

    @command
    def set_control_mode(self, open_loop: bool) -> None:
        """Set the control mode, open loop or closed loop, in the device settings; configure() sends the settings."""
        if open_loop:
            mode = self.nanotrak_channel.NanoTrakDeviceSettings.ControlMode.NanoTrakControlModeTypes.OpenLoop
        else:
            mode = self.nanotrak_channel.NanoTrakDeviceSettings.ControlMode.NanoTrakControlModeTypes.CloseLoop

        self.nanotrak_channel.NanoTrakDeviceSettings.ControlMode.set_ControlMode(mode)

    @command
    def set_feedback_source(self, feedback_source: FeedbackSource) -> None:
        """Set the feedback source: one of the BNC inputs or the TIA."""
        sources = GenericNanoTrakCLI.Settings.IOSettingsSettings.FeedbackSources
        members = {
            "10V BNC": sources.BNC_10V,
            "5V BNC": sources.BNC_5V,
            "2V BNC": sources.BNC_2V,
            "1V BNC": sources.BNC_1V,
            "TIA": sources.TIA,
        }
        self.nanotrak_channel.SetFeedbackSource(members[feedback_source])
