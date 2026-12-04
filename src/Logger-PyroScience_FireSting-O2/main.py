# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)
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


# Contribution: We like to thank TU Dresden/Toni Bärschneider for providing the initial version of this driver.

# Acknowledgement: We like to thank PyroScience GmbH for providing the package "FireSting3.py".

# SweepMe! driver
# * Module: Logger
# * Instrument: PyroScience FireSting-O2

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.FolderManager import addFolderToPATH

addFolderToPATH()

from FireSting3 import FireSting  # noqa: E402

NUMBER_OF_CHANNELS = 4
POSSIBLE_INTENSITIES = [10, 15, 20, 30, 40, 60, 80, 100]
POSSIBLE_AMPLIFICATIONS = [80, 200, 400]
POSSIBLE_FREQUENCIES = range(1, 32001)
POSSIBLE_MEASURE_TIMES = range(1, 201)
# result key -> unit; each key becomes a variable of each selected channel
MEASUREMENT_DATA = {
    "time": "s",
    "dPhi": "deg",
    "status": "str",
    "umolar": "uM",
    "mbar": "mbar",
    "airSat": "%",
    "percentO2": "%",
    "pressure": "mbar",
    "sample_temperature": "°C",
    "humidity": "%RH",
    "signal_intensity": "mV",
    "ambient_light": "mV",
    "device_temperature": "°C",
    "led_intensity": "%",
    "measure_time": "ms",
    "amplification": "",
    "frequency": "Hz",
    "temperature_setting": "°C",
    "salinity_setting": "g/L",
    "pressure_setting": "mbar",
}
# the GUI parameters of each channel without the prefix "Channel <n> ", and their defaults
CHANNEL_PARAMETERS = {
    "Name": "Ch{}",
    "Intensity in %": 20,
    "Measure time in ms": 100,
    "Frequency in Hz": 470,
    "Ampflification": 100,
    "Temperature in °C": -300,
    "Pressure in bar": "-1",
    "Salinity in g/L": 0,
}
Channel = Annotated[int, Selector(), Range(1, NUMBER_OF_CHANNELS)]


def possible_value(possible: list[int] | range, value: float) -> int:
    """Return the possible value that is closest to the given value; the first one if two are equally close."""
    return min(possible, key=lambda candidate: abs(candidate - value))


