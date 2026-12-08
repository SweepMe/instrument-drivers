# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2021-2026 SweepMe! GmbH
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
# * Instrument: National Instruments VirtualBench, mixed-signal oscilloscope

"""SweepMe! driver for the oscilloscope of the National Instruments VirtualBench."""

from __future__ import annotations

from typing import Annotated, Any, Literal

import numpy as np
import win32com.client
from pysweepme import EmptyDevice, error
from pysweepme.commands import Selector, Unit, command
from pyvirtualbench import (
    EdgeWithEither,
    MsoCoupling,
    MsoSamplingMode,
    MsoTriggerInstance,
    PyVirtualBench,
    PyVirtualBenchException,
)

Volts = Annotated[float, Unit("V")]
Seconds = Annotated[float, Unit("s")]
SampleRate = Annotated[float, Unit("1/s")]
Channel = Annotated[int, Selector()]
ProbeAttenuation = Literal[1, 10]
Coupling = Literal["AC", "DC"]
TriggerSlope = Literal["Rising", "Falling", "Either"]
SamplingMode = Literal["Sample", "Peak detect"]

# GUI label -> analog channel number of the trigger source
TRIGGER_SOURCES: dict[str, int] = {"Channel 1": 1, "Channel 2": 2}

# GUI label -> trigger slope of the commands
TRIGGER_SLOPES: dict[str, TriggerSlope] = {"Rising": "Rising", "Falling": "Falling", "Both": "Either"}

# GUI label -> factor from the entered value to the acquisition time; the screen has 8 divisions
TIME_RANGE_FACTORS: dict[str, float] = {"Time range in s": 1.0, "Time scale in s/div": 8.0}

# GUI label -> probe attenuation of the commands
PROBES: dict[str, ProbeAttenuation] = {"1x": 1, "10x": 10}

# GUI label -> coupling of the commands
COUPLINGS: dict[str, Coupling] = {"DC": "DC", "AC": "AC"}

# options of the module's VoltageRange field -> factor from the selected Channel<i>_Range to the vertical range sent
VOLTAGE_RANGE_FACTORS: dict[str, float] = {"Voltage range in V:": 0.5, "Voltage scale in V/div:": 4.0}

# command spelling -> library enum
TRIGGER_SLOPE_ENUMS: dict[str, EdgeWithEither] = {
    "Rising": EdgeWithEither.RISING,
    "Falling": EdgeWithEither.FALLING,
    "Either": EdgeWithEither.EITHER,
}
SAMPLING_MODE_ENUMS: dict[str, MsoSamplingMode] = {
    "Sample": MsoSamplingMode.SAMPLE,
    "Peak detect": MsoSamplingMode.PEAK_DETECT,
}
COUPLING_ENUMS: dict[str, MsoCoupling] = {"AC": MsoCoupling.AC, "DC": MsoCoupling.DC}

CHANNEL_RANGES = [5.0, 2.0, 1.0, 0.5, 0.2, 0.1, 0.05, 0.02, 0.01]

# samples the acquisition memory holds, and the lowest sample rate of the oscilloscope
MEMORY_DEPTH = 838860.0
MINIMUM_SAMPLE_RATE = 15260.0
DEFAULT_SAMPLE_RATE = 1e5
PRETRIGGER_TIME = 1e-9  # in s

LIBRARY_HINT = (
    "Install the NI VirtualBench driver software from ni.com, which provides nilcicapi.dll, and restart SweepMe!."
)


