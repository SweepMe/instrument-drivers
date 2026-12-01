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
# * Module: Scope
# * Instrument: Rohde&Schwarz RTx

from __future__ import annotations

import time
from typing import Any, Literal

import numpy as np
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# device_communication key, shared with SpectrumAnalyzer-Rohde&Schwarz_RTx: while it is set for a port, this driver
# starts the acquisitions there, so that the FFT driver does not start a second one.
ACQUISITION_KEY = "Rohde&Schwarz_RTx acquisition started by Scope"

# Time after which the user is told that the driver is still waiting for the acquisition
WAITING_NOTICE_TIME = 10.0

# Quantities of the communication commands. They become Annotated[float, Unit(...)] once the driver requires a
# pysweepme with the driver API (pysweepme.commands); until then they are plain types, so that older SweepMe! versions
# can still load the driver.
Seconds = float
SecondsPerDivision = float
Volts = float
Divisions = float
SamplesPerSecond = float

# The input channel a command addresses, 1 to 4. It becomes a Selector() with the driver API.
Channel = int

# Fixed choices of the communication commands, in the spelling the instrument expects.
DataFormat = Literal["ASC", "REAL,32", "INT,8", "INT,16"]
ByteOrder = Literal["LSBF", "MSBF"]
TriggerMode = Literal["AUTO", "NORM", "FRE"]
TriggerSource = Literal["CHAN1", "CHAN2", "CHAN3", "CHAN4", "EXT", "SBUS", "LINE"]
TriggerLevelSource = Literal[1, 2, 3, 4, 5]
TriggerType = Literal[
    "EDGE",
    "GLIT",
    "WIDT",
    "RUNT",
    "WIND",
    "TIM",
    "INT",
    "SLEW",
    "STAT",
    "PATT",
    "ANED",
    "SERP",
    "TV",
    "SETH",
    "NFC",
    "CDR",
]
EdgeSlope = Literal["POS", "NEG", "EITH"]
ExternalTriggerSlope = Literal["POS", "NEG"]
Coupling = Literal["DC", "DCLimit", "AC"]
RecordLengthMode = Literal["RES", "RECL"]
DecimationMode = Literal["SAMP", "PDET", "HRES", "RMS"]


