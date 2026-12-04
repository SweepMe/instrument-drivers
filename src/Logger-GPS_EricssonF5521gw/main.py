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
# * Module: Logger
# * Instrument: Ericsson F5521gw

"""SweepMe! driver for the GPS receiver of the Ericsson F5521gw mobile broadband module."""

from __future__ import annotations

from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

# Number of NMEA lines that are read at most to find a $GPGGA sentence with a valid position
MAX_LINES = 51

# Number of characters of the minutes in the latitude and longitude fields, e.g. '07.038000' of '4807.038000'
MINUTES_LENGTH = 9

NO_POSITION = (float("nan"), float("nan"), float("nan"), float("nan"), float("nan"))


def parse_gpgga(sentence: str) -> tuple[float, float, float, int, float]:
    """Return latitude and longitude in degrees, altitude in m, satellites and horizontal dilution of a $GPGGA line.

    The hemisphere letters (N/S, E/W) are not evaluated, so latitude and longitude are always positive.
    """
    data = sentence.split(",")
    latitude = data[2]
    longitude = data[4]
    satellites = data[7]
    horizontal_dilution = data[8]
    altitude = data[9]
    return (
        float(latitude[:-MINUTES_LENGTH]) + float(latitude[-MINUTES_LENGTH:]) / 60.0,
        float(longitude[:-MINUTES_LENGTH]) + float(longitude[-MINUTES_LENGTH:]) / 60.0,
        float(altitude),
        int(satellites),
        float(horizontal_dilution),
    )


class Device(EmptyDevice):
    """Driver for the GPS receiver of the Ericsson F5521gw mobile broadband module."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "GPS"

        self.variables = ["Latitude", "Longitude", "Altitude", "Satellites", "Horz Dilution"]
        self.units = ["deg", "deg", "m", "", ""]
        self.plottype = [True, True, True, True, True]
        self.savetype = [True, True, True, True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 9600,
            "timeout": 1.0,
            # A read timeout returns an empty line instead of raising, so that the search for $GPGGA goes on
            "Exception": False,
        }

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.position: tuple[float, float, float, int, float] | tuple[float, ...] = NO_POSITION

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values; the driver has none."""
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters

    def initialize(self) -> None:
        """Switch the GPS receiver on and start its NMEA output."""
        self.start_nmea_output()

    def read_result(self) -> None:
        """Read the position from the NMEA output."""
        self.position = self.get_position()

    def call(self) -> list[float]:
        """Return latitude, longitude, altitude, number of satellites and horizontal dilution."""
        return list(self.position)

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def start_nmea_output(self) -> None:
        """Switch the GPS receiver on (AT*E2GPSCTL) and start the NMEA output on the port (AT*E2GPSNPD)."""
        # The strings are sent as the driver always did, including the "Init1 = " prefix and "cat"
        self.port.write("Init1 = AT*E2GPSCTL=1,3,1")
        self.port.write("AT*E2GPSNPD")
        self.port.write("cat")

    @command(returns=("latitude", "longitude", "altitude", "satellites", "horizontal_dilution"))
    def get_position(self) -> tuple[float, float, float, int, float] | tuple[float, ...]:
        """Return the position of the next valid $GPGGA sentence, or NaN if none comes within 51 lines."""
        for _ in range(MAX_LINES):
            answer = self.port.read()
            if answer.startswith("$GPGGA"):
                try:
                    return parse_gpgga(answer)
                except (ValueError, IndexError):
                    # No position fix yet: the fields are empty
                    continue
        return NO_POSITION
