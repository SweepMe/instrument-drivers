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
# * Module: Logger
# * Instrument: PC Microphone

"""SweepMe! driver that records a snippet from a microphone of the PC and returns its volume."""

from __future__ import annotations

import math
import time
import wave
from pathlib import Path
from typing import Annotated, Any

import numpy as np

# sounddevice (with PortAudio) comes from the libraries folder of this driver
import sounddevice as sd
from pysweepme.commands import Elements, Range, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

SAMPLE_RATE = 44100  # frames per second of the recording
BLOCK_SIZE = 1024  # frames per block read from the stream
SAMPLE_WIDTH = 2  # bytes per sample, the stream delivers int16
READ_TIMEOUT_S = 2.0  # longest wait for a block beyond its own duration
POLL_INTERVAL_S = 0.001  # wait between two checks of the frames available in the stream

ChannelCount = Annotated[int, Range(1, None)]
Samples = Annotated[np.ndarray, Elements(int)]


class Device(EmptyDevice):
    """Driver that records a snippet from a microphone of the PC per point and returns its volume."""

    def __init__(self) -> None:
        """Define the returned variables."""
        super().__init__()

        self.shortname = "Microphone"

        self.variables = ["Volume"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [False]

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.channel_count: int = 2
        self.duration: float = 0.5

        self.device_index: int = -1
        self.count: int = 0
        self.wave_folder: Path = Path()
        self.stream: sd.InputStream | None = None
        self.frames: list[np.ndarray] = []
        self.rms: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Channels": 2,
            "Duration": 0.5,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections; they are converted and checked in configure."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")

        self.variables = ["Volume"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [False]

    # check_driver: ignore DC004 - a hook of the Logger module that fills the Port field
    def find_ports(self) -> list[str]:
        """Return the input devices of the PC as '<index> - <name>'."""
        return [
            f"{index} - {device['name']}"
            for index, device in enumerate(sd.query_devices())
            if device["max_input_channels"] > 0
        ]

    def connect(self) -> None:
        """Find the input device selected in the Port field."""
        self.device_index = self._parse_device_index(self.port_string)

    def disconnect(self) -> None:
        """Close a stream that is still open, e.g. after the run was stopped during a point."""
        if self.stream is not None:
            self.stop_stream()

    def initialize(self) -> None:
        """Reset the point counter and find the folder of the wave files."""
        self.count = 0
        self.wave_folder = Path(str(self.get_folder("TEMP")))

    def configure(self) -> None:
        """Convert and check the number of channels and the duration."""
        channels = self.gui_parameters.get("Channels", 2)
        try:
            self.channel_count = int(channels)
        except ValueError:
            msg = f"Channels must be a whole number, not '{channels}'."
            raise ValueError(msg) from None
        if self.channel_count < 1:
            msg = f"Channels must be at least 1, not {self.channel_count}."
            raise ValueError(msg)

        duration = self.gui_parameters.get("Duration", 0.5)
        try:
            self.duration = float(duration)
        except ValueError:
            msg = f"Duration must be a number in s, not '{duration}'."
            raise ValueError(msg) from None
        if not math.isfinite(self.duration) or self._block_count() < 1:
            msg = (
                f"Duration must be at least {BLOCK_SIZE / SAMPLE_RATE:.4f} s, the length of one block of "
                f"{BLOCK_SIZE} frames at {SAMPLE_RATE} Hz, not {self.duration} s."
            )
            raise ValueError(msg)

    def start(self) -> None:
        """Open and start the input stream for this point."""
        self.count += 1
        self.start_stream(self.channel_count)

    def measure(self) -> None:
        """Record the snippet block by block and calculate the volume of its last block."""
        self.frames = []
        for _ in range(self._block_count()):
            if self.is_run_stopped():
                break
            self.frames.append(self.get_samples())

        # RMS of the last block, the volume
        self.rms = self._calculate_rms(self.frames[-1]) if self.frames else float("nan")

    def call(self) -> list[float]:
        """Stop and close the stream and return the volume."""
        self.stop_stream()

        return [self.rms]

    def finish(self) -> None:
        """Save the recorded snippet of this point as a wave file in the temporary folder."""
        self._write_wave_file(self.wave_folder / f"mic{self.device_index}_{self.count}.wav")

    # --- communication commands ---------------------------------------------

    @command(kind="run")
    def start_stream(self, channel_count: ChannelCount) -> None:
        """Open and start an int16 input stream at 44100 Hz with the given number of channels on the device."""
        self.stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=channel_count,
            dtype="int16",
            blocksize=BLOCK_SIZE,
            device=self.device_index,
        )
        self.stream.start()

    @command
    def stop_stream(self) -> None:
        """Stop and close the input stream; does nothing if no stream is open."""
        stream = self.stream
        if stream is None:
            return
        self.stream = None
        try:
            stream.stop()
        finally:
            stream.close()

    @command(returns=("samples",))
    def get_samples(self) -> Samples:
        """Read the next block of 1024 frames from the stream, an int16 array with one column per channel."""
        stream = self._get_open_stream()
        deadline = time.monotonic() + BLOCK_SIZE / SAMPLE_RATE + READ_TIMEOUT_S
        parts: list[np.ndarray] = []
        missing = BLOCK_SIZE
        while missing > 0:
            available = stream.read_available
            if available <= 0:
                if time.monotonic() > deadline:
                    msg = (
                        f"The microphone delivered {BLOCK_SIZE - missing} of {BLOCK_SIZE} frames within "
                        f"{BLOCK_SIZE / SAMPLE_RATE + READ_TIMEOUT_S:.2f} s. Check that it is still connected."
                    )
                    raise TimeoutError(msg)
                time.sleep(POLL_INTERVAL_S)
                continue
            data, overflowed = stream.read(min(available, missing))
            if overflowed:
                debug("Logger-PC_Microphone: input overflow, frames were lost before this block.")
            parts.append(data)
            missing -= len(data)
        return parts[0] if len(parts) == 1 else np.concatenate(parts)

    @command(returns=("volume",), composite=True)
    def get_volume(self) -> float:
        """Read the next block of 1024 frames from the stream and return its RMS over all channels."""
        return self._calculate_rms(self.get_samples())

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the name of the input device selected in the Port field."""
        return str(sd.query_devices(self._parse_device_index(self.port_string))["name"])

    # --- helpers --------------------------------------------------------------

    def _block_count(self) -> int:
        """Return the number of blocks recorded per point; the duration is rounded down to whole blocks."""
        return int(SAMPLE_RATE / BLOCK_SIZE * self.duration)

    def _get_open_stream(self) -> sd.InputStream:
        """Return the open stream, or raise if none is open."""
        if self.stream is None:
            msg = "No input stream is open, call start_stream first."
            raise RuntimeError(msg)
        return self.stream

    @staticmethod
    def _parse_device_index(port_string: str) -> int:
        """Return the device index of a port string '<index> - <name>' as find_ports lists it."""
        index_text = port_string.split(" - ", 1)[0]
        try:
            return int(index_text)
        except ValueError:
            msg = f"Select a microphone in the Port field, '{port_string}' does not start with a device index."
            raise ValueError(msg) from None

    @staticmethod
    def _calculate_rms(block: np.ndarray) -> float:
        """Return the root mean square of all samples of a block."""
        samples = block.astype(np.float64)
        return float(np.sqrt(np.mean(samples**2)))

    def _write_wave_file(self, path: Path) -> None:
        """Write the recorded frames as a 16-bit wave file."""
        with wave.open(str(path), "wb") as wave_file:
            wave_file.setnchannels(self.channel_count)
            wave_file.setsampwidth(SAMPLE_WIDTH)
            wave_file.setframerate(SAMPLE_RATE)
            wave_file.writeframes(b"".join(frame.tobytes() for frame in self.frames))
