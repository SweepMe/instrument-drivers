# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: SpectrumAnalyzer
# * Instrument: Rohde&Schwarz RTO / RTE oscilloscopes (FFT math waveform)

from __future__ import annotations

import time
from typing import Any, Literal

import numpy as np
from pysweepme.EmptyDeviceClass import EmptyDevice

# Quantities of the communication commands. They become Annotated[float, Unit(...)] once the driver requires a
# pysweepme with the driver API (pysweepme.commands); until then they are plain types, so that older SweepMe! versions
# can still load the driver.
Hertz = float
Percent = float

# The input channel (1 to 4) and the math waveform (1 to 8) a command addresses. They become a Selector() with the
# driver API. The FFT of channel n is calculated in math waveform n, so that FFTs of different channels never share a
# math waveform and math waveforms 5 to 8 stay free for the user.
Channel = int
MathChannel = int

# Fixed choices of the communication commands, in the spelling the instrument expects.
DataFormat = Literal["ASC", "REAL,32", "INT,8", "INT,16"]
MagnitudeScale = Literal["LIN", "DBM", "DB", "DBUV", "DBMV", "DBV"]
WindowType = Literal["RECT", "HAMM", "HANN", "BLAC", "GAUS", "FLATTOP2", "KAIS"]
FrameArithmetic = Literal["OFF", "ENV", "AVER", "RMS", "MINH", "MAXH"]

MIN_FREQUENCY = 0.0
MAX_FREQUENCY = 5e9
MIN_RESOLUTION_BANDWIDTH = 5e-3
MAX_RESOLUTION_BANDWIDTH = 160e6
MAX_OVERLAP_FACTOR = 90
MAX_FRAME_COUNT = 10000

# device_communication key, shared with Scope-Rohde&Schwarz_RTx: while it is set for a port, the Scope driver starts the
# acquisitions there, and this driver only reads the spectrum of the same acquisition.
ACQUISITION_KEY = "Rohde&Schwarz_RTx acquisition started by Scope"

# Time after which the user is told that the driver is still waiting for the acquisition
WAITING_NOTICE_TIME = 10.0


