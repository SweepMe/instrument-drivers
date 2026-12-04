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
#
# SweepMe! driver
# * Module: Switch
# * Instrument: G2V sunbrick

"""SweepMe! driver for the G2V Sunbrick LED sun simulator."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Annotated, Any

from g2vsunbrick import G2VSunbrick
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Node = Annotated[int, Selector()]
"""A node of the Sunbrick, 0 addresses all nodes."""
Channel = Annotated[int, Selector()]
"""An LED channel of a node."""
Intensity = Annotated[float, Unit("%")]
IntensityFactor = Annotated[float, Unit("%")]
Celsius = Annotated[float, Unit("°C")]

MAX_INTENSITY = 100.0
"""The highest intensity and intensity factor in %."""

SWEEP_MODES = ("Intensity", "Spectrum", "None")
"""The sweep modes the driver offers."""


def parse_index_list(text: str, name: str) -> list[int]:
    """Return the indices of a comma separated list, or [0] (all) if the list contains 0."""
    try:
        indices = [int(index.strip()) for index in text.split(",")]
    except ValueError as e:
        msg = f"Invalid {name} format: {text}. Use comma separated list or '0' to select all {name}s."
        raise ValueError(msg) from e
    if 0 in indices:
        return [0]
    return indices


def parse_stabilization_time(text: str) -> float:
    """Return the stabilization time in s, or raise if it is not a number of at least 0."""
    try:
        stabilization_time = float(text)
    except (ValueError, TypeError) as e:
        msg = f"Stabilization time must be a number in s, not '{text}'."
        raise ValueError(msg) from e
    if stabilization_time < 0:
        msg = f"Stabilization time must not be negative, not {text} s."
        raise ValueError(msg)
    return stabilization_time


def parse_intensity(text: str) -> float:
    """Return the intensity in %, or raise if it is not a number from 0 to 100."""
    msg = f"Invalid value for intensity: {text}. Must be between 0 and 100%."
    try:
        intensity = float(text)
    except (ValueError, TypeError) as e:
        raise ValueError(msg) from e
    if not 0.0 <= intensity <= MAX_INTENSITY:
        raise ValueError(msg)
    return intensity


class Device(EmptyDevice):
    """Driver for the G2V Sunbrick LED sun simulator."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "sunbrick"  # short name will be shown in the sequencer

        self.variables = ["Temperature"]
        self.units = ["C"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]

        self.sunbrick: G2VSunbrick | None = None

        self.gui_parameters: dict[str, Any] = {}
        self.sweepmode: str = "Intensity"

        # values converted from the GUI parameters in configure()
        self.stabilization_time: float = 0.5
        self.timestamp_of_last_change: float = 0.0
        self.nodes: list[int] = [0]  # default to all nodes
        self.channels: list[int] = [0]  # default to all channels

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        # Nodes and Channels are only used in Intensity mode, Intensity in % only in Spectrum and None mode.
        return {
            "SweepMode": list(SWEEP_MODES),
            "Stabilization time in s": "0.5",
            "Spectrum": "my.spectrum",
            "Nodes": "0",
            "Channels": "0",
            "Intensity in %": "100",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters set by the user."""
        self.gui_parameters = parameters
        self.sweepmode = parameters.get("SweepMode", "Intensity")

    def connect(self) -> None:
        """Create the Sunbrick object, which reads the ID, the node and channel counts and the firmware versions."""
        # check_driver: ignore DC029 - the vendored g2vsunbrick library needs the pyserial object itself
        self.sunbrick = G2VSunbrick(self.port.port)

    def configure(self) -> None:
        """Convert and check the GUI parameters, then set the spectrum or intensity that is not swept."""
        if self.sweepmode not in SWEEP_MODES:
            msg = f"SweepMode '{self.sweepmode}' is not supported. Choose one of {list(SWEEP_MODES)}."
            raise ValueError(msg)

        self.stabilization_time = parse_stabilization_time(self.gui_parameters.get("Stabilization time in s", "0.5"))

        if self.sweepmode != "Spectrum":
            self.nodes = parse_index_list(str(self.gui_parameters.get("Nodes", "0")), "node")
            self.channels = parse_index_list(str(self.gui_parameters.get("Channels", "0")), "channel")

        intensity = MAX_INTENSITY
        if self.sweepmode != "Intensity":
            intensity = parse_intensity(self.gui_parameters.get("Intensity in %", "100"))

        if self.sweepmode != "Spectrum":
            self.set_spectrum_and_update_timestamp_of_last_change(str(self.gui_parameters.get("Spectrum", "")))
            if self.nodes != [0]:
                self.check_available("node", self.nodes, self.connected_sunbrick().node_list)
            if self.channels != [0]:
                self.check_available("channel", self.channels, self.connected_sunbrick().channel_list)

        if self.sweepmode != "Intensity":
            self.set_intensity_factor(intensity)
            self.update_timestamp_of_last_change()

        self.wait_for_device_to_stabilize()

    def poweroff(self) -> None:
        """Set all channels to 0."""
        if self.sunbrick is not None:
            self.turn_off()

    def apply(self) -> None:
        """Set the new sweep value: an intensity in % or the path of a spectrum file."""
        if self.sweepmode == "Intensity":
            intensity = float(self.value)
            if self.channels == [0]:
                self.set_intensity_factor(intensity)
            else:
                for channel in self.channels:
                    self.set_intensity(channel, intensity)

            self.update_timestamp_of_last_change()

        elif self.sweepmode == "Spectrum":
            self.set_spectrum_and_update_timestamp_of_last_change(str(self.value))

    def reach(self) -> None:
        """Wait for the device to apply the new parameters."""
        self.wait_for_device_to_stabilize()

    def call(self) -> float:
        """Return the average temperature."""
        return self.get_temperature()

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the Sunbrick ID, read when the connection was made."""
        return self.connected_sunbrick().brick_id

    @command(returns=("temperature",))
    def get_temperature(self) -> Celsius:
        """Measure the average temperature of all nodes; NaN if the Sunbrick sends no valid answer."""
        temperature = self.connected_sunbrick().get_avg_temperature()
        if temperature is None:
            return float("nan")
        return float(temperature)

    @command
    def set_intensity_factor(self, intensity_factor: Annotated[IntensityFactor, Range(0.0, MAX_INTENSITY)]) -> None:
        """Set the intensity factor of all nodes, which scales the whole spectrum."""
        ret = self.connected_sunbrick().set_intensity_factor(value=intensity_factor)
        if ret is None or ret is False:
            debug(f"The Sunbrick did not confirm the intensity factor {intensity_factor}.")

    @command
    def set_channel_intensity(
        self,
        node: Node,
        channel: Channel,
        intensity: Annotated[Intensity, Range(0.0, MAX_INTENSITY)],
    ) -> None:
        """Set the intensity of one LED channel of one node, node 0 addresses all nodes."""
        ret = self.connected_sunbrick().set_channel_value(channel, intensity, node)
        if ret is None or ret is False:
            msg = f"Failed to set the intensity of node {node} and channel {channel} to {intensity}."
            raise RuntimeError(msg)

    @command(composite=True)
    def set_intensity(self, channel: Channel, intensity: Annotated[Intensity, Range(0.0, MAX_INTENSITY)]) -> None:
        """Set the intensity of the LED channel on all nodes selected in the Nodes field (default: all nodes)."""
        for node in self.nodes:
            self.set_channel_intensity(node, channel, intensity)

    @command
    def set_spectrum(self, spectrum_file: str) -> None:
        """Set the channel values listed in a spectrum json file ([{"Channel": 1, "Value": 50.0}, ...])."""
        if not Path(spectrum_file).is_file():
            msg = f"The spectrum file {spectrum_file} does not exist."
            raise ValueError(msg)
        self.connected_sunbrick().set_spectrum(spectrum_file)

    @command
    def turn_off(self) -> None:
        """Set all channels of all nodes to 0."""
        self.connected_sunbrick().turn_off()

    # --- Helpers ---

    def connected_sunbrick(self) -> G2VSunbrick:
        """Return the Sunbrick object, or raise if the driver is not connected."""
        if self.sunbrick is None:
            msg = "The sunbrick is not connected."
            raise RuntimeError(msg)
        return self.sunbrick

    # check_driver: ignore DC004 - a helper of the semantic functions that also keeps the time of the change
    def set_spectrum_and_update_timestamp_of_last_change(self, spectrum_file: str) -> None:
        """Set the spectrum of the Sunbrick and remember the time of the change.

        Args:
            spectrum_file: The path to the json file containing the spectrum.
        """
        self.set_spectrum(spectrum_file)
        self.update_timestamp_of_last_change()

    def update_timestamp_of_last_change(self) -> None:
        """Set the timestamp of last change to the current timestamp to handle stabilization times."""
        self.timestamp_of_last_change = time.time()

    @staticmethod
    def check_available(name: str, selection: list[int], available: range) -> None:
        """Raise if a selected node or channel is not available."""
        for index in selection:
            if index not in available:
                msg = f"Unsupported {name}: {index}. Device supports only {available}"
                raise ValueError(msg)

    def wait_for_device_to_stabilize(self) -> None:
        """Wait until the stabilization time has passed after changing the last value (spectrum or intensity)."""
        if self.stabilization_time > 0:
            time_since_last_change = time.time() - self.timestamp_of_last_change

            # Split the sleep time in 1 s intervals to check every interval if the run has been aborted
            sleep_interval_length = 1

            while time_since_last_change < self.stabilization_time:
                if self.is_run_stopped():
                    break
                stabilization_time_left = self.stabilization_time - time_since_last_change
                # In case the remaining time is < 1 s, do not wait for the complete 1 s
                sleep_time = min(stabilization_time_left, sleep_interval_length)
                time.sleep(sleep_time)

                time_since_last_change = time.time() - self.timestamp_of_last_change