class Device(EmptyDevice):
    """Driver for the mixed-signal oscilloscope of an NI VirtualBench (VB-8012, VB-8034)."""

    def __init__(self) -> None:
        """Define the returned variables and the attributes used later."""
        super().__init__()

        self.shortname = "VirtualBench"

        self.variables = ["Time", "Ch1"]
        self.units = ["s", "V"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.gui_parameters: dict[str, Any] = {}
        self.device_name: str = ""

        self.virtualbench: PyVirtualBench | None = None
        self.scope: Any = None  # the oscilloscope session of the library

        self.channels_enabled: dict[int, bool] = {1: True, 2: False}  # as last sent with set_analog_channel
        self.returned_channels: list[int] = [1]  # the channels whose traces call returns, as selected in the GUI
        self.sample_rate: float = DEFAULT_SAMPLE_RATE  # in 1/s
        self.time_range: float = 1e-3  # in s
        self.traces: dict[int, list[float]] = {}  # of the last acquisition, per channel
        self.traces_time_range: float = 0.0  # acquisition time of the last acquisition, in s

    def find_ports(self) -> list[str]:
        """Return the names of the connected VirtualBench devices, e.g. 'VB8012-30A1C2D'."""
        return find_virtualbench_devices()

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "TriggerSource": list(TRIGGER_SOURCES),
            "TriggerSlope": list(TRIGGER_SLOPES),
            "TriggerLevel": 0.0,
            "TriggerHysteresis": 0.0,
            "TriggerDelay": 0.0,
            "TimeRange": list(TIME_RANGE_FACTORS),
            "TimeRangeValue": 1e-3,
            "Channel1": True,
            "Channel2": False,
            "Channel1_Name": "Ch1",
            "Channel2_Name": "Ch2",
            "Channel1_Range": list(CHANNEL_RANGES),
            "Channel2_Range": list(CHANNEL_RANGES),
            "Channel1_Offset": 0.0,
            "Channel2_Offset": 0.0,
            "Channel1_Coupling": list(COUPLINGS),
            "Channel2_Coupling": list(COUPLINGS),
            "Channel1_Probe": list(PROBES),
            "Channel2_Probe": list(PROBES),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections and set the returned variables of the selected channels."""
        self.gui_parameters = parameters
        self.device_name = str(parameters.get("Port", ""))

        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]
        self.savetype = [True]
        self.returned_channels = []
        for channel in (1, 2):
            if to_bool(parameters.get(f"Channel{channel}", channel == 1)):
                self.returned_channels.append(channel)
                self.variables.append(str(parameters.get(f"Channel{channel}_Name", f"Ch{channel}")))
                self.units.append("V")
                self.plottype.append(True)
                self.savetype.append(True)

    def connect(self) -> None:
        """Load the VirtualBench library and open the oscilloscope of the selected device."""
        if not self.device_name:
            msg = "No NI VirtualBench is selected. Click 'Find ports' and select the device, e.g. 'VB8012-30A1C2D'."
            raise ValueError(msg)

        self.virtualbench = open_virtualbench(self.device_name)
        try:
            self.scope = self.virtualbench.acquire_mixed_signal_oscilloscope(reset=False)
        except PyVirtualBenchException as e:
            # read the error text before the release, as it is looked up with the library handle
            details = library_error_text(e)
            self.virtualbench.release()
            self.virtualbench = None
            msg = (
                f"No NI VirtualBench named '{self.device_name}' was found. Check the USB connection and select "
                f"the device with 'Find ports'. The library reports: {details}"
            )
            raise ConnectionError(msg) from None

    def disconnect(self) -> None:
        """Close the oscilloscope session and release the library."""
        if self.scope is not None:
            self.scope.release()
            self.scope = None
        if self.virtualbench is not None:
            self.virtualbench.release()
            self.virtualbench = None

    def initialize(self) -> None:
        """Reset the oscilloscope to its default configuration."""
        self.reset_instrument()

    def deinitialize(self) -> None:
        """Stop the acquisition."""
        if self.scope is not None:
            self.stop_acquisition()

    def configure(self) -> None:
        """Convert and check the GUI values and write timing, channels and trigger to the oscilloscope."""
        self._convert_timing()
        channel_settings = self._convert_channels()
        trigger_channel, trigger_slope, trigger_level, trigger_hysteresis = self._convert_trigger()

        self.set_timing(self.sample_rate, self.time_range, PRETRIGGER_TIME, "Sample")
        for channel, settings in channel_settings.items():
            self.set_analog_channel(channel, *settings)
        self.set_analog_edge_trigger(trigger_channel, trigger_slope, trigger_level, trigger_hysteresis)

    def adapt(self) -> None:
        """Start an acquisition; the oscilloscope runs in single mode, so once per measurement point."""
        self.start_acquisition()

    def read_result(self) -> None:
        """Read the traces of the acquisition, assign them to the enabled channels and keep its acquisition time."""
        traces = self.fetch_analog_traces()
        enabled = sorted(channel for channel, channel_enabled in self.channels_enabled.items() if channel_enabled)
        if len(traces) != len(enabled):
            msg = f"The oscilloscope returned {len(traces)} traces for {len(enabled)} enabled channels."
            raise RuntimeError(msg)
        self.traces = dict(zip(enabled, traces, strict=True))
        # the timing the oscilloscope uses, also after set_timing was called by a script
        _, self.traces_time_range, _, _ = self.get_timing()

    def call(self) -> list[np.ndarray]:
        """Return the time axis and the trace of each channel selected in the GUI."""
        for channel in self.returned_channels:
            if channel not in self.traces:
                msg = f"Channel {channel} was disabled with set_analog_channel; its trace cannot be returned."
                raise RuntimeError(msg)
        number_of_samples = len(next(iter(self.traces.values()), []))
        result = [np.arange(number_of_samples) / max(number_of_samples, 1) * self.traces_time_range]
        result += [np.array(self.traces[channel]) for channel in self.returned_channels]
        return result

    # ----------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the device name and the version of the VirtualBench library."""
        return f"NI VirtualBench {self.device_name}, library version {self.virtualbench.get_library_version()}"

    @command
    def reset_instrument(self) -> None:
        """Reset the oscilloscope to its default configuration."""
        self.scope.reset_instrument()

    @command
    def set_timing(
        self,
        sample_rate: SampleRate,
        acquisition_time: Seconds,
        pretrigger_time: Seconds,
        sampling_mode: SamplingMode,
    ) -> None:
        """Set sample rate, acquisition time, pretrigger time and sampling mode."""
        self.scope.configure_timing(sample_rate, acquisition_time, pretrigger_time, SAMPLING_MODE_ENUMS[sampling_mode])

    @command(returns=("sample_rate", "acquisition_time", "pretrigger_time", "sampling_mode"), reads="setpoint")
    def get_timing(self) -> tuple[SampleRate, Seconds, Seconds, str]:
        """Return sample rate, acquisition time, pretrigger time and sampling mode."""
        sample_rate, acquisition_time, pretrigger_time, sampling_mode = self.scope.query_timing()
        modes = {enum: name for name, enum in SAMPLING_MODE_ENUMS.items()}
        return sample_rate, acquisition_time, pretrigger_time, modes.get(sampling_mode, str(sampling_mode))

    @command
    def set_analog_channel(  # noqa: PLR0913 - one library call takes all of them
        self,
        channel: Channel,
        channel_enabled: bool,
        vertical_range: Volts,
        vertical_offset: Volts,
        probe_attenuation: ProbeAttenuation,
        coupling: Coupling,
    ) -> None:
        """Enable or disable an analog channel and set its range, offset, probe attenuation and coupling."""
        self.scope.configure_analog_channel(
            f"mso/{channel}",
            channel_enabled,
            vertical_range,
            vertical_offset,
            probe_attenuation,
            COUPLING_ENUMS[coupling],
        )
        self.channels_enabled[channel] = channel_enabled  # which channel each fetched trace belongs to

    @command
    def set_analog_edge_trigger(
        self,
        trigger_channel: int,
        trigger_slope: TriggerSlope,
        trigger_level: Volts,
        trigger_hysteresis: Volts,
    ) -> None:
        """Trigger on an edge of an analog channel; uses trigger instance A."""
        self.scope.configure_analog_edge_trigger(
            f"mso/{trigger_channel}",
            TRIGGER_SLOPE_ENUMS[trigger_slope],
            trigger_level,
            trigger_hysteresis,
            MsoTriggerInstance.A,
        )

    @command
    def start_acquisition(self) -> None:
        """Start a single acquisition, triggered automatically if no trigger event occurs."""
        self.scope.run()

    @command
    def stop_acquisition(self) -> None:
        """Stop the acquisition."""
        self.scope.stop()

    @command(returns=("voltage",), reads="last")
    def fetch_analog_traces(self) -> list[list[Volts]]:
        """Wait for the acquisition to complete and return one trace per enabled analog channel, in channel order."""
        analog_data, stride, *_ = self.scope.read_analog_digital_u64()
        if stride == 0:
            return []
        # the samples of the enabled channels are interleaved: stride is the number of enabled channels
        return [list(analog_data[index::stride]) for index in range(stride)]

    # ----------------------------------------------------------------------------------------------------------------
    # Conversion of the GUI values, called from configure

    def _convert_timing(self) -> None:
        """Convert sampling rate and time range; reduce the sampling rate to what memory and instrument allow."""
        parameters = self.gui_parameters
        sample_rate = parameters.get("SamplingRate", "")
        if sample_rate in ("", None):
            self.sample_rate = DEFAULT_SAMPLE_RATE
        else:
            self.sample_rate = to_float(sample_rate, "The sampling rate", "1/s")

        time_range_factor = lookup(
            TIME_RANGE_FACTORS,
            parameters.get("TimeRange", "Time range in s"),
            "time range mode",
        )
        self.time_range = to_float(parameters.get("TimeRangeValue", 1e-3), "The time range", "s") * time_range_factor
        if self.time_range <= 0:
            msg = f"The time range must be greater than 0 s, not {self.time_range} s."
            raise ValueError(msg)

        if self.time_range * self.sample_rate > MEMORY_DEPTH:
            self.sample_rate = MEMORY_DEPTH / self.time_range / 1.01
            msg = f"Due to the depth of the memory, the sampling rate is reduced to {self.sample_rate:1.2e} 1/s."
            self.message_box(msg)
        if self.sample_rate < MINIMUM_SAMPLE_RATE:
            self.sample_rate = MINIMUM_SAMPLE_RATE
            self.message_box(f"The minimum sampling rate of {self.sample_rate:.0f} 1/s is used.")

    def _convert_channels(self) -> dict[int, tuple[bool, float, float, ProbeAttenuation, Coupling]]:
        """Return enabled, vertical range, offset, probe attenuation and coupling per channel, as the commands take."""
        parameters = self.gui_parameters
        enabled = {channel: to_bool(parameters.get(f"Channel{channel}", channel == 1)) for channel in (1, 2)}
        if not any(enabled.values()):
            msg = "Select at least one channel of the oscilloscope."
            raise ValueError(msg)

        voltage_range_factor = VOLTAGE_RANGE_FACTORS.get(parameters.get("VoltageRange", "Voltage range in V:"), 1.0)
        channel_settings = {}
        for channel in (1, 2):
            channel_range = to_float(
                parameters.get(f"Channel{channel}_Range", 5.0),
                f"The range of channel {channel}",
                "V",
            )
            offset = to_float(parameters.get(f"Channel{channel}_Offset", 0.0), f"The offset of channel {channel}", "V")
            coupling = lookup(
                COUPLINGS,
                parameters.get(f"Channel{channel}_Coupling", "DC"),
                f"coupling of channel {channel}",
            )
            probe = lookup(PROBES, parameters.get(f"Channel{channel}_Probe", "1x"), f"probe of channel {channel}")
            vertical_range = channel_range * voltage_range_factor
            # the offset of the library has the opposite sign of the offset shown in the GUI
            channel_settings[channel] = (enabled[channel], vertical_range, -offset, probe, coupling)
        return channel_settings

    def _convert_trigger(self) -> tuple[int, TriggerSlope, float, float]:
        """Return trigger channel, slope, level and hysteresis, as the commands take them."""
        parameters = self.gui_parameters
        return (
            lookup(TRIGGER_SOURCES, parameters.get("TriggerSource", "Channel 1"), "trigger source"),
            lookup(TRIGGER_SLOPES, parameters.get("TriggerSlope", "Rising"), "trigger slope"),
            to_float(parameters.get("TriggerLevel", 0.0), "The trigger level", "V"),
            to_float(parameters.get("TriggerHysteresis", 0.0), "The trigger hysteresis", "V"),
        )


# --------------------------------------------------------------------------------------------------------------------
# Helpers


def to_float(value: Any, name: str, unit: str) -> float:  # noqa: ANN401 - a GUI value of any type
    """Convert a GUI value to a float or raise an error naming the field."""
    try:
        return float(value)
    except (TypeError, ValueError):
        msg = f"{name} must be a number in {unit}, not '{value}'."
        raise ValueError(msg) from None


def lookup(options: dict[str, Any], label: Any, name: str) -> Any:  # noqa: ANN401 - a GUI value of any type
    """Return the value of a GUI option or raise an error naming the allowed options."""
    if label not in options:
        msg = f"Unknown {name} '{label}'. Allowed: {', '.join(options)}."
        raise ValueError(msg)
    return options[label]


def to_bool(value: Any) -> bool:  # noqa: ANN401 - a GUI value of any type
    """Convert a check box value, which an old sequence may hold as text, to a bool."""
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "on")
    return bool(value)


