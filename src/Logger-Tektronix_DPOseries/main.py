# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.

# MIT License

# Copyright (c) 2024-2026 SweepMe! GmbH (sweep-me.net)

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# Contribution: We like to thank Peter Hegarty (TU Dresden) for providing the initial version of this driver.

# SweepMe! driver
# * Module: Logger
# * Instrument: Tektronix DPOseries

"""SweepMe! Logger driver that reads the measurement slots of Tektronix DPO series oscilloscopes."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Slot = Annotated[int, Selector()]
MeasureType = Literal[
    "AMPlitude",
    "AREa",
    "BURst",
    "CARea",
    "CMEan",
    "CRMs",
    "DELay",
    "FALL",
    "FREQuency",
    "HIGH",
    "HITS",
    "LOW",
    "MAXimum",
    "MEAN",
    "MEDian",
    "MINImum",
    "NDUty",
    "NEDGECount",
    "NOVershoot",
    "NPULSECount",
    "NWIdth",
    "PEAKHits",
    "PEDGECount",
    "PDUty",
    "PERIod",
    "PHAse",
    "PK2Pk",
    "POVershoot",
    "PPULSECount",
    "PWIdth",
    "RISe",
    "RMS",
    "SIGMA1",
    "SIGMA2",
    "SIGMA3",
    "STDdev",
    "WAVEFORMS",
]

SLOTS: range = range(1, 9)
"""Measurement slots offered in the GUI."""

CHANNELS: list[str] = ["None", "1", "2", "3", "4"]
"""Channel options of a slot; "None" switches the slot off."""

# Measurement type label -> instrument spelling of MEASUrement:MEAS<x>:TYPe
MEASURE_TYPES: dict[str, str] = {
    "Amplitude": "AMPlitude",
    "Area": "AREa",
    "Burst": "BURst",
    "Cycle area": "CARea",
    "Cycle mean": "CMEan",
    "Cycle rms": "CRMs",
    "Delay": "DELay",
    "Fall": "FALL",
    "Frequency": "FREQuency",
    "High": "HIGH",
    "Histogram hits": "HITS",
    "Low": "LOW",
    "Maximum": "MAXimum",
    "Mean": "MEAN",
    "Median": "MEDian",
    "Minimum": "MINImum",
    "Negative Duty Cycle": "NDUty",
    "Negative edge count": "NEDGECount",
    "Negative overshoot": "NOVershoot",
    "Negative pulse count": "NPULSECount",
    "Negative width": "NWIdth",
    "Peak hits": "PEAKHits",
    "Peak edge count": "PEDGECount",
    "Positive duty cycle": "PDUty",
    "Period": "PERIod",
    "Phase": "PHAse",
    "Peak to peak": "PK2Pk",
    "Positive overshoot": "POVershoot",
    "Positive pulse count": "PPULSECount",
    "Positive width": "PWIdth",
    "Rise time": "RISe",
    "RMS": "RMS",
    "1 sigma histogram": "SIGMA1",
    "2 sigma histogram": "SIGMA2",
    "3 sigma histogram": "SIGMA3",
    "Standard deviation": "STDdev",
    "Waveform count": "WAVEFORMS",
}

# Measurement type label -> unit of the returned variable
MEASURE_TYPE_UNITS: dict[str, str] = {
    "Amplitude": "V",
    "Area": "Vs",
    "Burst": "s",
    "Cycle area": "Vs",
    "Cycle mean": "V",
    "Cycle rms": "V",
    "Delay": "s",
    "Fall": "s",
    "Frequency": "Hz",
    "High": "V",
    "Histogram hits": "",
    "Low": "V",
    "Maximum": "V",
    "Mean": "V",
    "Median": "V",
    "Minimum": "V",
    "Negative Duty Cycle": "%",
    "Negative edge count": "",
    "Negative overshoot": "%",
    "Negative pulse count": "",
    "Negative width": "s",
    "Peak hits": "",
    "Peak edge count": "",
    "Positive duty cycle": "%",
    "Period": "s",
    "Phase": "°",
    "Peak to peak": "V",
    "Positive overshoot": "%",
    "Positive pulse count": "",
    "Positive width": "s",
    "Rise time": "s",
    "RMS": "V",
    "1 sigma histogram": "%",
    "2 sigma histogram": "%",
    "3 sigma histogram": "%",
    "Standard deviation": "V",
    "Waveform count": "",
}

MEASURE_STATISTICS: list[str] = ["Current", "Average", "Minimum", "Maximum"]
"""Statistics a slot can return; the GUI offers "None" in front of them."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def to_positive_integer(key: str, text: Any) -> int:  # noqa: ANN401 - a GUI value of any type
    """Convert a GUI value to an integer of at least 1, or raise a ValueError naming the field."""
    try:
        number = int(text)
    except (TypeError, ValueError) as e:
        msg = f"{key} must be a whole number of at least 1, not '{text}'."
        raise ValueError(msg) from e
    if number < 1:
        msg = f"{key} must be a whole number of at least 1, not {number}."
        raise ValueError(msg)
    return number


