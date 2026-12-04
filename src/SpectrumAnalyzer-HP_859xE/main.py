# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2025-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: HP 859xE

from __future__ import annotations

from typing import Annotated, Any

import numpy as np
from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Hertz = Annotated[float, Unit("Hz")]
# the trace of the analyzer: TRA, TRB or TRC
Trace = Annotated[str, Selector()]

# number of points of a trace
TRACE_POINTS = 401

# dictionary for available resolution bandwidths;
# options below 1kHz require HP "Option 130" to be installed in the operated instrument
RBWS = {
    "Auto": "AUTO",
    "30 Hz (OPTION 130)": "30HZ",
    "100 Hz (OPTION 130)": "100HZ",
    "200 Hz (for EMI@200Hz FRQ only)": "200HZ",
    "300 Hz (OPTION 130 or uncalibrated w/o)": "300HZ",
    "1 kHz": "1KHZ",
    "3 kHz": "3KHZ",
    "9 kHz (for EMI@9kHz FRQ only)": "9KHZ",
    "10 kHz": "10KHZ",
    "30 kHz": "30KHZ",
    "100 kHz": "100KHZ",
    "120 kHz (for EMI@120kHz FRQ only)": "120KHZ",
    "300 kHz": "300KHZ",
    "1 MHz": "1MHZ",
    "3 MHz": "3MHZ",
    "5 MHz (uncalibrated)": "5MHZ",
}

# dictionary for available video bandwidths;
# options below 30Hz require HP "Option 130" to be installed in the operated instrument
VBWS = {
    "Auto": "AUTO",
    "1 Hz (OPTION 130)": "1HZ",
    "30 Hz": "30HZ",
    "100 Hz": "100HZ",
    "300 Hz": "300HZ",
    "1 kHz": "1KHZ",
    "3 kHz": "3KHZ",
    "10 kHz": "10KHZ",
    "30 kHz": "30KHZ",
    "100 kHz": "100KHZ",
    "300 kHz": "300KHZ",
    "1 MHz": "1MHZ",
    "3 MHz": "3MHZ",
}

# Trace Modes; "Average" is currently not implemented
TRACE_MODES = ["Current", "Max hold", "Min hold"]