class Device(EmptyDevice):
    """Driver for PyroScience FireSting-O2 and Piccolo oxygen meters with firmware < 4.0."""

    def __init__(self) -> None:
        """Define the port types and the variables of channel 1."""
        super().__init__()

        self.shortname = "FireSting-O2"

        # The port manager is only used to find ports; the FireSting3 package opens the port itself.
        self.port_types = ["COM"]

        self.measurement_data = MEASUREMENT_DATA
        self.possible_intensities = POSSIBLE_INTENSITIES
        self.possible_amplifications = POSSIBLE_AMPLIFICATIONS
        self.possible_frequencies = POSSIBLE_FREQUENCIES
        self.possible_measure_time = POSSIBLE_MEASURE_TIMES

        self.port_string: str = ""
        self.channels: list[int] = []
        self.channel_parameters: dict[int, dict[str, Any]] = {}
        self.channel_names: dict[int, str] = {}
        self.channel_intensities: dict[int, int] = {}
        self.channel_meas_times: dict[int, float] = {}
        self.channel_frequencies: dict[int, int] = {}
        self.channel_amplifications: dict[int, int] = {}
        self.channel_temperatures: dict[int, float] = {}
        self.channel_pressures: dict[int, float] = {}
        self.channel_salinities: dict[int, float] = {}

        self.firesting: Any = None
        self.results: dict[int, dict[str, Any]] = {}
        self.channel_data: list[Any] = []

        self.variables = [f"Ch1 {key}" for key in MEASUREMENT_DATA]
        self.units = list(MEASUREMENT_DATA.values())
        self.plottype = [True] * len(MEASUREMENT_DATA)
        self.savetype = [True] * len(MEASUREMENT_DATA)

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return a check box and the settings for each of the four channels."""
        gui_parameters: dict[str, Any] = {}
        for channel in range(1, NUMBER_OF_CHANNELS + 1):
            gui_parameters[f"Channel {channel}"] = False
            for name, default in CHANNEL_PARAMETERS.items():
                gui_parameters[f"Channel {channel} {name}"] = default.format(channel) if name == "Name" else default
            gui_parameters[" " * channel] = None
        return gui_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the parameters of the selected channels and set their variables."""
        self.port_string = str(parameters.get("Port", ""))

        self.channels = [
            channel for channel in range(1, NUMBER_OF_CHANNELS + 1) if parameters.get(f"Channel {channel}", False)
        ]

        self.channel_parameters = {}
        self.channel_names = {}
        self.variables = []
        self.units = []
        self.plottype = []
        self.savetype = []

        for channel in self.channels:
            self.channel_parameters[channel] = {
                name: parameters.get(f"Channel {channel} {name}", default)
                for name, default in CHANNEL_PARAMETERS.items()
            }
            self.channel_names[channel] = str(self.channel_parameters[channel]["Name"])

            for key, unit in MEASUREMENT_DATA.items():
                self.variables.append(f"{self.channel_names[channel]} {key}")
                self.units.append(unit)
                self.plottype.append(True)
                self.savetype.append(True)

    def connect(self) -> None:
        """Open the connection with the FireSting3 package."""
        self.firesting = FireSting(self.port_string)

    def initialize(self) -> None:
        """Check the channel parameters and whether the device has the selected channels."""
        for channel in self.channels:
            self._parse_channel_parameters(channel)

        for channel in self.channels:
            if channel not in self.firesting.channels:
                msg = f"Channel {channel} cannot be found. Please deselect and try again."
                raise ValueError(msg)

    def deinitialize(self) -> None:
        """Close the connection."""
        self.firesting.disconnect()

    def configure(self) -> None:
        """Activate the selected channels and set their parameters."""
        for channel in self.firesting.channels:
            self.set_channel_active(channel, channel in self.channels)

        for channel in self.channels:
            self.set_intensity(channel, possible_value(POSSIBLE_INTENSITIES, self.channel_intensities[channel]))
            self.set_measure_time(channel, possible_value(POSSIBLE_MEASURE_TIMES, self.channel_meas_times[channel]))
            self.set_frequency(channel, possible_value(POSSIBLE_FREQUENCIES, self.channel_frequencies[channel]))
            self.set_amplification(
                channel,
                possible_value(POSSIBLE_AMPLIFICATIONS, self.channel_amplifications[channel]),
            )
            self.set_temperature(channel, self.channel_temperatures[channel])
            self.set_pressure(channel, self.channel_pressures[channel])
            self.set_salinity(channel, self.channel_salinities[channel])

    def unconfigure(self) -> None:
        """Switch off all channels."""
        for channel in self.firesting.channels:
            self.set_channel_active(channel, False)

    def measure(self) -> None:
        """Measure all active channels and collect the values of the selected channels."""
        self.results = self.get_results()
        self.channel_data = []
        for channel in self.channels:
            channel_dict = self.results[channel]
            self.channel_data += [channel_dict[key] for key in MEASUREMENT_DATA]

    def call(self) -> list[Any]:
        """Return the values of all selected channels."""
        return self.channel_data

    def _parse_channel_parameters(self, channel: int) -> None:
        """Convert the GUI parameters of a channel to numbers."""
        values = self.channel_parameters[channel]
        try:
            self.channel_intensities[channel] = int(values["Intensity in %"])
            self.channel_meas_times[channel] = float(values["Measure time in ms"])
            self.channel_frequencies[channel] = int(values["Frequency in Hz"])
            self.channel_amplifications[channel] = int(values["Ampflification"])
            self.channel_temperatures[channel] = float(values["Temperature in °C"])
            pressure = values["Pressure in bar"]
            self.channel_pressures[channel] = float(pressure) if pressure != "nan" else -1.0
            self.channel_salinities[channel] = float(values["Salinity in g/L"])
        except ValueError as e:
            msg = f"The parameters of channel {channel} must be numbers ({e})."
            raise ValueError(msg) from e

    # --- Commands ---

    @command
    def set_channel_active(self, channel: Channel, active: bool) -> None:
        """Switch a channel on or off."""
        self.firesting.channels[channel].active = bool(active)

    @command
    def set_intensity(self, channel: Channel, intensity: int) -> None:
        """Set the LED intensity in %: 10, 15, 20, 30, 40, 60, 80 or 100."""
        self.firesting.channels[channel].intensity = int(intensity)

    @command
    def set_measure_time(self, channel: Channel, measure_time: int) -> None:
        """Set the measure time in ms, 1 to 200."""
        self.firesting.channels[channel].measure_time = int(measure_time)

    @command
    def set_frequency(self, channel: Channel, frequency: int) -> None:
        """Set the modulation frequency in Hz, 1 to 32000."""
        self.firesting.channels[channel].frequency = int(frequency)

    @command
    def set_amplification(self, channel: Channel, amplification: int) -> None:
        """Set the amplification: 80, 200 or 400."""
        self.firesting.channels[channel].amplification = int(amplification)

    @command
    def set_temperature(self, channel: Channel, temperature: float) -> None:
        """Set the sample temperature in °C used for the compensation."""
        self.firesting.channels[channel].temperature = temperature

    @command
    def set_pressure(self, channel: Channel, pressure: float) -> None:
        """Set the pressure used for the compensation."""
        self.firesting.channels[channel].pressure = pressure

    @command
    def set_salinity(self, channel: Channel, salinity: float) -> None:
        """Set the salinity in g/L used for the compensation."""
        self.firesting.channels[channel].salinity = salinity

    @command(returns=("results",), reads="measurement")
    def get_results(self) -> dict[int, dict[str, Any]]:
        """Measure all active channels and return the results as {channel: {key: value}}."""
        return self.firesting.measure()
