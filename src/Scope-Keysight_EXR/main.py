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

# SweepMe! driver
# * Module: Scope
# * Instrument: Keysight EXR/MXR/UXR Series (tested on EXR only)

"""SweepMe! Scope driver for the Keysight Infiniium EXR, MXR and UXR oscilloscopes."""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Elements, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Seconds = Annotated[float, Unit("s")]
SecondsPerDivision = Annotated[float, Unit("s/div")]
Volts = Annotated[float, Unit("V")]
VoltsPerDivision = Annotated[float, Unit("V/div")]
SamplesPerSecond = Annotated[float, Unit("Sa/s")]
Voltages = Annotated[np.ndarray, Elements(Volts)]
Channel = Annotated[int, Selector()]
TriggerSource = Literal["CHAN1", "CHAN2", "CHAN3", "CHAN4", "AUX", "LINE"]
LevelSource = Annotated[TriggerSource, Selector()]
TriggerSlope = Literal["POS", "NEG"]
TriggerSweep = Literal["AUTO", "TRIG"]
AdcResolution = Literal[
    "BITS10",
    "BITS11",
    "BITS12",
    "BITS13",
    "BITS14",
    "BITS15",
    "BITS16",
    "BITS16_4",
    "BITS16_2",
]
AcquisitionMode = Literal["RTIM"]
TimeReference = Literal["LEFT", "CENTER", "RIGHT"]
WaveformFormat = Literal["ASC", "BYTE", "WORD"]
WaveformType = Literal["RAW"]

AS_IS = "As is"
"""GUI option that leaves the setting of the instrument unchanged."""

TRIGGER_SLOPES: dict[str, str] = {AS_IS: "", "Rising": "POS", "Falling": "NEG"}

TRIGGER_SOURCES: dict[str, str] = {
    AS_IS: "",
    "CHAN1": "CHAN1",
    "CHAN2": "CHAN2",
    "CHAN3": "CHAN3",
    "CHAN4": "CHAN4",
    "AUX": "AUX",
    "LINE": "LINE",
}

# Time range type -> the timebase command it sets
TIME_RANGE_TYPES: dict[str, str] = {"Time range in s": "range", "Time scale in s/div": "scale"}

# Voltage range type -> the channel command it sets
VOLTAGE_RANGE_TYPES: dict[str, str] = {"Voltage range in V": "range", "Voltage scale in V/div": "scale"}

ACQUISITIONS: dict[str, str] = {"Continuous": "continuous", "Single": "single"}

SAMPLING_RATES: list[str] = ["10e+3", "100e+3", "1e+6", "10e+6", "100e+6", "1e+9", "5e+9", "10e+9", "16e+9"]

# ADC resolution: a higher resolution costs sampling rate and bandwidth
ADC_RESOLUTIONS: dict[str, str] = {
    "10 Bits (16 GSa or Manual)": "BITS10",
    "11 Bits (6.4 GSa)": "BITS11",
    "12 Bits (3.2 GSa)": "BITS12",
    "13 Bits (1.6 GSa)": "BITS13",
    "14 Bits (800 MSa)": "BITS14",
    "15 Bits (400 MSa)": "BITS15",
    "16 Bits (200 MSa)": "BITS16",
    "16 Bits (100 MSa)": "BITS16_4",
    "16 Bits (50 MSa)": "BITS16_2",
}

AVERAGES: list[str] = ["None", "2", "4", "8", "16", "32", "64", "128", "256", "512", "1024"]

CHANNEL_RANGES: list[str] = ["4e-2", "8e-2", "2e-1", "4e-1", "8e-1", "2", "4", "8", "20", "40", "80", "200"]

CHANNELS: range = range(1, 5)
"""The analog channels offered in the GUI."""

