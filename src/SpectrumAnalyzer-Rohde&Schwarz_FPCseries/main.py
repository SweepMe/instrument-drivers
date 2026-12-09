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
# * Module: SpectrumAnalyzer
# * Instrument: Rohde&Schwarz FPC Series

from __future__ import annotations

import math
from typing import Annotated, Any, Literal

import numpy as np
import pyvisa.errors
from pysweepme.commands import Elements, Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Hertz = Annotated[float, Unit("Hz")]
Decibels = Annotated[int, Unit("dB"), Range(0, 40)]
Seconds = Annotated[float, Unit("s"), Range(0, None)]
SweepTime = Annotated[float, Unit("s")]
TraceNumber = Annotated[int, Range(1, 6)]
DecibelMilliwatts = Annotated[float, Unit("dBm")]
Powers = Annotated[np.ndarray, Elements(DecibelMilliwatts)]

# Remote names of the applications
Application = Literal["SAN", "ADEM", "DDEM", "REC"]
# Detectors of the spectrum application
Detector = Literal["APE", "NEG", "POS", "SAMP", "RMS", "AVER"]

# GUI label -> bandwidth in Hz; 0 means automatic
BANDWIDTHS: dict[str, float] = {
    "Auto": 0,
    "1 Hz": 1,
    "3 Hz": 3,
    "10 Hz": 10,
    "30 Hz": 30,
    "100 Hz": 100,
    "300 Hz": 300,
    "1 kHz": 1e3,
    "3 kHz": 3e3,
    "10 kHz": 10e3,
    "30 kHz": 30e3,
    "100 kHz": 100e3,
    "200 kHz": 200e3,  # only for resolution, not for video
    "300 kHz": 300e3,
    "1 MHz": 1e6,
    "3 MHz": 3e6,
}

# GUI label -> attenuation in dB; 0 means automatic, also for "0 dB" as in earlier versions
ATTENUATIONS: dict[str, int] = {
    "Auto": 0,
    "0 dB": 0,
    "5 dB": 5,
    "10 dB": 10,
    "15 dB": 15,
    "20 dB": 20,
    "25 dB": 25,
    "30 dB": 30,
    "35 dB": 35,
    "40 dB": 40,
}

# GUI label -> remote name of the application; the Mode field is not offered yet
APPLICATIONS: dict[str, str] = {
    "Spectrum": "SAN",
    "Analog Demodulation": "ADEM",
    "Digital Demodulation": "DDEM",
    "Receiver": "REC",
}

CENTER_FREQUENCY_LABEL = "Center frequency in Hz:"
MIN_FREQUENCY_LABEL = "Min frequency in Hz:"
SPAN_LABEL = "Frequency span in Hz:"
MAX_FREQUENCY_LABEL = "Max frequency in Hz:"

LEGACY_FIELD_VALUES = (5000.0, 1000.0)
"""Defaults of the frequency fields before 2026-12; those versions ignored the fields and sent the values below."""
LEGACY_CENTER_FREQUENCY = 850e6
LEGACY_SPAN = 20e6

MAX_SWEEP_COUNT = 999
# Longest sweep in s the driver waits for
MAX_SWEEP_TIME = 15


