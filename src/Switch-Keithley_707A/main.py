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
# * Module: Switch
# * Instrument: Keithley 707A

"""SweepMe! driver for the Keithley 707A switching matrix."""

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Row = Annotated[str, Selector()]
Column = Annotated[int, Selector()]
Milliseconds = Annotated[int, Unit("ms")]

MAX_CROSSPOINTS = 25
"""The 707A takes at most 25 crosspoints in one close command."""


class Device(EmptyDevice):
    """Driver for the Keithley 707A switching matrix."""

    def __init__(self) -> None:
        """Set up device parameters."""
        super().__init__()

        self.shortname = "Keithley 707A"

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "timeout": 5,
            "EOL": "\r",
        }

        self.variables = ["Channels"]
        self.units = ["#"]
        self.plottype = [False]
        self.savetype = [True]

        #     Measurement parameters
        self.sweepmode: str = "Channels"

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": ["Channels"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.sweepmode = parameters.get("SweepMode", "Channels")

    def initialize(self) -> None:
        """Set Trigger on X."""
        self.set_trigger_on_x()

    def configure(self) -> None:
        """Clear all crosspoints."""
        self.open_all_crosspoints()

    def unconfigure(self) -> None:
        """Open all channels."""
        self.open_all_crosspoints()

    def apply(self) -> None:
        """Open/Close the given cross points.

        Currently, all crosspoints are opened before setting the new value. Another mode could be implemented where the
        crosspoints are not reset but rather building on the previous setup.
        """
        self.open_all_crosspoints()

        crosspoint_string = str(self.value).replace(";", ",")
        self.close_crosspoints_by_string(crosspoint_string)

    def call(self) -> str:
        """Return the applied crosspoints; the state could be read with the U2,0X command."""
        return str(self.value)

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def set_trigger_on_x(self) -> None:
        """Set the trigger to 'on X', so that every command is executed when its X arrives (T4X)."""
        self.port.write("T4X")

    @command
    def open_all_crosspoints(self) -> None:
        """Open all crosspoint relays."""
        self.port.write("P0X")

    @command
    def close_crosspoints_by_string(self, crosspoints: str) -> None:
        """Close the crosspoints of a comma-separated string like A8,C7,C12, in bundles of 25."""
        # The device can only handle 25 crosspoints at once
        if len(crosspoints.split(",")) > MAX_CROSSPOINTS:
            crosspoint_list = crosspoints.split(",")

            for i in range(0, len(crosspoint_list), MAX_CROSSPOINTS):
                bundled_crosspoints = ",".join(crosspoint_list[i : i + MAX_CROSSPOINTS])
                self.port.write(f"C{bundled_crosspoints}X")

        else:
            self.port.write(f"C{crosspoints}X")

    @command
    def open_crosspoint(self, row: Row, column: Column) -> None:
        """Open a crosspoint at a given row and column."""
        self.port.write(f"N{row}{column}X")

    @command
    def close_crosspoint(self, row: Row, column: Column) -> None:
        """Close a crosspoint at a given row and column."""
        self.port.write(f"C{row}{column}X")

    @command
    def set_settling_time(self, settling_time: Milliseconds) -> None:
        """Set the settling time of the relays in ms."""
        self.port.write(f"S{int(settling_time)}X")

    @command(returns=("matrix_state",), reads="state")
    def get_current_state(self) -> str:
        """Return the state of the matrix as the instrument sends it (U2,0X).

        The data format must be set first with the G command; the answer can be very large and is not transformed.
        """
        return self.port.query("U2,0X")
