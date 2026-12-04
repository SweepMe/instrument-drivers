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
# * Module: Scope
# * Instrument: Keithley 194

"""SweepMe! Scope driver for the waveform mode of the Keithley 194/194A high speed voltmeter."""

from __future__ import annotations

from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Elements, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Channel = Annotated[int, Selector(), Range(1, 2)]
Hertz = Annotated[float, Unit("Hz")]
Seconds = Annotated[float, Unit("s")]
Volts = Annotated[float, Unit("V")]
Voltages = Annotated[np.ndarray, Elements(Volts)]
VoltageRange = Literal["320 mV", "3.2 V", "32 V", "200 V"]
TriggerSource = Literal[
    "Continuous (int)",
    "Single (int)",
    "Continuous (ext)",
    "Single (ext)",
    "Continuous (pos. slope)",
    "Single (pos. slope)",
    "Continuous (neg. slope)",
    "Single (neg. slope)",
]
InputFilter = Literal["Off", "500kHz", "50kHz"]
Coupling = Literal["DC", "AC", "Ground"]

# Measuring ranges; autoranging ("R0") is not available in waveform mode
RANGES: dict[str, str] = {
    "320 mV": "R1",
    "3.2 V": "R2",
    "32 V": "R3",
    "200 V": "R4",
}

# Voltage of one count of the A/D converter per range, used to scale the samples
RANGE_SCALES: dict[str, float] = {
    "320 mV": 1e-05,
    "3.2 V": 1e-04,
    "32 V": 1e-03,
    "200 V": 1e-02,
}

# T26 and T27 trigger immediately on X, T6 and T7 on an external trigger signal, T20 to T23 on a slope of the signal
TRIGGERS: dict[str, str] = {
    "Continuous (int)": "T26",
    "Single (int)": "T27",
    "Continuous (ext)": "T6",
    "Single (ext)": "T7",
    "Continuous (pos. slope)": "T20",
    "Single (pos. slope)": "T21",
    "Continuous (neg. slope)": "T22",
    "Single (neg. slope)": "T23",
}

FILTERS: dict[str, str] = {
    "Off": "P0",
    "500kHz": "P1",
    "50kHz": "P2",
}

COUPLINGS: dict[str, str] = {
    "DC": "I0",
    "AC": "I1",
    "Ground": "I2",
}

