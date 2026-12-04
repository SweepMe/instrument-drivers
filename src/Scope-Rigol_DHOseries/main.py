# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.

# MIT License

# Copyright (c) 2024-2026 SweepMe! GmbH (sweep-me.net)

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# SweepMe! driver
# * Module: Scope
# * Instrument: Rigol DHO1000 Series

"""SweepMe! Scope driver for the Rigol DHO1000 series oscilloscopes."""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Elements, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Seconds = Annotated[float, Unit("s")]
SecondsPerDivision = Annotated[float, Unit("s/div")]
Volts = Annotated[float, Unit("V")]
VoltsPerDivision = Annotated[float, Unit("V/div")]
Voltages = Annotated[np.ndarray, Elements(Volts)]
Bits = Annotated[int, Unit("bit")]
Channel = Annotated[int, Selector(), Range(1, 4)]
TriggerSource = Literal["CHAN1", "CHAN2", "CHAN3", "CHAN4", "EXT", "ACL"]
TriggerCoupling = Literal["AC", "DC", "LFReject", "HFReject"]
TriggerSlope = Literal["POS", "NEG"]
TriggerSweep = Literal["AUTO", "NORM", "SING"]
AcquisitionType = Literal["NORM", "PEAK", "AVER", "HRES"]
WaveformFormat = Literal["ASC", "BYTE", "WORD"]
WaveformMode = Literal["NORM", "MAX", "RAW"]

AS_IS = "As is"
"""GUI option that leaves the setting of the instrument unchanged."""

TRIGGER_SLOPES: dict[str, str] = {AS_IS: "", "Rising": "POS", "Falling": "NEG"}

TRIGGER_SOURCES: dict[str, str] = {
    AS_IS: "",
    "CHAN1": "CHAN1",
    "CHAN2": "CHAN2",
    "CHAN3": "CHAN3",
    "CHAN4": "CHAN4",
    "EXT": "EXT",
    "ACL": "ACL",
}

TRIGGER_COUPLINGS: dict[str, str] = {
    AS_IS: "",
    "AC": "AC",
    "DC": "DC",
    "LFReject": "LFReject",
    "HFReject": "HFReject",
}

# Time range type -> the divisor from the GUI value to the time scale in s/div (10 horizontal divisions)
TIME_RANGE_TYPES: dict[str, int] = {"Time range in s": 10, "Time scale in s/div": 1}

TIME_RANGE_VALUES: list[str] = [
    AS_IS,
    "20e-09",
    "50e-09",
    "100e-09",
    "200e-09",
    "500e-09",
    "1e-06",
    "2e-06",
    "5e-06",
    "10e-06",
    "20e-06",
    "50e-06",
    "100e-06",
    "200e-06",
    "500e-06",
    "1e-03",
    "2e-03",
    "5e-03",
    "10e-03",
    "20e-03",
    "50e-03",
    "100e-03",
    "200e-03",
]

# ADC resolution in bit; 14 and 16 bit use the bandwidth limited high resolution acquisition
ADC_RESOLUTIONS: dict[str, int] = {"12bit": 12, "14bit BW limited": 14, "16bit BW limited": 16}

# Acquisition -> starts continuous (:RUN) or single (:SING) acquisitions; "As is" starts none
ACQUISITIONS: dict[str, str] = {AS_IS: "", "Continuous": "continuous", "Single": "single"}

AVERAGES: list[str] = ["None", "2", "4", "8", "16", "32", "64", "128", "256", "512", "1024"]

# The vertical range covers 8 divisions; the channel scale is the range divided by 8
VOLTAGE_RANGE_TYPES: list[str] = ["Voltage range in V"]

CHANNEL_RANGES: list[str] = ["2e-2", "4e-2", "8e-2", "2e-1", "4e-1", "8e-1", "2", "4", "8", "20", "40", "80", "200"]