class Device(EmptyDevice):
    """Driver for the spectrum analyzer function of the Rohde&Schwarz FPC1000 and FPC1500."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "FPC Series"  # Works for 1500 and 1000 as well

        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP", "USBTMC"]
        self.port_timeout = 5
        self.port_properties = {
            "timeout": self.port_timeout,
        }

        self.variables = ["Frequency", "Power"]
        self.units = ["Hz", "dbm"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # GUI parameters, as given; configure() converts and checks them
        self.gui_parameters: dict[str, Any] = {}

        # Calculated from the GUI frequencies and sent to the instrument as center frequency and span
        self.frequency_center: float = 0.0
        self.frequency_span: float = 0.0
        self.frequency_min: float = 0.0
        self.frequency_max: float = 0.0

        # Read from the instrument
        self.frequency_start: float = 1e6
        self.frequency_stop: float = 10e6
        self.sweep_time: float = 0.0

        self.power_values: np.ndarray = np.array([0] * 1183)  # 1183 is the default number of points
        self.frequency_values: np.ndarray = np.array([0] * 1183)

        self.mode: str = "SAN"
        self.preamplifier: bool = False
        self.attenuation: int = 0
        self.sweep_count: int = 1
        self.trace_number: int = 1
        self.bandwidth_resolution: float = 100e3
        self.bandwidth_video: float = 100e3

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Frequency label 1": [CENTER_FREQUENCY_LABEL, MIN_FREQUENCY_LABEL],
            "Frequency value 1": LEGACY_CENTER_FREQUENCY,
            "Frequency label 2": [SPAN_LABEL, MAX_FREQUENCY_LABEL],
            "Frequency value 2": LEGACY_SPAN,
            "Resolution bandwidth": list(BANDWIDTHS),
            "Video bandwidth": [bandwidth for bandwidth in BANDWIDTHS if bandwidth != "200 kHz"],
            "Trace mode integration type": ["Sweep count:"],
            "Trace mode integration": 1,
            "Attenuation": list(ATTENUATIONS),
            "Preamplifier": ["On", "Off"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI; configure() converts and checks them."""
        self.gui_parameters = parameters

    def initialize(self) -> None:
        """Clear the status and select binary data for traces."""
        self.clear_status()
        self.set_binary_data_format()

    def configure(self) -> None:
        """Convert and check the GUI values, then set up a single sweep with frequency, bandwidths and attenuation."""
        self._convert_gui_parameters()

        # Display on, can be switched off for faster operation
        self.set_display_update(True)
        self.set_detector("SAMP")
        self.set_application(self.mode)

        self.set_continuous_sweep(False)
        self.abort_sweep()
        self.wait_until_complete(self.port_timeout)

        self.set_center_frequency(self.frequency_center)
        if self.frequency_span == 0:
            debug("Span is 0, device will measure in time domain!")
        self.set_span(self.frequency_span)

        self.frequency_start = self.get_start_frequency()
        self.frequency_stop = self.get_stop_frequency()

        if self.bandwidth_resolution > 0:
            self.set_resolution_bandwidth(self.bandwidth_resolution)
        else:
            self.set_resolution_bandwidth_auto()
        if self.bandwidth_video > 0:
            self.set_video_bandwidth(self.bandwidth_video)
        else:
            self.set_video_bandwidth_auto()
        if self.attenuation > 0:
            self.set_attenuation(self.attenuation)
        else:
            self.set_attenuation_auto()

        self.set_preamplifier(self.preamplifier)

        # The sweep count only works in the average trace mode and is not sent

    def unconfigure(self) -> None:
        """Turn the display back on after the measurement."""
        self.set_display_update(True)

    def measure(self) -> None:
        """Check the sweep time and start a single sweep."""
        self.sweep_time = self.get_sweep_time()

        if self.sweep_time > self.port_timeout:
            debug(f"Long Sweep time detected: {self.sweep_time}s")
            if self.sweep_time > MAX_SWEEP_TIME:
                msg = (
                    f"Sweep time {self.sweep_time} is longer than max sweep time of {MAX_SWEEP_TIME}, "
                    "please adjust settings."
                )
                raise ValueError(msg)

        self.start_sweep()

    def request_result(self) -> None:
        """Wait for the sweep to end, with 50 % more time than the sweep time."""
        self.wait_until_complete(self.sweep_time * 1.5)

    def read_result(self) -> None:
        """Read the trace and calculate its frequencies."""
        self.power_values = self.get_trace(self.trace_number)

        # Spread evenly from start to stop frequency; not yet checked against the instrument
        self.frequency_values = np.linspace(
            self.frequency_start,
            self.frequency_stop,
            len(self.power_values),
            endpoint=True,
        )

    def call(self) -> list[np.ndarray]:
        """Return frequencies and powers of the trace."""
        return [self.frequency_values, self.power_values]

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _convert_gui_parameters(self) -> None:
        """Convert and check the values of the GUI."""
        parameters = self.gui_parameters
        self._calculate_frequencies(parameters)

        resolution_label = parameters.get("Resolution bandwidth", "Auto")
        video_label = parameters.get("Video bandwidth", "Auto")
        attenuation_label = parameters.get("Attenuation", "Auto")
        for name, label, options in (
            ("Resolution bandwidth", resolution_label, BANDWIDTHS),
            ("Video bandwidth", video_label, BANDWIDTHS),
            ("Attenuation", attenuation_label, ATTENUATIONS),
        ):
            if label not in options:
                msg = f"{name} '{label}' is not supported. Choose one of {', '.join(options)}."
                raise ValueError(msg)
        self.bandwidth_resolution = BANDWIDTHS[resolution_label]
        self.bandwidth_video = BANDWIDTHS[video_label]
        self.attenuation = ATTENUATIONS[attenuation_label]
        self.preamplifier = str(parameters.get("Preamplifier", "On")).upper() == "ON"

        try:
            self.sweep_count = int(parameters.get("Trace mode integration", 1))
        except (TypeError, ValueError) as e:
            msg = "Trace mode integration must be an integer."
            raise ValueError(msg) from e
        if self.sweep_count < 0 or self.sweep_count > MAX_SWEEP_COUNT:
            msg = f"Sweep count must be between 1 and {MAX_SWEEP_COUNT}."
            raise ValueError(msg)

        self.trace_number = 1

    def _calculate_frequencies(self, parameters: dict[str, Any]) -> None:
        """Calculate center, span, min and max frequency from the two frequency inputs."""
        input_1_type = parameters.get("Frequency label 1", CENTER_FREQUENCY_LABEL)
        input_2_type = parameters.get("Frequency label 2", SPAN_LABEL)
        try:
            input_1_value = float(parameters.get("Frequency value 1", LEGACY_CENTER_FREQUENCY))
            input_2_value = float(parameters.get("Frequency value 2", LEGACY_SPAN))
        except (TypeError, ValueError) as e:
            msg = "Frequency value 1 and Frequency value 2 must be numbers."
            raise ValueError(msg) from e

        # A sequence saved with the untouched fields of earlier versions keeps measuring what it measured then. 5 kHz
        # center with 1 kHz span is below the frequency range of the FPC, so no one can have meant these values.
        if (
            input_1_type == CENTER_FREQUENCY_LABEL
            and input_2_type == SPAN_LABEL
            and (input_1_value, input_2_value) == LEGACY_FIELD_VALUES
        ):
            debug(
                "FPC: the frequency fields hold the defaults of earlier driver versions, which always measured at "
                "850 MHz with 20 MHz span; these values are used. Enter the frequencies to measure elsewhere.",
            )
            input_1_value, input_2_value = LEGACY_CENTER_FREQUENCY, LEGACY_SPAN

        if input_1_type == CENTER_FREQUENCY_LABEL:
            self.frequency_center = input_1_value
            if input_2_type == SPAN_LABEL:
                self.frequency_span = input_2_value
                self.frequency_min = self.frequency_center - self.frequency_span / 2
                self.frequency_max = self.frequency_center + self.frequency_span / 2
            elif input_2_type == MAX_FREQUENCY_LABEL:
                self.frequency_max = input_2_value
                self.frequency_span = (self.frequency_max - self.frequency_center) * 2
                self.frequency_min = self.frequency_center - self.frequency_span / 2

        elif input_1_type == MIN_FREQUENCY_LABEL:
            self.frequency_min = input_1_value
            if input_2_type == SPAN_LABEL:
                self.frequency_span = input_2_value
                self.frequency_max = self.frequency_min + self.frequency_span
                self.frequency_center = (self.frequency_min + self.frequency_max) / 2
            elif input_2_type == MAX_FREQUENCY_LABEL:
                self.frequency_max = input_2_value
                self.frequency_center = (self.frequency_min + self.frequency_max) / 2
                self.frequency_span = self.frequency_max - self.frequency_min

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument."""
        return self.port.query("*IDN?")

    @command
    def clear_status(self) -> None:
        """Clear the status registers and the error queue."""
        self.port.write("*CLS")

    @command
    def set_binary_data_format(self) -> None:
        """Transfer traces as binary 32-bit floats."""
        self.port.write("FORMAT:DATA REAL,32")

    @command
    def set_display_update(self, display_update: bool) -> None:
        """Switch the display update on or off; off is faster."""
        self.port.write(f"SYST:DISP:UPD {'ON' if display_update else 'OFF'}")

    @command
    def set_detector(self, detector: Detector) -> None:
        """Set the detector of the trace."""
        self.port.write(f"DET {detector}")

    @command
    def set_application(self, application: Application) -> None:
        """Select the application by its remote name, e.g. SAN for the spectrum analyzer."""
        self.port.write(f"INST {application}")

    @command
    def set_continuous_sweep(self, continuous_sweep: bool) -> None:
        """Switch between continuous and single sweep."""
        self.port.write(f"INIT:CONT {'ON' if continuous_sweep else 'OFF'}")

    @command
    def abort_sweep(self) -> None:
        """Abort a running sweep."""
        self.port.write("ABORT")

    @command
    def start_sweep(self) -> None:
        """Start a single sweep."""
        self.port.write("INIT:IMM")

    @command
    def wait_until_complete(self, timeout: Seconds) -> None:
        """Wait until all operations are complete, reading the answer to *OPC? for up to the timeout."""
        self.port.write("*OPC?")  # answers "1" when all operations are complete

        # Always round up the number of reads, at least one
        number_of_tries = max(1, math.ceil(timeout / self.port_timeout))
        for _ in range(number_of_tries):
            try:
                self.port.read()
            except (TimeoutError, pyvisa.errors.VisaIOError):
                continue
            return
        msg = f"The operations did not complete within {timeout} s."
        raise TimeoutError(msg)

    @command
    def set_center_frequency(self, center_frequency: Hertz) -> None:
        """Set the center frequency in Hz."""
        self.port.write(f"FREQ:CENT {center_frequency}HZ")

    @command
    def set_span(self, span: Hertz) -> None:
        """Set the frequency span in Hz; 0 measures in the time domain."""
        self.port.write(f"FREQ:SPAN {span}HZ")

    @command(returns=("start_frequency",), reads="state")
    def get_start_frequency(self) -> Hertz:
        """Return the start frequency in Hz."""
        return float(self.port.query("SENS:FREQ:START?"))

    @command(returns=("stop_frequency",), reads="state")
    def get_stop_frequency(self) -> Hertz:
        """Return the stop frequency in Hz."""
        return float(self.port.query("SENS:FREQ:STOP?"))

    @command
    def set_resolution_bandwidth(self, resolution_bandwidth: Hertz) -> None:
        """Set the resolution bandwidth in Hz."""
        self.port.write(f"BAND {resolution_bandwidth}HZ")

    @command
    def set_resolution_bandwidth_auto(self) -> None:
        """Couple the resolution bandwidth to the span."""
        self.port.write("BAND:AUTO ON")

    @command
    def set_video_bandwidth(self, video_bandwidth: Hertz) -> None:
        """Set the video bandwidth in Hz."""
        self.port.write(f"BAND:VID {video_bandwidth}HZ")

    @command
    def set_video_bandwidth_auto(self) -> None:
        """Couple the video bandwidth to the resolution bandwidth."""
        self.port.write("BAND:VID:AUTO ON")

    @command
    def set_attenuation(self, attenuation: Decibels) -> None:
        """Set the RF attenuation in dB."""
        self.port.write(f"INP:ATT {attenuation}dB")

    @command
    def set_attenuation_auto(self) -> None:
        """Couple the RF attenuation to the reference level."""
        self.port.write("INP:ATT:AUTO ON")

    @command
    def set_preamplifier(self, preamplifier: bool) -> None:
        """Switch the preamplifier on or off."""
        self.port.write(f"INP:GAIN:STAT {'ON' if preamplifier else 'OFF'}")

    @command(returns=("sweep_time",), reads="state")
    def get_sweep_time(self) -> SweepTime:
        """Return the sweep time in s."""
        return float(self.port.query("SWE:TIME?"))

    @command(returns=("power",), reads="last")
    def get_trace(self, trace_number: TraceNumber) -> Powers:
        """Return the power values of a trace of the last sweep in dBm, read as binary block of 32-bit floats."""
        self.port.write(f"TRAC:DATA? TRACE{trace_number}")
        header = self.port.read_bytes(2)  # b"#<number of digits>"
        length = int(self.port.read_bytes(int(header[1:2])))
        payload = self.port.read_bytes(length)
        self.port.read_bytes(1)  # the terminator
        return np.frombuffer(payload, dtype="<f4")
