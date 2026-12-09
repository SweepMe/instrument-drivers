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

# The MIT license does not apply to the file he2325u.dll
# File he2325u.dll from H. Haftmann (https://www-user.tu-chemnitz.de/~heha/basteln/PC/hid-ser.de.htm)

# SweepMe! driver
# * Module: Logger
# * Instrument: UNI-T UT61E (USB)

"""SweepMe! driver for the UNI-T UT61E digital multimeter with its USB (HID) cable."""

from __future__ import annotations

import ctypes
from pathlib import Path
from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

# Switch position (low four bits of byte 6) -> unit and the factor of each range code (low four bits of byte 0).
# Switch positions without factors are not supported by the driver.
READOUTS: dict[int, dict[str, Any]] = {
    0: {"unit": "A", "factors": {0: 1e-3}},
    1: {"unit": "Diode", "factors": {}},
    2: {"unit": "Hz,%", "factors": {0: 1e-2, 1: 1e-1, 3: 1e0, 4: 1e2, 5: 1e3, 6: 1e4}},
    3: {"unit": "Ohm", "factors": {0: 1e-2, 1: 1e-1, 2: 1e0, 3: 1e1, 4: 1e2, 5: 1e3, 6: 1e4}},
    4: {"unit": "°C", "factors": {}},
    5: {"unit": "Beep", "factors": {}},
    6: {"unit": "F", "factors": {0: 1e-12, 1: 1e-11, 2: 1e-10, 3: 1e-9, 4: 1e-8, 5: 1e-7, 6: 1e-6, 7: 1e-5}},
    9: {"unit": "A", "factors": {}},
    11: {"unit": "V", "factors": {0: 1e-4, 1: 1e-3, 2: 1e-2, 3: 1e-1, 4: 1e-5}},
    13: {"unit": "A", "factors": {0: 1e-8, 1: 1e-7}},
    14: {"unit": "ADP", "factors": {}},
    15: {"unit": "mA", "factors": {0: 1e-6, 1: 1e-5}},
}

PACKET_LENGTH = 14
"""Bytes of one data packet of the multimeter, including CR and LF."""

MIN_PACKET_LENGTH = 11
"""Bytes of a packet up to the coupling byte, the last one evaluated."""

BAUD_RATE = 19200


def low_nibble(byte: int) -> int:
    """Return the low four bits of a byte."""
    return byte & 0x0F


def parse_value(packet: bytes) -> int:
    """Return the displayed digits of bytes 1 to 5 as an integer, without the range factor."""
    return int("".join(str(low_nibble(byte)) for byte in packet[1:6]))


def parse_unit(packet: bytes) -> tuple[str, float]:
    """Return the unit of the switch position and the factor of the range."""
    switch_position = low_nibble(packet[6])
    range_code = low_nibble(packet[0])
    readout = READOUTS.get(switch_position)
    if readout is None or range_code not in readout["factors"]:
        unit = readout["unit"] if readout else "unknown"
        msg = f"Switch position {switch_position} ({unit}) with range code {range_code} is not supported."
        raise ValueError(msg)
    return readout["unit"], readout["factors"][range_code]


def parse_coupling(packet: bytes) -> str:
    """Return 'AC' or 'DC' from the flags of byte 10, or '-' if neither is set."""
    if packet[10] & 0b0100:
        return "AC"
    if packet[10] & 0b1000:
        return "DC"
    return "-"


def display_text(value: float, unit: str) -> str:
    """Return the value with an SI prefix and the unit, e.g. '1.2340 mV'."""
    if value < 1e-9:  # noqa: PLR2004 - SI prefix limits
        return f"{value / 1e-12:1.4f} p{unit}"
    if value < 1e-6:  # noqa: PLR2004
        return f"{value / 1e-9:1.4f} n{unit}"
    if value < 1e-3:  # noqa: PLR2004
        return f"{value / 1e-6:1.4f} µ{unit}"
    if value < 1.0:
        return f"{value / 1e-3:1.4f} m{unit}"
    return f"{value:1.4f} {unit}"


class Device(EmptyDevice):
    """Driver for the UNI-T UT61E digital multimeter with its USB (HID) cable."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "UT61E"

        self.variables = ["Value", "Unit", "Display text", "Coupling"]
        self.units = ["", "", "", ""]
        self.plottype = [True, False, False, False]
        self.savetype = [True, True, True, True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.lib: Any = None
        self.handle: Any = None
        self.result: tuple[float, str, str, str] = (float("nan"), "", "", "")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values; the driver has none."""
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters

    def connect(self) -> None:
        """Load he2325u.dll from the libs folder and open the first USB cable it finds."""
        if ctypes.sizeof(ctypes.c_void_p) != 4:  # noqa: PLR2004 - pointer size of a 32-bit process
            msg = (
                "The UT61E driver needs the 32-bit SweepMe! 1.5: its he2325u.dll is a 32-bit library, which a "
                "64-bit SweepMe! cannot load."
            )
            raise RuntimeError(msg)
        self.lib = ctypes.windll.LoadLibrary(str(Path(__file__).resolve().parent / "libs" / "he2325u.dll"))
        self.list_devices()
        self.open_device()

    def disconnect(self) -> None:
        """Close the handle of the cable, so that it can be opened again by the next connect."""
        if self.handle is not None:
            self.close_device()

    def measure(self) -> None:
        """Read and evaluate a data packet."""
        self.result = self.get_measurement()

    def call(self) -> list[Any]:
        """Return value, unit, display text and coupling."""
        return list(self.result)

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("devices",), reads="state")
    def list_devices(self) -> bytes:
        """Return the list of USB cables found by he2325u.dll (HeEnum)."""
        devices = ctypes.create_string_buffer(256)
        self.lib.HeEnum(devices)
        return devices.value

    @command
    def open_device(self) -> None:
        """Open the first cable with 19200 baud (HeOpen)."""
        self.handle = self.lib.HeOpen(0, BAUD_RATE, 0)

    @command
    def close_device(self) -> None:
        """Close the handle of the cable (CloseHandle)."""
        ctypes.windll.kernel32.CloseHandle(self.handle)
        self.handle = None

    @command(returns=("packet",))
    def read_packet(self) -> bytes:
        """Return the next data packet of the multimeter (HeRead, 50 ms interval and 1 s total timeout)."""
        buffer = ctypes.create_string_buffer(PACKET_LENGTH)
        self.lib.HeRead(self.handle, buffer, ctypes.c_int(PACKET_LENGTH), ctypes.c_uint(50), ctypes.c_uint(1000), 0)
        return buffer.value

    @command(returns=("value", "unit", "display_text", "coupling"), composite=True)
    def get_measurement(self) -> tuple[float, str, str, str]:
        """Return the value in its unit, the unit, the display text and the coupling of the next data packet."""
        packet = self.read_packet()
        if len(packet) < MIN_PACKET_LENGTH:
            msg = f"No complete data packet from the UT61E: {packet!r}. Is the multimeter on and sending (RS232)?"
            raise ValueError(msg)
        unit, factor = parse_unit(packet)
        value = parse_value(packet) * factor
        return value, unit, display_text(value, unit), parse_coupling(packet)
