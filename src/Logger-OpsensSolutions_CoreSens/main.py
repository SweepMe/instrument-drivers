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
# * Instrument: Opsens Solutions CoreSens

from __future__ import annotations

import importlib
import time
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from pysweepme.FolderManager import addFolderToPATH
from scipy.stats import linregress

# CoreSensComm lives in the folder libs/ of the driver, which is not on sys.path by itself.
# It opens its own UDP sockets: the CoreSens talks over UDP command and multicast data ports, not a port manager port.
addFolderToPATH()
import CoreSensComm  # noqa: E402

# re-run the helper when the driver is loaded, so that changes in CoreSensComm take effect without a restart
importlib.reload(CoreSensComm)

# the part of the instrument a command addresses: system (chassis), slot (measurement card), channel of the slot
System = Annotated[int, Selector(), Range(1, 50)]
Slot = Annotated[int, Selector(), Range(1, 13)]
Channel = Annotated[int, Selector(), Range(1, 2)]

MeasureRate = Annotated[int, Unit("Hz")]
Seconds = Annotated[float, Unit("s")]

FilterType = Literal["None", "Moving average", "Adaptive filter"]

# filter type -> the state number of the FILTER command
FILTER_STATES: dict[str, str] = {"None": "0", "Moving average": "1", "Adaptive filter": "2"}

# GUI label (current and earlier) -> filter type, or "As is" to leave the filter unchanged
FILTERS: dict[str, str] = {
    "None": "None",
    "As is": "As is",
    "Moving average": "Moving average",
    "Adaptive filter (GSX modules only)": "Adaptive filter",
    "Adaptive filter": "Adaptive filter",
}