class Device(EmptyDevice):
    """Device class for the FFT spectrum analysis of Rohde&Schwarz RTO and RTE oscilloscopes."""

    def __init__(self) -> None:
        """Initialize the Device Class."""
        super().__init__()

        self.shortname = "RTx FFT"
        self.port_string: str = ""

        # Communication Parameters
        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP", "USB"]
        self.port_properties = {
            # Reading a long spectrum in ASCII format takes longer than the default of 2 s
            "timeout": 10.0,
        }

        # SweepMe Parameters
        self.variables = ["Frequency", "Power"]
        self.units = ["Hz", "dBm"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # GUI options mapped to the instrument commands
        self.resolution_bandwidths: dict[str, Hertz] = {
            "Auto": 0.0,
            "1 Hz": 1.0,
            "3 Hz": 3.0,
            "10 Hz": 10.0,
            "30 Hz": 30.0,
            "100 Hz": 100.0,
            "300 Hz": 300.0,
            "1 kHz": 1e3,
            "3 kHz": 3e3,
            "10 kHz": 10e3,
            "30 kHz": 30e3,
            "100 kHz": 100e3,
            "300 kHz": 300e3,
            "1 MHz": 1e6,
            "3 MHz": 3e6,
            "10 MHz": 10e6,
            "30 MHz": 30e6,
            "100 MHz": 100e6,
        }
        self.frame_arithmetics: dict[str, FrameArithmetic] = {
            "Average": "AVER",
            "Max hold": "MAXH",
            "Min hold": "MINH",
            "RMS": "RMS",
            "Off": "OFF",
        }
        self.window_types: dict[str, WindowType] = {
            "Blackman-Harris": "BLAC",
            "Hann": "HANN",
            "Hamming": "HAMM",
            "Rectangular": "RECT",
            "Flat top": "FLATTOP2",
            "Gaussian": "GAUS",
            "Kaiser-Bessel": "KAIS",
        }
        self.source_channels: dict[str, Channel] = {f"Channel {i}": i for i in range(1, 5)}

        # Only ASCII is read; the Scope driver of the same instrument uses ASCII as well, and both share the setting
        self.data_format: DataFormat = "ASC"

        # GUI parameters, stored as received from the GUI
        self.frequency_label_1: str = "Min frequency in Hz:"
        self.frequency_value_1: str = "0"
        self.frequency_label_2: str = "Max frequency in Hz:"
        self.frequency_value_2: str = "1e6"
        self.resolution_bandwidth: str = "Auto"
        self.trace_mode: str = "Average"
        self.source_channel: str = "Channel 1"
        self.window: str = "Blackman-Harris"
        self.overlap: Any = 50
        self.max_ffts: Any = 1000

        # Values converted and checked in initialize()
        self.start_frequency: Hertz = 0.0
        self.stop_frequency: Hertz = 1e6
        self.overlap_factor: Percent = 50.0
        self.max_frame_count: int = 1000
        self.channel: Channel = 1
        self.math_channel: MathChannel = 1

        # Results
        self.frequency_values: np.ndarray = np.array([])
        self.power_values: np.ndarray = np.array([])
        self.is_first_result: bool = True

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI parameters. Fields that are left out are greyed out in the SpectrumAnalyzer module."""
        del parameters  # the fields do not depend on the current selection

        return {
            "Frequency label 1": ["Min frequency in Hz:", "Center frequency in Hz:"],
            "Frequency value 1": "0",
            "Frequency label 2": ["Max frequency in Hz:", "Frequency span in Hz:"],
            "Frequency value 2": "1e6",
            "Resolution bandwidth": list(self.resolution_bandwidths.keys()),
            "Trace mode": list(self.frame_arithmetics.keys()),
            # Parameter box
            "Source channel": list(self.source_channels.keys()),
            "Window": list(self.window_types.keys()),
            "Overlap in %": 50,
            "Max FFTs per acquisition": 1000,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters."""
        self.port_string = parameters.get("Port", "")

        self.frequency_label_1 = parameters.get("Frequency label 1", "Min frequency in Hz:")
        self.frequency_value_1 = str(parameters.get("Frequency value 1", "0")).strip()
        self.frequency_label_2 = parameters.get("Frequency label 2", "Max frequency in Hz:")
        self.frequency_value_2 = str(parameters.get("Frequency value 2", "1e6")).strip()

        self.resolution_bandwidth = parameters.get("Resolution bandwidth", "Auto")
        self.trace_mode = parameters.get("Trace mode", "Average")

        self.source_channel = parameters.get("Source channel", "Channel 1")
        self.window = parameters.get("Window", "Blackman-Harris")
        self.overlap = parameters.get("Overlap in %", 50)
        self.max_ffts = parameters.get("Max FFTs per acquisition", 1000)

    """ here, semantic standard functions start that are called by SweepMe! during a measurement """

    def initialize(self) -> None:
        """Check the instrument model and the GUI parameters."""
        self.clear_status()

        identification = self.get_identification()
        if not any(model in identification for model in ("RTO", "RTE")):
            msg = (
                f"This driver supports the FFT of R&S RTO and RTE oscilloscopes only, but the instrument reports "
                f"'{identification.strip()}'. RTA and RTB series use a different set of spectrum commands."
            )
            raise ValueError(msg)

        self.start_frequency, self.stop_frequency = self._calculate_frequency_range()
        if not MIN_FREQUENCY <= self.start_frequency < self.stop_frequency <= MAX_FREQUENCY:
            msg = (
                f"The frequency range must lie between {MIN_FREQUENCY:g} Hz and {MAX_FREQUENCY:g} Hz with the start "
                f"below the stop frequency, but is {self.start_frequency:g} Hz to {self.stop_frequency:g} Hz."
            )
            raise ValueError(msg)

        if self.resolution_bandwidth not in self.resolution_bandwidths:
            msg = f"Unknown resolution bandwidth '{self.resolution_bandwidth}'."
            raise ValueError(msg)

        self.overlap_factor = self._to_number(self.overlap, "Overlap in %")
        if not 0 <= self.overlap_factor <= MAX_OVERLAP_FACTOR:
            msg = f"The overlap must be between 0 % and {MAX_OVERLAP_FACTOR} %, but is {self.overlap_factor:g} %."
            raise ValueError(msg)

        self.max_frame_count = int(self._to_number(self.max_ffts, "Max FFTs per acquisition"))
        if not 1 <= self.max_frame_count <= MAX_FRAME_COUNT:
            msg = f"Max FFTs per acquisition must be between 1 and {MAX_FRAME_COUNT}, but is {self.max_frame_count}."
            raise ValueError(msg)

        if self.source_channel not in self.source_channels:
            msg = f"Unknown source channel '{self.source_channel}'."
            raise ValueError(msg)
        self.channel = self.source_channels[self.source_channel]
        self.math_channel = self.channel

    def configure(self) -> None:
        """Set up the FFT math waveform."""
        self.set_data_format(self.data_format)
        self.set_include_x_values(False)

        self.set_channel_enabled(self.channel, True)

        # The math waveform must exist and be shown before its FFT settings take effect
        self.set_math_expression(self.math_channel, f"fftmag(Ch{self.channel}Wfm1)")
        self.set_math_enabled(self.math_channel, True)
        self.set_magnitude_scale(self.math_channel, "DBM")
        self.set_window_type(self.math_channel, self.window_types[self.window])

        # Center and span instead of start and stop: setting start above the current stop (or vice versa) would make
        # the instrument move the other limit
        self.set_center_frequency(self.math_channel, (self.start_frequency + self.stop_frequency) / 2)
        self.set_frequency_span(self.math_channel, self.stop_frequency - self.start_frequency)

        # A resolution bandwidth only sticks when it is not coupled to the span
        resolution_bandwidth = self.resolution_bandwidths[self.resolution_bandwidth]
        if resolution_bandwidth > 0:
            self.set_resolution_bandwidth_auto(self.math_channel, False)
            self.set_resolution_bandwidth(self.math_channel, resolution_bandwidth)
        else:
            self.set_resolution_bandwidth_auto(self.math_channel, True)

        self.set_overlap_factor(self.math_channel, self.overlap_factor)
        self.set_max_frame_count(self.math_channel, self.max_frame_count)
        self.set_frame_arithmetic(self.math_channel, self.frame_arithmetics[self.trace_mode])

        self.wait_for_operation_complete()

        self.message_log(
            f"RTx FFT: Math {self.math_channel} on channel {self.channel}, "
            f"{self.get_start_frequency(self.math_channel):g} Hz to {self.get_stop_frequency(self.math_channel):g} Hz, "
            f"effective resolution bandwidth {self.get_adjusted_resolution_bandwidth(self.math_channel):g} Hz.",
        )
        self.is_first_result = True

    def unconfigure(self) -> None:
        """Switch off the math waveform, so that the oscilloscope does not keep calculating the FFT."""
        self.set_math_enabled(self.math_channel, False)

    def measure(self) -> None:
        """Acquire a new waveform, unless the Scope driver of the same instrument starts the acquisition."""
        if self.device_communication.get(f"{ACQUISITION_KEY} {self.port_string}", False):
            return

        self.get_event_status()  # reading the register clears it
        self.run_single()
        self.set_operation_complete()
        self._wait_for_operation_complete_event()

    def read_result(self) -> None:
        """Read the spectrum of the last acquisition."""
        # The header of a math waveform describes its time base, not the frequency axis of the FFT, so the frequencies
        # are read together with the power values. The Scope driver of the same instrument reads y-values only, so the
        # x-values are switched off again right away.
        self.set_include_x_values(True)
        try:
            values = self.fetch_math_waveform(self.math_channel)
        finally:
            self.set_include_x_values(False)

        if values.size % 2:
            msg = f"The FFT data must contain pairs of frequency and power, but {values.size} values were returned."
            raise ValueError(msg)

        # The trace modes offered here return one value per frequency, so frequency and power alternate
        self.frequency_values = values[0::2]
        self.power_values = values[1::2]

        if self.is_first_result:
            self.message_log(f"RTx FFT: {self.get_frame_coverage(self.math_channel):g} % of the waveform analyzed.")
            self.is_first_result = False

    def call(self) -> list[np.ndarray]:
        """Return frequency and power of the spectrum."""
        return [self.frequency_values, self.power_values]

    """ here, communication commands are wrapped into python convenience functions """

    def get_identification(self) -> str:
        """Return the identification string of the instrument."""
        return str(self.port.query("*IDN?"))

    def clear_status(self) -> None:
        """Clear the status registers and the error queue."""
        self.port.write("*CLS")

    def wait_for_operation_complete(self) -> None:
        """Wait until all pending operations are finished."""
        self.port.query("*OPC?")

    def set_operation_complete(self) -> None:
        """Set the operation complete bit of the event status register once all pending operations are finished."""
        self.port.write("*OPC")

    def get_event_status(self) -> int:
        """Return and clear the standard event status register."""
        return int(self.port.query("*ESR?"))

    def set_data_format(self, data_format: DataFormat) -> None:
        """Set the format of the waveform data."""
        self.port.write(f"FORM:DATA {data_format}")

    def set_include_x_values(self, include_x_values: bool) -> None:
        """Set whether waveform data contain the horizontal values in addition to the vertical ones."""
        self.port.write(f"EXP:WAV:INCX {'ON' if include_x_values else 'OFF'}")

    def run_single(self) -> None:
        """Start a single acquisition."""
        self.port.write("SING")

    def stop_acquisition(self) -> None:
        """Stop the running acquisition."""
        self.port.write("STOP")

    def set_channel_enabled(self, channel: Channel, channel_enabled: bool) -> None:
        """Switch the input channel on or off."""
        self.port.write(f"CHAN{channel}:STAT {'ON' if channel_enabled else 'OFF'}")

    def set_math_expression(self, math_channel: MathChannel, math_expression: str) -> None:
        """Set the formula that the math waveform calculates, e.g. fftmag(Ch1Wfm1)."""
        self.port.write(f"CALC:MATH{math_channel} '{math_expression}'")

    def set_math_enabled(self, math_channel: MathChannel, math_enabled: bool) -> None:
        """Switch the math waveform on or off."""
        self.port.write(f"CALC:MATH{math_channel}:STAT {'ON' if math_enabled else 'OFF'}")

    def set_magnitude_scale(self, math_channel: MathChannel, magnitude_scale: MagnitudeScale) -> None:
        """Set the unit of the magnitude spectrum. Values in dBm are valid for 50 Ohm termination."""
        self.port.write(f"CALC:MATH{math_channel}:FFT:MAGN:SCAL {magnitude_scale}")

    def set_window_type(self, math_channel: MathChannel, window_type: WindowType) -> None:
        """Set the window function of the FFT."""
        self.port.write(f"CALC:MATH{math_channel}:FFT:WIND:TYPE {window_type}")

    def set_center_frequency(self, math_channel: MathChannel, center_frequency: Hertz) -> None:
        """Set the center frequency of the spectrum."""
        self.port.write(f"CALC:MATH{math_channel}:FFT:CFR {center_frequency}")

    def get_center_frequency(self, math_channel: MathChannel) -> Hertz:
        """Return the center frequency of the spectrum."""
        return float(self.port.query(f"CALC:MATH{math_channel}:FFT:CFR?"))

    def set_frequency_span(self, math_channel: MathChannel, frequency_span: Hertz) -> None:
        """Set the frequency span of the spectrum."""
        self.port.write(f"CALC:MATH{math_channel}:FFT:SPAN {frequency_span}")

    def get_frequency_span(self, math_channel: MathChannel) -> Hertz:
        """Return the frequency span of the spectrum."""
        return float(self.port.query(f"CALC:MATH{math_channel}:FFT:SPAN?"))

    def set_start_frequency(self, math_channel: MathChannel, start_frequency: Hertz) -> None:
        """Set the start frequency of the spectrum."""
        self.port.write(f"CALC:MATH{math_channel}:FFT:STAR {start_frequency}")

    def get_start_frequency(self, math_channel: MathChannel) -> Hertz:
        """Return the start frequency of the spectrum."""
        return float(self.port.query(f"CALC:MATH{math_channel}:FFT:STAR?"))

    def set_stop_frequency(self, math_channel: MathChannel, stop_frequency: Hertz) -> None:
        """Set the stop frequency of the spectrum."""
        self.port.write(f"CALC:MATH{math_channel}:FFT:STOP {stop_frequency}")

    def get_stop_frequency(self, math_channel: MathChannel) -> Hertz:
        """Return the stop frequency of the spectrum."""
        return float(self.port.query(f"CALC:MATH{math_channel}:FFT:STOP?"))

    def set_resolution_bandwidth_auto(self, math_channel: MathChannel, resolution_bandwidth_auto: bool) -> None:
        """Couple the resolution bandwidth to the span (on) or use the set resolution bandwidth (off)."""
        self.port.write(f"CALC:MATH{math_channel}:FFT:BAND:AUTO {'ON' if resolution_bandwidth_auto else 'OFF'}")

    def set_resolution_bandwidth(self, math_channel: MathChannel, resolution_bandwidth: Hertz) -> None:
        """Set the resolution bandwidth. Only takes effect when the automatic coupling to the span is off."""
        self.port.write(f"CALC:MATH{math_channel}:FFT:BAND {resolution_bandwidth}")

    def get_resolution_bandwidth(self, math_channel: MathChannel) -> Hertz:
        """Return the set resolution bandwidth."""
        return float(self.port.query(f"CALC:MATH{math_channel}:FFT:BAND?"))

    def get_adjusted_resolution_bandwidth(self, math_channel: MathChannel) -> Hertz:
        """Return the resolution bandwidth the instrument actually uses."""
        return float(self.port.query(f"CALC:MATH{math_channel}:FFT:BAND:ADJ?"))

    def set_overlap_factor(self, math_channel: MathChannel, overlap_factor: Percent) -> None:
        """Set the minimum overlap of neighboring FFT frames."""
        self.port.write(f"CALC:MATH{math_channel}:FFT:FRAM:OFAC {overlap_factor:g}")

    def get_overlap_factor(self, math_channel: MathChannel) -> Percent:
        """Return the minimum overlap of neighboring FFT frames."""
        return float(self.port.query(f"CALC:MATH{math_channel}:FFT:FRAM:OFAC?"))

    def set_max_frame_count(self, math_channel: MathChannel, max_frame_count: int) -> None:
        """Set the maximum number of FFTs calculated per acquisition."""
        self.port.write(f"CALC:MATH{math_channel}:FFT:FRAM:MAXC {max_frame_count}")

    def get_max_frame_count(self, math_channel: MathChannel) -> int:
        """Return the maximum number of FFTs calculated per acquisition."""
        return int(float(self.port.query(f"CALC:MATH{math_channel}:FFT:FRAM:MAXC?")))

    def set_frame_arithmetic(self, math_channel: MathChannel, frame_arithmetic: FrameArithmetic) -> None:
        """Set how the results of the individual FFT frames are combined."""
        self.port.write(f"CALC:MATH{math_channel}:FFT:FRAM:ARIT {frame_arithmetic}")

    def get_frame_coverage(self, math_channel: MathChannel) -> Percent:
        """Return the share of the waveform that the FFT frames covered."""
        return float(self.port.query(f"CALC:MATH{math_channel}:FFT:FRAM:COV?"))

    def fetch_math_waveform(self, math_channel: MathChannel) -> np.ndarray:
        """Return the values of the last math waveform, alternating x and y if x-values are included."""
        answer = str(self.port.query(f"CALC:MATH{math_channel}:DATA?"))
        return np.array(answer.split(","), dtype=float)

    """ here, helper functions translate the GUI selection into communication commands """

    @staticmethod
    def _to_number(value: object, name: str) -> float:
        """Return the value as float, or raise a ValueError with a user-readable message."""
        try:
            return float(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            msg = f"'{name}' must be a number, but is '{value}'."
            raise ValueError(msg) from None

    def _calculate_frequency_range(self) -> tuple[Hertz, Hertz]:
        """Return start and stop frequency from the two frequency fields of the GUI."""
        value_1 = self._to_number(self.frequency_value_1, self.frequency_label_1.rstrip(":"))
        value_2 = self._to_number(self.frequency_value_2, self.frequency_label_2.rstrip(":"))

        is_span = self.frequency_label_2.startswith("Frequency span")
        if self.frequency_label_1.startswith("Center frequency"):
            span = value_2 if is_span else 2 * (value_2 - value_1)
            return value_1 - span / 2, value_1 + span / 2

        return value_1, (value_1 + value_2 if is_span else value_2)

    def _wait_for_operation_complete_event(self) -> None:
        """Poll the event status register until the acquisition is complete.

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
                self.message_info("RTx FFT: Waiting for the oscilloscope to finish the acquisition, check the trigger.")
                is_notice_shown = True
            time.sleep(0.05)
