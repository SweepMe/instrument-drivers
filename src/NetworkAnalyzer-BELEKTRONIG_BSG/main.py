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
# * Module: NetworkAnalyzer
# * Instrument: BELEKTRONIG BSG0302

"""SweepMe! network-analyzer driver for BELEKTRONIG BSG0302 S-parameter scans."""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

import numpy as np
from numpy.typing import NDArray
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

FREQUENCY_MIN_HZ = 1e6
FREQUENCY_MAX_HZ = 215e6
POWER_MIN_DBM = -30.0
POWER_MAX_DBM = 36.0
POINTS_MIN = 2
POINTS_MAX = 65535
SCAN_BLOCK_POINTS = 8
SCAN_READ_ATTEMPTS = 100
VALID_SPARAMETERS = ("S11", "S12", "S21", "S22")
DIRECTION_COMMAND = {"reflection": "3", "transmission": "4"}  # digit of the scan commands

# write commands are processed within 10-50 ms before the device sends its acknowledge byte
ACKNOWLEDGE_DELAY_S = 0.05

# What the communication commands take and answer
Channel = Annotated[int, Selector(), Range(1, 2)]
Direction = Annotated[Literal["reflection", "transmission"], Selector()]
SParameter = Literal["S11", "S12", "S21", "S22"]
Hertz = Annotated[float, Unit("Hz"), Range(FREQUENCY_MIN_HZ, FREQUENCY_MAX_HZ)]
ScanPoints = Annotated[int, Range(POINTS_MIN, POINTS_MAX)]
DecibelMilliwatts = Annotated[float, Unit("dBm"), Range(POWER_MIN_DBM, POWER_MAX_DBM)]