class Device(EmptyDevice):
    """Driver for the Opsens Solutions CoreSens signal conditioner, talking UDP through the helper CoreSensComm."""

    def __init__(self) -> None:
        """Define the returned variables for the default channels 0101#1 and 0101#2."""
        super().__init__()

        self.shortname = "CoreSens"  # short name will be shown in the sequencer

        self.variables = ["Time 0101#1", "Values 0101#1", "Time 0101#2", "Values 0101#2"]
        self.units = ["s", "°C", "s", "°C"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.ip_local: str = ""

        # the entries of "System Slot #Channel" as given, and the name each one gets in the variables
        self.channel_strings: list[str] = []
        self.channel_names: list[str] = []
        self.calc_min: bool = False
        self.calc_max: bool = False
        self.calc_mean: bool = False
        self.calc_slope: bool = False

        # the values configure() converts from the GUI parameters
        self.channels: list[tuple[int, int, int]] = []
        self.acquisition_time: float = 0.0
        self.acquisition_mode: str = "infinite"
        self.rate: int = 10
        self.filter: str = "None"
        self.filter_average: str = "2"
        self.filter_adaptive: str = "1, 430, 0.15, 3"

        self.UDPcomm: CoreSensComm.UDPconnection | None = None
        self.starttime_finite: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        likely_ip, alternative_ips = CoreSensComm.UDPconnection.getIPSuggestions()

        return {
            "Port": "10.0.10.2",  # this is the address that is assigned if the CoreSens starts in DHCP server mode
            "IP local": [likely_ip, *alternative_ips],  # the IP of the computer where SweepMe! is running
            "Acquisition time in s": "0.0 (infinite)",  # 0.0 or inf means infinite mode, any number the time
            "System Slot #Channel": "0101#1, 0101#2",
            "Variable names": "",
            "Unit": ["°C"],
            "Rate in Hz": "10.0",
            "Save time series": True,
            "": None,
            "Filter": ["None", "As is", "Moving average", "Adaptive filter (GSX modules only)"],
            "Moving average": "2",
            "Adaptive filter": "1, 430, 0.15, 3",
            " ": None,
            "Postprocessing": None,
            "Min": False,
            "Max": False,
            "Mean": False,
            "Slope": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections and build the variables, as they depend on the channels and the post-processing."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.ip_local = parameters.get("IP local", "")

        self.channel_strings = [x.strip() for x in parameters.get("System Slot #Channel", "0101#1, 0101#2").split(",")]
        variable_names = [x.strip() for x in parameters.get("Variable names", "").split(",") if x != ""]
        # a given variable name replaces the System Slot #Channel string in the variable names
        self.channel_names = [
            variable_names[i] if i < len(variable_names) else item for i, item in enumerate(self.channel_strings)
        ]

        self.calc_min = parameters.get("Min", False)
        self.calc_max = parameters.get("Max", False)
        self.calc_mean = parameters.get("Mean", False)
        self.calc_slope = parameters.get("Slope", False)

        unit = parameters.get("Unit", "°C")
        save_time_series = bool(parameters.get("Save time series", True))

        self.variables = []
        self.units = []
        self.plottype = []
        self.savetype = []

        for name in self.channel_names:
            self.variables += ["Time " + name, "Values " + name]
            self.units += ["s", unit]
            self.plottype += [True, True]
            self.savetype += [save_time_series, save_time_series]

            for calc, prefix, calc_unit in (
                (self.calc_min, "Min ", unit),
                (self.calc_max, "Max ", unit),
                (self.calc_mean, "Mean ", unit),
                (self.calc_slope, "Slope ", unit + "/s"),
            ):
                if calc:
                    self.variables += [prefix + name]
                    self.units += [calc_unit]
                    self.plottype += [True]
                    self.savetype += [True]

    def connect(self) -> None:
        """Open the UDP connection, which is one instance shared by all driver instances, e.g. for several slots."""
        self.UDPcomm = CoreSensComm.UDPconnection(self.port_string, self.ip_local)
        self.UDPcomm._verbose_mode = True  # noqa: SLF001

    def disconnect(self) -> None:
        """Close the UDP connection."""
        if self.UDPcomm is not None:
            self.UDPcomm.close()
            self.UDPcomm = None

    def configure(self) -> None:
        """Convert and check the GUI values, enable the channels, set rate and filter and start an infinite run."""
        self._convert_acquisition_time()
        self._convert_channels()

        rate = str(self.gui_parameters.get("Rate in Hz", "10.0"))
        try:
            self.rate = int(float(rate))
        except ValueError:
            msg = f"Rate in Hz must be a number, not '{rate}'."
            raise ValueError(msg) from None

        self._convert_filter()

        # First we disable all channels and then we enable the selected ones
        self.disable_all_channels()

        for system, slot, channel in self.channels:
            self.enable_channel(system, slot, channel)

        self.set_measure_rate(self.rate)

        if self.filter != "As is":
            filter_parameters = {
                "None": "",
                "Moving average": self.filter_average,
                "Adaptive filter": self.filter_adaptive.strip(),
            }[self.filter]
            for system, slot, channel in self.channels:
                self.set_filter(system, slot, channel, self.filter, filter_parameters)

        # Starting infinite acquisition if requested
        if self.acquisition_mode == "infinite":
            self.start_infinite_acquisition()

    def unconfigure(self) -> None:
        """Stop the acquisition."""
        if self.UDPcomm is not None:
            self.stop_acquisition()

    def measure(self) -> None:
        """Start a finite acquisition of the acquisition time."""
        if self.acquisition_mode == "finite":
            self.start_finite_acquisition(int(self.acquisition_time * self.rate))

            self.starttime_finite = time.perf_counter()

    def request_result(self) -> None:
        """Wait until a finite acquisition is complete."""
        if self.acquisition_mode == "finite":
            while True:
                run_state = self.get_run_state()

                if run_state == "0":
                    break  # Acquisition complete

                if run_state == "-1":
                    msg = "CoreSens is in infinite mode, although it should be in finite mode."
                    raise RuntimeError(msg)

                debug(f"CoreSens: Data pending -> {run_state}")

                if time.perf_counter() - self.starttime_finite > self.acquisition_time + 5:
                    msg = "CoreSens did not stop measuring after acquisition time."
                    raise TimeoutError(msg)

                if self.is_run_stopped():
                    break

    def read_result(self) -> None:
        """Read out the data received since the last point."""
        self.receive_data()

    def call(self) -> list[Any]:
        """Return the time series of each channel and the selected post-processed values."""
        result: list[Any] = []
        for system, slot, channel in self.channels:
            timestamps, values = self.fetch_time_series(system, slot, channel)
            result += [timestamps, values]

            if self.calc_min:
                result.append(np.min(values) if len(values) > 0 else float("nan"))

            if self.calc_max:
                result.append(np.max(values) if len(values) > 0 else float("nan"))

            if self.calc_mean:
                result.append(np.mean(values) if len(values) > 0 else float("nan"))

            if self.calc_slope:
                result.append(linregress(timestamps, values).slope if len(values) > 0 else float("nan"))

        return result

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> list[str]:
        """Return the identification strings, one for each module or channel that answers."""
        # multi_package as this command can trigger multiple modules/channels to respond with a package
        return self._query("*IDN?", multi_package=True)

    @command(returns=("systems_count",), reads="state")
    def get_systems_count(self) -> int:
        """Return the number of connected systems."""
        answer = self._query("SYSTEMS:COUNt?")[0]
        return int(answer)

    @command
    def disable_all_channels(self) -> None:
        """Disable all channels of all systems."""
        # multi_package as every channel may answer with a package of its own
        self._query("CHannel:DISAble:ALL", multi_package=True)

    @command
    def enable_all_channels(self) -> None:
        """Enable all channels of all systems."""
        self._query("CHannel:ENABle:ALL")

    @command
    def enable_channel(self, system: System, slot: Slot, channel: Channel) -> None:
        """Enable a channel, so that it is acquired."""
        self._query(f"SYSTEM{system:02d}{slot:02d}:CH{channel}:ENAB")

    @command(returns=("measure_rate",), reads="setpoint")
    def get_measure_rate(self) -> MeasureRate:
        """Return the measurement rate of all enabled channels."""
        answer = self._query("SYSTEMS:MEASURE:RATE?")[0]
        return int(float(answer))

    @command
    def set_measure_rate(self, measure_rate: MeasureRate) -> None:
        """Set the measurement rate of all enabled channels."""
        self._query(f"SYSTEMS:MEASURE:RATE {measure_rate:d}")

    @command
    def set_filter(
        self,
        system: System,
        slot: Slot,
        channel: Channel,
        filter_type: FilterType,
        filter_parameters: str = "",
    ) -> None:
        """Set the filter of a channel with its parameters, e.g. '10' averages or '1, 430, 0.15, 3' (adaptive).

        The moving average takes the number of averages, the adaptive filter (GSX temperature modules only) the four
        comma-separated values TcLow, TcHigh, Threshold and Proportional Bandwidth. "None" takes no parameters.
        """
        filter_command = f"SYSTEM{system:02d}{slot:02d}:CH{channel}:FILTER {FILTER_STATES[filter_type]}"
        if filter_parameters:
            filter_command += f" {filter_parameters}"
        self._query(filter_command)

    @command
    def start_infinite_acquisition(self) -> None:
        """Start an acquisition that runs until stop_acquisition is called."""
        self._query("SYSTEMS:MEASURE:START INFI")

    @command(kind="run")
    def start_finite_acquisition(self, sample_count: int) -> None:
        """Start an acquisition of the given number of samples per channel."""
        self._query(f"SYSTEMS:MEASURE:START {sample_count:d}")

    @command
    def stop_acquisition(self) -> None:
        """Stop the acquisition."""
        self._query("SYSTEMS:MEASURE:STOP")

    @command(returns=("run_state",), reads="state")
    def get_run_state(self) -> str:
        """Return the acquisition state as answered: '0' complete, '-1' infinite run, else data pending."""
        return self._query("SYSTEMS:MEASURE:RUN?")[0]

    @command(returns=("running",), reads="state")
    def is_running(self) -> bool:
        """Return whether the CoreSens is running."""
        answer = self._query("SYSTEMS:MEASURE:RUN?")[0]
        if answer == "1":
            return True
        if answer == "0":
            return False
        msg = f"SYSTEMS:MEASURE:RUN? must respond with 0 or 1, but '{answer}' was received."
        raise ValueError(msg)

    @command
    def receive_data(self) -> None:
        """Read the data packages that arrived on the data port and buffer them per channel."""
        self._connection().read_data()

    @command(returns=("time", "values"), reads="last")
    def fetch_time_series(self, system: System, slot: Slot, channel: Channel) -> tuple[list[Seconds], list[float]]:
        """Return and clear the buffered time stamps (seconds since 01.01.1970) and values of a channel."""
        return self._connection().get_data(system, slot, channel)

    # --- Helpers ---

    def _connection(self) -> CoreSensComm.UDPconnection:
        """Return the UDP connection, raising if the driver is not connected."""
        if self.UDPcomm is None:
            msg = "CoreSens is not connected. Call connect() first."
            raise RuntimeError(msg)
        return self.UDPcomm

    def _query(self, cmd: str, multi_package: bool = False) -> list[str]:
        """Send a command and return the responses of all packages that answered."""
        return self._connection().query(cmd, multi_package=multi_package)

    def _convert_acquisition_time(self) -> None:
        """Convert the acquisition time; zero or 'inf' select the infinite mode."""
        acquisition_time = str(self.gui_parameters.get("Acquisition time in s", "0.0 (infinite)"))

        if "inf" in acquisition_time:
            self.acquisition_time = 0.0
            self.acquisition_mode = "infinite"
            return

        try:
            self.acquisition_time = float(acquisition_time.strip().split()[0])
        except (ValueError, IndexError):
            msg = (
                f"Acquisition time in s must be a number of seconds, or 0 or 'inf' for an infinite acquisition, "
                f"not '{acquisition_time}'."
            )
            raise ValueError(msg) from None

        if self.acquisition_time < 0:
            msg = f"Acquisition time in s must be 0 (infinite) or positive, not {self.acquisition_time}."
            raise ValueError(msg)

        self.acquisition_mode = "infinite" if self.acquisition_time == 0.0 else "finite"

    def _convert_channels(self) -> None:
        """Convert the entries of System Slot #Channel such as '0103#2' into system, slot and channel numbers."""
        self.channels = []
        for item in self.channel_strings:
            if len(item) < 6 or not (item[:4].isdigit() and item[5].isdigit()):  # noqa: PLR2004
                msg = (
                    f"System Slot #Channel entry '{item}' must have the format '0103#2' "
                    f"(system 01, slot 03, channel 2)."
                )
                raise ValueError(msg)
            self.channels.append((int(item[:2]), int(item[2:4]), int(item[5])))

    def _convert_filter(self) -> None:
        """Look up the filter and check its parameters."""
        filter_label = self.gui_parameters.get("Filter", "None")
        if filter_label not in FILTERS:
            msg = f"Filter '{filter_label}' is unknown. Choose one of {', '.join(FILTERS)}."
            raise ValueError(msg)
        self.filter = FILTERS[filter_label]
        self.filter_average = str(self.gui_parameters.get("Moving average", "2"))
        self.filter_adaptive = str(self.gui_parameters.get("Adaptive filter", "1, 430, 0.15, 3"))

        if self.filter == "Moving average":
            if not self.filter_average.isdigit():
                msg = f"Moving average must be an integer between 2 and 2000, not '{self.filter_average}'."
                raise ValueError(msg)

            if not 2 <= int(self.filter_average) <= 2000:  # noqa: PLR2004
                msg = f"Moving average must be an integer between 2 and 2000, not {self.filter_average}."
                raise ValueError(msg)

        elif self.filter == "Adaptive filter":
            params = self.filter_adaptive.split(",")

            if len(params) != 4:  # noqa: PLR2004
                msg = (
                    "Adaptive filter needs 4 comma-separated parameters, being TcLow, TcHigh, Threshold and "
                    f"Proportional Bandwidth, e.g. '1, 430, 0.15, 3', not '{self.filter_adaptive}'."
                )
                raise ValueError(msg)

            for par in params:
                try:
                    float(par)
                except ValueError:
                    msg = f"Unable to convert parameter '{par}' of the adaptive filter to a number."
                    raise ValueError(msg) from None