class Device(EmptyDevice):
    """Device class for the Rohde&Schwarz RTx Oscilloscopes."""

    def __init__(self) -> None:
        """Initialize the Device Class."""
        super().__init__()

        self.shortname = "RTx"
        self.port_string: str = ""

        # Communication Parameters
        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP", "USB"]
        self.port_properties = {
            "timeout": 2.0,
        }

        # SweepMe Parameters
        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]  # True to plot data
        self.savetype = [True]  # True to save data

        self.number_of_channels: int = 4

        # Measurement Parameters
        self.sweepmode: str = "None"

        # GUI options mapped to the instrument commands
        self.trigger_sources: dict[str, TriggerSource] = {
            "Channel 1": "CHAN1",
            "Channel 2": "CHAN2",
            "Channel 3": "CHAN3",
            "Channel 4": "CHAN4",
            "External": "EXT",
            "Serial bus": "SBUS",
            "Line": "LINE",
        }
        self.trigger_slopes: dict[str, ExternalTriggerSlope] = {
            "Rising": "POS",
            "Falling": "NEG",
        }
        self.trigger_couplings: dict[str, Coupling] = {
            "DC": "DC",
            "DCLimit": "DCLimit",
            "AC": "AC",
        }
        self.couplings: dict[str, Coupling] = {
            "DC 50 Ohm": "DC",
            "DC 1 MOhm": "DCLimit",
            "AC 1 MOhm": "AC",
        }

        self.data_format: DataFormat = "ASC"

        # Trigger
        self.trigger_source: str = "As is"
        self.trigger_source_levels: dict[str, TriggerLevelSource] = {
            "Channel 1": 1,
            "Channel 2": 2,
            "Channel 3": 3,
            "Channel 4": 4,
            "External": 5,
        }
        self.trigger_coupling: str = "As is"
        self.trigger_slope: str = "As is"
        self.trigger_level: str = "As is"

        # Timing
        self.time_range: str = "As is"
        self.time_range_value: str = "1e-3"
        self.time_offset_value: str = "0.0"
        self.time_values: np.ndarray = np.array([])

        self.acquisition_mode: str = "As is"
        self.average: str = "As is"
        self.sampling_rate_type: str = "As is sampling rate"
        self.sampling_rate: str = "As is"

        # Channels
        self.channels: list[int] = []
        self.channel_names: dict[int, str] = {}
        self.channel_ranges: dict[int, str] = {}
        self.channel_offsets: dict[int, str] = {}
        self.channel_couplings: dict[int, str] = {}
        self.channel_impedances: dict[int, str] = {}
        self.channel_data: list[np.ndarray] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI parameters of the Scope module."""
        new_parameters: dict[str, Any] = {
            "SweepMode": ["None", "Time range in s", "Time scale in s/div", "Time offset in s"],
            "TriggerSlope": ["As is", "Rising", "Falling"],
            "TriggerSource": [
                "As is",
                "Channel 1",
                "Channel 2",
                "Channel 3",
                "Channel 4",
                "External",
                "Line",
                "Serial bus",
                "Software",
            ],
            "TriggerCoupling": ["As is", "DC", "DCLimit", "AC"],
            "TriggerLevel": "As is",
            "Acquisition": ["As is", "Continuous", "Single"],
            "Average": ["As is", "1", "2", "4", "8", "16", "32", "64", "128", "256", "512", "1024"],
            "SamplingRateType": [
                "As is sampling rate",
                "Auto sampling rate",
                "Sampling rate in Sa/s:",
                "Sample resolution in s:",
                "Samples per time range:",
            ],
            "TimeRange": ["As is", "Time range in s:", "Time scale in s/div:"],
        }

        if parameters.get("SamplingRateType", "As is sampling rate") not in (
            "As is sampling rate",
            "Auto sampling rate",
        ):
            new_parameters["SamplingRate"] = "As is"

        if parameters.get("TimeRange", "As is") != "As is":
            new_parameters["TimeRangeValue"] = 1e-3
            new_parameters["TimeOffsetValue"] = 0.0

        for i in range(1, self.number_of_channels + 1):
            new_parameters[f"Channel{i}"] = False

            if parameters.get(f"Channel{i}", False):
                new_parameters[f"Channel{i}_Name"] = f"Ch{i}"
                new_parameters[f"Channel{i}_Range"] = ["As is", "1"]
                new_parameters[f"Channel{i}_Offset"] = "As is"
                new_parameters[f"Channel{i}_Impedance"] = ["As is", "50 Ohm"]
                new_parameters[f"Channel{i}_Coupling"] = ["As is", *self.couplings.keys()]

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and update the output variables."""
        self.port_string = parameters.get("Port", "")
        self.sweepmode = parameters.get("SweepMode", "None")

        self.trigger_source = parameters.get("TriggerSource", "As is")
        self.trigger_coupling = parameters.get("TriggerCoupling", "As is")
        self.trigger_slope = parameters.get("TriggerSlope", "As is")
        self.trigger_level = str(parameters.get("TriggerLevel", "As is")).strip()

        self.time_range = parameters.get("TimeRange", "As is")
        if self.time_range != "As is":
            self.time_range_value = str(parameters.get("TimeRangeValue", "1e-3")).strip()
            self.time_offset_value = str(parameters.get("TimeOffsetValue", "0.0")).strip()

        self.acquisition_mode = parameters.get("Acquisition", "As is")
        self.average = parameters.get("Average", "As is")
        self.sampling_rate_type = parameters.get("SamplingRateType", "As is sampling rate")
        self.sampling_rate = str(parameters.get("SamplingRate", "As is")).strip()

        # The output variables are rebuilt on every call, because this method is called on every GUI change
        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]
        self.savetype = [True]

        self.channels = []
        self.channel_names = {}
        self.channel_ranges = {}
        self.channel_offsets = {}
        self.channel_couplings = {}
        self.channel_impedances = {}

        for i in range(1, self.number_of_channels + 1):
            if not parameters.get(f"Channel{i}", False):
                continue

            self.channels.append(i)
            self.channel_names[i] = parameters.get(f"Channel{i}_Name", f"Ch{i}")
            self.channel_ranges[i] = str(parameters.get(f"Channel{i}_Range", "As is")).strip()
            self.channel_offsets[i] = str(parameters.get(f"Channel{i}_Offset", "As is")).strip()
            self.channel_couplings[i] = parameters.get(f"Channel{i}_Coupling", "As is")
            self.channel_impedances[i] = parameters.get(f"Channel{i}_Impedance", "As is")

            self.variables.append(f"{self.trigger_sources[f'Channel {i}']} {self.channel_names[i]}")
            self.units.append("V")
            self.plottype.append(True)
            self.savetype.append(True)

    def initialize(self) -> None:
        """Clear the status and verify the input values."""
        # do not use "SYST:PRES" as it will destroy all settings which is in conflict with using 'As is'
        self.clear_status()

        if self.time_range != "As is":
            self._check_float(self.time_range_value, "time range")
            if float(self.time_range_value) <= 0.0:
                msg = f"Time range must be a positive number, but is {self.time_range_value}."
                raise ValueError(msg)

            self._check_float(self.time_offset_value, "time offset")

        if self.trigger_source in self.trigger_source_levels and self.trigger_level not in ("", "As is"):
            self._check_float(self.trigger_level, "trigger level")

        if self.sampling_rate_type not in ("As is sampling rate", "Auto sampling rate") and self.sampling_rate not in (
            "",
            "As is",
        ):
            self._check_float(self.sampling_rate, "sampling rate")

        for channel in self.channels:
            if self.channel_ranges[channel] != "As is":
                self._check_float(self.channel_ranges[channel], f"range of channel {channel}")
            if self.channel_offsets[channel] != "As is":
                self._check_float(self.channel_offsets[channel], f"offset of channel {channel}")

    def configure(self) -> None:
        """Configure the measurement."""
        self.set_data_format(self.data_format)
        if self.data_format == "INT,16":
            # only relevant for the high-definition mode, LSBFirst | MSBFirst, default = LSBF
            self.set_byte_order("LSBF")

        self.set_display_update(True)

        self._configure_time_range()
        self._configure_trigger()

        # Modes
        # RUNContinous -> Starts the continuous acquisition, same like RUN
        # RUN -> Starts the continuous acquisition.
        # RUNSingle -> Starts a defined number of acquisition cycles. The number of cycles is set with ACQuire:COUNt.
        # SINGle -> Starts a defined number of acquisition cycles. The number of cycles is set with ACQuire:COUNt.
        # STOP -> Stops the running acquisition.
        if self.acquisition_mode == "Continuous":
            self.run_continuous()
        if self.acquisition_mode == "Single":
            self.stop_acquisition()  # we stop any acquisition to perform a single run during measure
            self.device_communication[f"{ACQUISITION_KEY} {self.port_string}"] = True
        else:
            # reconfigure() can switch from Single to another mode without unconfigure(), so the FFT driver must start
            # its acquisitions again
            self.device_communication.pop(f"{ACQUISITION_KEY} {self.port_string}", None)

        if self.average != "As is":
            self.set_acquisition_count(int(self.average))

        self._configure_sample_rate()

        # here all channels that are not selected are switched off as they may be activated from the last run
        for channel in range(1, self.number_of_channels + 1):
            if channel not in self.channels:
                self.set_channel_enabled(channel, False)

        # now we switch on and configure the channels that have to be used
        for channel in self.channels:
            self._configure_channel(channel)

        # let's make sure all previous commands are processed
        self.wait_for_operation_complete()

    def apply(self) -> None:
        """Apply the sweep value."""
        if self.sweepmode == "None":
            return

        value = float(self.value)

        if self.sweepmode == "Time range in s":
            self.set_time_range(value)

        elif self.sweepmode == "Time scale in s/div":
            self.set_time_scale(value)

        elif self.sweepmode == "Time offset in s":
            self.set_time_offset(value)

    def measure(self) -> None:
        """Start the measurement."""
        # resets the averaging immediately, done to collect fresh data
        self.reset_averaging()

        if self.acquisition_mode != "Single":
            if self.trigger_source == "Software":
                self.force_trigger()
            self.wait_for_operation_complete()
            return

        # A single acquisition can take longer than the port timeout, so its end is polled instead of awaited with *OPC?
        self.get_event_status()  # reading the register clears it
        self.run_single()
        if self.trigger_source == "Software":
            self.force_trigger()
        self.set_operation_complete()
        self._wait_for_operation_complete_event()

    def read_result(self) -> None:
        """Read the measurement result."""
        self.channel_data = [self.fetch_waveform(channel) for channel in self.channels]

        if self.channels:
            x_start, x_stop, record_length = self.fetch_waveform_header(self.channels[0])
            self.time_values = np.linspace(x_start, x_stop, record_length)
        else:
            self.time_values = np.array([])

    def call(self) -> list[Any]:
        """Return the measurement result."""
        return [self.time_values, *self.channel_data]

    def unconfigure(self) -> None:
        """Hand the start of acquisitions back to an FFT driver in another branch."""
        self.device_communication.pop(f"{ACQUISITION_KEY} {self.port_string}", None)

    """ here, communication commands are wrapped into python convenience functions """

    def get_identification(self) -> str:
        """Return the identification of the instrument."""
        return str(self.port.query("*IDN?"))

    def clear_status(self) -> None:
        """Clear the status registers and the error queue."""
        self.port.write("*CLS")

    def wait_for_operation_complete(self) -> None:
        """Wait until all previous commands are processed."""
        self.port.query("*OPC?")

    def set_operation_complete(self) -> None:
        """Set the operation complete bit of the event status register once all pending operations are finished."""
        self.port.write("*OPC")

    def get_event_status(self) -> int:
        """Return and clear the standard event status register."""
        return int(self.port.query("*ESR?"))

    def get_error_count(self) -> int:
        """Return the number of entries in the error queue."""
        return int(self.port.query("SYST:ERR:COUN?"))

    def get_error_codes(self) -> list[str]:
        """Return the codes of all entries in the error queue and clear it."""
        return [code.strip() for code in str(self.port.query("SYST:ERR:CODE:ALL?")).split(",")]

    def read_errors(self) -> None:
        """Print all entries of the error queue to the debug."""
        if self.get_error_count() > 0:
            for error_code in self.get_error_codes():
                debug("Scope R&S RTx error:", error_code)

    def set_data_format(self, data_format: DataFormat) -> None:
        """Set the data format of the waveform transfer."""
        self.port.write(f"FORM:DATA {data_format}")

    def set_byte_order(self, byte_order: ByteOrder) -> None:
        """Set the byte order of binary waveform data."""
        self.port.write(f"FORM:BORD {byte_order}")

    def set_display_update(self, display_update: bool) -> None:
        """Switch the display update during remote control on (True) or off (False)."""
        self.port.write(f"SYST:DISP:UPD {'ON' if display_update else 'OFF'}")

    def set_time_range(self, time_range: Seconds) -> None:
        """Set the acquisition time across all horizontal divisions."""
        self.port.write(f"TIM:RANG {time_range}")

    def get_time_range(self) -> Seconds:
        """Return the acquisition time across all horizontal divisions."""
        return float(self.port.query("TIM:RANG?"))

    def set_time_scale(self, time_scale: SecondsPerDivision) -> None:
        """Set the horizontal scale, the time per division."""
        self.port.write(f"TIM:SCAL {time_scale}")

    def get_time_scale(self) -> SecondsPerDivision:
        """Return the horizontal scale, the time per division."""
        return float(self.port.query("TIM:SCAL?"))

    def set_time_offset(self, time_offset: Seconds) -> None:
        """Set the time between the reference point and the trigger point."""
        self.port.write(f"TIM:HOR:POS {time_offset}")

    def get_time_offset(self) -> Seconds:
        """Return the time between the reference point and the trigger point."""
        return float(self.port.query("TIM:HOR:POS?"))

    def set_trigger_mode(self, trigger_mode: TriggerMode) -> None:
        """Set what the instrument does without a trigger: trigger repeatedly (AUTO), wait (NORM), or free run (FRE)."""
        self.port.write(f"TRIG1:MODE {trigger_mode}")

    def set_trigger_source(self, trigger_source: TriggerSource) -> None:
        """Set the source of the A-trigger."""
        self.port.write(f"TRIG1:SOUR {trigger_source}")

    def get_trigger_source(self) -> str:
        """Return the source of the A-trigger."""
        return str(self.port.query("TRIG1:SOUR?"))

    def set_trigger_level(self, level_source: TriggerLevelSource, trigger_level: Volts) -> None:
        """Set the trigger level of a source: 1 to 4 are the channels, 5 is the external trigger input."""
        self.port.write(f"TRIG1:LEV{level_source} {trigger_level:1.3e}")

    def get_trigger_level(self, level_source: TriggerLevelSource) -> Volts:
        """Return the trigger level of a source: 1 to 4 are the channels, 5 is the external trigger input."""
        return float(self.port.query(f"TRIG1:LEV{level_source}?"))

    def set_trigger_type(self, trigger_type: TriggerType) -> None:
        """Set the trigger type of the A-trigger, ANED for the external trigger input."""
        self.port.write(f"TRIG1:TYPE {trigger_type}")

    def set_trigger_slope(self, trigger_slope: EdgeSlope) -> None:
        """Set the slope of the edge trigger."""
        self.port.write(f"TRIG1:EDGE:SLOP {trigger_slope}")

    def set_external_trigger_coupling(self, external_trigger_coupling: Coupling) -> None:
        """Set the coupling of the external trigger input."""
        self.port.write(f"TRIG1:ANED:COUP {external_trigger_coupling}")

    def set_external_trigger_slope(self, external_trigger_slope: ExternalTriggerSlope) -> None:
        """Set the slope of the external trigger input."""
        self.port.write(f"TRIG1:ANED:SLOP {external_trigger_slope}")

    def force_trigger(self) -> None:
        """Force an immediate trigger."""
        self.port.write("TRIG1:FORC")

    def run_continuous(self) -> None:
        """Start the continuous acquisition."""
        self.port.write("RUN")

    def run_single(self) -> None:
        """Start the number of acquisitions set with set_acquisition_count."""
        self.port.write("SING")

    def stop_acquisition(self) -> None:
        """Stop the running acquisition."""
        self.port.write("STOP")

    def set_acquisition_count(self, acquisition_count: int) -> None:
        """Set the number of acquisitions of a single run, which is also the number of averages."""
        self.port.write(f"ACQ:COUN {acquisition_count}")

    def get_acquisition_count(self) -> int:
        """Return the number of acquisitions of a single run, which is also the number of averages."""
        return int(float(self.port.query("ACQ:COUN?")))

    def reset_averaging(self) -> None:
        """Reset the averaging immediately."""
        self.port.write("ACQ:ARES:IMM")

    def set_record_length_mode(self, record_length_mode: RecordLengthMode) -> None:
        """Set whether the resolution (RES) or the record length (RECL) stays constant when the time scale changes."""
        self.port.write(f"ACQ:POIN:AUTO {record_length_mode}")

    def set_sample_rate(self, sample_rate: SamplesPerSecond) -> None:
        """Set the sample rate."""
        self.port.write(f"ACQ:SRR {sample_rate}")

    def get_sample_rate(self) -> SamplesPerSecond:
        """Return the sample rate."""
        return float(self.port.query("ACQ:SRR?"))

    def set_record_length(self, record_length: int) -> None:
        """Set the record length, the number of samples of one acquisition."""
        self.port.write(f"ACQ:POIN:VAL {record_length}")

    def get_record_length(self) -> int:
        """Return the record length, the number of samples of one acquisition."""
        return int(float(self.port.query("ACQ:POIN:VAL?")))

    def set_resolution(self, resolution: Seconds) -> None:
        """Set the resolution, the time between two samples."""
        self.port.write(f"ACQ:RES {resolution}")

    def get_resolution(self) -> Seconds:
        """Return the resolution, the time between two samples."""
        return float(self.port.query("ACQ:RES?"))

    def set_channel_enabled(self, channel: Channel, channel_enabled: bool) -> None:
        """Switch the channel on (True) or off (False)."""
        self.port.write(f"CHAN{channel}:STAT {'ON' if channel_enabled else 'OFF'}")

    def get_channel_enabled(self, channel: Channel) -> bool:
        """Return whether the channel is switched on."""
        return str(self.port.query(f"CHAN{channel}:STAT?")).strip().upper() in ("1", "ON")

    def set_decimation_mode(self, channel: Channel, decimation_mode: DecimationMode) -> None:
        """Set how the ADC samples of the channel are reduced to waveform points."""
        self.port.write(f"CHAN{channel}:TYPE {decimation_mode}")

    def set_channel_range(self, channel: Channel, channel_range: Volts) -> None:
        """Set the vertical range of the channel."""
        self.port.write(f"CHAN{channel}:RANG {channel_range}")

    def get_channel_range(self, channel: Channel) -> Volts:
        """Return the vertical range of the channel."""
        return float(self.port.query(f"CHAN{channel}:RANG?"))

    def set_channel_position(self, channel: Channel, channel_position: Divisions) -> None:
        """Set the vertical position of the channel."""
        self.port.write(f"CHAN{channel}:POS {channel_position}")

    def get_channel_position(self, channel: Channel) -> Divisions:
        """Return the vertical position of the channel."""
        return float(self.port.query(f"CHAN{channel}:POS?"))

    def set_channel_coupling(self, channel: Channel, channel_coupling: Coupling) -> None:
        """Set the coupling of the channel: DC with 50 Ohm (DC), DC with 1 MOhm (DCLimit), or AC with 1 MOhm (AC)."""
        self.port.write(f"CHAN{channel}:COUP {channel_coupling}")

    def get_channel_coupling(self, channel: Channel) -> str:
        """Return the coupling of the channel."""
        return str(self.port.query(f"CHAN{channel}:COUP?"))

    def fetch_waveform(self, channel: Channel) -> np.ndarray:
        """Return the waveform of the last acquisition of the channel."""
        answer = str(self.port.query(f"CHAN{channel}:DATA?"))
        return np.array(answer.split(","), dtype=float)

    def fetch_waveform_header(self, channel: Channel) -> tuple[Seconds, Seconds, int]:
        """Return start time, stop time, and record length of the last waveform of the channel."""
        header = str(self.port.query(f"CHAN{channel}:DATA:HEAD?")).split(",")
        return float(header[0]), float(header[1]), int(header[2])

    """ here, helper functions translate the GUI selection into communication commands """

    @staticmethod
    def _check_float(value: str, name: str) -> None:
        """Raise a ValueError with a user-readable message if the value is not a number."""
        try:
            float(value)
        except ValueError:
            msg = f"The {name} must be a number, but is '{value}'."
            raise ValueError(msg) from None

    def _configure_time_range(self) -> None:
        """Set the time range or time scale and the time offset as selected in the GUI."""
        if self.time_range == "As is":
            return

        if self.time_range.startswith("Time range"):
            self.set_time_range(float(self.time_range_value))
        elif self.time_range.startswith("Time scale"):
            self.set_time_scale(float(self.time_range_value))

        self.set_time_offset(float(self.time_offset_value))

    def _configure_trigger(self) -> None:
        """Set the trigger as selected in the GUI."""
        self.set_trigger_mode("NORM")  # measurement is only done if a trigger is received

        if self.trigger_source not in ("As is", "Software"):
            self.set_trigger_source(self.trigger_sources[self.trigger_source])

            if self.trigger_source in self.trigger_source_levels and self.trigger_level not in ("", "As is"):
                self.set_trigger_level(self.trigger_source_levels[self.trigger_source], float(self.trigger_level))

        if self.trigger_source == "External":
            self.set_trigger_type("ANED")  # ANalogEDge

            if self.trigger_coupling != "As is":
                self.set_external_trigger_coupling(self.trigger_couplings[self.trigger_coupling])

            if self.trigger_slope != "As is":
                self.set_external_trigger_slope(self.trigger_slopes[self.trigger_slope])

        else:
            self.set_trigger_type("EDGE")

            if self.trigger_slope != "As is":
                self.set_trigger_slope(self.trigger_slopes[self.trigger_slope])

    def _configure_sample_rate(self) -> None:
        """Set the sample rate as selected in the GUI."""
        if self.sampling_rate_type == "As is sampling rate":
            return

        if self.sampling_rate_type == "Auto sampling rate":
            self.set_record_length_mode("RES")

        elif self.sampling_rate not in ("", "As is"):
            if self.sampling_rate_type.startswith("Sampling rate"):
                self.set_sample_rate(float(self.sampling_rate))

            elif self.sampling_rate_type.startswith("Samples per time range"):
                self.set_record_length(int(float(self.sampling_rate)))

            elif self.sampling_rate_type.startswith("Sample resolution"):
                self.set_resolution(float(self.sampling_rate))

    def _configure_channel(self, channel: Channel) -> None:
        """Switch on the channel and set its properties as selected in the GUI."""
        self.set_decimation_mode(channel, "SAMP")
        self.set_channel_enabled(channel, True)

        if self.channel_ranges[channel] != "As is":
            self.set_channel_range(channel, float(self.channel_ranges[channel]))

        if self.channel_offsets[channel] != "As is":
            self.set_channel_position(channel, float(self.channel_offsets[channel]))

        if self.channel_couplings[channel] != "As is":
            self.set_channel_coupling(channel, self.couplings[self.channel_couplings[channel]])

        # Impedance can only be set if an active probe is connected. Otherwise, 1 MOhm is automatically set.
        if self.channel_impedances[channel] == "50 Ohm":
            # Use the DC coupling for 50 Ohm impedance. Other modes (DCLimit, ACLimit, GND) are untested.
            self.set_channel_coupling(channel, "DC")

    def _wait_for_operation_complete_event(self) -> None:
        """Poll the event status register until the single acquisition is complete.

        There is no timeout, because waiting long for a rare trigger is valid. Instead, the run stays abortable and the
        user is told once when the acquisition takes long. A stopped run also stops the armed acquisition.
        """
        start = time.time()
        is_notice_shown = False
        while not self.get_event_status() & 1:
            if self.is_run_stopped():
                self.stop_acquisition()
                return
            if not is_notice_shown and time.time() - start > WAITING_NOTICE_TIME:
                self.message_info("RTx Scope: Waiting for the acquisition to finish, check the trigger.")
                is_notice_shown = True
            time.sleep(0.05)