def library_error_text(exception: PyVirtualBenchException) -> str:
    """Return the description of a library error, or its status code if the library cannot describe it."""
    try:
        return str(exception).strip()
    except OSError:
        return f"status code {exception.status}"


def open_virtualbench(device_name: str) -> PyVirtualBench:
    """Load the VirtualBench library for the given device or raise an error naming the missing library."""
    try:
        return PyVirtualBench(device_name)
    except OSError:
        msg = f"The NI VirtualBench library nilcicapi.dll cannot be loaded. {LIBRARY_HINT}"
        raise ImportError(msg) from None


def find_virtualbench_devices() -> list[str]:
    """Return the names of the VirtualBench devices connected via USB, as '<model>-<serial number>'."""
    controllers: dict[str, str] = {}  # vendor and product id -> serial number of the USB device
    models: dict[str, str] = {}  # vendor and product id -> model, e.g. 'VB8012'
    try:
        services = win32com.client.Dispatch("WbemScripting.SWbemLocator").ConnectServer(".", r"root\cimv2")
        for item in services.ExecQuery("SELECT * FROM Win32_PnPEntity"):
            device_id = str(getattr(item, "DeviceID", None) or "")
            name = str(getattr(item, "Name", None) or "")
            service = str(getattr(item, "Service", None) or "")
            if "VID" not in device_id or "PID" not in device_id:
                continue
            parts = device_id.split("\\")
            if len(parts) < 3:  # noqa: PLR2004 - bus, ids and serial number
                continue
            ids = parts[1].split("&")
            try:
                vendor_and_product = ids[0].split("_")[1] + ids[1].split("_")[1]
            except IndexError:
                continue
            if "VID_3923" in device_id and service == "usbccgp":
                controllers[vendor_and_product] = parts[2]
            if "NI VB-" in name and "Interface 1 of 4" in name:
                models[vendor_and_product] = name.split(" ")[1].replace("-", "")
    except Exception:  # the search must not stop SweepMe!
        error("The search for NI VirtualBench devices failed.")
        return []
    return [f"{models[key]}-{serial}" for key, serial in controllers.items() if key in models]
