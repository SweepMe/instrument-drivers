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
# * Module: Temperature
# * Instrument: Eurotherm 350x

from __future__ import annotations

import os

from pysweepme import load_source

EurothermBaseClass35xx = load_source(
    "Eurotherm35xxBaseClass", os.path.dirname(os.path.abspath(__file__)) + os.sep + "EurothermBaseClass.py"
)


class Device(EurothermBaseClass35xx.Eurotherm):
    """Driver for the Eurotherm 350x temperature controllers, with Modbus or EI-Bisync."""

    def __init__(self) -> None:
        """Set the model-specific properties of the base class."""
        super().__init__()

        self.shortname = "35xx"

        # Eurotherm manual:
        # 1 Start /7 Data / Even parity / 1.5 Stop Bits
        # 1 Start /8 Data / No Parity / 1 Stop Bit

        # Modbus default: 1 Start / 8 Data / No Parity / 1 Stop Bit / 19200
        self.default_port_properties_Modbus = {
            "timeout": 1,
            "baudrate": 19200,  # Default is 19200
            "parity": "N",  # None,Even,Odd -> Default is None
            "bytesize": 8,
            "stopbits": 1,
        }

        self.channels_available = ["1", "2"]

        # Modbus only; the registers 21204 and 21130 were tried as alternatives
        self.registers["Resolution"] = (21258, 0, "h6")

    def _get_decimal_positions(self) -> int:
        """Return the number of decimal positions: for the 350x, the PV resolution is the number of digits."""
        return self.get_resolution()

    def _get_digits(self, key: str) -> int:
        """Return the number of decimal places of a register."""
        if key.startswith("SetPointRampRate"):
            # The setpoint ramp rate has always one digit more than the process value
            return self._digits + 1

        return self._digits
