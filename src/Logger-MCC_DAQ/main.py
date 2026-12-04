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

# Contribution: We like to thank TU Dresden/Shayan Miri for providing the initial version of this driver.

# SweepMe! driver
# * Module: Logger
# * Instrument: Measurement Computing Corporation DAQ devices

"""SweepMe! driver that reads the analog inputs of Measurement Computing (MCC) DAQ devices."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.FolderManager import addFolderToPATH

addFolderToPATH()

# This driver needs the MCC Universal Library (cbw64.dll), installed with the MCC DAQ Software package.
# A missing library is reported in find_ports() and connect(), so that the driver still loads in the GUI.
mcculw_library_missing = False
try:
    from mcculw import ul
    from mcculw.device_info import DaqDeviceInfo
    from mcculw.enums import AnalogInputMode, InterfaceType, ULRange
except (ImportError, OSError):
    mcculw_library_missing = True

# GUI label -> name of the AnalogInputMode member
MEASUREMENT_MODES = {
    "Single-Ended": "SINGLE_ENDED",
    "Differential": "DIFFERENTIAL",
}

# GUI label -> name of the ULRange member
AI_RANGES = {
    "10 V": "BIP10VOLTS",
    "5 V": "BIP5VOLTS",
    "2 V": "BIP2VOLTS",
    "1 V": "BIP1VOLTS",
}

NO_DEVICE_FOUND = "No device was found"

# devices with a resolution up to this number of bits are read with a_in, others with a_in_32
RESOLUTION_LIMIT = 16

Volts = Annotated[float, Unit("V")]
Channel = Annotated[int, Selector()]


class Device(EmptyDevice):
    """Driver to read out the analog inputs of MCC DAQ devices."""

    def __init__(self) -> None:
        """Initialize driver parameters."""
        super().__init__()

        self.shortname = "MCC-DAQ"  # short name will be shown in the sequencer

        self.variables = ["AI0", "AI1"]
        self.units = ["V", "V"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.board_num = 0  # only fixed board 0 supported at the moment

        self.data: list[float] = []  # results of measure() that are returned in call()

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.analog_input_mode_label: str = "Single-Ended"
        self.analog_inputs_string: str = "0, 1"
        self.ai_range_label: str = "10 V"

        # values converted from the GUI parameters in configure
        self.analog_input_mode: str = ""
        self.analog_inputs: list[int] = []
        self.daq_info = None

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Analog input mode": list(MEASUREMENT_MODES),
            "Analog input channels": "0, 1",
            "Analog input range": list(AI_RANGES),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables, one per analog input channel."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.analog_input_mode_label = parameters.get("Analog input mode", "Single-Ended")
        self.analog_inputs_string = parameters.get("Analog input channels", "0, 1")
        self.ai_range_label = parameters.get("Analog input range", "10 V")

        try:
            channels = self._parse_channels(self.analog_inputs_string)
        except ValueError:
            channels = []  # reported in configure()

        self.variables = [f"AI{channel}" for channel in channels]
        self.units = ["V"] * len(channels)
        self.plottype = [True] * len(channels)
        self.savetype = [True] * len(channels)

    def find_ports(self) -> list[str]:
        """Find ports of available DAQ devices."""
        self._check_mcculw()
        ul.ignore_instacal()
        ul.release_daq_device(self.board_num)

        device_list = self._create_device_list()

        if not device_list:
            device_list = [NO_DEVICE_FOUND]

        return device_list

    def connect(self) -> None:
        """Connect to the selected DAQ device and flash its LED."""
        self._check_mcculw()
        ul.ignore_instacal()

        inventory = ul.get_daq_device_inventory(InterfaceType.ANY)
        device_list = self._create_device_list()

        if self.port_string in device_list:
            descriptor = inventory[device_list.index(self.port_string)]
        elif self.port_string == NO_DEVICE_FOUND:
            msg = "No MCC DAQ device selected. Use 'Find ports' and select a device."
            raise ConnectionError(msg)
        else:
            msg = (
                f"MCC DAQ device '{self.port_string}' not found. Use 'Find ports' and check whether the device is "
                "still connected."
            )
            raise ConnectionError(msg)

        ul.create_daq_device(self.board_num, descriptor)
        self.flash_led()

    def disconnect(self) -> None:
        """Release the DAQ device."""
        if not mcculw_library_missing:
            ul.release_daq_device(self.board_num)

    def initialize(self) -> None:
        """Read the analog input properties of the DAQ device."""
        self.daq_info = self._read_ai_info()

    def configure(self) -> None:
        """Convert and check the GUI parameters, then set the input mode to single-ended or differential."""
        if self.analog_input_mode_label not in MEASUREMENT_MODES:
            msg = (
                f"Analog input mode '{self.analog_input_mode_label}' is not supported. Allowed are: "
                f"{', '.join(MEASUREMENT_MODES)}."
            )
            raise ValueError(msg)
        self.analog_input_mode = MEASUREMENT_MODES[self.analog_input_mode_label]

        try:
            self.analog_inputs = self._parse_channels(self.analog_inputs_string)
        except ValueError:
            msg = (
                "Analog input channels must be comma-separated integers such as '0, 1', "
                f"not '{self.analog_inputs_string}'."
            )
            raise ValueError(msg) from None

        if self.ai_range_label not in AI_RANGES:
            msg = f"Analog input range '{self.ai_range_label}' is not supported. Allowed are: {', '.join(AI_RANGES)}."
            raise ValueError(msg)
        if ULRange[AI_RANGES[self.ai_range_label]] not in self.daq_info.supported_ranges:
            msg = f"The DAQ device does not support the analog input range {self.ai_range_label}."
            raise ValueError(msg)

        self.set_analog_input_mode(self.analog_input_mode)

    def measure(self) -> None:
        """Read out the analog inputs."""
        self.data = [self.get_voltage(channel, self.ai_range_label) for channel in self.analog_inputs]

    def call(self) -> list[float]:
        """Return the measured voltages."""
        return self.data

    # --- helpers ------------------------------------------------------------

    @staticmethod
    def _parse_channels(channels: str) -> list[int]:
        """Return the analog input channels of a comma-separated string such as '0, 1'."""
        return [int(s.strip()) for s in str(channels).split(",")]

    @staticmethod
    def _create_device_list() -> list[str]:
        """Return a list of the available DAQ devices, each as '<descriptor>_<unique id>'."""
        device_list = []
        inventory = ul.get_daq_device_inventory(InterfaceType.ANY)
        for device in inventory:
            device_list.append(str(device) + "_" + device.unique_id)

        return device_list

    @staticmethod
    def _check_mcculw() -> None:
        """Raise an ImportError if the mcculw library or the MCC Universal Library is missing."""
        if mcculw_library_missing:
            msg = (
                "MCC DAQ software missing. Install the Universal Library (UL) of the MCC DAQ Software package from "
                "https://digilent.com/reference/software/universal-library/windows/start"
            )
            raise ImportError(msg)

    def _read_ai_info(self) -> Any:  # noqa: ANN401
        """Return the analog input properties (resolution, supported ranges) of the DAQ device."""
        daq_dev_info = DaqDeviceInfo(self.board_num)
        if not daq_dev_info.supports_analog_input:
            msg = "The DAQ device does not support analog inputs."
            raise ValueError(msg)
        # The number of analog inputs can be retrieved from .num_chans of the returned info
        return daq_dev_info.get_ai_info()

    # --- communication commands ---------------------------------------------

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the board name of the DAQ device."""
        return ul.get_board_name(self.board_num)

    @command
    def flash_led(self) -> None:
        """Flash the LED of the DAQ device."""
        ul.flash_led(self.board_num)

    @command
    def set_analog_input_mode(self, analog_input_mode: Literal["SINGLE_ENDED", "DIFFERENTIAL"]) -> None:
        """Set the analog inputs to single-ended or differential measurement."""
        ul.a_input_mode(self.board_num, AnalogInputMode[analog_input_mode])

    @command(returns=("voltage",))
    def get_voltage(self, channel: Channel, voltage_range: Literal["10 V", "5 V", "2 V", "1 V"]) -> Volts:
        """Measure the voltage of an analog input channel in the given bipolar range."""
        if self.daq_info is None:
            self.daq_info = self._read_ai_info()
        ai_range = ULRange[AI_RANGES[voltage_range]]

        if self.daq_info.resolution <= RESOLUTION_LIMIT:
            raw_value = ul.a_in(self.board_num, channel, ai_range)
            return ul.to_eng_units(self.board_num, ai_range, raw_value)

        raw_value = ul.a_in_32(self.board_num, channel, ai_range)
        return ul.to_eng_units_32(self.board_num, ai_range, raw_value)
