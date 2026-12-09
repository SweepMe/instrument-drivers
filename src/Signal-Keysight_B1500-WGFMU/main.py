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
#
# SweepMe! driver
# * Module: Signal
# * Instrument: Keysight B1500

"""SweepMe! driver for the WGFMU modules of the Keysight B1500, which generate arbitrary waveforms and measure."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Annotated, Any

import numpy as np
from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pywgfmu import wgfmu

# What the communication commands take and answer: a WGFMU channel id is 100 * slot + channel, e.g. 101
Channel = Annotated[int, Selector()]
Seconds = Annotated[float, Unit("s")]

# Time in s that measure() waits at most for the sequence to start
START_TIMEOUT = 3

# Columns of a measure-event row of the waveform file: start, points and interval, then the optional averaging
MEASURE_EVENT_COLUMNS = 3
AVERAGING_COLUMN = 3


class Device(EmptyDevice):
    """Driver for the Keysight B1500."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "B1500"  # short name will be shown in the sequencer

        # SweepMe! parameters
        self.variables = ["Timestamp", "Voltage"]
        self.units = ["s", "V"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Communication Parameters
        self.port_string: str = ""
        self.port_manager = False  # True
        self.port_types = ["GPIB"]
        self.channel_string: str = "Slot 1, Channel 1"
        self.channel: int = 101
        self.is_master: bool = True
        self.device_communication_key: str = ""
        self.communication_dict: dict[str, Any] = {}  # dictionary for this device in device_communication

        # Sequence parameters
        self.csv_file_path: str = "Path to file"
        # list of (measure_start, points, interval, average)
        self.measure_events: list[tuple[float, int, float, float]] = []
        # list of (start_time, CurrentMeasurementRange) — only applied in current measure mode
        self.range_events: list[tuple[float, wgfmu.CurrentMeasurementRange]] = []
        self.time_increments_s: np.ndarray = np.array([])
        self.voltages: np.ndarray = np.array([])

        self.end_condition: str = "Repetitions"
        self.end_value: float = 1.0
        self.scaling_mode: str = "No scaling"
        self.scaling_value: float = 1.0

        self.measure_mode: str = "Measure Voltage"

        # Measured values
        self.measured_timestamps: list[float] = []
        self.measured_voltages: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        del parameters
        return {
            "SweepMode": ["None"],
            "Waveform": ["Custom"],
            "Channel": ["Slot 1, Channel 1", "Slot 1, Channel 2"],
            "PeriodFrequency": ["Repetitions", "Measurement time in s"],
            "PeriodFrequencyValue": 1.0,
            "AmplitudeHiLevel": ["Amplitude in V", "No scaling"],
            "AmplitudeHiLevelValue": 1.0,
            "OperationMode": ["Measure Voltage", "Measure Current"],
            "ArbitraryWaveformFile": "Path to file",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.port_string = parameters.get("Port", "")
        self.channel_string = parameters.get("Channel", "")
        self.end_condition = parameters.get("PeriodFrequency", "Repetitions")
        self.end_value = parameters.get("PeriodFrequencyValue", 1.0)
        self.scaling_mode = parameters.get("AmplitudeHiLevel", "No scaling")
        self.scaling_value = parameters.get("AmplitudeHiLevelValue", 1.0)
        self.measure_mode = parameters.get("OperationMode", "Measure Voltage")
        self.csv_file_path = parameters.get("ArbitraryWaveformFile", "Path to file")

        if "Voltage" in self.measure_mode:
            self.variables = ["Timestamp", "Voltage"]
            self.units = ["s", "V"]
        else:
            self.variables = ["Timestamp", "Current"]
            self.units = ["s", "A"]

    def disconnect(self) -> None:
        """Disconnect from the device. This function is called only once at the end of the measurement."""
        wgfmu.disconnect(self.channel)
        if self.communication_dict and self.communication_dict.get("wgfmu_session_open", False):
            wgfmu.close_session()
            self.communication_dict["wgfmu_session_open"] = False

    def initialize(self) -> None:
        """Connect to the device. This function is called only once at the start of the measurement.

        The SMU driver calls *RST in connect, therefore the initialization is done after in initialize.
        """
        # Share the key with SMU-Agilent_B1500 and PulseBuilder WGFMU CustomFunction
        self.device_communication_key = f"Keysight_B1500_{self.port_string}"
        if self.device_communication_key not in self.device_communication or not self.device_communication[
            self.device_communication_key
        ].get("wgfmu_session_open", False):
            wgfmu.load_dll()
            wgfmu.open_session(self.port_string)
            wgfmu.initialize()
            wgfmu.clear()  # clear any previous waveforms and sequences
            if self.device_communication_key not in self.device_communication:
                self.device_communication[self.device_communication_key] = {}

            self.device_communication[self.device_communication_key]["wgfmu_session_open"] = True
            # updated in measure
            self.device_communication[self.device_communication_key]["wgfmu_master_channel"] = -1

        self.communication_dict = self.device_communication[self.device_communication_key]

        # retrieve slot and channel from channel_string
        # expected format: "Slot X, Channel Y"
        try:
            slot_str, channel_str = self.channel_string.split(",")
            slot = int(slot_str.strip().split(" ")[1])
            channel = int(channel_str.strip().split(" ")[1])
            self.channel = wgfmu.create_channel_id(slot, channel)
        except (ValueError, IndexError) as e:
            msg = f"Expected channel format 'Slot X, Channel Y', got '{self.channel_string}'. Error: {e}"
            raise ValueError(msg) from e

        wgfmu.connect(self.channel)

    def configure(self) -> None:
        """Configure the device. This function is called every time the device is used in the sequencer."""
        self.read_csv()

        if self.scaling_mode == "Amplitude in V":
            # scale the voltage values to the specified amplitude while level
            max_voltage = np.max(np.abs(self.voltages))
            if max_voltage != 0:
                self.voltages *= float(self.scaling_value) / max_voltage

        pattern_name = f"sweepme_pattern_{self.channel}"

        if self.time_increments_s[0] != 0.0:
            msg = f"Time increments in the CSV file should start with 0.0, but got {self.time_increments_s[0]}."
            raise ValueError(msg)

        wgfmu.create_pattern(pattern_name, self.voltages[0])
        wgfmu.add_vector_array(
            pattern_name,
            time_values=self.time_increments_s[1:].tolist(),
            voltage_values=self.voltages[1:].tolist(),
        )

        count = self.calculate_repetitions()
        wgfmu.add_sequence(self.channel, pattern_name, count=count)

        # For long range box, there might be a different mode
        wgfmu.set_operation_mode(self.channel, wgfmu.OperationMode.FASTIV)

        measure_mode = "Voltage" if "voltage" in self.measure_mode.lower() else "Current"
        wgfmu.set_measure_mode(self.channel, measure_mode)

        # Add measurement events
        for number, measurement_event in enumerate(self.measure_events):
            measure_start, points, interval, average = measurement_event
            event_name = f"Event_{self.channel}_{number}"
            wgfmu.set_measure_event(
                pattern_name,
                event=event_name,
                start_time=measure_start,
                points=points,
                interval=interval,
                average=average,
                mode="average",
            )

        # Range events are only valid in current measurement mode. Without them the WGFMU stays on its default (least
        # sensitive) current range
        if measure_mode == "Current":
            for number, (start_time, range_enum) in enumerate(self.range_events):
                wgfmu.set_range_event(
                    pattern_name,
                    event=f"Range_{self.channel}_{number}",
                    start_time=start_time,
                    range=range_enum,
                )

    def unconfigure(self) -> None:
        """Unconfigure the device. This function is called when the procedure leaves a branch of the sequencer."""
        if self.communication_dict.get("wgfmu_master_channel", -1) == self.channel:
            self.communication_dict["wgfmu_master_channel"] = -1  # reset master channel when leaving the branch

    def measure(self) -> None:
        """Perform the measurement."""
        master_channel = self.communication_dict["wgfmu_master_channel"]
        if master_channel < 0:  # no master channel set yet
            self.is_master = True
            self.communication_dict["wgfmu_master_channel"] = self.channel
        elif master_channel == self.channel:
            self.is_master = True
        else:
            self.is_master = False

        if self.is_master:
            self.execute()
            # ensure the measurement is started by waiting for the running state (max 3s)
            start_time = time.time()
            while not self.is_run_stopped() and time.time() - start_time < START_TIMEOUT:
                status, _, _ = wgfmu.get_channel_status(self.channel)
                if status in (wgfmu.ChannelStatus.RUNNING, wgfmu.ChannelStatus.COMPLETED):
                    break
                time.sleep(0.1)

    def request_result(self) -> None:
        """Each channel waits until its status is not 'RUNNING'."""
        while not self.is_run_stopped():
            status, elapsed_time, estimated_total_time = wgfmu.get_channel_status(self.channel)
            if status != wgfmu.ChannelStatus.RUNNING:
                break

            if elapsed_time > 2 * estimated_total_time:
                msg = (
                    f"Measurement is taking much longer than estimated (elapsed: {elapsed_time:.2f}s, estimated "
                    f"total: {estimated_total_time:.2f}s). Stopping measurement."
                )
                raise RuntimeError(msg)

            time.sleep(0.5)

    def read_result(self) -> None:
        """Read the results."""
        if not self.measure_events:
            # No measurement events defined, so no results to read
            return

        completed_points, _total_points = self.get_measure_value_size(self.channel)
        if completed_points < 1:
            msg = "No measurement points completed. Cannot read results."
            raise RuntimeError(msg)
        self.measured_timestamps, self.measured_voltages = self.get_measure_values(self.channel, 0, completed_points)

    def call(self) -> list[list[float]]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        return [self.measured_timestamps, self.measured_voltages]

    # Helper functions

    # check_driver: ignore DC004 - reads the waveform file, not the instrument
    def read_csv(self) -> None:  # noqa: C901 - one pass over the sections of the file
        """Read the csv file and extract measurement events, range events, time stamps and voltage values.

        The file is ``;``-delimited with up to three sections, identified by their
        header rows. The measure-event averaging column is optional (defaults to
        0.0). The ``range_start`` section is optional and only consumed in
        current measurement mode:

            measure_start;points;interval;averaging   <- averaging column optional
            0.001;10;0.00001;0
            range_start;current_range                 <- section optional
            0.0005;1 uA
            time in s;voltage in V
            0;0
            0.001;1
        """
        self.measure_events = []
        self.range_events = []

        if not self.csv_file_path or self.csv_file_path == "Path to file" or not Path(self.csv_file_path).is_file():
            msg = f"CSV file path is not set or file does not exist: '{self.csv_file_path}'."
            raise ValueError(msg)

        range_map = {
            "1 uA": wgfmu.CurrentMeasurementRange.RANGE_1uA,
            "10 uA": wgfmu.CurrentMeasurementRange.RANGE_10uA,
            "100 uA": wgfmu.CurrentMeasurementRange.RANGE_100uA,
            "1 mA": wgfmu.CurrentMeasurementRange.RANGE_1mA,
            "10 mA": wgfmu.CurrentMeasurementRange.RANGE_10mA,
        }

        with Path(self.csv_file_path).open(encoding="utf-8") as fh:
            number_of_header_lines = 0
            section: str | None = None

            while True:
                next_line = fh.readline().strip()
                number_of_header_lines += 1

                if next_line.startswith("measure_start"):
                    section = "measure"
                    continue
                if next_line.startswith("range_start"):
                    section = "range"
                    continue
                if next_line.startswith("time in s"):
                    break

                if section == "range":
                    start_str, range_str = next_line.split(";")
                    range_str = range_str.strip()
                    if range_str not in range_map:
                        msg = f"Unknown current range '{range_str}'. Valid: {list(range_map)}."
                        raise ValueError(msg)
                    self.range_events.append((float(start_str), range_map[range_str]))
                else:  # default to measure-events section for backwards compatibility
                    parts = [p.strip() for p in next_line.split(";")]
                    if len(parts) < MEASURE_EVENT_COLUMNS:
                        msg = f"Measure-event row needs at least 3 columns, got: '{next_line}'."
                        raise ValueError(msg)
                    measure_start, points, interval = parts[0], parts[1], parts[2]
                    average = (
                        parts[AVERAGING_COLUMN] if len(parts) > AVERAGING_COLUMN and parts[AVERAGING_COLUMN] else "0"
                    )
                    self.measure_events.append(
                        (float(measure_start), int(points), float(interval), float(average)),
                    )

        data = np.genfromtxt(self.csv_file_path, delimiter=";", skip_header=number_of_header_lines)
        self.time_increments_s = data[:, 0]
        self.voltages = data[:, 1]

        if len(self.time_increments_s) == 0 or len(self.voltages) == 0:
            msg = "No time increments or voltage values found in the CSV file."
            raise ValueError(msg)

        if len(self.time_increments_s) != len(self.voltages):
            msg = (
                f"Number of time increments ({len(self.time_increments_s)}) does not match number of voltage values "
                f"({len(self.voltages)})."
            )
            raise ValueError(msg)

    def calculate_repetitions(self) -> int:
        """Calculate the number of repetitions based on the end condition and end value."""
        if self.end_condition == "Repetitions":
            return int(float(self.end_value))
        if self.end_condition == "Measurement time in s":
            pattern_length_s = np.sum(self.time_increments_s)
            count = float(self.end_value) / pattern_length_s  # round up to next integer
            return int(np.ceil(count))
        return 1

    # Communication commands start here. The waveform setup and the status poll call the WGFMU library directly, as
    # its answers there are library enums.

    @command
    def execute(self) -> None:
        """Start the sequences of all connected WGFMU channels."""
        wgfmu.execute()

    @command(returns=("completed_points", "total_points"), reads="state")
    def get_measure_value_size(self, channel: Channel) -> tuple[int, int]:
        """Return the number of completed measurement points and the total number of points of the channel."""
        return wgfmu.get_measure_value_size(channel)

    @command(returns=("timestamps", "values"), reads="last")
    def get_measure_values(self, channel: Channel, start_index: int, count: int) -> tuple[list[Seconds], list[float]]:
        """Return the time stamps and the measured voltages or currents of count points from start_index on."""
        return wgfmu.get_measure_values(channel, start_index, count)