class Device(EmptyDevice):
    """Configure and read out the measurement slots of Tektronix DPO series oscilloscopes."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "DPOseries"

        self.variables = []
        self.units = []
        self.plottype = []
        self.savetype = []

        self.port_manager = True
        self.port_types = ["USB", "GPIB", "TCPIP"]
        # No port_identifications: the driver was developed with a DPO7354C but serves the whole series

        self.port_properties = {
            "timeout": 5.0,
            "delay": 1.0,
        }

        # Measurement parameters set via the GUI
        self.gui_parameters: dict[str, Any] = {}

        self.slot_channels: dict[int, str] = {}
        """Slot 1-8 -> measured channel "1" to "4", or "None"."""

        self.slot_measure_types: dict[int, str] = {}
        """Slot 1-8 -> instrument spelling of the measurement type (AMPlitude, ...), or "None"."""

        self.slot_statistics: dict[int, str] = {}
        """Slot 1-8 -> statistics returned (Current, Average, Minimum, Maximum), or "None"."""

        # The device waits for 'weighting' number of waveforms for a single point. The device then calculates the mean/
        # min/max/... of 'count' number of points.
        self.statistics_count: int = 0  # Number of points measured for one result
        self.statistics_weighting: int = 10  # Number of waveforms that are averaged for one point
        self.results: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002 - fixed fields
        """Return a dictionary with keys and values to generate GUI elements in the SweepMe! GUI."""
        gui_parameters: dict[str, Any] = {
            "Count": "1",
            "Weighting": "10",
        }

        for slot in SLOTS:
            gui_parameters[" " * slot] = None  # Empty line
            gui_parameters[f"Slot {slot} channel"] = CHANNELS
            gui_parameters[f"Slot {slot} measure type"] = ["None", *MEASURE_TYPES]
            gui_parameters[f"Slot {slot} statistics"] = ["None", *MEASURE_STATISTICS]

        return gui_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters

        self.variables = []
        self.units = []
        self.plottype = []
        self.savetype = []

        for slot in SLOTS:
            channel = parameters.get(f"Slot {slot} channel", "None")
            measure_type = parameters.get(f"Slot {slot} measure type", "None")
            if channel != "None" and measure_type != "None":
                self.variables.append(f"Ch{channel} - {measure_type}")
                self.units.append(MEASURE_TYPE_UNITS.get(measure_type, ""))
                self.plottype.append(True)
                self.savetype.append(True)

    def configure(self) -> None:
        """Convert and check the GUI values, then configure the measurement slots."""
        parameters = self.gui_parameters

        self.statistics_count = to_positive_integer("Count", parameters.get("Count", "1"))
        self.statistics_weighting = to_positive_integer("Weighting", parameters.get("Weighting", "10"))

        self.slot_channels = {}
        self.slot_measure_types = {}
        self.slot_statistics = {}
        for slot in SLOTS:
            channel = str(parameters.get(f"Slot {slot} channel", "None"))
            if channel not in CHANNELS:
                msg = f"Slot {slot} channel '{channel}' is not supported. Choose one of {CHANNELS}."
                raise ValueError(msg)
            measure_type = parameters.get(f"Slot {slot} measure type", "None")
            statistics = parameters.get(f"Slot {slot} statistics", "None")
            if statistics not in ("None", *MEASURE_STATISTICS):
                msg = (
                    f"Slot {slot} statistics '{statistics}' is not supported. "
                    f"Choose one of {['None', *MEASURE_STATISTICS]}."
                )
                raise ValueError(msg)

            self.slot_channels[slot] = channel
            self.slot_statistics[slot] = statistics
            if measure_type == "None":
                self.slot_measure_types[slot] = "None"
            else:
                self.slot_measure_types[slot] = lookup(MEASURE_TYPES, f"Slot {slot} measure type", measure_type)

        self.set_measure_statistics_mode(True)
        self.set_statistics_weighting(self.statistics_weighting)

        for slot in SLOTS:
            if self._is_slot_active(slot):
                self.set_measure_state(slot, True)
                self.set_measure_type(slot, self.slot_measure_types[slot])
                self.set_measure_source1(slot, int(self.slot_channels[slot]))  # from channel (single channel types)
                self.set_measure_source2(slot, int(self.slot_channels[slot]))  # to channel
            else:
                self.set_measure_state(slot, False)

        # Sends the WEIghting command again, as the original driver did; see doc/description.md
        self.set_measure_statistics_count(self.statistics_count)

    def measure(self) -> None:
        """Reset the statistics and wait until every slot with statistics has measured 'Count' points.

        Alternative measurement modes are "MEASUrement?" and "MEASUrement:IMMed?".
        """
        self.results = []

        self.reset_measurement_statistics()

        # Wait for all slots to reach enough measured points for the statistics
        for slot in SLOTS:
            if not self._is_slot_active(slot) or self.slot_statistics[slot] in ("None", "Current"):
                continue  # No need to wait for the current value

            while not self.is_run_stopped():
                measured_points = self.get_measurement_count(slot)
                if measured_points >= self.statistics_count:
                    break

    def request_result(self) -> None:
        """Retrieve the measured data of every active slot."""
        for slot in SLOTS:
            if not self._is_slot_active(slot):
                continue

            if self.statistics_count == 1 or self.slot_statistics[slot] == "Current":
                result = self.get_measure_value(slot)
            elif self.slot_statistics[slot] == "Minimum":
                result = self.get_measure_minimum(slot)
            elif self.slot_statistics[slot] == "Maximum":
                result = self.get_measure_maximum(slot)
            else:  # "Average" or "None"
                result = self.get_measure_mean(slot)

            self.results.append(result)

    def call(self) -> list[float]:
        """Return the measurement results in the order of self.variables."""
        return self.results

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the oscilloscope (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the oscilloscope to its default settings (*RST)."""
        self.port.write("*RST")

    @command(returns=("acquisition_number",), reads="state")
    def get_acquisition_number(self) -> int:
        """Return the number of acquisitions since the acquisition was started."""
        return int(self.port.query("ACQ:NUMACQ?"))

    @command(returns=("measure_settings",), reads="setpoint")
    def get_measure_type(self, slot: Slot) -> str:
        """Return the settings of a measurement slot as the instrument answers MEASUrement:MEAS<x>?."""
        return self.port.query(f"MEASUrement:MEAS{slot}?")

    @command(returns=("measure_unit",), reads="state")
    def get_measure_unit(self, slot: Slot) -> str:
        """Return the unit of the measurement of a slot."""
        return self.port.query(f"MEASUrement:MEAS{slot}:UNIts?")

    @command(returns=("measure_value",), reads="last")
    def get_measure_value(self, slot: Slot) -> float:
        """Return the current measurement value of a slot."""
        return float(self.port.query(f"MEASUrement:MEAS{slot}:VALue?"))

    @command(returns=("measure_minimum",), reads="last")
    def get_measure_minimum(self, slot: Slot) -> float:
        """Return the minimum of the measurement statistics of a slot."""
        return float(self.port.query(f"MEASUrement:MEAS{slot}:MINImum?"))

    @command(returns=("measure_maximum",), reads="last")
    def get_measure_maximum(self, slot: Slot) -> float:
        """Return the maximum of the measurement statistics of a slot."""
        return float(self.port.query(f"MEASUrement:MEAS{slot}:MAXImum?"))

    @command(returns=("measure_mean",), reads="last")
    def get_measure_mean(self, slot: Slot) -> float:
        """Return the mean of the measurement statistics of a slot."""
        return float(self.port.query(f"MEASUrement:MEAS{slot}:MEAN?"))

    @command(returns=("measure_standard_deviation",), reads="last")
    def get_measure_standard_deviation(self, slot: Slot) -> float:
        """Return the standard deviation of the measurement statistics of a slot."""
        return float(self.port.query(f"MEASUrement:MEAS{slot}:STDdev?"))

    @command
    def set_measure_state(self, slot: Slot, measure_state: bool) -> None:
        """Switch the measurement of a slot on or off."""
        self.port.write(f"MEASUrement:MEAS{slot}:STATE {'ON' if measure_state else 'OFF'}")

    @command
    def set_measure_type(self, slot: Slot, measure_type: MeasureType) -> None:
        """Set the measurement type of a slot."""
        self.port.write(f"MEASUrement:MEAS{slot}:TYPe {measure_type}")

    @command
    def set_measure_source1(self, slot: Slot, source1_channel: int) -> None:
        """Set the channel of the first source of a slot (the only source of single-channel measurements)."""
        self.port.write(f"MEASUrement:MEAS{slot}:SOUrce1 CH{source1_channel}")

    @command
    def set_measure_source2(self, slot: Slot, source2_channel: int) -> None:
        """Set the channel of the second source of a slot (the 'to' channel of two-channel measurements)."""
        self.port.write(f"MEASUrement:MEAS{slot}:SOUrce2 CH{source2_channel}")

    @command
    def set_statistics_weighting(self, statistics_weighting: int) -> None:
        """Set the number of waveforms that are averaged for one point. Standard is 10."""
        self.port.write(f"MEASUrement:STATIstics:WEIghting {statistics_weighting}")

    @command(returns=("measurement_statistics",), reads="state")
    def get_measurement_statistics(self) -> str:
        """Return the measurement statistics settings."""
        return self.port.query("MEASUrement:STATIstics?")

    @command(returns=("measurement_count",), reads="state")
    def get_measurement_count(self, slot: Slot) -> int:
        """Return the number of measurements of a slot since the last reset of the statistics."""
        return int(self.port.query(f"MEASU:MEAS{slot}:COUN?"))

    @command
    def reset_measurement_statistics(self) -> None:
        """Reset the measurement statistics."""
        self.port.write("MEASUrement:STATIstics RESET")

    @command
    def set_measure_statistics_mode(self, statistics: bool) -> None:
        """Switch the measurement statistics on or off."""
        self.port.write(f"MEASUrement:STATIstics:MODE {'ON' if statistics else 'OFF'}")

    @command(returns=("statistics",), reads="setpoint")
    def get_measure_statistics_mode(self) -> str:
        """Return the measurement statistics mode."""
        return self.port.query("MEASUrement:STATIstics:MODE?")

    @command
    def set_measure_statistics_count(self, statistics_count: int) -> None:
        """Set the statistics count; sends the same WEIghting command as set_statistics_weighting."""
        self.port.write(f"MEASUrement:STATIstics:WEIghting {statistics_count}")

    @command(returns=("statistics_count",), reads="setpoint")
    def get_measure_statistics_count(self) -> int:
        """Return the statistics count; reads the WEIghting setting like set_measure_statistics_count writes it."""
        return int(self.port.query("MEASUrement:STATIstics:WEIghting?"))

    # --- Helpers ---

    def _is_slot_active(self, slot: int) -> bool:
        """Return True if a channel and a measurement type are selected for the slot."""
        return self.slot_channels[slot] != "None" and self.slot_measure_types[slot] != "None"
