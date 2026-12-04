# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2024-2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: Logger
# * Instrument: PCsensor HidTEMPer

"""SweepMe! driver for the PCsensor HidTEMPer USB thermometers."""

from __future__ import annotations

import ctypes
import os
from typing import Annotated, Any

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Celsius = Annotated[float, Unit("°C")]
DeviceIndex = Annotated[int, Range(0, None)]

DLL_NAME = "HidFTDll.dll"

# EMyReadTemp answers these values instead of a temperature when the sensor cannot be read
INVALID_TEMPERATURES = (888.0, 999.0)


class Device(EmptyDevice):
    """Driver that reads the temperature of a PCsensor HidTEMPer USB thermometer via the vendor DLL HidFTDll.dll."""

    def __init__(self) -> None:
        """Define the returned variables."""
        super().__init__()

        self.shortname = "TEMPer"

        self.variables = ["Temperature"]
        self.units = ["°C"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_string: str = ""
        self.device_index: int = 0
        self.lib: Any = None  # ctypes.CDLL of HidFTDll.dll, loaded in connect() or find_ports()

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields: the driver has none besides the Port (the device index)."""
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selected port, which is the index of the device."""
        self.port_string = parameters.get("Port", "")

    def find_ports(self) -> list[str]:
        """Return the indices of the connected devices."""
        self.lib = self._load_library()
        return [str(i) for i in range(self.detect_devices())]

    def connect(self) -> None:
        """Load HidFTDll.dll and detect the devices, which the DLL needs before any other call."""
        self.lib = self._load_library()
        self.detect_devices()

    def initialize(self) -> None:
        """Select the device given by the port and initialize it."""
        try:
            self.device_index = int(self.port_string)
        except ValueError:
            msg = f"The Port must be the index of a device (0, 1, ...), not '{self.port_string}'. Use 'Find ports'."
            raise ValueError(msg) from None

        self.set_current_device(self.device_index)
        self.initialize_configuration()

    def deinitialize(self) -> None:
        """Close the device."""
        if self.lib is not None:
            self.close_device()

    def call(self) -> float:
        """Return the temperature."""
        return self.get_temperature()

    # --- communication commands ---------------------------------------------

    @command(returns=("device_count",), reads="state")
    def detect_devices(self) -> int:
        """Detect the connected devices and return their number; needed before any other call."""
        return int(self._get_lib().EMyDetectDevice(ctypes.c_int(0)))

    @command
    def set_current_device(self, device_index: DeviceIndex) -> None:
        """Select the device that the following commands address, by its index (0, 1, ...)."""
        self._get_lib().EMySetCurrentDev(ctypes.c_int(device_index))

    @command
    def initialize_configuration(self) -> None:
        """Initialize the configuration of the selected device."""
        self._get_lib().EMyInitConfig(ctypes.c_bool(True))

    @command
    def close_device(self) -> None:
        """Close the selected device."""
        self._get_lib().EMyCloseDevice()

    @command(returns=("temperature",))
    def get_temperature(self) -> Celsius:
        """Measure the temperature of the selected device."""
        temperature = float(self._get_lib().EMyReadTemp(ctypes.c_bool(True)))

        if temperature in INVALID_TEMPERATURES:
            msg = f"Incorrect temperature reading ({temperature}), connection to the HidTEMPer lost."
            raise ValueError(msg)

        return temperature

    # --- helpers --------------------------------------------------------------

    def _get_lib(self) -> Any:  # noqa: ANN401 - a ctypes.CDLL
        """Return the loaded DLL, raising if connect() has not loaded it yet."""
        if self.lib is None:
            msg = f"{DLL_NAME} is not loaded. Call connect() first."
            raise ConnectionError(msg)
        return self.lib

    def _load_library(self) -> ctypes.CDLL:
        """Load HidFTDll.dll from the public folder 'External libraries' and set the return types."""
        dll_file_path = os.path.join(str(self.get_folder("EXTLIBS")), DLL_NAME)  # noqa: PTH118
        if not os.path.exists(dll_file_path):  # noqa: PTH110
            msg = (
                f"No {DLL_NAME} found. Put the file into the folder 'External libraries' of the public SweepMe! "
                "folder. It comes with the free software of PCsensor: http://pcsensor.com/software-d6.html"
            )
            raise ImportError(msg)

        lib = ctypes.cdll.LoadLibrary(dll_file_path)
        lib.EMyReadHUM.restype = ctypes.c_double
        lib.EMyReadTemp.restype = ctypes.c_double
        lib.EMyInitConfig.restype = ctypes.c_int
        return lib
