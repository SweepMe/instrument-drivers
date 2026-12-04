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
# * Module: Logger
# * Instrument: Voltcraft VC840

"""SweepMe! driver for the Voltcraft VC840 multimeter and other multimeters with the FS9721-LPx protocol."""

from __future__ import annotations

import time
from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# Number of bytes of one display frame. The upper nibble of each byte is its index in the frame, 1 to 14.
FRAME_LENGTH = 14
FIRST_BYTE_INDEX = 1
LAST_BYTE_INDEX = 14

# byte index -> name of the display segment or symbol of bit 0, 1, 2 and 3 of the lower nibble
SEGMENT_NAMES: dict[int, list[str]] = {
    1: ["RS232", "AUTO", "DC", "AC"],
    2: ["A1", "A6", "A5", "Minus"],
    3: ["A2", "A7", "A3", "A4"],
    4: ["B1", "B6", "B5", "P1"],
    5: ["B2", "B7", "B3", "B4"],
    6: ["C1", "C6", "C5", "P2"],
    7: ["C2", "C7", "C3", "C4"],
    8: ["D1", "D6", "D5", "P3"],
    9: ["D2", "D7", "D3", "D4"],
    10: ["Diode", "k", "n", "µ"],
    11: ["Beep", "M", "%", "m"],
    12: ["Hold", "Delta", "Ohm", "F"],
    13: ["Batt.", "Hz", "V", "A"],
    14: ["°C", "", "", ""],
}

# character -> sorted numbers of the lit segments of one 7-segment digit
DIGIT_SEGMENTS: dict[int | str, list[int]] = {
    0: [1, 2, 3, 4, 5, 6],
    1: [2, 3],
    2: [1, 2, 4, 5, 7],
    3: [1, 2, 3, 4, 7],
    4: [2, 3, 6, 7],
    5: [1, 3, 4, 6, 7],
    6: [1, 3, 4, 5, 6, 7],
    7: [1, 2, 3],
    8: [1, 2, 3, 4, 5, 6, 7],
    9: [1, 2, 3, 4, 6, 7],
    "L": [4, 5, 6],
}

# The four digits of the display, from left to right. A digit segment is named by its position and its number (A1).
DIGIT_POSITIONS = ("A", "B", "C", "D")
SEGMENT_NAME_LENGTH = 2

# Unit symbols of the display, the first one shown is returned
UNIT_SYMBOLS = ("Ohm", "F", "Hz", "V", "A", "°C", "%")

# Prefix symbols of the display, the first one shown scales the value
MAGNITUDES: dict[str, float] = {
    "n": 1e-9,
    "µ": 1e-6,
    "m": 1e-3,
    "k": 1e3,
    "M": 1e6,
}

# Decimal point symbol -> divisor of the four digits, the first one shown is used
DECIMAL_POINTS: dict[str, float] = {
    "P1": 1000.0,
    "P2": 100.0,
    "P3": 10.0,
}


class Device(EmptyDevice):
    """Driver that reads the display of a Voltcraft VC840 or another FS9721-LPx multimeter over its serial cable."""

    def __init__(self) -> None:
        """Define the returned variables and the serial port settings."""
        super().__init__()

        self.shortname = "VC840"

        self.variables = ["Value", "Unit"]
        self.units = ["", ""]
        self.plottype = [True, False]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        # DTR on and RTS off power the optical interface of the cable
        self.port_properties = {
            "baudrate": 2400,
            "timeout": 3,
            "dtr": True,
            "rts": False,
            "raw_read": True,
        }

        self.port_string: str = ""
        self.readout_timeout: float = 2.0  # in s, to receive a complete display frame

        self.reading: float = float("nan")
        self.reading_unit: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters: the driver has none besides the Port of the module."""
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selected port."""
        self.port_string = parameters.get("Port", "")

    def measure(self) -> None:
        """Read the display of the multimeter."""
        self.reading, self.reading_unit = self.get_reading()

    def call(self) -> list[float | str]:
        """Return the displayed value and its unit."""
        return [self.reading, self.reading_unit]

    # --- communication commands ---------------------------------------------

    @command(returns=("reading", "unit"))
    def get_reading(self) -> tuple[float, str]:
        """Read the next complete display frame and return the displayed value and its unit.

        The multimeter sends its display continuously, so frames that arrived before the call are skipped. The value
        is NaN with the unit "no value" if no complete frame arrives within the readout timeout, "overload" if the
        display shows an overload, and "error" if the digits cannot be decoded.
        """
        self._skip_old_frames()

        segments: set[str] = set()
        byte_indices: set[int] = set()

        start_time = time.perf_counter()
        while True:
            frame_byte = self.port.read(1)

            if len(frame_byte) > 0:
                byte_index = frame_byte[0] >> 4
                for bit in range(4):
                    if (frame_byte[0] >> bit) & 1 and byte_index in SEGMENT_NAMES:
                        segments.add(SEGMENT_NAMES[byte_index][bit])
                        byte_indices.add(byte_index)

                # with the last byte and the first byte received, a complete frame is assumed
                if byte_index == LAST_BYTE_INDEX and FIRST_BYTE_INDEX in byte_indices:
                    break

            if time.perf_counter() - start_time > self.readout_timeout:
                return float("nan"), "no value"

        return self._decode_display(segments)

    # --- helpers --------------------------------------------------------------

    def _skip_old_frames(self) -> None:
        """Throw away the waiting bytes, each time up to the last byte of a frame, so that a fresh frame is read."""
        while self.port.in_waiting() > FRAME_LENGTH:
            for _ in range(FRAME_LENGTH):
                frame_byte = self.port.read(1)
                if frame_byte[0] >> 4 == LAST_BYTE_INDEX:
                    break

    @staticmethod
    def _decode_digit(segments: set[str], position: str) -> int | str | None:
        """Return the character shown by the 7-segment digit at the position, or None if it is no known character."""
        digit_segment_names = [
            name
            for name in segments
            if len(name) == SEGMENT_NAME_LENGTH and name[0] == position and name not in ("AC", "DC")
        ]
        lit_segments = sorted(int(name[1]) for name in digit_segment_names)
        for character, character_segments in DIGIT_SEGMENTS.items():
            if lit_segments == character_segments:
                return character
        return None

    def _decode_display(self, segments: set[str]) -> tuple[float, str]:
        """Return the value and the unit shown by the lit segments and symbols of a display frame."""
        digits = [self._decode_digit(segments, position) for position in DIGIT_POSITIONS]

        if digits[1] == 0 and digits[2] == "L":
            return float("nan"), "overload"

        numbers = [digit for digit in digits if isinstance(digit, int)]
        if len(numbers) != len(digits):
            debug(f"Voltcraft VC840: the display digits {digits} cannot be read as a number.")
            return float("nan"), "error"

        value = numbers[0] * 1000.0 + numbers[1] * 100.0 + numbers[2] * 10.0 + numbers[3] * 1.0

        for decimal_point, divisor in DECIMAL_POINTS.items():
            if decimal_point in segments:
                value /= divisor
                break

        for prefix, magnitude in MAGNITUDES.items():
            if prefix in segments:
                value *= magnitude
                break

        if "Minus" in segments:
            value *= -1.0

        unit = ""
        for symbol in UNIT_SYMBOLS:
            if symbol in segments:
                unit = symbol
                break

        return value, unit