SLOPE_TRIGGER_SUFFIX = "slope)"
"""Trigger sources ending with this text trigger on the signal and need a trigger level."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def to_float(value: Any, name: str) -> float:  # noqa: ANN401 - a GUI value of any type
    """Convert a GUI value to a float, or raise a ValueError naming the parameter."""
    try:
        return float(value)
    except (TypeError, ValueError) as e:
        msg = f"{name} must be a number, not '{value}'."
        raise ValueError(msg) from e


class Device(EmptyDevice):
    """SweepMe! Scope driver for the waveform mode of the Keithley 194/194A high speed voltmeter."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Keithley194Waveform"

        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB"]

        self.port_properties = {
            "timeout": 10,
            "delay": 0.05,
        }

        # GUI parameters
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.channels: list[int] = []

        # values converted and checked by configure
        self.trigger_source: str = "Single (int)"
        self.trigger_level: float = 0.0
        self.sampling_rate: float = 1e4
        self.acquisition_time: float = 1e-4
        self.input_filter: str = "Off"
        self.coupling: str = "DC"
        self.trigger_delay: float = 0.0

        # range set by set_range, used to scale the samples
        self.voltage_range: str = ""

        # results
        self.timecode: np.ndarray = np.array([])
        self.voltages: np.ndarray = np.array([])

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields with their defaults; the trigger level is offered only for slope triggers."""
        trigger = parameters.get("TriggerSource", "Single (int)")

        new_parameters: dict[str, Any] = {
            "SamplingRate": "1E+04",
            "SamplingRateType": ["Samples per s"],
            "TimeRange": ["Time range in s"],
            "TimeRangeValue": "1E-04",
            "TriggerSource": list(TRIGGERS),
            "Filter": list(FILTERS),
            "TriggerDelay": 0.000,
        }

        if str(trigger).endswith(SLOPE_TRIGGER_SUFFIX):
            new_parameters["TriggerLevel"] = 0.000

        for i in range(1, 3):
            new_parameters[f"Channel{i}"] = i == 1  # channel 1 is selected by default
            new_parameters[f"Channel{i}_Name"] = f"CH{i}"
            new_parameters[f"Channel{i}_Range"] = list(RANGES)
            new_parameters[f"Channel{i}_Coupling"] = list(COUPLINGS)

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")

        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]
        self.savetype = [True]

        self.channels = []
        for i in range(1, 3):
            if parameters.get(f"Channel{i}", False):
                self.channels.append(i)
                self.variables.append(parameters.get(f"Channel{i}_Name", f"CH{i}"))
                self.units.append("V")
                self.plottype.append(True)
                self.savetype.append(True)

    def initialize(self) -> None:
        """Set up the GPIB communication and the binary data format."""
        self.enable_eoi_disable_holdoff()
        self.set_binary_data_format()
        self.clear_waveform_output()

    def configure(self) -> None:
        """Convert and check the GUI values, then write the waveform settings of the selected channel."""
        parameters = self.gui_parameters

        if len(self.channels) == 0:
            msg = "Please select one channel for recording."
            raise ValueError(msg)
        if len(self.channels) > 1:
            msg = "Please select only one channel for recording, the driver records a single channel."
            raise ValueError(msg)
        channel = self.channels[0]

        self.trigger_source = parameters.get("TriggerSource", "Single (int)")
        lookup(TRIGGERS, "Trigger source", self.trigger_source)
        self.trigger_level = 0.0
        if self.trigger_source.endswith(SLOPE_TRIGGER_SUFFIX):
            self.trigger_level = to_float(parameters.get("TriggerLevel", 0.0), "Trigger level in V")

        self.sampling_rate = to_float(parameters.get("SamplingRate", "1E+04"), "Sampling rate in samples per s")
        if not self.sampling_rate > 0:
            msg = f"Sampling rate must be above 0 samples per s, not {self.sampling_rate}."
            raise ValueError(msg)

        self.acquisition_time = to_float(parameters.get("TimeRangeValue", "1E-04"), "Time range in s")
        if not self.acquisition_time > 0:
            msg = f"Time range must be above 0 s, not {self.acquisition_time}."
            raise ValueError(msg)

        voltage_range = parameters.get(f"Channel{channel}_Range", "320 mV")
        lookup(RANGES, f"Channel {channel} range", voltage_range)
        self.input_filter = parameters.get("Filter", "Off")
        lookup(FILTERS, "Filter", self.input_filter)
        self.coupling = parameters.get(f"Channel{channel}_Coupling", "DC")
        lookup(COUPLINGS, f"Channel {channel} coupling", self.coupling)
        self.trigger_delay = to_float(parameters.get("TriggerDelay", 0.0), "Trigger delay in s")

        # Setting the waveform mode on both channels disarms the A/D converters of both, so that the unused channel
        # does not feed results into the output buffer, which would be read instead of those of the selected channel.
        self.select_waveform_mode(1)
        self.select_waveform_mode(2)

        # a single external trigger disables the other channel
        self.disable_channel(2 if channel == 1 else 1)
        self.select_channel(channel)

        # the following commands act on the selected channel
        self.set_sampling_rate(self.sampling_rate)
        self.request_sampling_rate_status()
        self.set_acquisition_time(self.acquisition_time)
        self.request_number_of_samples_status()
        self.set_range(voltage_range)
        self.set_filter(self.input_filter)
        self.set_coupling(self.coupling)
        self.set_trigger_delay(self.trigger_delay)
        self.disable_reading_buffer()

    def unconfigure(self) -> None:
        """Set the trigger back to continuous."""
        self.set_continuous_talk_trigger()

    def measure(self) -> None:
        """Arm the trigger; immediate triggers start the acquisition at once."""
        self.arm_trigger(self.trigger_source, self.trigger_level)

    def read_result(self) -> None:
        """Read the waveform and create the time axis."""
        self.voltages = self.fetch_voltages()
        self.timecode = np.linspace(0, self.acquisition_time, len(self.voltages))

    def call(self) -> list[np.ndarray]:
        """Return the time axis and the voltages."""
        return [self.timecode, self.voltages]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # The 194 keeps a selected channel (C1 or C2); the commands without a channel act on the selected one.

    @command
    def enable_eoi_disable_holdoff(self) -> None:
        """Enable EOI on the GPIB bus and disable the bus hold-off on X (K2)."""
        self.port.write("K2X")

    @command
    def set_binary_data_format(self) -> None:
        """Set the data output format to binary (G7): a 6-byte header followed by the samples."""
        self.port.write("G7X")

    @command
    def clear_waveform_output(self) -> None:
        """Clear the waveform output and decrement the reading buffer pointer (B0)."""
        self.port.write("B0X")

    @command
    def select_waveform_mode(self, channel: Channel) -> None:
        """Select the channel and set it to waveform mode (F0), which also disarms its A/D converter."""
        self.port.write(f"C{channel}XF0X")

    @command
    def disable_channel(self, channel: Channel) -> None:
        """Select the channel and set its trigger to single external (T7), so that it does not acquire."""
        self.port.write(f"C{channel}T7X")

    @command
    def select_channel(self, channel: Channel) -> None:
        """Select the channel the following commands act on."""
        self.port.write(f"C{channel}X")

    @command
    def set_sampling_rate(self, sampling_rate: Hertz) -> None:
        """Set the sampling rate, rounded to whole Hz (S1)."""
        self.port.write(f"S1,{round(sampling_rate):.5E}X")

    @command
    def request_sampling_rate_status(self) -> None:
        """Request the sampling rate status word (U6), which the instrument sends on the next read."""
        self.port.write("U6X")

    @command
    def set_acquisition_time(self, acquisition_time: Seconds) -> None:
        """Set the measurement duration (N1); the number of samples follows from it and the sampling rate."""
        self.port.write(f"N1,{acquisition_time:.5E}X")

    @command
    def request_number_of_samples_status(self) -> None:
        """Request the number of samples status word (U5), which the instrument sends on the next read."""
        self.port.write("U5X")

    @command
    def set_range(self, voltage_range: VoltageRange) -> None:
        """Set the measuring range; fetch_voltages scales the samples with it."""
        self.port.write(f"{RANGES[voltage_range]}X")
        self.voltage_range = voltage_range

    @command
    def set_filter(self, input_filter: InputFilter) -> None:
        """Set the input filter."""
        self.port.write(f"{FILTERS[input_filter]}X")

    @command
    def set_coupling(self, coupling: Coupling) -> None:
        """Set the input coupling."""
        self.port.write(f"{COUPLINGS[coupling]}X")

    @command
    def set_trigger_delay(self, trigger_delay: Seconds) -> None:
        """Set the trigger delay (W1)."""
        self.port.write(f"W1,{trigger_delay}X")

    @command
    def disable_reading_buffer(self) -> None:
        """Disable the reading buffer (Q0)."""
        self.port.write("Q0X")

    @command
    def set_continuous_talk_trigger(self) -> None:
        """Set the trigger to continuous on talk (T0)."""
        self.port.write("T0X")

    @command(kind="run")
    def arm_trigger(
        self,
        trigger_source: TriggerSource,
        trigger_level: Annotated[Volts, Range(-200.0, 200.0)] = 0.0,
    ) -> None:
        """Arm the trigger; immediate triggers start at once. The trigger level is sent for slope triggers only."""
        if trigger_source.endswith(SLOPE_TRIGGER_SUFFIX):
            self.port.write(f"{TRIGGERS[trigger_source]},{trigger_level}X")
        else:
            self.port.write(f"{TRIGGERS[trigger_source]}X")

    @command(returns=("voltage",), reads="last")
    def fetch_voltages(self) -> Voltages:
        """Read the binary waveform of the last acquisition and scale it with the range set by set_range."""
        if self.voltage_range not in RANGE_SCALES:
            msg = "No range is known to scale the waveform, call set_range first."
            raise RuntimeError(msg)

        rawdata = self.port.read_raw()

        # The header has 6 bytes. Bit 6 of the unpacked first byte (big-endian bit order) is 0 for 8-bit and 1 for
        # 16-bit samples. The instrument uses 8-bit samples above 100 kHz or above 32768 samples; as the number of
        # samples follows from sampling rate and duration with rounding, the bit depth is taken from the header.
        bit_mode_flag = np.unpackbits(np.frombuffer(rawdata, dtype="u1", offset=0, count=1))[6]
        if bit_mode_flag == 0:
            bit_weight = 256
            samples = np.frombuffer(rawdata, dtype="i1", offset=6)
        else:
            bit_weight = 1
            samples = np.frombuffer(rawdata, dtype=">i2", offset=6)  # 16-bit big endian

        # Weight the samples by their bit depth and shift them by half the 16-bit span, as in the programming manual.
        # A sample of 0 stays 0 as before. Computed in floats: the shifted values do not fit the sample's integer type.
        counts = samples.astype(np.float64) * bit_weight
        counts = np.where(counts > 0, counts - 32768, np.where(counts < 0, counts + 32768, counts))
        return counts * RANGE_SCALES[self.voltage_range]