CHANNELS: range = range(1, 5)
"""The analog channels offered in the GUI."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def to_float(key: str, text: Any) -> float:  # noqa: ANN401 - a GUI value of any type
    """Convert a GUI value to float, or raise a ValueError naming the field."""
    try:
        return float(text)
    except (TypeError, ValueError) as e:
        msg = f"{key} must be a number, not '{text}'."
        raise ValueError(msg) from e


class Device(EmptyDevice):
    """Driver for the Rigol DHO1000 series oscilloscopes; basic functionality only."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "DHO1000"

        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]  # True to plot data
        self.savetype = [True]  # True to save data

        self.port_manager = True
        self.port_types = ["TCPIP", "USB"]
        self.port_identifications = ["RIGOL,DHO1*"]

        self.port_properties = {
            "timeout": 10.0,
        }

        # GUI parameters, converted and checked in configure()
        self.gui_parameters: dict[str, Any] = {}
        self.channels: list[int] = []
        self.trigger_source: str = ""
        self.trigger_coupling: str = ""
        self.trigger_slope: str = ""
        self.trigger_level: float = 0.0
        self.trigger_delay: float = 0.0
        self.trigger_timeout: float = 3.0
        self.time_scale: float | None = None
        self.time_offset: float | None = 0.0
        self.adc_resolution: int = 12
        self.acquisition: str = ""
        self.average_count: int | None = None
        self.channel_scales: dict[int, float] = {}
        self.channel_offsets: dict[int, float | None] = {}

        # measured data
        self.timecode: np.ndarray = np.zeros(0)
        self.voltages: np.ndarray = np.zeros((0, 0))

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        # The sampling rate can only be queried: the DHO sets it from the memory depth and the time scale.
        gui_parameters: dict[str, Any] = {
            "SweepMode": ["None"],
            "TriggerSlope": list(TRIGGER_SLOPES),
            "TriggerSource": list(TRIGGER_SOURCES),
            "TriggerCoupling": list(TRIGGER_COUPLINGS),
            "TriggerLevel": 0,
            "TriggerDelay": 0,
            "TriggerTimeout": 3,
            "TimeRange": list(TIME_RANGE_TYPES),
            "TimeRangeValue": TIME_RANGE_VALUES,
            "TimeOffsetValue": 0.0,
            "ADCResolution": list(ADC_RESOLUTIONS),
            "Acquisition": list(ACQUISITIONS),
            "Average": AVERAGES,
            "VoltageRange": VOLTAGE_RANGE_TYPES,
        }

        for i in CHANNELS:
            gui_parameters[f"Channel{i}"] = i == 1
            gui_parameters[f"Channel{i}_Name"] = f"CH{i}"
            gui_parameters[f"Channel{i}_Range"] = CHANNEL_RANGES
            gui_parameters[f"Channel{i}_Offset"] = 0.0

        return gui_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set one returned variable per selected channel."""
        self.gui_parameters = parameters

        self.variables = ["Time"]
        self.units = ["s"]
        self.plottype = [True]
        self.savetype = [True]

        self.channels = []
        for i in CHANNELS:
            if parameters.get(f"Channel{i}", i == 1):
                self.channels.append(i)
                self.variables.append(f"CH{i} {parameters.get(f'Channel{i}_Name', f'CH{i}')}")
                self.units.append("V")
                self.plottype.append(True)
                self.savetype.append(True)

    def initialize(self) -> None:
        """Clear the screen, stop running acquisitions and select the waveform transfer."""
        # The driver does not reset the instrument, so that the user can change options manually.

        # Clears the waveform on the screen and, not documented in the programming manual, also in the memory.
        # Without it, a run that times out without a trigger returns the waveform of the last successful run again.
        self.clear_display()

        # stops running acquisitions, if any are active
        self.stop_acquisition()

        # ASCII instead of BYTE or WORD
        self.set_waveform_format("ASC")
        # normal waveform capture: the screen content
        self.set_waveform_mode("NORM")

    def configure(self) -> None:  # noqa: C901, PLR0912 - one block per GUI setting, in the order they are sent
        """Convert and check the GUI values, then write them to the instrument."""
        self._read_gui_parameters()

        # Acquisition
        if self.adc_resolution == 12:  # noqa: PLR2004 - the standard ADC resolution
            # averaging is only allowed with the standard 12 bit ADC resolution
            if self.average_count is not None:
                self.set_acquisition_type("AVER")
                self.set_average_count(self.average_count)
        else:
            # the bandwidth limited high resolution mode for a bit depth higher than 12
            self.set_acquisition_type("HRES")
            self.set_adc_resolution(self.adc_resolution)

        # sets the memory depth automatically and with that the sampling rate as well
        self.set_memory_depth_auto()

        # Trigger
        if self.trigger_coupling:
            self.set_trigger_coupling(self.trigger_coupling)  # type: ignore[arg-type]  # checked by lookup()

        if self.trigger_source:
            self.set_trigger_source(self.trigger_source)  # type: ignore[arg-type]  # checked by lookup()

        self.set_trigger_level(self.trigger_level)

        if self.trigger_slope:
            self.set_trigger_slope(self.trigger_slope)  # type: ignore[arg-type]  # checked by lookup()

        # NORMAL sweep (only triggered events) instead of AUTO for continuous triggering
        if self.acquisition == "continuous":
            self.set_trigger_sweep("NORM")

        # Time range
        if self.time_scale is not None:
            self.set_time_scale(self.time_scale)

        if self.time_offset is not None:
            self.set_time_offset(self.time_offset)

        # only the selected channels are displayed
        for i in CHANNELS:
            if i in self.channels:
                self.set_channel_display(i, True)
                self.set_channel_scale(i, self.channel_scales[i])
                channel_offset = self.channel_offsets[i]
                if channel_offset is not None:
                    self.set_channel_offset(i, channel_offset)
            else:
                self.set_channel_display(i, False)

    def measure(self) -> None:
        """Start the acquisition, wait for the trigger and read the waveforms of the selected channels."""
        time.sleep(self.trigger_delay)

        if self.acquisition == "continuous":
            self.run_continuous()
        elif self.acquisition == "single":
            self.run_single()

        time.sleep(0.4)
        self._wait_for_trigger()

        # the preamble describes the stored waveform: format, type, points, count, x increment, x origin, ...
        preamble = self.get_waveform_preamble()
        x_increment = float(preamble[4])
        x_origin = float(preamble[5])

        for column, channel in enumerate(self.channels):
            self.set_waveform_channel(channel)
            data = self.fetch_waveform()

            if column == 0:
                number_of_points = len(data)
                self.voltages = np.zeros((number_of_points, len(self.channels)))
                # The end point x_origin + x_increment * number_of_points makes the step slightly larger than
                # x_increment; kept as in the tested version of the driver.
                self.timecode = np.linspace(
                    x_origin,
                    x_origin + x_increment * number_of_points,
                    number_of_points,
                )

            self.voltages[:, column] = data

    def call(self) -> list[Any]:
        """Return the time and the voltages of the selected channels."""
        return [self.timecode] + [self.voltages[:, i] for i in range(self.voltages.shape[1])]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def clear_display(self) -> None:
        """Clear the waveforms on the screen; this also clears the waveform in the memory."""
        self.port.write(":CLE")

    @command
    def run_continuous(self) -> None:
        """Start continuous acquisitions."""
        self.port.write(":RUN")

    @command
    def run_single(self) -> None:
        """Start a single acquisition."""
        self.port.write(":SING")

    @command
    def stop_acquisition(self) -> None:
        """Stop the acquisition."""
        self.port.write(":STOP")

    @command
    def set_waveform_format(self, waveform_format: WaveformFormat) -> None:
        """Set the data format of the waveform transfer; fetch_waveform reads ASC only."""
        self.port.write(f"WAV:FORM {waveform_format}")

    @command
    def set_waveform_mode(self, waveform_mode: WaveformMode) -> None:
        """Set the waveform mode of the transfer; NORM transfers the waveform shown on the screen."""
        self.port.write(f"WAV:MODE {waveform_mode}")

    @command
    def set_acquisition_type(self, acquisition_type: AcquisitionType) -> None:
        """Set the acquisition type: normal, peak detect, average or high resolution."""
        self.port.write(f"ACQ:TYPE {acquisition_type}")

    @command
    def set_average_count(self, average_count: int) -> None:
        """Set the number of acquisitions that are averaged in the acquisition type AVER."""
        self.port.write(f"ACQ:AVER {average_count}")

    @command
    def set_adc_resolution(self, adc_resolution: Bits) -> None:
        """Set the bit depth of the high resolution acquisition (acquisition type HRES)."""
        self.port.write(f"ACQ:BITS {adc_resolution}")

    @command
    def set_memory_depth_auto(self) -> None:
        """Set the memory depth to AUTO, which also sets the sampling rate."""
        self.port.write("ACQ:MDEP AUTO")

    @command
    def set_trigger_coupling(self, trigger_coupling: TriggerCoupling) -> None:
        """Set the coupling of the trigger."""
        self.port.write(f"TRIG:COUP {trigger_coupling}")

    @command
    def set_trigger_source(self, trigger_source: TriggerSource) -> None:
        """Set the source of the edge trigger."""
        self.port.write(f"TRIG:EDGE:SOUR {trigger_source}")

    @command
    def set_trigger_level(self, trigger_level: Volts) -> None:
        """Set the level of the edge trigger."""
        self.port.write(f"TRIG:EDGE:LEV {trigger_level:.4E}")

    @command
    def set_trigger_slope(self, trigger_slope: TriggerSlope) -> None:
        """Set the slope of the edge trigger: POS rising, NEG falling."""
        self.port.write(f"TRIG:EDGE:SLOP {trigger_slope}")

    @command
    def set_trigger_sweep(self, trigger_sweep: TriggerSweep) -> None:
        """Set the trigger sweep: AUTO, NORM (only triggered events) or SING."""
        self.port.write(f"TRIG:SWE {trigger_sweep}")

    @command(returns=("trigger_status",), reads="state")
    def get_trigger_status(self) -> str:
        """Return the trigger status, e.g. TD (triggered), WAIT, RUN, AUTO or STOP."""
        return self.port.query("TRIG:STAT?")

    @command
    def set_time_scale(self, time_scale: SecondsPerDivision) -> None:
        """Set the horizontal time scale per division of the main timebase."""
        self.port.write(f"TIM:MAIN:SCAL {time_scale:.3E}")

    @command
    def set_time_offset(self, time_offset: Seconds) -> None:
        """Set the time offset of the main timebase."""
        self.port.write(f"TIM:MAIN:OFFS {time_offset}")

    @command
    def set_channel_display(self, channel: Channel, channel_display: bool) -> None:
        """Switch the display of a channel on or off."""
        self.port.write(f"CHAN{channel}:DISP {'ON' if channel_display else 'OFF'}")

    @command
    def set_channel_scale(self, channel: Channel, channel_scale: VoltsPerDivision) -> None:
        """Set the vertical scale per division of a channel."""
        self.port.write(f"CHAN{channel}:SCAL {channel_scale}")

    @command
    def set_channel_offset(self, channel: Channel, channel_offset: Volts) -> None:
        """Set the vertical offset of a channel."""
        self.port.write(f"CHAN{channel}:OFFS {channel_offset}")

    @command(returns=("waveform_preamble",), reads="last")
    def get_waveform_preamble(self) -> list[str]:
        """Return the fields of the waveform preamble, which describes the stored waveform."""
        return self.port.query("WAV:PRE?").split(",")

    @command
    def set_waveform_channel(self, waveform_channel: int) -> None:
        """Select the channel whose waveform fetch_waveform reads."""
        self.port.write(f"WAV:SOUR CHAN{waveform_channel}")

    @command(returns=("voltage",), reads="last")
    def fetch_waveform(self) -> Voltages:
        """Return the voltages of the waveform of the selected channel (ASC format)."""
        return np.array(self.port.query("WAV:DATA?").split(","), dtype=float)

    # --- Helpers ---

    def _read_gui_parameters(self) -> None:
        """Convert and check the GUI parameters."""
        parameters = self.gui_parameters

        if len(self.channels) == 0:
            msg = "Please select at least one channel to be read out."
            raise ValueError(msg)

        self.trigger_source = lookup(TRIGGER_SOURCES, "Trigger source", parameters.get("TriggerSource", AS_IS))
        self.trigger_coupling = lookup(TRIGGER_COUPLINGS, "Trigger coupling", parameters.get("TriggerCoupling", AS_IS))
        self.trigger_slope = lookup(TRIGGER_SLOPES, "Trigger slope", parameters.get("TriggerSlope", AS_IS))
        self.trigger_level = to_float("Trigger level", parameters.get("TriggerLevel", 0))
        self.trigger_delay = to_float("Trigger delay", parameters.get("TriggerDelay", 0))
        self.trigger_timeout = to_float("Trigger timeout", parameters.get("TriggerTimeout", 3))

        time_range_divisor = lookup(TIME_RANGE_TYPES, "Time range", parameters.get("TimeRange", "Time range in s"))
        time_range_value = parameters.get("TimeRangeValue", AS_IS)
        if time_range_value == AS_IS:
            self.time_scale = None
        else:
            self.time_scale = to_float("Time range value", time_range_value) / time_range_divisor

        time_offset = parameters.get("TimeOffsetValue", 0.0)
        # an empty field or "As is" leaves the offset unchanged
        self.time_offset = None if time_offset in (AS_IS, "") else to_float("Time offset", time_offset)

        self.adc_resolution = lookup(ADC_RESOLUTIONS, "ADC resolution", parameters.get("ADCResolution", "12bit"))
        self.acquisition = lookup(ACQUISITIONS, "Acquisition", parameters.get("Acquisition", AS_IS))

        average = parameters.get("Average", "None")
        if average == "None":
            self.average_count = None
        else:
            try:
                self.average_count = int(average)
            except (TypeError, ValueError) as e:
                msg = f"Average must be 'None' or a whole number, not '{average}'."
                raise ValueError(msg) from e
            if self.adc_resolution != 12:  # noqa: PLR2004 - the standard ADC resolution
                msg = (
                    f"Averaging is only possible with the ADC resolution '12bit', not with "
                    f"'{parameters.get('ADCResolution')}'. Set Average to 'None' or the ADC resolution to '12bit'."
                )
                raise ValueError(msg)
            if self.acquisition == "single":
                msg = "Averaging needs the acquisition 'Continuous'. Set Average to 'None' or choose 'Continuous'."
                raise ValueError(msg)

        self.channel_scales = {}
        self.channel_offsets = {}
        for i in self.channels:
            channel_range = to_float(f"Channel {i} range", parameters.get(f"Channel{i}_Range", CHANNEL_RANGES[0]))
            # the vertical range covers 8 divisions
            self.channel_scales[i] = channel_range / 8
            offset = parameters.get(f"Channel{i}_Offset", 0.0)
            # an empty field or "As is" leaves the offset unchanged
            self.channel_offsets[i] = None if offset in (AS_IS, "") else to_float(f"Channel {i} offset", offset)

    def _wait_for_trigger(self) -> None:
        """Poll the trigger status once per second; stop the acquisition after the trigger timeout or a run stop."""
        # The DHO cannot report the number of acquired averages, and during continuous triggering it reports TD
        # also when a trigger was successful but it already waits for the next one. Therefore, the acquisition is
        # stopped after the trigger timeout, which has to be adjusted to the averaging. Without averaging, a
        # successful trigger ends the wait.
        trigger_counter = 0
        while True:
            if trigger_counter >= self.trigger_timeout or self.is_run_stopped():
                self.stop_acquisition()
                break

            trigger_status = self.get_trigger_status()
            debug(f"Trigger status: {trigger_status}")
            # STOP: a single acquisition is done or the scope was stopped at the instrument.
            # TD is reported only shortly after a trigger; rare events can be missed and then end with the timeout.
            if trigger_status == "STOP":
                break
            if self.acquisition == "continuous" and trigger_status == "TD":
                break
            trigger_counter += 1
            time.sleep(1)
