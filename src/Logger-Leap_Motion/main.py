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

# The files LeapC.dll and LeapCSharp.NET4.5.dll are not covered by the above license

# SweepMe! driver
# * Module: Logger
# * Instrument: Leap Motion

"""SweepMe! driver for the Leap Motion hand tracking sensor."""

from __future__ import annotations

import ctypes
import ctypes.util
from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Millimeters = Annotated[float, Unit("mm")]

# the .NET assembly LeapCSharp.NET4.5.dll, which calls the native LeapC.dll
LEAP_ASSEMBLY = "LeapCSharp.NET4.5"

LIBRARY_MISSING_MESSAGE = (
    "The libraries LeapCSharp.NET4.5.dll and LeapC.dll cannot be loaded. Put both files into the public SweepMe! "
    "folder 'ExternalLibraries' or into the 'libs' folder of this driver. Both files are part of the Leap Motion SDK, "
    "e.g. 'Leap Motion Orion 3.2.1'; SweepMe! 1.6.1 and newer need the 64-bit LeapC.dll."
)

HAND_VARIABLES = ["x", "y", "z", "grab strength"]
HAND_UNITS = ["mm", "mm", "mm", ""]


class Device(EmptyDevice):
    """Driver that returns the palm position and grab strength of the hands seen by a Leap Motion sensor."""

    def __init__(self) -> None:
        """Define the returned variables for the default selection of both hands."""
        super().__init__()

        self.shortname = "LeapMotion"

        self.variables = [f"{hand} hand {variable}" for hand in ("Right", "Left") for variable in HAND_VARIABLES]
        self.units = HAND_UNITS * 2
        self.plottype = [True] * 8
        self.savetype = [True] * 8

        self.right_hand: bool = True
        self.left_hand: bool = True

        self.controller: Any = None  # Leap.Controller, created in connect()
        self.hands: tuple[float, ...] = (float("nan"),) * 8
        self.results: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Right hand": True,
            "Left hand": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selected hands and define the returned variables accordingly."""
        self.right_hand = bool(parameters.get("Right hand", True))
        self.left_hand = bool(parameters.get("Left hand", True))

        self.variables = []
        self.units = []
        for hand, selected in (("Right", self.right_hand), ("Left", self.left_hand)):
            if selected:
                self.variables.extend(f"{hand} hand {variable}" for variable in HAND_VARIABLES)
                self.units.extend(HAND_UNITS)
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def find_ports(self) -> list[str]:
        """Return the active Leap Motion sensor, or an empty list if none is connected."""
        self.controller = self._load_library()()

        if self.is_sensor_connected():
            return [self.get_identification()]

        debug("Leap Motion: no sensor found.")
        return []

    def connect(self) -> None:
        """Load the Leap Motion libraries and create the controller that connects to the Leap service."""
        self.controller = self._load_library()()

    def request_result(self) -> None:
        """Read the palm positions and grab strengths from the latest tracking frame."""
        self.hands = self.get_hands()

    def process_data(self) -> None:
        """Select the values of the hands chosen in the GUI."""
        self.results = []
        if self.right_hand:
            self.results.extend(self.hands[:4])
        if self.left_hand:
            self.results.extend(self.hands[4:])

    def call(self) -> list[float]:
        """Return the values of the selected hands."""
        return self.results

    # --- communication commands ---------------------------------------------

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the description of the active sensor as reported by the Leap service."""
        return str(self._get_controller().Devices.ActiveDevice)

    @command(returns=("sensor_connected",), reads="state")
    def is_sensor_connected(self) -> bool:
        """Return whether the Leap service is connected and reports at least one sensor."""
        controller = self._get_controller()
        return bool(controller.IsConnected and not controller.Devices.IsEmpty)

    @command(
        returns=(
            "right_hand_x",
            "right_hand_y",
            "right_hand_z",
            "right_hand_grab_strength",
            "left_hand_x",
            "left_hand_y",
            "left_hand_z",
            "left_hand_grab_strength",
        ),
    )
    def get_hands(
        self,
    ) -> tuple[Millimeters, Millimeters, Millimeters, float, Millimeters, Millimeters, Millimeters, float]:
        """Return palm position and grab strength (0 to 1) of the right and left hand; NaN for a hand not seen."""
        frame = self._get_controller().Frame()  # the latest tracking frame

        right = None
        left = None
        for hand in list(frame.Hands):
            if hand.IsRight:
                right = hand
            if hand.IsLeft:
                left = hand

        values: list[float] = []
        for hand in (right, left):
            if hand is None:
                values.extend([float("nan")] * 4)
            else:
                vector = hand.PalmPosition
                values.extend([float(vector.x), float(vector.y), float(vector.z), float(hand.GrabStrength)])

        return (values[0], values[1], values[2], values[3], values[4], values[5], values[6], values[7])

    # --- helpers --------------------------------------------------------------

    def _get_controller(self) -> Any:  # noqa: ANN401 - a .NET object of the Leap library
        """Return the controller, raising if connect() has not created it yet."""
        if self.controller is None:
            msg = "Leap Motion: not connected. Call connect() first."
            raise ConnectionError(msg)
        return self.controller

    @staticmethod
    def _load_library() -> Any:  # noqa: ANN401 - the .NET class Leap.Controller
        """Load the Leap Motion .NET assembly and return its Controller class."""
        # The assembly calls the native LeapC.dll only when a Controller is created. If LeapC.dll is missing or has
        # the wrong bitness, that fails, and the finalizer of the half-created connection fails again and ends the
        # whole process. So LeapC.dll is loaded here first, to raise a clear error instead.
        leapc_path = ctypes.util.find_library("LeapC")
        if leapc_path is None:
            raise ImportError(LIBRARY_MISSING_MESSAGE)
        try:
            ctypes.CDLL(leapc_path)
        except OSError as e:
            msg = f"{leapc_path} cannot be loaded ({e}). SweepMe! 1.6.1 and newer need the 64-bit LeapC.dll of the SDK."
            raise ImportError(msg) from e

        try:
            import clr  # noqa: PLC0415 - pythonnet is loaded only when the sensor is used

            clr.AddReference(LEAP_ASSEMBLY)
            from Leap import Controller  # noqa: PLC0415 - provided by the assembly loaded above
        except Exception as e:
            raise ImportError(LIBRARY_MISSING_MESSAGE) from e

        return Controller
