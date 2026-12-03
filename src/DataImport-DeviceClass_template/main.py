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
# * Module: DataImport
# * Instrument: Template

from __future__ import annotations

from pathlib import Path

from pysweepme import debug
from pysweepme.EmptyDeviceClass import EmptyDevice


class Device(EmptyDevice):
    """Template of a DataImport driver: the sweep value is the path of a file to load."""

    def __init__(self) -> None:
        """Define the returned variables."""
        super().__init__()

        self.shortname = "<name of the import filter>"  # short name will be shown in the sequencer
        self.variables = ["Variable1", "Variable2"]  # define as many variables as you want
        self.units = ["Unit1", "Unit2"]  # make sure that units and variables have the same length
        self.plottype = [True, True]  # True to plot data, corresponding to self.variables
        self.savetype = [True, True]  # True to save data, corresponding to self.variables

        self.var1: list[float] = []
        self.var2: list[float] = []

    def apply(self) -> None:
        """Load the file whose path is the new sweep value 'self.value'."""
        filepath_to_load = str(self.value)
        debug(f"DataImport template: loading {filepath_to_load}")

        with Path(filepath_to_load).open(encoding="utf-8") as datafile:
            for line in datafile:
                debug(line.strip())
                # add your commands to parse the lines of your files

        # and then define your values here
        self.var1 = [1, 2]
        self.var2 = [3, 4]

    def call(self) -> list[list[float]]:
        """Return the data according to the defined variables and units."""
        return [self.var1, self.var2]
