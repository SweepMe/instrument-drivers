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

import re
import time
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme import debug
from pysweepme.commands import Elements, Label, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# device_communication key, shared with SpectrumAnalyzer-Rohde&Schwarz_RTx: while it is set for a port, this driver
# starts the acquisitions there, so that the FFT driver does not start a second one.
ACQUISITION_KEY = "Rohde&Schwarz_RTx acquisition started by Scope"

# Time after which the user is told that the driver is still waiting for the acquisition
WAITING_NOTICE_TIME = 10.0
# Pause between two polls of the event status register while a single acquisition runs
POLL_INTERVAL = 0.05
# Bit 0 of the event status register, set by *OPC once all preceding commands have been executed (appendix "Command
# sequence and synchronization" of the manuals)
OPERATION_COMPLETE_BIT = 1

# What the communication commands take and answer (checked by @command on every call). The spellings are the
# keywords of the R&S RTO1000/RTO2000 (user manual 1332.9725.02) and RTE1000 (user manual 1326.1032.02) "Remote
# control commands" chapters; the instrument accepts the short and the long form. Ranges are declared only where the
# three manuals state the same bounds for every model; what differs per model is checked in the command.
Channel = Annotated[int, Selector(), Range(1, 4)]  # CHANnel<m>, m = 1..4; a two-channel model refuses 3 and 4
# TRIGger<m>:LEVel<n>: n = 1..4 selects the level of channel 1 to 4, 5 the level of the external trigger input
TriggerInput = Annotated[int, Selector(), Range(1, 5), Label("Trigger input")]
Volts = Annotated[float, Unit("V")]
Seconds = Annotated[float, Unit("s")]
SecondsPerDivision = Annotated[float, Unit("s/div"), Label("Time scale")]
VoltsPerDivision = Annotated[float, Unit("V/div"), Label("Voltage scale")]
Divisions = Annotated[float, Unit("div")]
SamplesPerSecond = Annotated[float, Unit("Sa/s"), Label("Sample rate")]
Times = Annotated[np.ndarray, Elements(Seconds)]
Voltages = Annotated[np.ndarray, Elements(Volts)]
ChannelCoupling = Literal["DC", "DCLimit", "AC"]  # CHANnel<m>:COUPling: DC = 50 Ohm, DCLimit = 1 MOhm, AC = 1 MOhm
# TRIGger<m>:SOURce, the analog sources; LINE is documented for the RTE only and refused on other families
TriggerSource = Literal["CHAN1", "CHAN2", "CHAN3", "CHAN4", "EXTernanalog", "SBUS", "LINE"]
# TRIGger<m>:TYPE, the types all three manuals list; the driver configures only EDGE and ANEDge
TriggerType = Literal[
    "EDGE",
    "GLITch",
    "WIDTh",
    "RUNT",
    "WINDow",
    "TIMeout",
    "INTerval",
    "SLEWrate",
    "STATe",
    "PATTern",
    "ANEDge",
    "SERPattern",
    "TV",
]
TriggerSlope = Literal["POSitive", "NEGative", "EITHer"]  # TRIGger<m>:EDGE:SLOPe
ExternalTriggerSlope = Literal["POSitive", "NEGative"]  # TRIGger<m>:ANEDge:SLOPe
TriggerMode = Literal["AUTO", "NORMal", "FREerun"]  # TRIGger<m>:MODE
# FORMat[:DATA]; REAL,64 exists on the RTO2000 with firmware 5.60 only and is left out
DataFormat = Literal["ASCii", "REAL,32", "INT,8", "INT,16"]
ByteOrder = Literal["LSBFirst", "MSBFirst"]  # FORMat:BORDer
RecordLengthMode = Literal["RESolution", "RECLength"]  # ACQuire:POINts:AUTO
DecimationMode = Literal["SAMPle", "PDETect", "HRESolution", "RMS"]  # CHANnel<m>:TYPE
WaveformArithmetics = Literal["OFF", "ENVelope", "AVERage"]  # CHANnel<m>:ARIThmetics

# Scope module labels -> instrument keywords. The variable of a channel is named "CHAN<m> <name>" after this table, as
# in every earlier version of the driver.
TRIGGER_SOURCES: dict[str, TriggerSource] = {
    "Channel 1": "CHAN1",
    "Channel 2": "CHAN2",
    "Channel 3": "CHAN3",
    "Channel 4": "CHAN4",
    "External": "EXTernanalog",
    "Serial bus": "SBUS",
    "Line": "LINE",
}
# The trigger sources whose level TRIGger<m>:LEVel<n> can set, with their suffix n
TRIGGER_INPUTS: dict[str, int] = {"Channel 1": 1, "Channel 2": 2, "Channel 3": 3, "Channel 4": 4, "External": 5}
TRIGGER_SLOPES: dict[str, ExternalTriggerSlope] = {"Rising": "POSitive", "Falling": "NEGative"}
TRIGGER_COUPLINGS: dict[str, ChannelCoupling] = {"DC": "DC", "DCLimit": "DCLimit", "AC": "AC"}
CHANNEL_COUPLINGS: dict[str, ChannelCoupling] = {"DC 50 Ohm": "DC", "DC 1 MOhm": "DCLimit", "AC 1 MOhm": "AC"}
CHANNEL_RANGES = ["As is", "0.01", "0.02", "0.05", "0.1", "0.2", "0.5", "1", "2", "5", "10", "20", "50", "100"]
# Largest time scale (TIMebase:SCALe) and acquisition time (TIMebase:RANGe) per family: "25E-12 to 10000 (RTO, RTP) |
# 5000 (RTE)" and "250E-12 to 100E+3 (RTO, RTP) | 50E+3 (RTE)"
TIME_SCALE_MAXIMUM: dict[str, float] = {"RTO": 10000.0, "RTP": 10000.0, "RTE": 5000.0}
TIME_RANGE_MAXIMUM: dict[str, float] = {"RTO": 100e3, "RTP": 100e3, "RTE": 50e3}
# The channel counts the K-code of the order number in the *IDN? answer can encode (e.g. 1329.7002k24 = RTO2024)
CHANNEL_COUNTS = (2, 4)
# A waveform header answers one value per sample interval in SAMPle, HRESolution and RMS decimation; 2 in PDETect and
# envelope mode, which the trace reader does not unpack
VALUES_PER_SAMPLE = 1


