# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.

# MIT License

# Copyright (c) 2021-2026 SweepMe! GmbH (sweep-me.net)

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# Contribution: We like to thank Heliatek GmbH/Dr. Ivan Ramirez for providing the initial version of this driver.

# SweepMe! driver
# * Module: Switch
# * Instrument: Picard Industries USB-Filterwheel

from __future__ import annotations

import ctypes
import pathlib
import struct
import time
from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

POSITIONS = [1, 2, 3, 4, 5, 6]
SWEEP_MODES = ["Position", "None"]
ERRORS = {
    0: "no error",
    1: "PI device not found",
    2: "PI object not found",
    3: "PI cannot create object",
    4: "PI invalid dev handle",
    5: "Read Timeout",
    6: "read thread abandoned",
    7: "PI read failed",
    8: "PI invalid parameter",
    9: "PI write fail",
}
MS_PER_S = 1000


class Device(EmptyDevice):
    """Driver for the USB controlled filter wheel of Picard Industries, using the PiUsb DLL."""

    def __init__(self) -> None:
        """Define the variables."""
        super().__init__()

        self.shortname = "USB Filterwheel"

        self.variables = ["Position"]
        self.units = ["#"]
        self.plottype = [True]
        self.savetype = [False]

        # hardware and backend
        self.usb_fw_ptr: int | None = None  # a pointer to the device
        self.positions = POSITIONS
        self.errors = ERRORS
        self.dll: Any = None

        self.sweepmode: str = "Position"
        self.SN: Any = "SNXXX"  # the serial number given in the field 'Port'
        self.pos_string: str = "1"
        self.s_delay_string: str = "1600"
        self.home: str = "None"
        self.pos: int = 1
        self.s_delay: int = 1600
        self.curr_filter: int = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Settle delay in ms": 1600,
            "Port": "SNXXX",
            "Filter position": 1,
            "Home position": ["None"] + [str(x) for x in POSITIONS],
            "SweepMode": SWEEP_MODES,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode, serial number, filter position, settle delay and home position."""
        self.sweepmode = str(parameters.get("SweepMode", "Position"))
        self.SN = str(parameters.get("Port", "SNXXX"))  # not actually a port, but the serial number
        self.pos_string = str(parameters.get("Filter position", 1))
        self.s_delay_string = str(parameters.get("Settle delay in ms", 1600))
        self.home = str(parameters.get("Home position", "None"))

    def connect(self) -> None:
        """Load the DLL and connect to the filter wheel with the serial number."""
        libs = pathlib.Path(__file__).resolve().parent / "libs"
        python_bits = struct.calcsize("P") * 8
        self.dll = ctypes.WinDLL(str(libs / ("PiUsb64.dll" if python_bits == 64 else "PiUsb32.dll")))  # noqa: PLR2004

        # when a pointer is specified in argtypes, use byref; for c_void_p use c_void_p(handle)
        self.dll.piConnectFilter.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int]
        self.dll.piConnectFilter.restype = ctypes.c_void_p
        self.dll.piSetFilterPosition.argtypes = [ctypes.c_int, ctypes.c_void_p]
        self.dll.piSetFilterPosition.restype = ctypes.c_int
        self.dll.piDisconnectFilter.argtypes = [ctypes.c_void_p]
        self.dll.piGetFilterPosition.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_void_p]
        self.dll.piGetFilterPosition.restype = ctypes.c_int

        try:
            serial_number = int(str(self.SN)[2:])
        except ValueError:
            msg = f"Serial number {self.SN} did not have expected SNxxx (x = digit) format"
            raise ValueError(msg) from None

        err = ctypes.c_int(0)
        self.usb_fw_ptr = self.dll.piConnectFilter(ctypes.byref(err), ctypes.c_int(serial_number))
        if err.value != 0:
            msg = f"ERROR connecting to Picard USB FW: {self.errors.get(err.value, err.value)}"
            raise ConnectionError(msg)

    def disconnect(self) -> None:
        """Disconnect the filter wheel."""
        self.dll.piDisconnectFilter(ctypes.c_void_p(self.usb_fw_ptr))
        self.usb_fw_ptr = None

    def initialize(self) -> None:
        """Check filter position and settle delay."""
        try:
            self.pos = int(float(self.pos_string))
            self.s_delay = int(float(self.s_delay_string))
        except ValueError:
            msg = "Filter position and Settle delay in ms must be numbers."
            raise ValueError(msg) from None

        if self.sweepmode != "Position" and self.pos not in POSITIONS:
            msg = f"Filter position {self.pos} not in 1-6 range"
            raise ValueError(msg)

    def deinitialize(self) -> None:
        """Move to the home position, unless it is 'None'."""
        if self.home != "None":
            self.goto(int(self.home))

    def configure(self) -> None:
        """Move to the filter position of the GUI if there is no sweep."""
        if self.sweepmode != "Position":
            self.goto(self.pos)

    def apply(self) -> None:
        """Move to the sweep value."""
        if self.sweepmode == "Position":
            self.goto(int(self.value))

    def measure(self) -> None:
        """Read the filter position."""
        self.curr_filter = self.get_filter_position()

    def call(self) -> list[int]:
        """Return the filter position."""
        return [self.curr_filter]

    # --- Commands ---

    @command
    def goto(self, filter_position: int) -> None:
        """Move to a filter position and wait the settle delay; the return code of the DLL is not checked."""
        self.dll.piSetFilterPosition(ctypes.c_int(int(filter_position)), ctypes.c_void_p(self.usb_fw_ptr))
        time.sleep(self.s_delay / MS_PER_S)

    @command(returns=("filter_position",), reads="measurement")
    def get_filter_position(self) -> int:
        """Return the filter position."""
        position = ctypes.c_int(0)
        err = self.dll.piGetFilterPosition(ctypes.byref(position), ctypes.c_void_p(self.usb_fw_ptr))
        if err != 0:
            msg = f"ERROR getting Picard USB FW position: {self.errors.get(err, err)}"
            raise RuntimeError(msg)
        return position.value