class Device(EmptyDevice):
    """Device class for HP 859xE Spectrum Analyzer."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "HP859xE"

        self.variables = ["Frequency", "Power"]
        self.units = ["Hz", "dBm"]
        self.plottype = [True, True]  # True to plot data
        self.savetype = [True, True]  # True to save data

        self.port_manager = True
        self.port_types = ["GPIB"]

        self.port_properties = {
            "timeout": 100,  # required for very slow sweeps
        }

        # kept as attributes for scripts that read them
        self.rbws = RBWS
        self.vbws = VBWS
        self.trace_modes = TRACE_MODES

        self.gui_parameters: dict[str, Any] = {}
        self.center_span: bool = True
        self.frequency_1: float = 900e6
        self.frequency_2: float = 1.8e9
        self.reflev: float = 0.0
        self.rbw: str = "Auto"
        self.vbw: str = "Auto"
        self.vavg: bool = False
        self.trace_mode: str = "Current"
        self.repetitions: int = 10
        self.frequencies: np.ndarray = np.array([])
        self.data: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Frequency label 1": ["Center frequency in Hz:", "Min frequency in Hz:"],
            "Frequency value 1": "900E06",
            "Frequency label 2": ["Frequency span in Hz:", "Max frequency in Hz:"],
            "Frequency value 2": "1.8E09",
            # Reference level in dBm, currently not sent to the instrument
            "Reference level in dBm": 0.00,
            "Resolution bandwidth": list(RBWS),
            "Video bandwidth": list(VBWS),
            # Video averaging to localise small peaks near the noise level
            "Video averaging": False,
            # Normal sweep record, max hold or min hold
            "Trace mode": TRACE_MODES,
            # the amount of single sweeps to use for finding the maximum values; a definition by time is not offered,
            # as it can interrupt even the first sweep when a very small RBW requires a long sweep time
            "Trace mode integration": 10,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and checks them."""
        self.gui_parameters = parameters
        self.rbw = parameters.get("Resolution bandwidth", "Auto")
        self.vbw = parameters.get("Video bandwidth", "Auto")
        self.vavg = bool(parameters.get("Video averaging", False))
        self.trace_mode = parameters.get("Trace mode", "Current")

    def initialize(self) -> None:
        """Erase trace A; this also removes a max or min hold."""
        self.blank_trace("TRA")

    def configure(self) -> None:
        """Check the parameters and set frequencies, bandwidths and video averaging."""
        label_1 = self.gui_parameters.get("Frequency label 1", "Center frequency in Hz:")
        label_2 = self.gui_parameters.get("Frequency label 2", "Frequency span in Hz:")
        self.center_span = label_1 == "Center frequency in Hz:"
        if self.center_span and label_2 != "Frequency span in Hz:":
            msg = "Input with Center frequency requires second frequency to be entered as Span"
            raise ValueError(msg)
        if not self.center_span and label_2 != "Max frequency in Hz:":
            msg = "Input with Min frequency requires second frequency to be entered as Max"
            raise ValueError(msg)
        # rounded to whole Hz as sent by the frequency setters, so that the frequency axis matches the instrument
        self.frequency_1 = float(round(float(self.gui_parameters.get("Frequency value 1", "900E06"))))
        self.frequency_2 = float(round(float(self.gui_parameters.get("Frequency value 2", "1.8E09"))))
        self.reflev = float(self.gui_parameters.get("Reference level in dBm", 0.0))
        self.repetitions = int(self.gui_parameters.get("Trace mode integration", 10))
        for name, value, options in [
            ("Resolution bandwidth", self.rbw, RBWS),
            ("Video bandwidth", self.vbw, VBWS),
            ("Trace mode", self.trace_mode, TRACE_MODES),
        ]:
            if value not in options:
                msg = f"{name} '{value}' is not supported. Use one of {list(options)}."
                raise ValueError(msg)

        # a trace has 401 points from center - span/2 to center + span/2, or from start to stop
        if self.center_span:
            self.frequencies = np.linspace(
                self.frequency_1 - self.frequency_2 / 2,
                self.frequency_1 + self.frequency_2 / 2,
                TRACE_POINTS,
            )
            self.set_center_frequency(self.frequency_1)
            self.set_span(self.frequency_2)
        else:
            self.frequencies = np.linspace(self.frequency_1, self.frequency_2, TRACE_POINTS)
            self.set_start_frequency(self.frequency_1)
            self.set_stop_frequency(self.frequency_2)

        self.set_resolution_bandwidth(RBWS[self.rbw])
        self.set_video_bandwidth(VBWS[self.vbw])
        self.set_video_averaging(self.vavg)

    def unconfigure(self) -> None:
        """Switch video averaging off, clear the traces and return to continuous sweeps."""
        if self.vavg:
            # disable video averaging if it was enabled before
            self.set_video_averaging(False)

        # clears trace a to c, disabling max and min hold functions
        self.blank_trace("TRA")
        # makes sure Trace A is the active one
        self.clear_write("TRA")
        # return to continuous sweep upon exit
        self.set_single_sweep(False)

    def measure(self) -> None:
        """Record one sweep, or the max or min hold of several sweeps."""
        self.set_single_sweep(True)

        # makes sure Trace A is the active one
        self.clear_write("TRA")

        # in case the standard acquisition mode "Current" is used, we ignore the repetitions set via GUI
        if self.trace_mode == "Current":
            self.take_sweep()
            return

        if self.trace_mode == "Max hold":
            self.max_hold("TRA")
        else:
            self.min_hold("TRA")
        for _ in range(self.repetitions):
            self.take_sweep()

    def read_result(self) -> None:
        """Read trace A."""
        self.data = self.get_trace("TRA")

    def call(self) -> list:
        """Return frequencies and powers of the trace."""
        return [self.frequencies, self.data]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (ID?)."""
        return self.port.query("ID?")

    @command(kind="run")
    def blank_trace(self, trace: Trace) -> None:
        """Erase a trace and remove a max or min hold."""
        self.port.write(f"BLANK {trace}")

    @command(kind="run")
    def clear_write(self, trace: Trace) -> None:
        """Clear a trace and make it the active trace that sweeps write to."""
        self.port.write(f"CLRW {trace}")

    @command(kind="run")
    def max_hold(self, trace: Trace) -> None:
        """Let a trace keep the maximum of all following sweeps."""
        self.port.write(f"MXMH {trace}")

    @command(kind="run")
    def min_hold(self, trace: Trace) -> None:
        """Let a trace keep the minimum of all following sweeps."""
        self.port.write(f"MINH {trace}")

    @command
    def set_center_frequency(self, center_frequency: Hertz) -> None:
        """Set the center frequency in Hz, with a resolution of 1 Hz."""
        self.port.write(f"CF{center_frequency:.0f}HZ")

    @command
    def set_span(self, span: Hertz) -> None:
        """Set the frequency span in Hz, with a resolution of 1 Hz."""
        self.port.write(f"SP{span:.0f}HZ")

    @command
    def set_start_frequency(self, start_frequency: Hertz) -> None:
        """Set the start frequency in Hz, with a resolution of 1 Hz."""
        self.port.write(f"FA{start_frequency:.0f}HZ")

    @command
    def set_stop_frequency(self, stop_frequency: Hertz) -> None:
        """Set the stop frequency in Hz, with a resolution of 1 Hz."""
        self.port.write(f"FB{stop_frequency:.0f}HZ")

    @command
    def set_resolution_bandwidth(self, resolution_bandwidth: str) -> None:
        """Set the resolution bandwidth, e.g. AUTO or 10KHZ."""
        self.port.write(f"RB {resolution_bandwidth}")

    @command
    def set_video_bandwidth(self, video_bandwidth: str) -> None:
        """Set the video bandwidth, e.g. AUTO or 10KHZ."""
        self.port.write(f"VB {video_bandwidth}")

    @command
    def set_video_averaging(self, video_averaging: bool) -> None:
        """Switch video averaging on or off."""
        self.port.write(f"VAVG {'ON' if video_averaging else 'OFF'}")

    @command
    def set_single_sweep(self, single_sweep: bool) -> None:
        """Select single sweeps (SNGLS), which take_sweep starts, or continuous sweeps (CONTS)."""
        self.port.write("SNGLS" if single_sweep else "CONTS")

    @command(kind="run")
    def take_sweep(self) -> None:
        """Take a sweep and wait for its end."""
        self.port.write("TS")

    @command(returns=("powers",), reads="last")
    def get_trace(self, trace: Trace) -> list[float]:
        """Return the powers of a trace in dBm."""
        return [float(value) for value in self.port.query(f"{trace}?").split(",")]
