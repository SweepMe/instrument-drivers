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
#
# SweepMe! driver
# * Module: Logger
# * Instrument: Minolta CS-100A

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

CandelasPerSquareMeter = Annotated[float, Unit("cd/m^2")]

# How often a measurement is requested until the meter answers with all four fields
MEASUREMENT_ATTEMPTS = 5

# Fields of a complete answer: status, luminance, CIE x, CIE y
ANSWER_FIELDS = 4


class Device(EmptyDevice):
    """Driver that reads luminance and chromaticity from a Minolta CS-100A chroma meter."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "CS100A"

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 3,
            "delay": 0.01,
            "baudrate": 4800,
            "bytesize": 7,
            "stopbits": 2,
            "parity": "E",
            "EOL": "\r\n",
            "rts": True,
            "dtr": True,
        }

        self.variables = ["Luminance", "CIEx", "CIEy"]
        self.units = ["cd/m^2", "", ""]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        self.results: tuple[float, float, float] = (float("nan"), float("nan"), float("nan"))

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields; the driver has none besides the port."""
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Nothing to store; the driver has no GUI fields besides the port."""

    def measure(self) -> None:
        """Measure luminance and chromaticity."""
        self.results = self.get_luminance_and_chromaticity()

    def call(self) -> list[float]:
        """Return luminance, CIE x and CIE y."""
        return list(self.results)

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("luminance", "cie_x", "cie_y"), reads="measurement")
    def get_luminance_and_chromaticity(self) -> tuple[CandelasPerSquareMeter, float, float]:
        """Measure and return the luminance in cd/m^2 and the CIE 1931 chromaticity coordinates x and y.

        A measurement takes 1 to 2 s. It is requested up to 5 times until the answer is complete, else NaN is returned.
        """
        fields = ["nan", "nan", "nan", "nan"]
        for _attempt in range(MEASUREMENT_ATTEMPTS):
            self.port.clear()
            self.port.write("MES")
            answer = self.port.read().replace(" ", "").split(",")
            if len(answer) == ANSWER_FIELDS:
                fields = answer
                break

        return float(fields[1]), float(fields[2]), float(fields[3])