class Device(EmptyDevice):
    """Driver for the analog channels of Rohde&Schwarz RTO1000, RTO2000 and RTE1000 oscilloscopes."""

    def __init__(self) -> None:
        """Define the returned variables, the port and the default values of every attribute."""
        super().__init__()

        self.shortname = "RTx"
        self.port_string: str = ""

        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP", "USB"]
        self.port_properties = {"timeout": 2.0}

        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]  # True to plot data
        self.savetype = [True]  # True to save data

        # The channels the GUI offers; the connected model may have fewer (see channel_count)
        self.number_of_channels: int = 4

        # GUI parameters, kept as text as they arrive from the GUI; checked and converted in configure()
        self.sweepmode: str = "None"
        self.data_format: DataFormat = "ASCii"
        self.trigger_source: str = "As is"
        self.trigger_coupling: str = "As is"
        self.trigger_slope: str = "As is"
        self.trigger_level: str = "As is"
        self.time_range: str = "As is"
        self.time_range_value: str = "1e-3"
        self.time_offset_value: str = "0.0"
        self.acquisition_mode: str = "As is"
        self.average: str = "As is"
        self.sampling_rate_type: str = "As is sampling rate"
        self.sampling_rate: str = "As is"
        self.channels: list[int] = []
        self.channel_names: dict[int, str] = {}
        self.channel_ranges: dict[int, str] = {}
        self.channel_offsets: dict[int, str] = {}
        self.channel_couplings: dict[int, str] = {}
        self.channel_impedances: dict[int, str] = {}

        # Instrument properties read in initialize()
        self.identification: str = ""
        self.model_family: str = ""  # "RTO", "RTE" or "RTP" from the *IDN? answer; "" when unknown
        self.channel_count: int = 0  # 2 or 4 from the *IDN? answer; 0 when unknown, which checks nothing

        # Measured data
        self.time_values: np.ndarray = np.array([])
        self.channel_data: list[np.ndarray] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI parameters of the Scope module."""
        new_parameters: dict[str, Any] = {
            "SweepMode": ["None", "Time range in s", "Time scale in s/div", "Time offset in s"],
            "TriggerSlope": ["As is", *TRIGGER_SLOPES],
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
            "TriggerCoupling": ["As is", *TRIGGER_COUPLINGS],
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
                new_parameters[f"Channel{i}_Range"] = CHANNEL_RANGES
                new_parameters[f"Channel{i}_Offset"] = "As is"
                new_parameters[f"Channel{i}_Impedance"] = ["As is", "50 Ohm"]
                new_parameters[f"Channel{i}_Coupling"] = ["As is", *CHANNEL_COUPLINGS]

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters as text and update the output variables."""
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

            self.variables.append(f"CHAN{i} {self.channel_names[i]}")
            self.units.append("V")
            self.plottype.append(True)
            self.savetype.append(True)

    def initialize(self) -> None:
        """Identify the instrument and clear its status, once per run.

        The driver deliberately sends no reset or preset ("SYST:PRES"), so that everything the GUI leaves "As is" stays
        as set on the instrument.
        """
        self.identification = self.get_identification()
        self.model_family, self.channel_count = self._parse_identification(self.identification)
        self.clear_status()

    def configure(self) -> None:
        """Check the GUI parameters, then write the timebase, trigger, acquisition and channel settings."""
        self._check_gui_parameters()

        self.set_data_format(self.data_format)
        if self.data_format == "INT,16":
            # only relevant for the high-definition mode, default = LSBFirst
            self.set_byte_order("LSBFirst")

        self.set_display_update(True)

        self._configure_time_range()
        self._configure_trigger()
        self._configure_acquisition()
        self._configure_sample_rate()
        self._configure_channels()

        # Make sure all settings are processed before the error queue is read
        self.wait_for_operation_complete()
        self._raise_on_errors()

    def unconfigure(self) -> None:
        """Hand the start of acquisitions back to an FFT driver in another branch."""
        self.device_communication.pop(f"{ACQUISITION_KEY} {self.port_string}", None)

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
            self.set_horizontal_position(value)

    def measure(self) -> None:
        """Start the measurement."""
        # Restart the averaging so that only fresh acquisitions enter the waveform
        self.reset_waveform_arithmetics()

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
        self.request_operation_complete()
        self._wait_for_operation_complete_event()

    def read_result(self) -> None:
        """Read the waveform of every selected channel; the time axis comes from the first one."""
        self.time_values = np.array([])
        self.channel_data = []
        for channel in self.channels:
            times, voltages = self.get_trace(channel)
            if channel == self.channels[0]:
                self.time_values = times
            self.channel_data.append(voltages)

    def call(self) -> list[Any]:
        """Return the time axis and one trace per selected channel."""
        return [self.time_values, *self.channel_data]

    """ here, helper functions translate the GUI selection into communication commands """

    @staticmethod
    def _check_float(value: str, name: str) -> None:
        """Raise a ValueError with a user-readable message if the value is not a number."""
        try:
            float(value)
        except ValueError:
            msg = f"The {name} must be a number, but is '{value}'."
            raise ValueError(msg) from None

    def _check_gui_parameters(self) -> None:
        """Raise with a message for the user when a GUI value is not a number or not supported.

        Done in configure() and not in the GUI methods, so that a value changed during the run through {...} is checked
        too.
        """
        if self.time_range != "As is":
            self._check_float(self.time_range_value, "time range")
            if float(self.time_range_value) <= 0.0:
                msg = f"Time range must be a positive number, but is {self.time_range_value}."
                raise ValueError(msg)
            self._check_float(self.time_offset_value, "time offset")

        if self.trigger_source in TRIGGER_INPUTS and self.trigger_level not in ("", "As is"):
            self._check_float(self.trigger_level, "trigger level")

        if self.sampling_rate_type not in ("As is sampling rate", "Auto sampling rate") and self.sampling_rate not in (
            "",
            "As is",
        ):
            self._check_float(self.sampling_rate, "sampling rate")

        for channel in self.channels:
            self._check_channel(channel)
            if self.channel_ranges[channel] != "As is":
                self._check_float(self.channel_ranges[channel], f"range of channel {channel}")
            if self.channel_offsets[channel] != "As is":
                self._check_float(self.channel_offsets[channel], f"offset of channel {channel}")

    def _configure_time_range(self) -> None:
        """Set the time range or time scale and the time offset as selected in the GUI."""
        if self.time_range == "As is":
            return

        if self.time_range.startswith("Time range"):
            self.set_time_range(float(self.time_range_value))
        elif self.time_range.startswith("Time scale"):
            self.set_time_scale(float(self.time_range_value))

        self.set_horizontal_position(float(self.time_offset_value))

    def _configure_trigger(self) -> None:
        """Set the A trigger as selected in the GUI.

        The external trigger input uses the analog edge trigger type (ANEDge) with its own slope and coupling commands;
        every other source uses the edge trigger type (EDGE).
        """
        self.set_trigger_mode("NORMal")  # measurement is only done if a trigger is received

        if self.trigger_source not in ("As is", "Software"):
            self.set_trigger_source(TRIGGER_SOURCES[self.trigger_source])

            if self.trigger_source in TRIGGER_INPUTS and self.trigger_level not in ("", "As is"):
                self.set_trigger_level(TRIGGER_INPUTS[self.trigger_source], float(self.trigger_level))

        if self.trigger_source == "External":
            self.set_trigger_type("ANEDge")

            if self.trigger_coupling != "As is":
                self.set_external_trigger_coupling(TRIGGER_COUPLINGS[self.trigger_coupling])

            if self.trigger_slope != "As is":
                self.set_external_trigger_slope(TRIGGER_SLOPES[self.trigger_slope])

        else:
            self.set_trigger_type("EDGE")

            if self.trigger_slope != "As is":
                self.set_trigger_slope(TRIGGER_SLOPES[self.trigger_slope])

    def _configure_acquisition(self) -> None:
        """Start or stop the acquisition, and write the acquisition count with the waveform arithmetic.

        RUN starts the continuous acquisition. A single acquisition is started in measure(), so the running acquisition
        is stopped here. The acquisition count is the number of waveforms of a single acquisition and of the average;
        the average is switched on for the selected channels when the count is larger than 1 and off for a count of 1.
        """
        if self.acquisition_mode == "Continuous":
            self.run_continuous()
        if self.acquisition_mode == "Single":
            self.stop()  # we stop any acquisition to perform a single run during measure
            self.device_communication[f"{ACQUISITION_KEY} {self.port_string}"] = True
        else:
            # reconfigure() can switch from Single to another mode without unconfigure(), so the FFT driver must start
            # its acquisitions again
            self.device_communication.pop(f"{ACQUISITION_KEY} {self.port_string}", None)

        if self.average != "As is":
            count = int(self.average)
            self.set_acquisition_count(count)
            for channel in self.channels:
                self.set_waveform_arithmetics(channel, "AVERage" if count > 1 else "OFF")

    def _configure_sample_rate(self) -> None:
        """Set the sample rate as selected in the GUI."""
        if self.sampling_rate_type == "As is sampling rate":
            return

        if self.sampling_rate_type == "Auto sampling rate":
            self.set_record_length_mode("RESolution")

        elif self.sampling_rate not in ("", "As is"):
            if self.sampling_rate_type.startswith("Sampling rate"):
                self.set_sample_rate(float(self.sampling_rate))

            elif self.sampling_rate_type.startswith("Samples per time range"):
                self.set_record_length(int(float(self.sampling_rate)))

            elif self.sampling_rate_type.startswith("Sample resolution"):
                self.set_resolution(float(self.sampling_rate))

    def _configure_channels(self) -> None:
        """Switch the unselected channels off and the selected ones on, and write their settings.

        Unselected channels are switched off because they may still be on from an earlier run.
        """
        channel_count = self.channel_count if self.channel_count else self.number_of_channels
        for channel in range(1, channel_count + 1):
            if channel not in self.channels:
                self.set_channel_active(channel, False)

        for channel in self.channels:
            self.set_decimation_mode(channel, "SAMPle")
            self.set_channel_active(channel, True)

            # The coupling is written before the range, because the range limits depend on the input termination
            if self.channel_couplings[channel] != "As is":
                self.set_coupling(channel, CHANNEL_COUPLINGS[self.channel_couplings[channel]])

            # Impedance can only be set if an active probe is connected. Otherwise, 1 MOhm is automatically set.
            if self.channel_impedances[channel] == "50 Ohm":
                # Use the DC coupling for 50 Ohm impedance. Other modes (DCLimit, ACLimit, GND) are untested.
                self.set_coupling(channel, "DC")

            if self.channel_ranges[channel] != "As is":
                self.set_voltage_range(channel, float(self.channel_ranges[channel]))

            if self.channel_offsets[channel] != "As is":
                self.set_vertical_position(channel, float(self.channel_offsets[channel]))

    def _wait_for_operation_complete_event(self) -> None:
        """Poll the event status register until the single acquisition is complete.

        There is no timeout, because waiting long for a rare trigger is valid. Instead, the run stays abortable and the
        user is told once when the acquisition takes long. A stopped run also stops the armed acquisition.
        """
        start = time.time()
        is_notice_shown = False
        while not self.get_event_status() & OPERATION_COMPLETE_BIT:
            if self.is_run_stopped():
                self.stop()
                return
            if not is_notice_shown and time.time() - start > WAITING_NOTICE_TIME:
                self.message_info("RTx Scope: Waiting for the acquisition to finish, check the trigger.")
                is_notice_shown = True
            time.sleep(POLL_INTERVAL)

    def _raise_on_errors(self) -> None:
        """Read the error queue and raise with the messages the instrument reported."""
        errors = self.get_errors()
        if errors:
            msg = f"The R&S RTx reported errors: {'; '.join(errors)}"
            raise ValueError(msg)

    """ here, communication commands are wrapped into python convenience functions """

    # One instrument command each, declared with pysweepme's @command. The commands send the keywords in their long
    # form. All trigger commands address the A trigger (suffix 1); the trigger mode and the force command take no
    # suffix ("irrelevant, omit the suffix" in the manuals). Section titles refer to the RTO1000 manual 1332.9725.02
    # version 11 (firmware 3.70); the RTO2000 (version 30, firmware 5.60) and RTE (1326.1032.02 version 21, firmware
    # 4.80) manuals document the same commands unless noted.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?), e.g. Rohde&Schwarz,RTO,1329.7002k24/...,3.50."""
        return str(self.port.query("*IDN?")).strip()

    @command
    def reset(self) -> None:
        """Reset the instrument to its default state (*RST)."""
        self.port.write("*RST")

    @command
    def clear_status(self) -> None:
        """Clear the status registers and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command
    def request_operation_complete(self) -> None:
        """Set bit 0 of the event status register once all preceding commands have been executed (*OPC)."""
        self.port.write("*OPC")

    @command(returns=("event_status",), reads="state")
    def get_event_status(self) -> int:
        """Return and clear the event status register (*ESR?); bit 0 is set once *OPC has completed."""
        return int(str(self.port.query("*ESR?")).strip())

    @command
    def wait_for_operation_complete(self) -> None:
        """Wait until all preceding commands have been executed (*OPC?), bounded by the port timeout."""
        answer = str(self.port.query("*OPC?")).strip()
        if answer != "1":
            msg = f"Unexpected answer to *OPC?: {answer!r}"
            raise ValueError(msg)

    @command(returns=("errors",), reads="state")
    def get_errors(self) -> list[str]:
        """Return and remove all entries of the error queue as 'code,message' (SYSTem:ERRor:ALL?); empty if none."""
        answer = str(self.port.query("SYSTem:ERRor:ALL?")).strip()
        # One answer holds all entries, e.g. -222,"Data out of range;TIM:SCAL 1E-20",-113,"Undefined header"
        errors = [f"{code},{text}" for code, text in re.findall(r'(-?\d+),"((?:[^"]|"")*)"', answer) if int(code) != 0]
        for error in errors:
            debug("Scope R&S RTx error:", error)
        return errors

    @command(returns=("error_codes",), reads="state")
    def get_error_codes(self) -> list[int]:
        """Return and remove all entries of the error queue as codes (SYSTem:ERRor:CODE:ALL?); empty if none."""
        answer = str(self.port.query("SYSTem:ERRor:CODE:ALL?")).strip()
        return [int(code) for code in answer.split(",") if int(code) != 0]

    @command(returns=("error_count",), reads="state")
    def get_error_count(self) -> int:
        """Return the number of entries in the error queue (SYSTem:ERRor:COUNt?)."""
        return int(str(self.port.query("SYSTem:ERRor:COUNt?")).strip())

    # -- General remote settings: FORMat and SYSTem:DISPlay --

    @command
    def set_data_format(self, data_format: DataFormat) -> None:
        """Set the format of the waveform data query (FORMat[:DATA]); the driver reads ASCii."""
        self.port.write(f"FORMat:DATA {data_format}")

    @command(returns=("data_format",), reads="setpoint")
    def get_data_format(self) -> str:
        """Return the format of the waveform data query, e.g. ASC,0 or REAL,32."""
        return str(self.port.query("FORMat:DATA?")).strip()

    @command
    def set_byte_order(self, byte_order: ByteOrder) -> None:
        """Set the byte order of INT,16 waveform data (FORMat:BORDer)."""
        self.port.write(f"FORMat:BORDer {byte_order}")

    @command(returns=("byte_order",), reads="setpoint")
    def get_byte_order(self) -> str:
        """Return the byte order of INT,16 waveform data, LSBF or MSBF."""
        return str(self.port.query("FORMat:BORDer?")).strip()

    @command
    def set_display_update(self, display_update: bool) -> None:
        """Switch the display update during remote control on or off (SYSTem:DISPlay:UPDate); off is faster."""
        self.port.write(f"SYSTem:DISPlay:UPDate {'ON' if display_update else 'OFF'}")

    @command(returns=("display_update",), reads="setpoint")
    def get_display_update(self) -> bool:
        """Return whether the display is updated during remote control."""
        return self._is_on(self.port.query("SYSTem:DISPlay:UPDate?"))

    # -- Starting and stopping the acquisition --

    @command
    def run_continuous(self) -> None:
        """Start the continuous acquisition (RUN)."""
        self.port.write("RUN")

    @command
    def run_single(self) -> None:
        """Start a single acquisition of the number of waveforms set with set_acquisition_count (SINGle)."""
        self.port.write("SINGle")

    @command
    def stop(self) -> None:
        """Stop the running acquisition (STOP)."""
        self.port.write("STOP")

    # -- Time base --

    @command
    def set_time_scale(self, time_scale: Annotated[SecondsPerDivision, Range(25e-12, None)]) -> None:
        """Set the time per division (TIMebase:SCALe); at most 10000 s/div on an RTO or RTP, 5000 s/div on an RTE."""
        self._check_maximum("time scale", time_scale, TIME_SCALE_MAXIMUM)
        self.port.write(f"TIMebase:SCALe {time_scale}")

    @command(returns=("time_scale",), reads="setpoint")
    def get_time_scale(self) -> SecondsPerDivision:
        """Return the time per division in s/div."""
        return float(self.port.query("TIMebase:SCALe?"))

    @command
    def set_time_range(self, time_range: Annotated[Seconds, Range(250e-12, None)]) -> None:
        """Set the acquisition time across the 10 divisions (TIMebase:RANGe); at most 100 ks (RTO) or 50 ks (RTE)."""
        self._check_maximum("time range", time_range, TIME_RANGE_MAXIMUM)
        self.port.write(f"TIMebase:RANGe {time_range}")

    @command(returns=("time_range",), reads="setpoint")
    def get_time_range(self) -> Seconds:
        """Return the acquisition time in s."""
        return float(self.port.query("TIMebase:RANGe?"))

    @command
    def set_horizontal_position(self, horizontal_position: Annotated[Seconds, Range(-100e24, 100e24)]) -> None:
        """Set the time between the reference point and the trigger point (TIMebase:HORizontal:POSition)."""
        self.port.write(f"TIMebase:HORizontal:POSition {horizontal_position}")

    @command(returns=("horizontal_position",), reads="setpoint")
    def get_horizontal_position(self) -> Seconds:
        """Return the time between the reference point and the trigger point in s."""
        return float(self.port.query("TIMebase:HORizontal:POSition?"))

    @command
    def set_record_length_mode(self, record_length_mode: RecordLengthMode) -> None:
        """Keep the resolution or the record length constant when the time scale changes (ACQuire:POINts:AUTO)."""
        self.port.write(f"ACQuire:POINts:AUTO {record_length_mode}")

    @command(returns=("record_length_mode",), reads="setpoint")
    def get_record_length_mode(self) -> str:
        """Return what is kept constant when the time scale changes, RES or RECL."""
        return str(self.port.query("ACQuire:POINts:AUTO?")).strip()

    @command
    def set_sample_rate(self, sample_rate: SamplesPerSecond) -> None:
        """Set the number of captured waveform points per second (ACQuire:SRReal, firmware 3.40 or newer).

        The accepted range depends on the model (up to 20 GSa/s with interpolation off on an RTO1000), so none is
        declared; the instrument refuses what it cannot do.
        """
        self.port.write(f"ACQuire:SRReal {sample_rate}")

    @command(returns=("sample_rate",), reads="setpoint")
    def get_sample_rate(self) -> SamplesPerSecond:
        """Return the number of captured waveform points per second in Sa/s."""
        return float(self.port.query("ACQuire:SRReal?"))

    @command
    def set_resolution(self, resolution: Annotated[Seconds, Range(1e-15, 0.5)]) -> None:
        """Set the time between two waveform points (ACQuire:RESolution)."""
        self.port.write(f"ACQuire:RESolution {resolution}")

    @command(returns=("resolution",), reads="setpoint")
    def get_resolution(self) -> Seconds:
        """Return the time between two waveform points in s."""
        return float(self.port.query("ACQuire:RESolution?"))

    @command
    def set_record_length(self, record_length: Annotated[int, Range(1000, 1_000_000_000)]) -> None:
        """Set the number of waveform points across the acquisition time (ACQuire:POINts)."""
        self.port.write(f"ACQuire:POINts:VALue {record_length}")

    @command(returns=("record_length",), reads="setpoint")
    def get_record_length(self) -> int:
        """Return the number of waveform points across the acquisition time."""
        return int(float(self.port.query("ACQuire:POINts:VALue?")))

    # -- Acquisition --

    @command
    def set_acquisition_count(self, acquisition_count: Annotated[int, Range(1, 16777215)]) -> None:
        """Set the number of waveforms of a single acquisition and of the average (ACQuire:COUNt)."""
        self.port.write(f"ACQuire:COUNt {acquisition_count}")

    @command(returns=("acquisition_count",), reads="setpoint")
    def get_acquisition_count(self) -> int:
        """Return the number of waveforms of a single acquisition and of the average."""
        return int(float(self.port.query("ACQuire:COUNt?")))

    @command(returns=("acquisition_number",), reads="state")
    def get_acquisition_number(self) -> int:
        """Return the number of acquisitions acquired so far (ACQuire:CURRent?)."""
        return int(float(self.port.query("ACQuire:CURRent?")))

    @command
    def reset_waveform_arithmetics(self) -> None:
        """Restart the average and envelope calculation of all waveforms (ACQuire:ARESet:IMMediate)."""
        self.port.write("ACQuire:ARESet:IMMediate")

    # -- Trigger: the A trigger (suffix 1) --

    @command
    def set_trigger_mode(self, trigger_mode: TriggerMode) -> None:
        """Set what happens without a trigger (TRIGger:MODE): AUTO triggers anyway, NORMal waits, FREerun ignores."""
        self.port.write(f"TRIGger:MODE {trigger_mode}")

    @command(returns=("trigger_mode",), reads="setpoint")
    def get_trigger_mode(self) -> str:
        """Return the trigger mode, AUTO, NORM or FRE."""
        return str(self.port.query("TRIGger:MODE?")).strip()

    # check_driver: ignore DC012 - LINE is checked against the connected model family, not against the choices
    @command
    def set_trigger_source(self, trigger_source: TriggerSource) -> None:
        """Set the source of the A trigger (TRIGger1:SOURce); LINE exists on the RTE only."""
        if trigger_source == "LINE" and self.model_family and self.model_family != "RTE":
            msg = f"The trigger source LINE is documented for the RTE only, not for the connected {self.model_family}."
            raise ValueError(msg)
        if trigger_source.startswith("CHAN"):
            self._check_channel(int(trigger_source[-1]))
        self.port.write(f"TRIGger1:SOURce {trigger_source}")

    @command(returns=("trigger_source",), reads="setpoint")
    def get_trigger_source(self) -> str:
        """Return the source of the A trigger, e.g. CHAN1, EXT or SBUS."""
        return str(self.port.query("TRIGger1:SOURce?")).strip()

    @command
    def set_trigger_type(self, trigger_type: TriggerType) -> None:
        """Set the type of the A trigger (TRIGger1:TYPE); ANEDge is the only type of the external trigger input."""
        self.port.write(f"TRIGger1:TYPE {trigger_type}")

    @command(returns=("trigger_type",), reads="setpoint")
    def get_trigger_type(self) -> str:
        """Return the type of the A trigger, e.g. EDGE or ANED."""
        return str(self.port.query("TRIGger1:TYPE?")).strip()

    @command
    def set_trigger_level(self, trigger_input: TriggerInput, trigger_level: Volts) -> None:
        """Set the A trigger level of a channel (1 to 4) or of the external trigger input (5) (TRIGger1:LEVel<n>).

        The level must lie within the display range of the source; the instrument refuses other values.
        """
        if trigger_input in range(1, 5):
            self._check_channel(trigger_input)
        self.port.write(f"TRIGger1:LEVel{trigger_input} {trigger_level}")

    @command(returns=("trigger_level",), reads="setpoint")
    def get_trigger_level(self, trigger_input: TriggerInput) -> Volts:
        """Return the A trigger level of a channel (1 to 4) or of the external trigger input (5) in V."""
        if trigger_input in range(1, 5):
            self._check_channel(trigger_input)
        return float(self.port.query(f"TRIGger1:LEVel{trigger_input}?"))

    @command
    def set_trigger_slope(self, trigger_slope: TriggerSlope) -> None:
        """Set the slope of the A edge trigger (TRIGger1:EDGE:SLOPe)."""
        self.port.write(f"TRIGger1:EDGE:SLOPe {trigger_slope}")

    @command(returns=("trigger_slope",), reads="setpoint")
    def get_trigger_slope(self) -> str:
        """Return the slope of the A edge trigger, POS, NEG or EITH."""
        return str(self.port.query("TRIGger1:EDGE:SLOPe?")).strip()

    @command
    def set_external_trigger_coupling(self, external_trigger_coupling: ChannelCoupling) -> None:
        """Set the coupling of the external trigger input (TRIGger1:ANEDge:COUPling): DC 50 Ohm, DCLimit 1 MOhm, AC."""
        self.port.write(f"TRIGger1:ANEDge:COUPling {external_trigger_coupling}")

    @command(returns=("external_trigger_coupling",), reads="setpoint")
    def get_external_trigger_coupling(self) -> str:
        """Return the coupling of the external trigger input, DC, DCL or AC."""
        return str(self.port.query("TRIGger1:ANEDge:COUPling?")).strip()

    @command
    def set_external_trigger_slope(self, external_trigger_slope: ExternalTriggerSlope) -> None:
        """Set the slope of the analog edge trigger on the external trigger input (TRIGger1:ANEDge:SLOPe)."""
        self.port.write(f"TRIGger1:ANEDge:SLOPe {external_trigger_slope}")

    @command(returns=("external_trigger_slope",), reads="setpoint")
    def get_external_trigger_slope(self) -> str:
        """Return the slope of the analog edge trigger on the external trigger input, POS or NEG."""
        return str(self.port.query("TRIGger1:ANEDge:SLOPe?")).strip()

    @command
    def force_trigger(self) -> None:
        """Provoke an immediate single acquisition while the acquisition waits for a trigger (TRIGger:FORCe)."""
        self.port.write("TRIGger:FORCe")

    # -- Channels: the CHANnel<m> commands --

    @command
    def set_channel_active(self, channel: Channel, active: bool) -> None:
        """Switch the channel signal on or off (CHANnel<m>:STATe)."""
        self._check_channel(channel)
        self.port.write(f"CHANnel{channel}:STATe {'ON' if active else 'OFF'}")

    @command(returns=("active",), reads="setpoint")
    def get_channel_active(self, channel: Channel) -> bool:
        """Return whether the channel signal is on."""
        self._check_channel(channel)
        return self._is_on(self.port.query(f"CHANnel{channel}:STATe?"))

    @command
    def set_decimation_mode(self, channel: Channel, decimation_mode: DecimationMode) -> None:
        """Set how the ADC samples are reduced to waveform points (CHANnel<m>:TYPE), e.g. SAMPle or PDETect."""
        self._check_channel(channel)
        self.port.write(f"CHANnel{channel}:TYPE {decimation_mode}")

    @command(returns=("decimation_mode",), reads="setpoint")
    def get_decimation_mode(self, channel: Channel) -> str:
        """Return the decimation mode of the channel, SAMP, PDET, HRES or RMS."""
        self._check_channel(channel)
        return str(self.port.query(f"CHANnel{channel}:TYPE?")).strip()

    @command
    def set_waveform_arithmetics(self, channel: Channel, waveform_arithmetics: WaveformArithmetics) -> None:
        """Set how consecutive acquisitions build the waveform (CHANnel<m>:ARIThmetics): OFF, ENVelope or AVERage."""
        self._check_channel(channel)
        self.port.write(f"CHANnel{channel}:ARIThmetics {waveform_arithmetics}")

    @command(returns=("waveform_arithmetics",), reads="setpoint")
    def get_waveform_arithmetics(self, channel: Channel) -> str:
        """Return the waveform arithmetic of the channel, OFF, ENV or AVER."""
        self._check_channel(channel)
        return str(self.port.query(f"CHANnel{channel}:ARIThmetics?")).strip()

    @command
    def set_coupling(self, channel: Channel, coupling: ChannelCoupling) -> None:
        """Set the input coupling (CHANnel<m>:COUPling): DC is 50 Ohm, DCLimit 1 MOhm, AC 1 MOhm through a capacitor."""
        self._check_channel(channel)
        self.port.write(f"CHANnel{channel}:COUPling {coupling}")

    @command(returns=("coupling",), reads="setpoint")
    def get_coupling(self, channel: Channel) -> str:
        """Return the input coupling of the channel, DC, DCL or AC."""
        self._check_channel(channel)
        return str(self.port.query(f"CHANnel{channel}:COUPling?")).strip()

    @command
    def set_voltage_range(self, channel: Channel, voltage_range: Volts) -> None:
        """Set the voltage range across the 10 vertical divisions (CHANnel<m>:RANGe).

        With a 1:1 probe the range is 10 mV to 10 V at 50 Ohm and 10 mV to 100 V at 1 MOhm, multiplied by the
        attenuation of the probe, so none is declared.
        """
        self._check_channel(channel)
        self.port.write(f"CHANnel{channel}:RANGe {voltage_range}")

    @command(returns=("voltage_range",), reads="setpoint")
    def get_voltage_range(self, channel: Channel) -> Volts:
        """Return the voltage range across the 10 vertical divisions in V."""
        self._check_channel(channel)
        return float(self.port.query(f"CHANnel{channel}:RANGe?"))

    @command
    def set_voltage_scale(self, channel: Channel, voltage_scale: VoltsPerDivision) -> None:
        """Set the vertical scale in V per division (CHANnel<m>:SCALe); the range depends on the probe and coupling."""
        self._check_channel(channel)
        self.port.write(f"CHANnel{channel}:SCALe {voltage_scale}")

    @command(returns=("voltage_scale",), reads="setpoint")
    def get_voltage_scale(self, channel: Channel) -> VoltsPerDivision:
        """Return the vertical scale in V per division."""
        self._check_channel(channel)
        return float(self.port.query(f"CHANnel{channel}:SCALe?"))

    @command
    def set_vertical_position(self, channel: Channel, vertical_position: Annotated[Divisions, Range(-5, 5)]) -> None:
        """Set the vertical position of the waveform in divisions (CHANnel<m>:POSition); positive moves it up."""
        self._check_channel(channel)
        self.port.write(f"CHANnel{channel}:POSition {vertical_position}")

    @command(returns=("vertical_position",), reads="setpoint")
    def get_vertical_position(self, channel: Channel) -> Divisions:
        """Return the vertical position of the waveform in divisions."""
        self._check_channel(channel)
        return float(self.port.query(f"CHANnel{channel}:POSition?"))

    @command
    def set_voltage_offset(self, channel: Channel, voltage_offset: Volts) -> None:
        """Set the offset voltage subtracted from the signal (CHANnel<m>:OFFSet); the range depends on the probe."""
        self._check_channel(channel)
        self.port.write(f"CHANnel{channel}:OFFSet {voltage_offset}")

    @command(returns=("voltage_offset",), reads="setpoint")
    def get_voltage_offset(self, channel: Channel) -> Volts:
        """Return the offset voltage subtracted from the signal in V."""
        self._check_channel(channel)
        return float(self.port.query(f"CHANnel{channel}:OFFSet?"))

    # -- Waveform data --

    @command(returns=("start_time", "stop_time", "record_length", "values_per_sample"), reads="last")
    def get_waveform_header(self, channel: Channel) -> tuple[Seconds, Seconds, int, int]:
        """Return start time, stop time, record length and values per sample interval (CHANnel<m>:DATA:HEADer?)."""
        self._check_channel(channel)
        fields = str(self.port.query(f"CHANnel{channel}:DATA:HEADer?")).strip().split(",")
        if len(fields) != 4:  # noqa: PLR2004 - the four fields of table "Header data"
            msg = f"Unexpected waveform header of channel {channel}: {fields}"
            raise ValueError(msg)
        return float(fields[0]), float(fields[1]), int(float(fields[2])), int(float(fields[3]))

    @command(returns=("voltage",), reads="last")
    def get_waveform_values(self, channel: Channel) -> Voltages:
        """Return the last acquired waveform of a channel in V (CHANnel<m>:DATA?), in the ASCii data format."""
        self._check_channel(channel)
        answer = str(self.port.query(f"CHANnel{channel}:DATA?"))
        return np.array(answer.split(","), dtype=float)

    @command(returns=("time", "voltage"), reads="last", composite=True)
    def get_trace(self, channel: Channel) -> tuple[Times, Voltages]:
        """Read the last acquired waveform of a channel as time in s and voltage in V.

        Reads the header for the time axis, evenly spaced from the start to the stop time over the record length,
        and the waveform values. Decimation and arithmetic modes with two values per sample interval (peak detect,
        envelope) are refused.
        """
        start_time, stop_time, record_length, values_per_sample = self.get_waveform_header(channel)
        if values_per_sample != VALUES_PER_SAMPLE:
            msg = (
                f"Channel {channel} answers {values_per_sample} values per sample interval; only decimation and "
                "arithmetic modes with one value (no peak detect or envelope) are supported."
            )
            raise ValueError(msg)
        voltages = self.get_waveform_values(channel)
        if len(voltages) != record_length:
            msg = f"Channel {channel} answered {len(voltages)} values, but its header announces {record_length}."
            raise ValueError(msg)
        times = np.linspace(start_time, stop_time, record_length)
        return times, voltages

    # -- Helpers of the communication commands --

    @staticmethod
    def _is_on(answer: str) -> bool:
        """Return whether a boolean answer means on; the instrument answers 1/0, the manuals write ON/OFF."""
        return str(answer).strip().upper() in ("1", "ON")

    @staticmethod
    def _parse_identification(identification: str) -> tuple[str, int]:
        """Return the model family and the channel count from the *IDN? answer, "" and 0 where not recognised.

        The answer is Rohde&Schwarz,<family>,<order number>k<variant>/<serial>,<firmware>; the last digit of the
        variant is the channel count of every RTO1000, RTO2000 and RTE1000 model (user manual, "Models").
        """
        family, order_number = ([*identification.split(","), "", ""])[1:3]
        match = re.search(r"[kK](\d)(\d)\b", order_number)
        channel_count = int(match.group(2)) if match else 0
        family = family.strip().upper()
        return family, channel_count if channel_count in CHANNEL_COUNTS else 0

    def _check_channel(self, channel: int) -> None:
        """Raise when the connected model does not have the channel."""
        if self.channel_count and channel > self.channel_count:
            msg = f"The connected model has {self.channel_count} channels, channel {channel} does not exist."
            raise ValueError(msg)

    def _check_maximum(self, name: str, value: float, maxima: dict[str, float]) -> None:
        """Raise when a value exceeds the maximum of the connected model family; unknown families are not checked."""
        maximum = maxima.get(self.model_family)
        if maximum is not None and value > maximum:
            msg = f"The {name} {value} exceeds the maximum of {maximum} of the connected {self.model_family}."
            raise ValueError(msg)
