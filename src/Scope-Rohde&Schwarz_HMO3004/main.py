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
# * Module: Scope
# * Instrument: Rohde&Schwarz HMO3004

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Elements, Label, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# What the communication commands take and answer (checked by @command on every call). The commands follow the
# SCPI programmer's manual of the HMO compact series; ranges are left out, as they differ between the series.
Channel = Annotated[int, Selector(), Range(1, 4)]
# The trigger input of a trigger level: 1 to 4 are the channels, 5 is the external trigger input
TriggerInput = Annotated[int, Selector(), Range(1, 5)]
Seconds = Annotated[float, Unit("s")]
SecondsPerDivision = Annotated[float, Unit("s/div")]
Volts = Annotated[float, Unit("V")]
Divisions = Annotated[float, Unit("div")]
Voltages = Annotated[np.ndarray, Elements(Volts)]
TriggerB = Annotated[bool, Label("Trigger B")]  # the B trigger, a second condition after the A trigger

TriggerSource = Literal["CH1", "CH2", "CH3", "CH4", "EXT", "LINE", "NONE"]
TriggerSlope = Literal["POS", "NEG"]
EdgeTriggerCoupling = Literal["DC", "AC", "HF", "ALEV"]
ExternalTriggerCoupling = Literal["AC", "DC"]
WaveformRate = Literal["AUTO", "MWAV", "MSAM"]

# GUI option -> instrument spelling
TRIGGER_SOURCES: dict[str, TriggerSource] = {
    "Channel 1": "CH1",
    "Channel 2": "CH2",
    "Channel 3": "CH3",
    "Channel 4": "CH4",
    "External": "EXT",
    "Line": "LINE",
    "None": "NONE",
}
TRIGGER_SLOPES: dict[str, TriggerSlope] = {"Rising": "POS", "Falling": "NEG"}
EDGE_TRIGGER_COUPLINGS: dict[str, EdgeTriggerCoupling] = {"AC": "AC", "DC": "DC", "HF": "HF", "Auto level": "ALEV"}
# The external trigger input knows AC and DC only; HF and Auto level fall back to AC there
EXTERNAL_TRIGGER_COUPLINGS: dict[str, ExternalTriggerCoupling] = {
    "AC": "AC",
    "DC": "DC",
    "HF": "AC",
    "Auto level": "AC",
}
# The current labels end with a colon; the labels without it are mapped too
TIME_RANGE_TYPES: dict[str, str] = {
    "Time range in s:": "range",
    "Time range in s": "range",
    "Time scale in s/div:": "scale",
    "Time scale in s/div": "scale",
}
WAVEFORM_RATES: dict[str, WaveformRate] = {
    "Auto sampling rate": "AUTO",
    "Maximum waveform rate": "MWAV",
    "Maximum sample rate": "MSAM",
}
AVERAGES = ["As is", "1", "2", "4", "8", "16", "32", "64", "128", "256", "512", "1024"]

NUMBER_OF_CHANNELS = 4
# Seconds to wait in measure() for the averaging to complete; the waveform is read after that time in any case
MAX_WAIT_TIME = 10.0


