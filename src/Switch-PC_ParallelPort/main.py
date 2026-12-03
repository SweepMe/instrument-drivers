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
# * Instrument: PC ParallelPort

from __future__ import annotations

import ctypes
from pathlib import Path
from typing import Annotated, Any

from pysweepme.commands import Range, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# The 8 data pins D0 to D7 as one byte, pin i set if bit i is set
OutputByte = Annotated[int, Range(0, 255)]

# Address of the data register of the first parallel port (LPT1)
LPT1_DATA_ADDRESS = 0x378

# InpOut DLLs, the 64-bit one first; inpoutx64.dll is not shipped with the driver
INPOUT_DLLS = ("inpoutx64.dll", "inpout32.dll")
LIBS_FOLDER = Path(__file__).resolve().parent / "libs"


class Device(EmptyDevice):
    """Driver that sets the 8 data pins of the parallel port LPT1 of the PC, using the InpOut DLL."""

    def __init__(self) -> None:
        """Define the returned variable; the DLL is loaded in connect()."""
        super().__init__()

        self.shortname = "ParallelPort"

        self.variables = ["Configuration"]
        self.units = [""]
        self.plottype = [False]
        self.savetype = [True]

        self.inpout: Any = None
        self.output_byte: int = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["Configuration"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Nothing to store; the only sweep mode is Configuration."""

    def find_ports(self) -> list[str]:
        """Return the parallel port as the only port."""
        return ["Parallel Port"]

    def connect(self) -> None:
        """Load the InpOut DLL, the 64-bit one if available."""
        errors = []
        for dll_name in INPOUT_DLLS:
            dll_path = LIBS_FOLDER / dll_name
            try:
                self.inpout = ctypes.WinDLL(str(dll_path) if dll_path.exists() else dll_name)
            except OSError as e:
                errors.append(f"{dll_name}: {e}")
                continue
            return
        msg = (
            "The InpOut DLL could not be loaded. SweepMe! 1.6 and newer run 64 bit and need inpoutx64.dll from "
            f"highrez.co.uk in the driver's libs folder. {'; '.join(errors)}"
        )
        raise ConnectionError(msg)

    def initialize(self) -> None:
        """Set all data pins low."""
        self.set_output_byte(0)

    def deinitialize(self) -> None:
        """Set all data pins low."""
        self.set_output_byte(0)

    def apply(self) -> None:
        """Set the data pins to the sweep value, cut to an integer."""
        self.output_byte = int(self.value)
        self.set_output_byte(self.output_byte)

    def call(self) -> list[int]:
        """Return the byte that was set."""
        return [self.output_byte]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def set_output_byte(self, output_byte: OutputByte) -> None:
        """Set the data pins D0 to D7 of LPT1; pin i is high if bit i of the byte is set."""
        self.inpout.Out32(LPT1_DATA_ADDRESS, output_byte)