POLL_INTERVAL = 0.2
"""Seconds between two status queries; the trigger timeout is a multiple of it."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def to_float(key: str, text: Any) -> float:  # noqa: ANN401 - a GUI value of any type
    """Convert a GUI value to float, or raise a ValueError naming the field."""
    try:
        return float(text)
    except (TypeError, ValueError) as e:
        msg = f"{key} must be a number, not '{text}'."
        raise ValueError(msg) from e


class Device(EmptyDevice):
    """Driver for the Keysight Infiniium EXR, MXR and UXR oscilloscopes; main functions only."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "EXRxxxA"

        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]  # True to plot data
        self.savetype = [True]  # True to save data

        self.port_manager = True
        self.port_types = ["USB"]
        self.port_identifications = ["Keysight,EXR*"]

        self.port_properties = {
            "timeout": 10.0,
            "delay": 1.0,
        }

        # GUI parameters, converted and checked in configure()
        self.gui_parameters: dict[str, Any] = {}
        self.channels: list[int] = []
        self.trigger_source: str = ""
        self.trigger_slope: str = ""
        self.trigger_level: float = 0.0
        self.trigger_level_fifty_percent: bool = False
        self.trigger_delay: float = 0.0
        self.trigger_timeout: float = 2.0
        self.time_range_type: str = "range"
        self.time_range_value: float = 5e-4
        self.time_offset: float | None = 0.0
        self.sample_rate: float = 10e3
        self.adc_resolution: str = "BITS10"
        self.acquisition: str = "continuous"
        self.average_count: int | None = None
        self.voltage_range_type: str = "range"
        self.channel_ranges: dict[int, float] = {}
        self.channel_offsets: dict[int, float | None] = {}

        # measured data
        self.timecode: np.ndarray = np.zeros(0)
        self.voltages: np.ndarray = np.zeros((0, 0))

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        gui_parameters: dict[str, Any] = {
            "SweepMode": ["None"],
            "TriggerSlope": list(TRIGGER_SLOPES),
            "TriggerSource": list(TRIGGER_SOURCES),
            "TriggerLevel": 0,
            "TriggerDelay": 0,
            "TriggerTimeout": 2,
            "TimeRange": list(TIME_RANGE_TYPES),
            "TimeRangeValue": 5e-4,
            "TimeOffsetValue": 0.0,
            "SamplingRate": SAMPLING_RATES,
            "SamplingRateType": ["Samples per s"],
            "ADCResolution": list(ADC_RESOLUTIONS),
            "Acquisition": list(ACQUISITIONS),
            "Average": AVERAGES,
            "VoltageRange": list(VOLTAGE_RANGE_TYPES),
        }

        for i in CHANNELS:
            gui_parameters[f"Channel{i}"] = i == 1
            gui_parameters[f"Channel{i}_Name"] = f"CH{i}"
            gui_parameters[f"Channel{i}_Range"] = CHANNEL_RANGES
            gui_parameters[f"Channel{i}_Offset"] = 0.0

        return gui_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set one returned variable per selected channel."""
        self.gui_parameters = parameters

        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]
        self.savetype = [True]

        self.channels = []
        for i in CHANNELS:
            if parameters.get(f"Channel{i}", i == 1):
                self.channels.append(i)
                self.variables.append(f"CH{i} {parameters.get(f'Channel{i}_Name', f'CH{i}')}")
                self.units.append("V")
                self.plottype.append(True)
                self.savetype.append(True)

    def initialize(self) -> None:
        """Clear the status and select the waveform transfer format."""
        # The driver does not reset the instrument, so that the user can change options manually.
        self.clear_status()

        # ASCII instead of BYTE or WORD: BYTE and WORD would transfer the data much quicker, but the values would
        # have to be converted before use.
        self.set_waveform_format("ASC")

        # only the true sampling points, without interpolation
        self.set_waveform_type("RAW")

    def configure(self) -> None:  # noqa: C901, PLR0912 - one block per GUI setting, in the order they are sent
        """Convert and check the GUI values, then write them to the instrument."""
        self._read_gui_parameters()

        # Acquisition
        self.set_acquisition_mode("RTIM")  # real time acquisition

        if self.average_count is None:
            self.set_averaging(False)
        else:
            self.set_averaging(True)
            self.set_average_count(self.average_count)

        # memory depth AUTO gives priority to the sampling rate
        self.set_memory_depth_auto()

        if self.adc_resolution == "BITS10":
            # the memory depth adjusts to the sampling rate; a sampling rate can be set with 10 bits only
            self.set_sample_rate(self.sample_rate)
        else:
            self.set_sample_rate_auto()

        self.set_adc_resolution(self.adc_resolution)  # type: ignore[arg-type]  # checked by lookup()

        self.set_time_reference("CENTER")

        # Trigger
        if self.trigger_source:
            self.set_trigger_source(self.trigger_source)  # type: ignore[arg-type]  # checked by lookup()
            self.set_trigger_level(self.trigger_source, self.trigger_level)  # type: ignore[arg-type]

        if self.trigger_level_fifty_percent:
            self.set_trigger_level_fifty_percent()

        if self.trigger_slope:
            self.set_trigger_slope(self.trigger_slope)  # type: ignore[arg-type]  # checked by lookup()

        # a trigger delay helps when the scope is combined with other instruments in a sequence
        self.set_trigger_delay(self.trigger_delay)

        self.set_trigger_sweep("TRIG")

        # Time range
        if self.time_range_type == "range":
            self.set_time_range(self.time_range_value)
        else:
            self.set_time_scale(self.time_range_value)

        if self.time_offset is not None:
            self.set_time_offset(self.time_offset)

        # only the selected channels are displayed
        for i in CHANNELS:
            if i in self.channels:
                self.set_channel_display(i, True)
                if self.voltage_range_type == "range":
                    self.set_channel_range(i, self.channel_ranges[i])
                else:
                    self.set_channel_scale(i, self.channel_ranges[i])
                channel_offset = self.channel_offsets[i]
                if channel_offset is not None:
                    self.set_channel_offset(i, channel_offset)
            else:
                self.set_channel_display(i, False)

    def measure(self) -> None:
        """Start the acquisition, wait for it and read the waveforms of the selected channels."""
        if self.acquisition == "continuous":
            # reset the averaging counter; done without averaging too, as before
            self.clear_display()
            time.sleep(0.3)

        if self.acquisition == "single":
            self.run_single()
        else:
            self.run_continuous()

        time.sleep(self.trigger_delay)
        if not self._wait_for_acquisition():
            return

        if self.acquisition == "continuous":
            self.stop_acquisition()

        time.sleep(0.2)
        # the preamble describes the stored waveform: format, type, points, count, x increment, x origin, ...
        preamble = self.get_waveform_preamble()
        number_of_points = int(preamble[2])
        x_increment = float(preamble[4])
        x_origin = float(preamble[5])

        self.timecode = x_origin + x_increment * np.arange(number_of_points)
        self.voltages = np.zeros((number_of_points, len(self.channels)))

        for column, channel in enumerate(self.channels):
            self.set_waveform_channel(channel)
            data = self.fetch_waveform()
            self._wait_for_operation_complete()
            self.voltages[:, column] = data[:number_of_points]

    def call(self) -> list[Any]:
        """Return the time and the voltages of the selected channels."""
        return [self.timecode] + [self.voltages[:, i] for i in range(self.voltages.shape[1])]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def clear_status(self) -> None:
        """Clear all event registers and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command
    def set_waveform_format(self, waveform_format: WaveformFormat) -> None:
        """Set the data format of the waveform transfer; fetch_waveform reads ASC only."""
        self.port.write(f":WAV:FORM {waveform_format}")

    @command
    def set_waveform_type(self, waveform_type: WaveformType) -> None:
        """Set the waveform type of the transfer; RAW transfers the true sampling points without interpolation."""
        self.port.write(f":WAV:TYPE {waveform_type}")

    @command
    def set_acquisition_mode(self, acquisition_mode: AcquisitionMode) -> None:
        """Set the acquisition mode; RTIM is real time acquisition."""
        self.port.write(f":ACQ:MODE {acquisition_mode}")

    @command
    def set_averaging(self, averaging: bool) -> None:
        """Switch the averaging of triggered acquisitions on or off."""
        self.port.write(f":ACQ:AVER {'ON' if averaging else 'OFF'}")

    @command
    def set_average_count(self, average_count: int) -> None:
        """Set the number of triggered acquisitions that are averaged."""
        self.port.write(f":ACQ:AVER:COUN {average_count}")

    @command
    def set_memory_depth_auto(self) -> None:
        """Set the analog memory depth to AUTO, which gives priority to the sampling rate."""
        self.port.write(":ACQ:POIN:ANAL AUTO")

    @command
    def set_sample_rate(self, sample_rate: SamplesPerSecond) -> None:
        """Set the analog sampling rate; allowed with the 10 bit ADC resolution only."""
        self.port.write(f":ACQ:SRAT:ANAL {sample_rate}")

    @command
    def set_sample_rate_auto(self) -> None:
        """Set the analog sampling rate to AUTO."""
        self.port.write(":ACQ:SRAT:ANAL AUTO")

    @command
    def set_adc_resolution(self, adc_resolution: AdcResolution) -> None:
        """Set the ADC resolution; a higher resolution reduces the sampling rate and the bandwidth."""
        self.port.write(f":ACQ:ADCR {adc_resolution}")

    @command
    def set_time_reference(self, time_reference: TimeReference) -> None:
        """Set the timebase reference point on the screen."""
        self.port.write(f":TIM:REF {time_reference}")

    @command
    def set_trigger_source(self, trigger_source: TriggerSource) -> None:
        """Set the source of the edge trigger."""
        self.port.write(f":TRIG:EDGE:SOUR {trigger_source}")

    @command
    def set_trigger_level(self, level_source: LevelSource, trigger_level: Volts) -> None:
        """Set the trigger level of a trigger source."""
        self.port.write(f":TRIG:LEV {level_source},{trigger_level}")

    @command
    def set_trigger_level_fifty_percent(self) -> None:
        """Set the trigger level to 50 % of the signal."""
        self.port.write(":TRIG:LEV:FIFT")

    @command
    def set_trigger_slope(self, trigger_slope: TriggerSlope) -> None:
        """Set the slope of the edge trigger: POS rising, NEG falling."""
        self.port.write(f":TRIG:EDGE:SLOP {trigger_slope}")

    @command
    def set_trigger_delay(self, trigger_delay: Seconds) -> None:
        """Set the trigger delay time."""
        self.port.write(f":TRIG:DEL:TDEL:TIME {trigger_delay}")

    @command
    def set_trigger_sweep(self, trigger_sweep: TriggerSweep) -> None:
        """Set the trigger sweep mode: AUTO or TRIG (triggered)."""
        self.port.write(f":TRIG:SWE {trigger_sweep}")

    @command
    def set_time_range(self, time_range: Seconds) -> None:
        """Set the full-scale horizontal time range."""
        self.port.write(f":TIM:RANG {time_range}")

    @command
    def set_time_scale(self, time_scale: SecondsPerDivision) -> None:
        """Set the horizontal time scale per division."""
        self.port.write(f":TIM:SCAL {time_scale}")

    @command
    def set_time_offset(self, time_offset: Seconds) -> None:
        """Set the time offset (position) of the timebase."""
        self.port.write(f":TIM:POS {time_offset}")

    @command
    def set_channel_display(self, channel: Channel, channel_display: bool) -> None:
        """Switch the display of a channel on or off."""
        self.port.write(f":CHAN{channel}:DISP {'ON' if channel_display else 'OFF'}")

    @command
    def set_channel_range(self, channel: Channel, channel_range: Volts) -> None:
        """Set the full-scale vertical range of a channel."""
        self.port.write(f":CHAN{channel}:RANG {channel_range}")

    @command
    def set_channel_scale(self, channel: Channel, channel_scale: VoltsPerDivision) -> None:
        """Set the vertical scale per division of a channel."""
        self.port.write(f":CHAN{channel}:SCAL {channel_scale}")

    @command
    def set_channel_offset(self, channel: Channel, channel_offset: Volts) -> None:
        """Set the vertical offset of a channel."""
        self.port.write(f":CHAN{channel}:OFFS {channel_offset}")

    @command
    def clear_display(self) -> None:
        """Clear the display and reset the averaging counter."""
        self.port.write(":CDIS")

    @command
    def run_single(self) -> None:
        """Start a single acquisition."""
        self.port.write(":SING")

    @command
    def run_continuous(self) -> None:
        """Start continuous acquisitions."""
        self.port.write(":RUN")

    @command
    def stop_acquisition(self) -> None:
        """Stop the acquisition."""
        self.port.write(":STOP")

    @command(returns=("acquisition_done",), reads="state")
    def is_acquisition_done(self) -> bool:
        """Return whether the acquisition is done; with averaging only after all averages were taken."""
        return int(self.port.query(":ADER?")) != 0

    @command(returns=("operation_complete",), reads="state")
    def get_operation_complete(self) -> bool:
        """Return whether all pending operations are complete (*OPC?)."""
        return int(self.port.query("*OPC?")) != 0

    @command(returns=("waveform_preamble",), reads="last")
    def get_waveform_preamble(self) -> list[str]:
        """Return the fields of the waveform preamble, which describes the stored waveform."""
        self.port.write(":WAV:PRE?")
        time.sleep(0.2)
        return self.port.read().split(",")

    @command
    def set_waveform_channel(self, waveform_channel: int) -> None:
        """Select the channel whose waveform fetch_waveform reads."""
        self.port.write(f":WAV:SOUR CHAN{waveform_channel}")

    @command(returns=("voltage",), reads="last")
    def fetch_waveform(self) -> Voltages:
        """Return the voltages of the waveform of the selected channel (ASC format)."""
        # *OPC sets the operation complete bit after the transfer, which get_operation_complete polls
        self.port.write(":WAV:DATA?;*OPC")
        time.sleep(0.2)  # give the scope time to prepare the waveform data
        fields = self.port.read().split(",")
        return np.array([field for field in fields if field.strip()], dtype=float)

    # --- Helpers ---

    def _read_gui_parameters(self) -> None:
        """Convert and check the GUI parameters."""
        parameters = self.gui_parameters

        if len(self.channels) == 0:
            msg = "Please select at least one channel to be read out."
            raise ValueError(msg)

        self.trigger_source = lookup(TRIGGER_SOURCES, "Trigger source", parameters.get("TriggerSource", AS_IS))
        self.trigger_slope = lookup(TRIGGER_SLOPES, "Trigger slope", parameters.get("TriggerSlope", AS_IS))

        trigger_level = parameters.get("TriggerLevel", 0)
        if self.trigger_source:
            self.trigger_level = to_float("Trigger level", trigger_level)
        # As before, only a numeric 0 (e.g. from a pysweepme script) selects the 50 % level; the Scope module
        # passes the level as text, so there a level of 0 V is set.
        self.trigger_level_fifty_percent = trigger_level == 0

        self.trigger_delay = to_float("Trigger delay", parameters.get("TriggerDelay", 0))

        self.trigger_timeout = to_float("Trigger timeout", parameters.get("TriggerTimeout", 2))
        # multiplied by 10 to compare in integers
        if int(10 * self.trigger_timeout) % 2 != 0:
            msg = f"Trigger timeout can only be set in steps of 0.2 s, not {self.trigger_timeout} s."
            raise ValueError(msg)

        self.time_range_type = lookup(TIME_RANGE_TYPES, "Time range", parameters.get("TimeRange", "Time range in s"))
        self.time_range_value = to_float("Time range value", parameters.get("TimeRangeValue", 5e-4))

        time_offset = parameters.get("TimeOffsetValue", 0.0)
        # an empty field leaves the offset as is: the instrument refused the empty command the driver sent before
        self.time_offset = None if time_offset in (AS_IS, "") else to_float("Time offset", time_offset)

        self.adc_resolution = lookup(
            ADC_RESOLUTIONS,
            "ADC resolution",
            parameters.get("ADCResolution", "10 Bits (16 GSa or Manual)"),
        )
        if self.adc_resolution == "BITS10":
            self.sample_rate = to_float("Sampling rate", parameters.get("SamplingRate", SAMPLING_RATES[0]))

        self.acquisition = lookup(ACQUISITIONS, "Acquisition", parameters.get("Acquisition", "Continuous"))

        average = parameters.get("Average", "None")
        if average == "None":
            self.average_count = None
        else:
            try:
                self.average_count = int(average)
            except (TypeError, ValueError) as e:
                msg = f"Average must be 'None' or a whole number, not '{average}'."
                raise ValueError(msg) from e

        self.voltage_range_type = lookup(
            VOLTAGE_RANGE_TYPES,
            "Voltage range",
            parameters.get("VoltageRange", "Voltage range in V"),
        )

        self.channel_ranges = {}
        self.channel_offsets = {}
        for i in self.channels:
            self.channel_ranges[i] = to_float(f"Channel {i} range", parameters.get(f"Channel{i}_Range", "4e-2"))
            offset = parameters.get(f"Channel{i}_Offset", 0.0)
            # an empty field leaves the offset as is: the instrument refused the empty command the driver sent before
            self.channel_offsets[i] = None if offset in (AS_IS, "") else to_float(f"Channel {i} offset", offset)

    def _wait_for_acquisition(self) -> bool:
        """Wait until the acquisition is done; False if the run was stopped, a TimeoutError after the timeout."""
        max_count = int(round(self.trigger_timeout, 1) * 5)
        trigger_counter = 0
        while True:
            # with averaging, the acquisition is done only when all averages have been taken
            acquisition_done = self.is_acquisition_done()
            debug(f"Acquisition done: {acquisition_done}")
            if acquisition_done:
                return True
            if trigger_counter >= max_count:
                self.stop_acquisition()
                if self.average_count is None:
                    msg = "Oscilloscope could not trigger before timeout."
                else:
                    msg = "Oscilloscope could not trigger for sufficient averaging samples before timeout."
                raise TimeoutError(msg)
            if self.is_run_stopped():
                self.stop_acquisition()
                return False
            trigger_counter += 1
            time.sleep(POLL_INTERVAL)

    def _wait_for_operation_complete(self) -> None:
        """Poll *OPC? until the waveform transfer is complete, for at most 5 s."""
        poll_counter = 0
        while not self.get_operation_complete() and poll_counter < 25:  # noqa: PLR2004 - 25 polls of 0.2 s
            poll_counter += 1
            time.sleep(POLL_INTERVAL)