class Device(EmptyDevice):
    """Driver for the Rohde & Schwarz HMO3004 oscilloscope series."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "HMO3004"

        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]  # True to plot data
        self.savetype = [True]  # True to save data

        self.port_manager = True
        self.port_types = ["USB"]
        self.port_properties = {
            "timeout": 5.0,
            "delay": 1.0,
        }

        # The GUI parameters as text; converted and checked in configure
        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "None"
        self.trigger_source: str = "As is"
        self.trigger_coupling: str = "As is"
        self.trigger_slope: str = "As is"
        self.trigger_level: str = "As is"
        self.time_range: str = "Time range in s:"
        self.time_range_value: str = "1e-3"
        self.time_offset_value: str = "0.0"
        self.average: str = "As is"
        self.sampling_rate_type: str = "Auto sampling rate"
        # Read for saved sequences only: the SamplingRate field of the module has no effect in this driver
        self.sampling_rate: str = "As is"

        self.channels: list[int] = []
        self.channel_names: dict[int, str] = {}
        self.channel_ranges: dict[int, str] = {}
        self.channel_offsets: dict[int, str] = {}

        self.time_values: np.ndarray = np.array([])
        self.channel_data: list[np.ndarray] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields of the Scope module."""
        new_parameters: dict[str, Any] = {
            "SweepMode": ["None", "Time range in s", "Time scale in s/div", "Time offset in s"],
            "TriggerSlope": ["As is", *TRIGGER_SLOPES],
            "TriggerSource": ["As is", *TRIGGER_SOURCES],
            "TriggerCoupling": ["As is", *EDGE_TRIGGER_COUPLINGS],
            "TriggerLevel": "As is",
            "TimeRange": ["Time range in s:", "Time scale in s/div:"],
            "TimeRangeValue": 1e-3,
            "TimeOffsetValue": 0.0,
            "Acquisition": ["Continuous", "Single"],
            "Average": AVERAGES,
            "SamplingRateType": ["Auto sampling rate", "Maximum waveform rate"],
        }
        for i in range(1, NUMBER_OF_CHANNELS + 1):
            new_parameters[f"Channel{i}"] = False
            new_parameters[f"Channel{i}_Name"] = f"Ch{i}"
            new_parameters[f"Channel{i}_Range"] = "1"
            new_parameters[f"Channel{i}_Offset"] = "As is"
        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters as text and update the output variables."""
        self.gui_parameters = parameters
        self.sweep_mode = str(parameters.get("SweepMode", "None"))

        self.trigger_source = str(parameters.get("TriggerSource", "As is"))
        self.trigger_coupling = str(parameters.get("TriggerCoupling", "As is"))
        self.trigger_slope = str(parameters.get("TriggerSlope", "As is"))
        self.trigger_level = str(parameters.get("TriggerLevel", "As is")).strip()

        self.time_range = str(parameters.get("TimeRange", "Time range in s:"))
        self.time_range_value = str(parameters.get("TimeRangeValue", "1e-3")).strip()
        self.time_offset_value = str(parameters.get("TimeOffsetValue", "0.0")).strip()

        self.average = str(parameters.get("Average", "As is"))
        self.sampling_rate_type = str(parameters.get("SamplingRateType", "Auto sampling rate"))
        self.sampling_rate = str(parameters.get("SamplingRate", "As is"))

        # The output variables are rebuilt on every call, because this method is called on every GUI change
        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]
        self.savetype = [True]

        self.channels = []
        self.channel_names = {}
        self.channel_ranges = {}
        self.channel_offsets = {}
        for i in range(1, NUMBER_OF_CHANNELS + 1):
            if not parameters.get(f"Channel{i}", False):
                continue
            self.channels.append(i)
            self.channel_names[i] = str(parameters.get(f"Channel{i}_Name", f"Ch{i}"))
            self.channel_ranges[i] = str(parameters.get(f"Channel{i}_Range", "1")).strip()
            self.channel_offsets[i] = str(parameters.get(f"Channel{i}_Offset", "As is")).strip()

            self.variables.append(f"CH{i} {self.channel_names[i]}")
            self.units.append("V")
            self.plottype.append(True)
            self.savetype.append(True)

    def initialize(self) -> None:
        """Clear the status; no reset, as it would overwrite every setting the user keeps with 'As is'."""
        self.clear_status()

    def configure(self) -> None:
        """Check the GUI parameters and set time base, trigger, acquisition and channels."""
        if not self.channels:
            msg = "Select at least one channel: the scope returns no waveform without one."
            raise ValueError(msg)

        self._configure_time_base()
        self._configure_trigger()
        self._configure_acquisition()
        self._configure_channels()

    def apply(self) -> None:
        """Set the time range, time scale or time offset to the sweep value."""
        if self.sweep_mode == "None":
            return
        value = self._to_float(self.value, "The sweep value")
        if self.sweep_mode == "Time range in s":
            self.set_time_range(value)
        elif self.sweep_mode == "Time scale in s/div":
            self.set_time_scale(value)
        elif self.sweep_mode == "Time offset in s":
            self.set_time_position(value)

    def measure(self) -> None:
        """Wait until the averaging is complete, then read the waveform of each selected channel."""
        start_time = time.perf_counter()
        while not self.is_average_complete():
            if time.perf_counter() - start_time > MAX_WAIT_TIME or self.is_run_stopped():
                break
            time.sleep(0.01)

        self.channel_data = [self.get_channel_data(channel) for channel in self.channels]

        x_start, x_stop, record_length, _values_per_sample = self.get_channel_data_header(self.channels[0])
        self.time_values = np.linspace(x_start, x_stop, record_length)

    def call(self) -> list[np.ndarray]:
        """Return the time axis and the waveform of each selected channel."""
        return [self.time_values, *self.channel_data]

    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification: Rohde&Schwarz,<device type>,<serial number>,<firmware version>."""
        return self.port.query("*IDN?").strip()

    @command
    def clear_status(self) -> None:
        """Clear the status registers and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command
    def set_time_range(self, time_range: Seconds) -> None:
        """Set the time of one acquisition, across the 12 divisions of the screen (TIM:RANG)."""
        self.port.write(f"TIM:RANG {time_range}")

    @command
    def set_time_scale(self, time_scale: SecondsPerDivision) -> None:
        """Set the horizontal scale of all waveforms (TIM:SCAL)."""
        self.port.write(f"TIM:SCAL {time_scale}")

    @command
    def set_time_position(self, time_position: Seconds) -> None:
        """Set the trigger offset: the time between trigger point and reference point (TIM:POS)."""
        self.port.write(f"TIM:POS {time_position}")

    @command
    def set_trigger_b(self, trigger_b: TriggerB) -> None:
        """Switch the B trigger (a second trigger condition after the A trigger) on (True) or off (False)."""
        self.port.write(f"TRIG:B:ENAB {'ON' if trigger_b else 'OFF'}")

    @command
    def set_trigger_mode(self, trigger_mode: Literal["AUTO", "NORM"]) -> None:
        """Set the trigger mode: AUTO acquires also without trigger, NORM only when a trigger occurs."""
        self.port.write(f"TRIG:A:MODE {trigger_mode}")

    @command
    def set_trigger_source(self, trigger_source: TriggerSource) -> None:
        """Set the source of the A trigger: a channel, the external input, the AC line or none."""
        self.port.write(f"TRIG:A:SOUR {trigger_source}")

    @command
    def set_external_trigger_coupling(self, external_trigger_coupling: ExternalTriggerCoupling) -> None:
        """Set the coupling of the external trigger input."""
        self.port.write(f"TRIG:EXT:COUP {external_trigger_coupling}")

    @command
    def set_edge_trigger_coupling(self, edge_trigger_coupling: EdgeTriggerCoupling) -> None:
        """Set the coupling of the edge trigger: DC, AC (5 Hz high pass), HF (15 kHz high pass) or auto level."""
        self.port.write(f"TRIG:A:EDGE:COUP {edge_trigger_coupling}")

    @command
    def set_trigger_type(self, trigger_type: Literal["EDGE"]) -> None:
        """Set the type of the A trigger; the driver uses the edge trigger only."""
        self.port.write(f"TRIGger:A:TYPE {trigger_type}")

    @command
    def set_trigger_slope(self, trigger_slope: TriggerSlope) -> None:
        """Set the slope of the edge trigger: rising (POS) or falling (NEG)."""
        self.port.write(f"TRIG:A:EDGE:SLOP {trigger_slope}")

    @command
    def set_trigger_level(self, trigger_input: TriggerInput, trigger_level: Volts) -> None:
        """Set the trigger level of a channel (1 to 4) or of the external trigger input (5)."""
        self.port.write(f"TRIG:A:LEV{trigger_input} {trigger_level}")

    @command
    def set_high_resolution(self, high_resolution: Literal["AUTO", "OFF"]) -> None:
        """Set the high resolution mode: AUTO uses it where possible."""
        self.port.write(f"ACQ:HRES {high_resolution}")

    @command
    def set_acquisition_type(self, acquisition_type: Literal["AVER"]) -> None:
        """Set the acquisition type; the driver uses averaging (AVER), with the count of set_average_count."""
        self.port.write(f"ACQ:TYPE {acquisition_type}")

    @command
    def set_average_count(self, average_count: int) -> None:
        """Set the number of waveforms that are averaged."""
        self.port.write(f"ACQ:AVER:COUN {average_count}")

    @command
    def set_waveform_rate(self, waveform_rate: WaveformRate) -> None:
        """Set how sample rate and waveform rate are chosen: AUTO, maximum waveform rate or maximum sample rate."""
        self.port.write(f"ACQ:WRAT {waveform_rate}")

    @command(returns=("average_complete",), reads="state")
    def is_average_complete(self) -> bool:
        """Return whether the averaging of the waveforms is complete."""
        return self.port.query("ACQ:AVER:COMP?").strip() == "1"

    @command
    def set_channel_active(self, channel: Channel, channel_active: bool) -> None:
        """Switch the channel on (True) or off (False)."""
        self.port.write(f"CHAN{channel}:STAT {'ON' if channel_active else 'OFF'}")

    @command
    def set_decimation_mode(self, channel: Channel, decimation_mode: Literal["SAMP", "PDET", "HRES"]) -> None:
        """Set how the ADC samples are reduced to waveform points: sample, peak detect or high resolution."""
        self.port.write(f"CHAN{channel}:TYPE {decimation_mode}")

    @command
    def set_channel_range(self, channel: Channel, channel_range: Volts) -> None:
        """Set the voltage range across the 8 vertical divisions of the channel."""
        self.port.write(f"CHAN{channel}:RANG {channel_range} ")

    @command
    def set_channel_position(self, channel: Channel, channel_position: Divisions) -> None:
        """Set the vertical position of the channel in divisions."""
        self.port.write(f"CHAN{channel}:POS {channel_position} ")

    @command(returns=("voltage",), reads="last")
    def get_channel_data(self, channel: Channel) -> Voltages:
        """Return the waveform of the channel as read from the screen, one voltage per point."""
        answer = self.port.query(f"CHAN{channel}:DATA?")
        if "\r\n" in answer:
            # Lines of "<time>,<voltage>" after two header lines, as the driver has always parsed them
            lines = answer.split("\r\n")[2:-1]
            return np.array([float(line.split(",")[1]) for line in lines])
        # The comma separated list of the ASCII format (FORM ASC, the default after a reset)
        return np.array([float(value) for value in answer.split(",") if value.strip()])

    @command(returns=("x_start", "x_stop", "record_length", "values_per_sample"), reads="state")
    def get_channel_data_header(self, channel: Channel) -> tuple[Seconds, Seconds, int, int]:
        """Return the time of the first and the last point, the record length and the values per sample."""
        fields = self.port.query(f"CHAN{channel}:DATA:HEAD?").split(",")
        return float(fields[0]), float(fields[1]), int(float(fields[2])), int(float(fields[3]))

    # Helpers

    def _configure_time_base(self) -> None:
        """Set the time range or scale and the time offset."""
        if self.time_range not in TIME_RANGE_TYPES:
            msg = f"Unknown time range type '{self.time_range}'. Choose one of {list(TIME_RANGE_TYPES)}."
            raise ValueError(msg)
        if self.time_range_value not in ("", "0"):
            value = self._to_float(self.time_range_value, "The time range value")
            if TIME_RANGE_TYPES[self.time_range] == "range":
                self.set_time_range(value)
            else:
                self.set_time_scale(value)
        if self.time_offset_value != "":
            self.set_time_position(self._to_float(self.time_offset_value, "The time offset"))

    def _configure_trigger(self) -> None:
        """Set the A trigger: source, coupling, slope and level."""
        self.set_trigger_b(False)
        self.set_trigger_mode("AUTO")

        if self.trigger_source != "As is":
            self._configure_trigger_source()

        if self.trigger_slope != "As is":
            if self.trigger_slope not in TRIGGER_SLOPES:
                msg = f"Unknown trigger slope '{self.trigger_slope}'. Choose one of {list(TRIGGER_SLOPES)}."
                raise ValueError(msg)
            self.set_trigger_slope(TRIGGER_SLOPES[self.trigger_slope])

        if self.trigger_level not in ("", "As is"):
            level = self._to_float(self.trigger_level, "The trigger level")
            if self.trigger_source.startswith("Channel"):
                self.set_trigger_level(int(self.trigger_source[-1]), level)
            elif self.trigger_source == "External":
                self.set_trigger_level(5, level)

    def _configure_trigger_source(self) -> None:
        """Set the source of the A trigger, its coupling and the edge trigger type."""
        if self.trigger_source not in TRIGGER_SOURCES:
            msg = f"Unknown trigger source '{self.trigger_source}'. Choose one of {list(TRIGGER_SOURCES)}."
            raise ValueError(msg)
        self.set_trigger_source(TRIGGER_SOURCES[self.trigger_source])

        if self.trigger_coupling != "As is":
            if self.trigger_coupling not in EDGE_TRIGGER_COUPLINGS:
                msg = (
                    f"Unknown trigger coupling '{self.trigger_coupling}'. Choose one of "
                    f"{list(EDGE_TRIGGER_COUPLINGS)}."
                )
                raise ValueError(msg)
            if self.trigger_source == "External":
                self.set_external_trigger_coupling(EXTERNAL_TRIGGER_COUPLINGS[self.trigger_coupling])
            else:
                self.set_edge_trigger_coupling(EDGE_TRIGGER_COUPLINGS[self.trigger_coupling])

        self.set_trigger_type("EDGE")

    def _configure_acquisition(self) -> None:
        """Set high resolution, averaging and the waveform rate."""
        self.set_high_resolution("AUTO")
        # ACQ:TYPE REFR switches the scope to average mode as well, so averaging is set explicitly
        self.set_acquisition_type("AVER")

        if self.average != "As is":
            if self.average not in AVERAGES:
                msg = f"Unknown average count '{self.average}'. Choose one of {AVERAGES}."
                raise ValueError(msg)
            self.set_average_count(int(self.average))

        if self.sampling_rate_type not in WAVEFORM_RATES:
            msg = f"Unknown sampling rate type '{self.sampling_rate_type}'. Choose one of {list(WAVEFORM_RATES)}."
            raise ValueError(msg)
        self.set_waveform_rate(WAVEFORM_RATES[self.sampling_rate_type])

    def _configure_channels(self) -> None:
        """Switch off the channels not used, as they may be on from an earlier run, and set the selected ones."""
        for i in range(1, NUMBER_OF_CHANNELS + 1):
            if i not in self.channels:
                self.set_channel_active(i, False)

        for i in self.channels:
            self.set_decimation_mode(i, "SAMP")
            self.set_channel_active(i, True)
            if self.channel_ranges[i] != "As is":
                self.set_channel_range(i, self._to_float(self.channel_ranges[i], f"The range of channel {i}"))
            if self.channel_offsets[i] != "As is":
                self.set_channel_position(i, self._to_float(self.channel_offsets[i], f"The offset of channel {i}"))

    @staticmethod
    def _to_float(value: str | float, name: str) -> float:
        """Convert a GUI value to a float, with a message naming the field."""
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{name} must be a number, not '{value}'."
            raise ValueError(msg) from None
