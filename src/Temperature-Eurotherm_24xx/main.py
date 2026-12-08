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
# * Instrument: Eurotherm 24xxe

from __future__ import annotations

import os

from pysweepme import debug, load_source

EurothermBaseClass24xxe = load_source(
    "Eurotherm24xxeBaseClass", os.path.dirname(os.path.abspath(__file__)) + os.sep + "EurothermBaseClass.py"
)


class Device(EurothermBaseClass24xxe.Eurotherm):
    """Driver for the Eurotherm 24xxe temperature controllers, with Modbus or EI-Bisync."""

    def __init__(self) -> None:
        """Set the model-specific properties of the base class."""
        super().__init__()

        self.shortname = "24xxe"

        # Eurotherm manual:
        # 1 Start /7 Data / Even parity / 1.5 Stop Bits
        # 1 Start /8 Data / No Parity / 1 Stop Bit

        # Registers: can be used to update the registers of the base class if needed
        individual_registers: dict = {}
        self.registers.update(individual_registers)

    def _get_rampunit_conversion_to_s(self) -> float:
        """Return the factor from the ramp rate unit of the instrument to seconds."""
        rampunit_int = self.get_rampunit()
        debug(f"Eurotherm 24xx rampunit response: {rampunit_int}")

        if rampunit_int == 0:
            return 1.0
        if rampunit_int == 1:
            return 60.0
        if rampunit_int == 2:  # noqa: PLR2004 - ramp unit code of hours
            return 3600.0

        msg = f"Unable to determine the ramp rate unit, the instrument returned {rampunit_int}."
        raise ValueError(msg)
