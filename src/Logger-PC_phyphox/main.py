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
# * Instrument: phyphox

from __future__ import annotations

from typing import Any

import requests
from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

# Measurement -> (buffer name in phyphox, variable, unit) per returned value. Names and units are kept as in earlier
# versions, also where they are wrong (see Known limitations in the description).
# The buffer names are in the experiments at https://github.com/Staacks/phyphox-experiments
MEASUREMENTS: dict[str, list[tuple[str, str, str]]] = {
    "Acceleration": [
        ("acc_time", "Time", "s"),
        ("accX", "Acceleration x", "m/s^2"),
        ("accY", "Acceleration y", "m/s^2"),
        ("accZ", "Acceleration z", "m/s^2"),
        ("acc", "Acceleration abs.", "m/s^2"),
    ],
    "Magnetic field": [
        ("mag_time", "Time", "s"),
        ("magX", "Magnetic field x", "µT"),
        ("magY", "Magnetic field x", "µT"),
        ("magZ", "Magnetic field x", "µT"),
        ("mag", "Magnetic field abs.", "µT"),
    ],
    "Gyroscope": [
        ("gyr_time", "Time", "s"),
        ("gyrX", "Gyroscope x", "rad/s"),
        ("gyrY", "Gyroscope y", "rad/s"),
        ("gyrZ", "Gyroscope z", "rad/s"),
        ("gyr", "Gyroscope abs.", "rad/s"),
    ],
    "GPS": [
        ("t", "Time", "s"),
        ("lat", "Latitude", "°"),
        ("lon", "Longitude", "°"),
        ("z", "Altitude", "°"),
        ("zwgs84", "Altitude WGS84", "m"),
        ("v", "Speed", "m/s"),
        ("dir", "Direction", "°"),
        ("dist", "Distance", "m"),
        ("satellites", "Sattelites", ""),
        ("status", "Status", ""),
        ("accuracy", "Accuracy", "°"),
        ("zAccurary", "Accuracy z", "m"),
    ],
    "Pressure": [
        ("p_time", "Time", "s"),
        ("pressure", "Pressure", "hPa"),
    ],
    "Light": [
        ("illum_time", "Time", "s"),
        ("illum", "Illumination", "lx"),
    ],
}

DEFAULT_MEASUREMENT = "Acceleration"


class Device(EmptyDevice):
    """Driver that reads sensor values from a smartphone running the phyphox app with remote access enabled."""

    def __init__(self) -> None:
        """Define the variables of the default measurement and the request timeout."""
        super().__init__()

        self.shortname = "phyphox"

        self.timeout = 4  # in s, for each request

        # Address of the phone, e.g. http://192.168.0.10:8080
        self.address: str = ""
        self.measurement: str = DEFAULT_MEASUREMENT
        self.topics = [topic for topic, _variable, _unit in MEASUREMENTS[DEFAULT_MEASUREMENT]]
        self.variables = [variable for _topic, variable, _unit in MEASUREMENTS[DEFAULT_MEASUREMENT]]
        self.units = [unit for _topic, _variable, unit in MEASUREMENTS[DEFAULT_MEASUREMENT]]
        self.plottype = [True] * len(self.topics)
        self.savetype = [True] * len(self.topics)

        self.return_data: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults; the Port field takes the address shown by the phyphox app."""
        return {
            "Port": "192.168.0.x:8080",
            "Measurement": list(MEASUREMENTS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the address and set the variables of the selected measurement."""
        self.address = parameters.get("Port", "")
        if not self.address.startswith("http://"):
            self.address = "http://" + self.address

        self.measurement = parameters.get("Measurement", DEFAULT_MEASUREMENT)
        if self.measurement in MEASUREMENTS:
            self._set_variables(self.measurement)

    def initialize(self) -> None:
        """Start the data acquisition of the phyphox experiment and read the buffers once."""
        if self.measurement not in MEASUREMENTS:
            msg = f"Measurement '{self.measurement}' is not supported. Choose one of {', '.join(MEASUREMENTS)}."
            raise ValueError(msg)

        self.start_acquisition()
        # The answer is not used; whether phyphox measures is checked at each point
        self.get_latest_values()

    def deinitialize(self) -> None:
        """Stop the data acquisition."""
        self.stop_acquisition()

    def measure(self) -> None:
        """Read the latest value of each buffer of the measurement."""
        _measuring, self.return_data = self.get_latest_values()

    def call(self) -> list[float]:
        """Return the values read in measure."""
        return self.return_data

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _set_variables(self, measurement: str) -> None:
        """Set buffer names, variables and units of a measurement."""
        self.topics = [topic for topic, _variable, _unit in MEASUREMENTS[measurement]]
        self.variables = [variable for _topic, variable, _unit in MEASUREMENTS[measurement]]
        self.units = [unit for _topic, _variable, unit in MEASUREMENTS[measurement]]
        self.plottype = [True] * len(self.topics)
        self.savetype = [True] * len(self.topics)

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def start_acquisition(self) -> None:
        """Start the data acquisition of the experiment, like the play button of the app."""
        requests.get(url=self.address + "/control?cmd=start", timeout=self.timeout).json()

    @command
    def stop_acquisition(self) -> None:
        """Stop the data acquisition of the experiment."""
        requests.get(url=self.address + "/control?cmd=stop", timeout=self.timeout).json()

    @command(returns=("measuring", "values"), reads="measurement")
    def get_latest_values(self) -> tuple[bool, list[float]]:
        """Return whether phyphox measures and the latest value of each buffer of the measurement.

        A value is NaN if phyphox does not measure or the experiment has no such buffer.
        """
        url = self.address + "/get?" + ("&".join(self.topics))
        data = requests.get(url=url, timeout=self.timeout).json()

        measuring = data["status"]["measuring"]
        values = []
        for topic in self.topics:
            if measuring and topic in data["buffer"]:
                values.append(data["buffer"][topic]["buffer"][-1])
            else:
                values.append(float("nan"))
        return bool(measuring), values