class Device(EmptyDevice):
    """Driver for BELEKTRONIG BSG0302 reflection/transmission S-parameter scans."""

    def __init__(self) -> None:
        """Initialize the device class and the communication parameters."""
        super().__init__()

        self.shortname = "BSG0302"

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 9600,
            "timeout": 0.5,
            "EOL": "\r",
        }

        self.sparameters: list[str] = ["S11"]

        # raw GUI texts, converted in initialize
        self.source_power_text: str = "0.0"
        self.frequency_start_text: str = "1e6"
        self.frequency_stop_text: str = "215e6"
        self.points_text: str = "101"

        self.source_power: float = 0.0
        self.frequency_start_hz: float = FREQUENCY_MIN_HZ
        self.frequency_stop_hz: float = FREQUENCY_MAX_HZ
        self.points: int = 101

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameter options of the driver."""
        return {
            "Sparameters": "S11",
            "SourcePower": "0.0",  # max 10dbm
            "FrequencyStart": "1e6",
            "FrequencyEnd": "215e6",
            "FrequencyStepPointsType": ["Linear (points)"],
            "FrequencyStepPoints": "101",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameter selections and define the return variables."""
        self.sparameters = parameters.get("Sparameters", "S11").replace(" ", "").split(",")
        self.source_power_text = str(parameters.get("SourcePower", "0.0"))
        self.frequency_start_text = str(parameters.get("FrequencyStart", "1e6"))
        self.frequency_stop_text = str(parameters.get("FrequencyEnd", "215e6"))
        self.points_text = str(parameters.get("FrequencyStepPoints", "101"))

        self.variables = ["Frequency", *self.sparameters]
        self.units = ["Hz", *(["dB"] * len(self.sparameters))]
        self.plottype = [True, *([False] * len(self.sparameters))]
        self.savetype = [True, *([True] * len(self.sparameters))]

    # --- SweepMe! semantic phases ---------------------------------------------------------------

    def initialize(self) -> None:
        """Validate the scan settings and that the device responds."""
        try:
            self.source_power = float(self.source_power_text)
            self.frequency_start_hz = float(self.frequency_start_text)
            self.frequency_stop_hz = float(self.frequency_stop_text)
            self.points = int(float(self.points_text))
        except ValueError:
            msg = "Source power, frequency start, frequency end and points must be numbers."
            raise ValueError(msg) from None

        for s_parameter in self.sparameters:
            if s_parameter not in VALID_SPARAMETERS:
                msg = f"invalid S-parameter '{s_parameter}'. Use any of {VALID_SPARAMETERS}."
                raise Exception(msg)

        if not FREQUENCY_MIN_HZ <= self.frequency_start_hz < self.frequency_stop_hz <= FREQUENCY_MAX_HZ:
            msg = (
                f"Frequency range must satisfy {FREQUENCY_MIN_HZ * 1e-6} MHz <= start < stop <= "
                f"{FREQUENCY_MAX_HZ * 1e-6} MHz."
            )
            raise Exception(msg)

        if not POINTS_MIN <= self.points <= POINTS_MAX:
            msg = f"Points {self.points} out of range ({POINTS_MIN}-{POINTS_MAX})."
            raise Exception(msg)

        if self.get_identification() <= 0:
            msg = "No valid serial number returned. Check port and baud rate."
            raise Exception(msg)

    def configure(self) -> None:
        """Set the source power of the channels used by the requested S-parameters."""
        # assumption: a scan uses the output power that is set with p3 on its channel
        channels = sorted({self._scan_channel(s_parameter) for s_parameter in self.sparameters})
        for channel in channels:
            self.set_output_power_dbm(channel, self.source_power)

    def call(self) -> list[NDArray[np.float64]]:
        """Run each requested S-parameter scan and return the frequency and S arrays."""
        frequencies = np.linspace(self.frequency_start_hz, self.frequency_stop_hz, self.points)
        results: list[NDArray[np.float64]] = [frequencies]
        for s_parameter in self.sparameters:
            results.append(self.get_s_scan(s_parameter))
        return results

    # --- Wrapped device commands --------------------------------------------------------------------------------

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> int:
        """Return the device serial number (command N20)."""
        return self._query("N20", 4, signed=True)

    @command
    def set_output_power_dbm(self, channel: Channel, output_power_dbm: DecibelMilliwatts) -> None:
        """Set the output power in dBm (command p3, -30 to 36 dBm)."""
        self._write(f"p3{channel}", int(output_power_dbm * 100), 2, signed=True)

    @command(returns=("s_parameter",), composite=True)
    def get_s_scan(self, s_parameter: SParameter) -> NDArray[np.float64]:
        """Configure, trigger and read a reflection or transmission scan.

        S11/S22 use a reflection scan, S12/S21 a transmission scan. The channel is 2 for S2x and 1 otherwise. Returns
        the S array in dB.
        """
        channel = self._scan_channel(s_parameter)
        direction = "transmission" if s_parameter in ("S12", "S21") else "reflection"

        self.set_scan_points(channel, self.points, direction)
        self.set_start_frequency(channel, self.frequency_start_hz, direction)
        self.set_stop_frequency(channel, self.frequency_stop_hz, direction)
        self.trigger_measurement(channel, direction)

        return self.fetch_scan_data(self.points)

    @staticmethod
    def _scan_channel(s_parameter: str) -> int:
        """Return the channel used for an S-parameter scan: 2 for S2x, 1 otherwise."""
        return 2 if s_parameter.startswith("S2") else 1

    @command(returns=("s_parameter",), reads="last")
    def fetch_scan_data(self, points: ScanPoints) -> NDArray[np.float64]:
        """Read back the scan points in blocks of 8 as big-endian int16 (value/100 = dB), command S50."""
        bsg_int16 = np.dtype(np.int16).newbyteorder(">")
        s_values = np.array([])
        remaining = points
        while remaining > 0:
            count = min(remaining, SCAN_BLOCK_POINTS)
            need = count * 2
            self.port.port.reset_input_buffer()
            self.port.write("S50")
            block = b""
            attempts = 0
            while len(block) < need and attempts < SCAN_READ_ATTEMPTS:
                if self.is_run_stopped():
                    msg = "Scan readout aborted because the run was stopped."
                    raise Exception(msg)
                block += self.port.read_raw(need - len(block))
                attempts += 1
            if len(block) < need:
                msg = f"Scan readout incomplete: received {len(block)} of {need} bytes. Check the connection."
                raise Exception(msg)
            value_db = np.frombuffer(block, count=count, dtype=bsg_int16) / 100
            s_values = np.append(s_values, value_db)
            remaining -= SCAN_BLOCK_POINTS
        return s_values

    # --- Scan settings -----------------------------------------------------------------------

    @command
    def set_start_frequency(self, channel: Channel, frequency_start: Hertz, direction: Direction) -> None:
        """Set the start frequency for a scan (command d3x for reflection, d4x for transmission)."""
        command = f"d{DIRECTION_COMMAND[direction]}{channel}"
        self._write(command, int(frequency_start), 4, signed=True)

    @command
    def set_stop_frequency(self, channel: Channel, frequency_stop: Hertz, direction: Direction) -> None:
        """Set the stop frequency for a scan (command g3x for reflection, g4x for transmission)."""
        command = f"g{DIRECTION_COMMAND[direction]}{channel}"
        self._write(command, int(frequency_stop), 4, signed=True)

    @command
    def set_scan_points(self, channel: Channel, points: ScanPoints, direction: Direction) -> None:
        """Set the number of points for a scan (command q3x for reflection, q4x for transmission)."""
        command = f"q{DIRECTION_COMMAND[direction]}{channel}"
        self._write(command, points, 2, signed=False)

    @command
    def trigger_measurement(self, channel: Channel, direction: Direction) -> None:
        """Trigger a scan measurement (command t3x for reflection, t4x for transmission)."""
        command = f"t{DIRECTION_COMMAND[direction]}{channel}"
        self._write(command, 1, 1, signed=False)

    # --- Low level framing -----------------------------------------------------------------------

    def _write(self, command: str, parameter: int, num_bytes: int, *, signed: bool) -> None:
        """Send a write command with a big-endian parameter and check the acknowledge byte.

        The input buffer is flushed first and the whole reply is drained after the processing time, so that a stale
        byte can never be taken as the acknowledge of the next command.
        """
        payload = command + parameter.to_bytes(num_bytes, "big", signed=signed).decode("latin-1")
        self.port.port.reset_input_buffer()
        self.port.write(payload)
        time.sleep(ACKNOWLEDGE_DELAY_S)
        reply = self.port.read_raw(max(1, self.port.in_waiting()))
        for status in reply:
            self._check_error(status)

    def _query(self, command: str, num_ret_bytes: int, *, signed: bool) -> int:
        """Send a read command and return the big-endian integer response."""
        self.port.port.reset_input_buffer()
        self.port.write(command)
        return int.from_bytes(self.port.read_raw(num_ret_bytes), "big", signed=signed)

    @staticmethod
    def _check_error(status: int) -> None:
        """Raise on the BSG status byte error bits (0 means no error / no response)."""
        errors = {
            1 << 1: "no active command",
            1 << 2: "incorrect channel number",
            1 << 3: "parameter out of range",
            1 << 5: "incorrect termination character",
        }
        for bit, message in errors.items():
            if status & bit:
                msg = f"BSG0302 communication error: {message}."
                raise Exception(msg)
