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
# * Module: Logger
# * Instrument: Rohde&Schwarz RT-Series (RTA, RTB, ...)

"""SweepMe! Logger driver for the automatic measurements of Rohde & Schwarz RT-Series oscilloscopes."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Annotated, Any, Literal, TypeVar

from pysweepme.commands import Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

T = TypeVar("T")

# The measurement place (MEAS<n>) a command addresses. The RTB2004 has 6 places; other models may have more.
Place = Annotated[int, Selector()]

# Main measurement types of a measurement place, in the spelling of MEAS<n>:MAIN
MeasurementMode = Literal[
    "FREQ",
    "PER",
    "PEAK",
    "UPE",
    "LPE",
    "PPC",
    "NPC",
    "REC",
    "FEC",
    "HIGH",
    "LOW",
    "AMPL",
    "MEAN",
    "RMS",
    "RTIM",
    "FTIM",
    "PDCY",
    "NDCY",
    "PPW",
    "NPW",
    "CYCM",
    "CYCR",
    "STDD",
    "CYCS",
    "DEL",
    "PHAS",
    "BWID",
    "POV",
    "NOV",
]

# GUI label -> measurement type of MEAS<n>:MAIN; the part before " in " names the output variable, the part after it
# is the unit
MODES: dict[str, str] = {
    "None": "NONE",
    "Frequency in Hz": "FREQ",
    "Period time in s": "PER",
    "Peak to peak in V": "PEAK",
    "Maximum peak in V": "UPE",
    "Minimum peak in V": "LPE",
    "Positive pulse count": "PPC",
    "Negative pulse count": "NPC",
    "Rising edge count": "REC",
    "Falling edge count": "FEC",
    "High reference in V": "HIGH",
    "Low reference in V": "LOW",
    "Amplitude in V": "AMPL",
    "Mean in V": "MEAN",
    "RMS in V": "RMS",
    "Rise time in s": "RTIM",
    "Fall time in s": "FTIM",
    "Positive duty cycle in %": "PDCY",
    "Negative duty cycle in %": "NDCY",
    "Positive pulse width in s": "PPW",
    "Negative pulse width in s": "NPW",
    "Cycle mean in V": "CYCM",
    "Cycle RMS in V": "CYCR",
    "STDDev": "STDD",
    "CYCStddev": "CYCS",
    "Delay in s": "DEL",
    "Phase difference in °": "PHAS",
    "Burst width in s": "BWID",
    "Positive overshoot in %": "POV",
    "Negative overshoot in %": "NOV",
}

# GUI label -> number of the input channel used as source of a measurement place
CHANNELS: dict[str, int] = {"CH1": 1, "CH2": 2, "CH3": 3, "CH4": 4}

# Statistic value returned for a measurement place; "None" and "Current" both return the current value
STATISTICS: list[str] = ["None", "Current", "Minimum", "Maximum", "Average"]

MAXIMUM_MEASUREMENT_PLACES = 6
"""Number of measurement places of the RTB2004; might differ for other models."""

INVALID_RESULT = "9.91E+37"
"""Answer of the oscilloscope when a measurement result is not available; converted to NaN."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Logger driver to read out the measurement places of Rohde & Schwarz RT-Series oscilloscopes (RTA, RTB, ...)."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "RTX"

        # Communication Parameters
        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP", "USB"]
        self.port_properties = {
            "timeout": 20,  # higher timeout if noise is measured, some modes need more time
        }

        # SweepMe return parameters
        self.variables = []
        self.units = []
        self.plottype = []
        self.savetype = []

        self.gui_parameters: dict[str, Any] = {}

        # Measurement places - The devices can have up to 6 measurement 'places' with predefined modes and sources to
        # read out.
        self.maximum_measurement_places: int = MAXIMUM_MEASUREMENT_PLACES
        self.measurement_places: dict[int, tuple[int, str, str]] = {}
        """A dictionary with the place number as key and a tuple of channel, mode code, and statistics as value."""

        # If True, the measurement places are defined on the device and used as is. If False, the places are defined in
        # the GUI. This mode is currently disabled as SweepMe cannot update the number of variables during runtime, so
        # the variables and units are always empty strings.
        self.use_preset: bool = False
        """Currently not used. If True, the measurement places are defined on the device and used as is."""

        self.waveform_count: int = 1
        """Number of waveform to average. If set to 1, no averaging is performed."""

        self.results: list[float] = []

    @staticmethod
    def parse_parameter(func: Callable[[Any], T], parameters: dict[str, Any], key: str, fallback: T) -> T:
        """Parse and convert a parameter from the given dictionary and return the value or a fallback value."""
        try:
            return func(parameters[key])
        except Exception:  # the GUI methods must not raise on incomplete or unexpected values
            return fallback

    def selected_places(self, parameters: dict[str, Any]) -> list[tuple[int, str, str, str]]:
        """Return place number, channel, mode and statistics labels of every place with a channel and a mode."""
        number_of_places = self.parse_parameter(int, parameters, "Number of places", self.maximum_measurement_places)
        places = []
        for place in range(1, number_of_places + 1):
            channel = parameters.get(f"Place {place} channel", "None")
            mode = parameters.get(f"Place {place} mode", "None")
            statistics = parameters.get(f"Place {place} statistics", "None")
            if channel != "None" and mode != "None":
                places.append((place, channel, mode, statistics))
        return places

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Returns a dictionary with keys and values to generate GUI elements in the SweepMe! GUI."""
        # The number of places can be set by the user
        number_of_places = self.parse_parameter(int, parameters, "Number of places", self.maximum_measurement_places)

        new_parameters = {
            # "Use preset": False,  # Do not offer this option for now
            "Number of places": list(range(1, self.maximum_measurement_places + 1)),
            "Waveform count": 1,
        }
        # Each measurement place can be configured with a channel and a mode
        for place in range(1, number_of_places + 1):
            new_parameters[" " * place] = None  # empty line
            new_parameters[f"Place {place} channel"] = ["None", *CHANNELS]
            current_channel = parameters.get(f"Place {place} channel", "None")
            if current_channel != "None":
                new_parameters[f"Place {place} mode"] = list(MODES)
                new_parameters[f"Place {place} statistics"] = STATISTICS

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters
        # "Use preset" is not offered in the GUI for now, so self.use_preset stays False

        # Must reset
        self.variables = []
        self.units = []
        self.plottype = []
        self.savetype = []

        if self.use_preset:
            # Define placeholder variables, because SweepMe! currently does not allow updating variables during runtime
            self.variables = [f"Place {n}" for n in range(1, self.maximum_measurement_places + 1)]
            self.units = [""] * self.maximum_measurement_places
            self.plottype = [True] * self.maximum_measurement_places
            self.savetype = [True] * self.maximum_measurement_places

        else:
            for _place, channel, mode, _statistics in self.selected_places(parameters):
                mode_short = mode.split(" in ")[0]
                self.variables.append(f"{channel} {mode_short}")
                self.units.append(mode.split(" in ")[-1])
                self.plottype.append(True)
                self.savetype.append(True)

    def connect(self) -> None:
        """Read the measurement places defined on the device, if the preset is used."""
        if self.use_preset:
            self.measurement_places = {}
            for place in range(1, self.maximum_measurement_places + 1):
                mode = self.get_measurement_mode(place)

                if mode != "NONE":
                    source = int(self.get_source(place))
                    self.measurement_places[place] = (source, mode, "Average")
                    # If SweepMe! allows updating variables during runtime, this could be done here

    def initialize(self) -> None:
        """Clear the status of the device. This function is called only once at the start of the measurement."""
        # do not use "SYST:PRES" as it will destroy all settings which is in conflict with using 'As is'
        self.clear_status()

    def configure(self) -> None:
        """Convert and check the GUI values, then set up the measurement places."""
        parameters = self.gui_parameters
        waveform_count = parameters.get("Waveform count", 1)
        try:
            self.waveform_count = int(waveform_count)
        except (TypeError, ValueError) as e:
            msg = f"Waveform count must be a whole number of at least 1, not '{waveform_count}'."
            raise ValueError(msg) from e
        if self.waveform_count < 1:
            msg = f"Waveform count must be at least 1, not {self.waveform_count}."
            raise ValueError(msg)

        if not self.use_preset:
            self.measurement_places = {}
            for place, channel, mode, statistics in self.selected_places(parameters):
                if statistics not in STATISTICS:
                    msg = f"Place {place} statistics '{statistics}' is not supported. Choose one of {STATISTICS}."
                    raise ValueError(msg)
                self.measurement_places[place] = (
                    lookup(CHANNELS, f"Place {place} channel", channel),
                    lookup(MODES, f"Place {place} mode", mode),
                    statistics,
                )

            for place, (channel, mode, _) in self.measurement_places.items():
                self.set_source(place, channel)
                self.set_measurement_mode(place, mode)
                self.set_measurement_enabled(place, True)

        if self.waveform_count > 1 or self.use_preset:
            # Enable statistical evaluation for all places. Place number is irrelevant.
            self.set_statistics_enabled(True)

    def measure(self) -> None:
        """Reset the averaged values at the start of the measurement."""
        if self.waveform_count > 1 or self.use_preset:
            for place in self.measurement_places:
                self.reset_statistical_measurement(place)

    def request_result(self) -> None:
        """Wait until the given number of waveforms are acquired."""
        if self.waveform_count > 1:
            for place in self.measurement_places:
                while self.get_waveform_count(place) < self.waveform_count:
                    if self.is_run_stopped():
                        return
                    time.sleep(0.1)

    def read_result(self) -> None:
        """Read the result of every measurement place with the selected statistics."""
        self.results = []
        for place, (_, mode, statistics) in self.measurement_places.items():
            if statistics == "Minimum":
                result = self.get_measurement_minimum(place)
            elif statistics == "Maximum":
                result = self.get_measurement_maximum(place)
            elif statistics == "Average":
                result = self.get_averaged_measurement(place)
            else:
                # "Current" or no statistics: return the current measurement
                result = self.get_measurement(place, mode)

            self.results.append(result)

        # If the preset uses less than the maximum number of places, fill the measured results with NaN as placeholder
        if self.use_preset and len(self.results) < self.maximum_measurement_places:
            diff = self.maximum_measurement_places - len(self.results)
            self.results += [float("nan")] * diff

    def call(self) -> list[float]:
        """Return the results of the measurement places in the order of self.variables."""
        return self.results

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the oscilloscope (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def clear_status(self) -> None:
        """Clear the status registers and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command
    def set_source(self, place: Place, source_channel: int) -> None:
        """Select the input channel used as source of the measurement place."""
        self.port.write(f"MEAS{place}:SOUR CH{source_channel}")

    @command(returns=("source_channel",), reads="setpoint")
    def get_source(self, place: Place) -> str:
        """Return the source of the measurement place, e.g. CH1."""
        return self.port.query(f"MEAS{place}:SOUR?")

    @command
    def set_measurement_mode(self, place: Place, measurement_mode: MeasurementMode) -> None:
        """Select the main measurement type of the measurement place."""
        self.port.write(f"MEAS{place}:MAIN {measurement_mode}")

    @command(returns=("measurement_mode",), reads="setpoint")
    def get_measurement_mode(self, place: Place) -> str:
        """Return the main measurement type of the measurement place, NONE if it is not used."""
        return self.port.query(f"MEAS{place}:MAIN?")

    @command
    def set_measurement_enabled(self, place: Place, measurement_enabled: bool) -> None:
        """Switch the measurement place on or off."""
        self.port.write(f"MEAS{place}:ENAB {'ON' if measurement_enabled else 'OFF'}")

    @command
    def set_statistics_enabled(self, statistics_enabled: bool) -> None:
        """Switch the statistical evaluation of all measurement places on or off."""
        self.port.write(f"MEAS1:STAT:ENAB {'ON' if statistics_enabled else 'OFF'}")

    @command
    def reset_statistical_measurement(self, place: Place) -> None:
        """Delete the statistical results of the measurement place.

        Starts a new statistical evaluation if the acquisition is running.
        """
        self.port.write(f"MEAS{place}:STAT:RES")

    @command(returns=("waveform_count",), reads="state")
    def get_waveform_count(self, place: Place) -> int:
        """Return the number of waveforms in the statistical evaluation of the measurement place."""
        return int(self.port.query(f"MEAS{place}:RES:WFMCount?"))

    @command(returns=("measurement",), reads="last")
    def get_measurement(self, place: Place, measurement_mode: MeasurementMode) -> float:
        """Return the current result of the given measurement type of the measurement place, NaN if not available."""
        return self.convert_result(self.port.query(f"MEAS{place}:RES:ACT? {measurement_mode}"))

    @command(returns=("measurement_average",), reads="last")
    def get_averaged_measurement(self, place: Place) -> float:
        """Return the average of the measurement results of the measurement place, NaN if not available."""
        return self.convert_result(self.port.query(f"MEAS{place}:RES:AVG?"))

    @command(returns=("measurement_minimum",), reads="last")
    def get_measurement_minimum(self, place: Place) -> float:
        """Return the minimum of the measurement results of the current series (negative peak), NaN if not available."""
        return self.convert_result(self.port.query(f"MEAS{place}:RES:NPE?"))

    @command(returns=("measurement_maximum",), reads="last")
    def get_measurement_maximum(self, place: Place) -> float:
        """Return the maximum of the measurement results of the current series (positive peak), NaN if not available."""
        return self.convert_result(self.port.query(f"MEAS{place}:RES:PPE?"))

    # --- Helpers ---

    @staticmethod
    def convert_result(answer: str) -> float:
        """Convert a result answer to a float; the invalid result 9.91E+37 becomes NaN."""
        return float(answer) if answer != INVALID_RESULT else float("nan")
