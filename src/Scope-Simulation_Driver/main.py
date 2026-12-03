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
# * Instrument: Simulation Oscilloscope

"""SweepMe! driver of a simulated oscilloscope with two channels."""

from __future__ import annotations

from typing import Annotated, Any

import numpy as np
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Seconds = Annotated[float, Unit("s")]
Hertz = Annotated[float, Unit("Hz")]
Volts = Annotated[float, Unit("V")]
Channel = Annotated[int, Selector(), Range(1, 2)]

MIN_POINTS = 2
"""Fewest points of a waveform that set_timebase accepts."""

MAX_POINTS = 1_000_000
"""Most points of a waveform that set_timebase accepts."""


class Device(EmptyDevice):
    """Simulated Oscilloscope Driver Class.

    This driver returns a simulated sine (Ch1) and cosine (Ch2) wave signal with a frequency of 1 kHz and an amplitude
    of 1 V. Each channel clips the signal to its offset +/- voltage range.

    If a Signal-Simulation_Driver is used at the same time, channel 1 shows its signal instead of the sine.
    """

    def __init__(self) -> None:
        """Initialize the simulated oscilloscope."""
        super().__init__()

        self.shortname = "Simulation"

        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]  # True to plot data
        self.savetype = [True]  # True to save data

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = "Simulation Scope"

        self.sampling_rate_type: str = "Sampling rate in Hz"
        self.sampling_rate: float = 1e6  # as the GUI default: 1000 points
        self.time_range: float = 1e-3

        self.channel1: bool = False
        self.channel1_range: float = 5.0
        self.channel1_offset: float = 0.0

        self.channel2: bool = False
        self.channel2_range: float = 5.0
        self.channel2_offset: float = 0.0

        self.use_simulated_signal: bool = False
        """If True, the driver uses the simulated signal from a Signal-Simulation driver in the same branch."""

    def find_ports(self) -> list[str]:
        """Return dummy port."""
        return ["Simulation Scope"]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            # Timing:
            "TimeRange": ["Time range in s"],
            "TimeRangeValue": ["1e-3"],
            "SamplingRateType": ["Sampling rate in Hz"],
            "SamplingRate": ["1e6"],
            # Channels:
            "Channel1": True,
            "Channel2": False,
            "Channel1_Name": "Ch1",
            "Channel2_Name": "Ch2",
            "Channel1_Range": [5.0, 2.0, 1.0, 0.5, 0.2, 0.1, 0.05, 0.02, 0.01],
            "Channel2_Range": [5.0, 2.0, 1.0, 0.5, 0.2, 0.1, 0.05, 0.02, 0.01],
            "Channel1_Offset": 0.0,
            "Channel2_Offset": 0.0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "Simulation Scope")
        self.sampling_rate_type = parameters.get("SamplingRateType", "Sampling rate in Hz")
        self.channel1 = bool(parameters.get("Channel1", True))
        self.channel2 = bool(parameters.get("Channel2", False))

        # Return Variables
        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]  # True to plot data
        self.savetype = [True]  # True to save data

        for channel, enabled in ((1, self.channel1), (2, self.channel2)):
            if enabled:
                self.variables += [parameters.get(f"Channel{channel}_Name", f"Ch{channel}")]
                self.units += ["V"]
                self.plottype += [True]  # True to plot data
                self.savetype += [True]  # True to save data

    def configure(self) -> None:
        """Convert and check the GUI parameters; it runs at every start of the branch and after a reconfigure."""
        parameters = self.gui_parameters
        self.time_range = float(parameters.get("TimeRangeValue", 1e-3))
        self.sampling_rate = float(parameters.get("SamplingRate", 1e6))
        if self.time_range <= 0 or self.sampling_rate <= 0:
            msg = (
                f"Time range ({self.time_range} s) and sampling rate ({self.sampling_rate} Hz) must be greater "
                "than 0."
            )
            raise ValueError(msg)

        for channel in (1, 2):
            if getattr(self, f"channel{channel}"):
                voltage_range = float(parameters.get(f"Channel{channel}_Range", 5.0))
                if voltage_range <= 0:
                    msg = f"Range of channel {channel} is {voltage_range} V, but it must be greater than 0 V."
                    raise ValueError(msg)
                setattr(self, f"channel{channel}_range", voltage_range)
                setattr(self, f"channel{channel}_offset", float(parameters.get(f"Channel{channel}_Offset", 0.0)))

        # If the Signal-Simulation driver is used in the sequencer, use its signal
        self.use_simulated_signal = "Simulated signal" in self.device_communication

    def call(self) -> list[list[float]]:
        """Generate simulated data."""
        time = self._time_axis()
        data = [time]

        if self.channel1:
            data.append(self._digitize(self._input_signal(1, time), self.channel1_range, self.channel1_offset))

        if self.channel2:
            data.append(self._digitize(self._input_signal(2, time), self.channel2_range, self.channel2_offset))

        return data

    SIGNAL_AMPLITUDE: float = 1.0
    """Amplitude in V of the simulated 1 kHz sine (channel 1) and cosine (channel 2)."""

    def _time_axis(self) -> np.ndarray:
        """Return the sampling times; the number of points is rounded, so floating point steps add no extra point."""
        points = round(float(self.time_range) * float(self.sampling_rate))
        return np.arange(points) / float(self.sampling_rate)

    @staticmethod
    def _digitize(signal: np.ndarray, voltage_range: float, offset: float) -> np.ndarray:
        """Clip the signal to the window offset +/- range, like an overdriven input of a real oscilloscope."""
        return np.clip(signal, offset - voltage_range, offset + voltage_range)

    def _input_signal(self, channel: int, time: np.ndarray) -> np.ndarray:
        """Return the signal in V at the input of a channel, before it is digitized.

        Channel 1 shows the signal of a Signal-Simulation_Driver if one shares it in device_communication. This is
        checked at every acquisition, so the oscilloscope also works on its own and follows a generator that is added
        or removed later.
        """
        shared_signal = None
        if channel == 1:
            shared_signal = self.device_communication.get("Simulated signal")
            self.use_simulated_signal = shared_signal is not None
        if shared_signal is not None:
            # Pass a copy, so a generator can never change the time axis of the oscilloscope.
            return np.asarray(shared_signal(time.copy()), dtype=float) * np.ones_like(time)
        wave = np.sin(time * 2 * np.pi * 1e3) if channel == 1 else np.cos(time * 2 * np.pi * 1e3)
        return self.SIGNAL_AMPLITUDE * wave

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # Channel 1 shows a 1 kHz sine and channel 2 a 1 kHz cosine, each with an amplitude of 1 V and clipped to the window
    # offset +/- voltage range of the channel. If a Signal-Simulation_Driver is connected at the same time, channel 1
    # shows its signal instead. The commands do not need 'initialize' or 'configure'.

    # check_driver: ignore DC012 - a Range is inclusive, but 0 must be refused; also checks the number of points
    @command
    def set_timebase(
        self,
        time_range: Annotated[Seconds, Range(0.0, None)],
        sampling_rate: Annotated[Hertz, Range(0.0, None)],
    ) -> None:
        """Set the acquisition time in s and the sampling rate in Hz, both greater than 0, for 2 to 1,000,000 points."""
        if time_range <= 0 or sampling_rate <= 0:
            msg = "Time range and sampling rate must be greater than 0."
            raise ValueError(msg)
        points = time_range * sampling_rate
        if not MIN_POINTS <= points <= MAX_POINTS:
            msg = f"Time range and sampling rate give {points:.0f} points, but 2 to 1,000,000 are allowed."
            raise ValueError(msg)
        self.time_range = time_range
        self.sampling_rate = sampling_rate

    @command(returns=("time_range", "sampling_rate"), reads="setpoint")
    def get_timebase(self) -> tuple[Seconds, Hertz]:
        """Return (time range in s, sampling rate in Hz)."""
        return float(self.time_range), float(self.sampling_rate)

    # check_driver: ignore DC012 - a Range is inclusive, but a voltage range of 0 V must be refused
    @command
    def set_channel(
        self,
        channel: Channel,
        channel_enabled: bool = True,
        voltage_range: Annotated[Volts, Range(0.0, None)] = 5.0,
        offset: Volts = 0.0,
    ) -> None:
        """Enable or disable a channel and set its voltage range in V (greater than 0 V) and offset in V."""
        if voltage_range <= 0:
            msg = f"Voltage range {voltage_range} V must be greater than 0 V."
            raise ValueError(msg)
        setattr(self, f"channel{channel}", channel_enabled)
        setattr(self, f"channel{channel}_range", voltage_range)
        setattr(self, f"channel{channel}_offset", offset)

    @command(returns=("channel_enabled", "voltage_range", "offset"), reads="setpoint")
    def get_channel(self, channel: Channel) -> tuple[bool, Volts, Volts]:
        """Return (whether the channel is enabled, its voltage range in V, its offset in V)."""
        return (
            bool(getattr(self, f"channel{channel}")),
            float(getattr(self, f"channel{channel}_range")),
            float(getattr(self, f"channel{channel}_offset")),
        )

    # check_driver: ignore DC012 - checks whether the channel is enabled, not its range
    @command(returns=("time", "voltage"))
    def acquire_waveform(
        self,
        channel: Channel,
    ) -> tuple[list[Seconds], list[Volts]]:
        """Acquire the waveform of an enabled channel and return (time in s, voltage in V) as lists."""
        if not getattr(self, f"channel{channel}"):
            msg = f"Channel {channel} is not enabled. Use 'set_channel' first."
            raise ValueError(msg)
        time = self._time_axis()
        voltage_range = float(getattr(self, f"channel{channel}_range"))
        offset = float(getattr(self, f"channel{channel}_offset"))
        voltage = self._digitize(self._input_signal(channel, time), voltage_range, offset)
        return time.tolist(), voltage.tolist()
