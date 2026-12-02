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

# We like to thank Dr. Thomas Windisch (IFW Dresden) for the major contribution to
# the development of this driver.

# SweepMe! driver
# * Module: NetworkAnalyzer
# * Instrument: Keysight ENA E507x


from __future__ import annotations

import time
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme import debug
from pysweepme.commands import Elements, Label, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# What the communication commands take and answer (checked by @command on every call). The channel range is the
# largest of the series (E5070B/E5071B: 16 channels, E5071C: 160); the channels an instrument offers also depend on its
# channel/trace setting. Window and trace numbers have no Range, as their maximum depends on that setting too.
Channel = Annotated[int, Selector(), Range(1, 160)]  # <ch> of CALCulate, SENSe, SOURce and INITiate
Window = Annotated[int, Selector()]  # DISPlay:WINDow<w>
Trace = Annotated[int, Selector()]  # PARameter<tr> and TRACe<tr>
Hertz = Annotated[float, Unit("Hz")]
IfBandwidth = Annotated[float, Unit("Hz"), Label("IF bandwidth")]
DecibelMilliwatts = Annotated[float, Unit("dBm")]
Decibels = Annotated[float, Unit("dB")]
Seconds = Annotated[float, Unit("s")]
Frequencies = Annotated[np.ndarray, Elements(Hertz)]
TraceValues = Annotated[np.ndarray, Elements(float)]
DataFormat = Literal["ASC", "REAL"]  # FORMat:DATA
ByteOrder = Literal["NORM", "SWAP"]  # FORMat:BORDer
SweepType = Literal["LIN", "LOG"]  # SENSe<ch>:SWEep:TYPE
TriggerSource = Literal["INT", "EXT", "BUS", "MAN"]  # TRIGger:SOURce

# Data format of the trace transfer. Only ASC is read and tested; REAL is kept from earlier versions of the driver.
DATA_FORMAT: DataFormat = "ASC"
# An E507x channel holds up to 16 traces; more S-parameters are spread over further channels.
TRACES_PER_CHANNEL = 16
# Bit 4 of the operation status condition register is set while the instrument measures.
MEASURING_BIT = 1 << 4
# Pause between two polls of the operation status while an average cycle runs.
POLL_INTERVAL = 0.2
# An S-parameter typed by the user is "S" and two port numbers, e.g. "S21".
S_PARAMETER_LENGTH = 3

# GUI labels -> instrument spelling; the first key is the default of the dropdown
TRIGGER_SOURCES: dict[str, TriggerSource] = {
    "Software": "BUS",
    "Internal": "INT",
    "External": "EXT",
    "ManualSingle": "MAN",
}
SWEEP_TYPES: dict[str, SweepType] = {
    "Linear (points)": "LIN",
    "Logarithmic (points)": "LOG",
}
IF_BANDWIDTHS = [
    100e3, 70e3, 50e3, 30e3, 20e3, 15e3, 10e3, 7e3, 5e3, 3e3, 2e3, 1.5e3, 1e3, 700, 500, 300, 200, 150, 100, 70, 50,
    30, 20, 15, 10,
]  # fmt: skip


def parse_numbers(text: str) -> list[str]:
    """Split a comma or semicolon separated list as typed into a GUI field, ignoring spaces."""
    return text.replace(" ", "").replace(";", ",").replace(",,", ",").split(",")


def s_parameters_of(terminals: list[int], s_parameters_text: str) -> list[str]:
    """Return the S-parameters typed by the user ("S11, S21"), or else all S-parameters of the terminals."""
    s_parameters = parse_numbers(s_parameters_text)
    is_s_parameter = [x.startswith("S") and len(x) == S_PARAMETER_LENGTH and x[1:].isdigit() for x in s_parameters]
    if is_s_parameter and all(is_s_parameter):
        return s_parameters
    if not any(is_s_parameter):
        return [f"S{j}{i}" for i in terminals for j in terminals]
    # a mixture of S-parameters and other text: nothing is measured and configure() tells the user
    return []


class Device(EmptyDevice):
    """Driver for the Keysight (Agilent) ENA E5070/E5071 vector network analyzers."""

    def __init__(self) -> None:
        """Define the returned variables, the port and the default values of every attribute."""
        super().__init__()

        self.shortname = "ENA507x"

        self.variables = ["Frequency"]
        self.units = ["Hz"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP", "USB"]
        self.port_properties = {"timeout": 10.0}

        self.calibration_file_extensions = [".csa", ".cst", ".sta", ".cal"]

        # GUI selections as given, converted in configure()
        self.gui_parameters: dict[str, Any] = {}
        self.terminals: list[int] = []
        self.s_parameters: list[str] = []
        self.s_parameter_lists: list[list[str]] = [[]]
        self.calibration_file_name: str = "None"
        self.correction: str = "On"

        # converted values
        self.frequency_start: float = 30e6
        self.frequency_end: float = 3000e6
        self.sweep_type: SweepType = "LIN"
        self.number_points: int = 1000
        self.source_power: float = -55.0
        self.source_attenuation: float = 0.0
        self.if_bandwidth: float = 100e3
        self.number_averages: int = 1
        self.trigger_source: TriggerSource = "BUS"
        self.trigger_delay: float = 0.0
        self.update_display: bool = True
        self.average_timeout: float = 0.0
        self.window_number: int = 1
        self.results: list[Any] = []
        # False until configure() is done: the teardown then skips its queries, so that an instrument that does not
        # answer gives one message, not a second one from the teardown
        self.setup_complete: bool = False

    # check_driver: ignore DC004 - a hook of the NetworkAnalyzer module
    def find_calibrations(self) -> list[str]:
        """Return the calibrations the user can select; "None" deselects a calibration."""
        return ["None"]

    # check_driver: ignore DC004 - a hook of the NetworkAnalyzer module
    def get_calibrationfile_properties(self, port: str = "") -> tuple[list[str], list[str]]:
        """Return the file extensions of calibration files and the required parts of their names (any name)."""
        del port  # the same for every port
        return self.calibration_file_extensions, [""]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields with their defaults."""
        del parameters  # the fields do not depend on the selections
        return {
            "Terminals": "1,2",
            "Sparameters": "",
            "Average": 1,
            "SourcePower": [f"{i}" for i in range(-55, 15, 5)],
            "SourceAttenuation": [f"{i}" for i in range(0, 40, 5)],
            "IFBandwidth": [f"{int(x)}" for x in IF_BANDWIDTHS],
            "Correction": ["On", "Off"],
            "Trigger": list(TRIGGER_SOURCES),
            "TriggerDelay": 0.0,
            "FrequencyStart": 30e6,
            "FrequencyEnd": 3000e6,
            "FrequencyStepPointsType": list(SWEEP_TYPES),
            "FrequencyStepPoints": 1e3,
            "Display": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections and define one returned variable per S-parameter."""
        self.gui_parameters = parameters
        # The Calibration field of the module is read for older sequences but has no effect: the E507x driver loads
        # no calibration, and neither does the Correction field switch the correction.
        self.calibration_file_name = parameters.get("Calibration", "None")
        self.correction = parameters.get("Correction", "On")

        try:
            self.terminals = [int(x) for x in parse_numbers(str(parameters.get("Terminals", "1,2")))]
        except ValueError:
            self.terminals = []

        self.s_parameters = s_parameters_of(self.terminals, str(parameters.get("Sparameters", "")))
        self.s_parameter_lists = [
            self.s_parameters[i : i + TRACES_PER_CHANNEL] for i in range(0, len(self.s_parameters), TRACES_PER_CHANNEL)
        ] or [[]]

        self.variables = ["Frequency", *self.s_parameters]
        self.units = ["Hz"] + [""] * len(self.s_parameters)
        self.plottype = [True] + [False] * len(self.s_parameters)
        self.savetype = [True] * (1 + len(self.s_parameters))

    def initialize(self) -> None:
        """Clear the status and set the data format of the trace transfer."""
        self.setup_complete = False
        self.clear_status()
        self.set_data_format(DATA_FORMAT)
        if DATA_FORMAT == "ASC":
            self.set_byte_order("NORM")  # SWAP does not work with the ASC data format

    def deinitialize(self) -> None:
        """Report the errors the instrument collected during the run, if the setup was completed."""
        if self.setup_complete:
            self.report_errors()

    def configure(self) -> None:
        """Convert and check the GUI values, then preset the instrument and set up channels, traces and the sweep."""
        self.setup_complete = False
        self.convert_gui_parameters()

        self.preset()
        self.window_number = 1

        for i, s_parameter_list in enumerate(self.s_parameter_lists):
            self.set_trace_count(i + 1, len(s_parameter_list))

        # the measured parameters must be defined before the sweep is set up
        for i, s_parameter_list in enumerate(self.s_parameter_lists):
            for j, s_parameter in enumerate(s_parameter_list):
                self.set_trace_parameter(i + 1, j + 1, s_parameter)

        # The source power is set in the last channel, as in all earlier versions of the driver; the sweep below only
        # in channel 1. Both are the same as long as there are at most 16 S-parameters.
        last_channel = len(self.s_parameter_lists)
        self.set_source_power(last_channel, self.source_power)
        self.set_source_attenuation(last_channel, self.source_attenuation)

        channel = 1
        self.set_if_bandwidth(channel, self.if_bandwidth)
        self.set_sweep_type(channel, self.sweep_type)
        self.set_frequency_start(channel, self.frequency_start)
        self.set_frequency_stop(channel, self.frequency_end)
        self.set_sweep_points(channel, self.number_points)
        self.set_sweep_time_auto(channel, sweep_time_auto=True)
        self.average_timeout = self.number_points * (0.01 + 1.5 / self.if_bandwidth)

        if self.update_display:
            self.set_display(display=True)
            self.activate_window(channel)
            for i in range(len(self.s_parameters)):
                self.set_trace_display(self.window_number, i + 1, trace_display=True)
        else:
            self.set_display(display=False)

        if self.number_averages > 1:
            self.set_averaging(channel, averaging=True)
            self.set_average_count(channel, self.number_averages)
            self.clear_average(channel)
        else:
            self.set_average_count(channel, 1)
            self.set_averaging(channel, averaging=False)

        self.set_trigger_source(self.trigger_source)
        if self.trigger_source == "EXT":
            self.set_trigger_delay(self.trigger_delay)
        # internal trigger: the instrument sweeps continuously; otherwise measure() starts each sweep
        self.set_continuous_sweep(continuous_sweep=self.trigger_source == "INT")

        self.wait_for_operation_complete()
        self.report_errors()
        self.setup_complete = True

    def unconfigure(self) -> None:
        """Abort the sweeps and return to continuous internal triggering with the display on."""
        self.abort_sweeps()
        self.set_trigger_source("INT")
        self.set_continuous_sweep(continuous_sweep=True)
        self.set_display(display=True)

    def measure(self) -> None:
        """Trigger one sweep per average unless the instrument sweeps continuously, and wait until it is done."""
        channel = 1
        if self.trigger_source == "INT":
            return

        self.clear_average(channel)
        for _ in range(self.number_averages):
            self.initiate(channel)
            if self.trigger_source == "BUS":
                self.trigger_sweep()
            self.wait_to_continue()
            self.wait_for_operation_complete()

            start_time = time.perf_counter()
            while self.get_operation_status() & MEASURING_BIT:
                if self.is_run_stopped():
                    return
                if time.perf_counter() - start_time > self.average_timeout:
                    msg = (
                        f"The E507x did not finish the sweep within {self.average_timeout:.1f} s, the time expected "
                        f"for {self.number_points} points at an IF bandwidth of {self.if_bandwidth:g} Hz."
                    )
                    raise TimeoutError(msg)
                time.sleep(POLL_INTERVAL)

    def read_result(self) -> None:
        """Read the frequencies and the complex data of every S-parameter."""
        channel = 1
        self.results = [self.get_frequencies(channel)]
        self.wait_to_continue()

        for i, s_parameter_list in enumerate(self.s_parameter_lists):
            for j, s_parameter in enumerate(s_parameter_list):
                self.select_trace(i + 1, j + 1)
                data = self.get_trace_data(i + 1)
                if len(data) % 2:
                    msg = f"The E507x answered an odd number of values ({len(data)}) for {s_parameter}."
                    raise ValueError(msg)
                self.results.append(data[::2] + 1j * data[1::2])

    def call(self) -> list[Any]:
        """Return the frequencies and one complex array per S-parameter."""
        return self.results

    def finish(self) -> None:
        """Autoscale the displayed traces."""
        if self.update_display:
            for i in range(len(self.s_parameters)):
                self.autoscale_trace(self.window_number, i + 1)

    # Helpers of the semantic functions

    def convert_gui_parameters(self) -> None:
        """Convert the GUI values to typed attributes and check them, with a message naming what is allowed."""
        parameters = self.gui_parameters

        if not self.s_parameters:
            msg = "Unable to parse the S-parameters. Please define them in the field 'S-parameters', e.g. 'S11, S21'."
            raise ValueError(msg)
        if not self.terminals:
            msg = "Unable to parse the terminal numbers. Please define them in the field 'Terminals', e.g. '1, 2'."
            raise ValueError(msg)

        sweep_type = parameters.get("FrequencyStepPointsType", "Linear (points)")
        if sweep_type not in SWEEP_TYPES:
            msg = f"Frequency step type '{sweep_type}' is not supported. Choose one of {list(SWEEP_TYPES)}."
            raise ValueError(msg)
        self.sweep_type = SWEEP_TYPES[sweep_type]

        trigger = parameters.get("Trigger", "Software")
        if trigger not in TRIGGER_SOURCES:
            msg = f"Trigger '{trigger}' is not supported. Choose one of {list(TRIGGER_SOURCES)}."
            raise ValueError(msg)
        self.trigger_source = TRIGGER_SOURCES[trigger]

        self.frequency_start = float(parameters.get("FrequencyStart", 30e6))
        self.frequency_end = float(parameters.get("FrequencyEnd", 3000e6))
        self.number_points = int(float(parameters.get("FrequencyStepPoints", 1e3)))
        if self.number_points < 1:
            msg = f"The number of frequency points must be at least 1, not {self.number_points}."
            raise ValueError(msg)

        self.source_power = float(parameters.get("SourcePower", "-55"))
        self.source_attenuation = float(parameters.get("SourceAttenuation", "0"))
        self.if_bandwidth = float(parameters.get("IFBandwidth", "100000"))
        if self.if_bandwidth <= 0:
            msg = f"The IF bandwidth must be larger than 0 Hz, not {self.if_bandwidth:g} Hz."
            raise ValueError(msg)

        self.number_averages = int(parameters.get("Average", 1))
        if self.number_averages < 1:
            msg = f"Average must be at least 1, not {self.number_averages}."
            raise ValueError(msg)

        self.trigger_delay = float(parameters.get("TriggerDelay", 0.0))
        self.update_display = bool(parameters.get("Display", True))

    def report_errors(self) -> None:
        """Read the error queue of the instrument (at most 100 entries) and write each error to the debug log."""
        for i in range(100):
            answer = self.get_error()
            if parse_error_code(answer) == 0:
                break
            debug(f"Keysight E507x error {i} reported: {answer}")

    def _read_values(self) -> np.ndarray:
        """Read one answer of numbers in the data format the driver set."""
        if DATA_FORMAT == "ASC":
            return np.array([float(x) for x in self.port.read().split(",")])
        # 64-bit REAL would need "f8"; "f4" is kept from earlier versions of the driver, which never used REAL
        return self._read_binary_block("f4")

    def _read_binary_block(self, dtype: str) -> np.ndarray:
        """Read a definite length block (#<digits><length><data>) and its terminator from the port."""
        header = self.port.read_bytes(2)  # "#" and the number of digits of the length
        if header[:1] != b"#":
            msg = f"The answer {header!r} does not start a binary block."
            raise OSError(msg)
        length = int(self.port.read_bytes(int(header[1:2])))
        data = self.port.read_bytes(length)
        self.port.read_bytes(1)  # the terminator
        return np.frombuffer(data, dtype=np.dtype(dtype))

    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def clear_status(self) -> None:
        """Clear the event status registers and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command
    def preset(self) -> None:
        """Preset the instrument (SYSTem:PRESet)."""
        self.port.write(":SYST:PRES")

    @command(returns=("error",), reads="state")
    def get_error(self) -> str:
        """Return the oldest entry of the error queue, e.g. '+0,"No error"'."""
        return self.port.query("SYST:ERR?")

    @command
    def set_data_format(self, data_format: DataFormat) -> None:
        """Set the format in which the instrument transfers data."""
        self.port.write(f":FORM:DATA {data_format}")

    @command
    def set_byte_order(self, byte_order: ByteOrder) -> None:
        """Set the byte order of binary data transfers."""
        self.port.write(f":FORM:BORD {byte_order}")

    @command
    def set_trace_count(self, channel: Channel, trace_count: int) -> None:
        """Set the number of traces of a channel."""
        self.port.write(f":CALC{channel}:PAR:COUN {trace_count}")

    @command
    def set_trace_parameter(self, channel: Channel, trace: Trace, s_parameter: str) -> None:
        """Set the S-parameter a trace measures, e.g. S21."""
        self.port.write(f":CALC{channel}:PAR{trace}:DEF {s_parameter}")

    @command
    def set_source_power(self, channel: Channel, source_power: DecibelMilliwatts) -> None:
        """Set the power of the source."""
        self.port.write(f":SOUR{channel}:POW {source_power}")

    @command
    def set_source_attenuation(self, channel: Channel, source_attenuation: Decibels) -> None:
        """Set the attenuation of the source."""
        self.port.write(f":SOUR{channel}:POW:ATT {source_attenuation}")

    @command
    def set_if_bandwidth(self, channel: Channel, if_bandwidth: IfBandwidth) -> None:
        """Set the IF bandwidth."""
        self.port.write(f":SENS{channel}:BAND {if_bandwidth}")

    @command
    def set_sweep_type(self, channel: Channel, sweep_type: SweepType) -> None:
        """Set a linear (LIN) or logarithmic (LOG) frequency sweep."""
        self.port.write(f":SENS{channel}:SWE:TYPE {sweep_type}")

    @command
    def set_frequency_start(self, channel: Channel, frequency_start: Hertz) -> None:
        """Set the start frequency of the sweep."""
        self.port.write(f":SENS{channel}:FREQ:STAR {frequency_start}")

    @command
    def set_frequency_stop(self, channel: Channel, frequency_stop: Hertz) -> None:
        """Set the stop frequency of the sweep."""
        self.port.write(f":SENS{channel}:FREQ:STOP {frequency_stop}")

    @command
    def set_sweep_points(self, channel: Channel, sweep_points: int) -> None:
        """Set the number of points of the sweep."""
        self.port.write(f":SENS{channel}:SWE:POIN {sweep_points}")

    @command
    def set_sweep_time_auto(self, channel: Channel, sweep_time_auto: bool) -> None:
        """Switch the automatic sweep time on or off."""
        self.port.write(f"SENS{channel}:SWE:TIME:AUTO {'ON' if sweep_time_auto else 'OFF'}")

    @command
    def set_display(self, display: bool) -> None:
        """Switch the update of the display on or off."""
        self.port.write(f":DISP:ENAB {'ON' if display else 'OFF'}")

    @command
    def activate_window(self, window: Window) -> None:
        """Make a window the active one."""
        self.port.write(f":DISP:WIND{window}:ACT")

    @command
    def set_trace_display(self, window: Window, trace: Trace, trace_display: bool) -> None:
        """Show or hide a trace in a window."""
        self.port.write(f":DISP:WIND{window}:TRAC{trace}:STAT {'ON' if trace_display else 'OFF'}")

    @command
    def autoscale_trace(self, window: Window, trace: Trace) -> None:
        """Scale the y-axis of a trace automatically to its data."""
        self.port.write(f"DISP:WIND{window}:TRAC{trace}:Y:AUTO")

    @command
    def set_averaging(self, channel: Channel, averaging: bool) -> None:
        """Switch the sweep averaging on or off."""
        self.port.write(f":SENS{channel}:AVER:STAT {'ON' if averaging else 'OFF'}")

    @command
    def set_average_count(self, channel: Channel, average_count: int) -> None:
        """Set the number of sweeps that are averaged."""
        self.port.write(f":SENS{channel}:AVER:COUN {average_count}")

    @command
    def clear_average(self, channel: Channel) -> None:
        """Restart the averaging."""
        self.port.write(f":SENS{channel}:AVER:CLE")

    @command
    def set_trigger_source(self, trigger_source: TriggerSource) -> None:
        """Set the trigger source: internal, external, bus (software) or manual."""
        self.port.write(f":TRIG:SOUR {trigger_source}")

    @command
    def set_trigger_delay(self, trigger_delay: Seconds) -> None:
        """Set the delay after an external trigger."""
        self.port.write(f":TRIG:DEL {trigger_delay}")

    @command
    def set_continuous_sweep(self, continuous_sweep: bool) -> None:
        """Switch the continuous initiation of sweeps on or off."""
        self.port.write(f":INIT:CONT {'ON' if continuous_sweep else 'OFF'}")

    @command
    def initiate(self, channel: Channel) -> None:
        """Arm the trigger of a channel for one sweep."""
        self.port.write(f":INIT{channel}:IMM")

    @command
    def trigger_sweep(self) -> None:
        """Trigger a sweep when the trigger source is the bus (software)."""
        self.port.write("TRIG")

    @command
    def abort_sweeps(self) -> None:
        """Abort all sweeps."""
        self.port.write(":ABOR")

    @command
    def wait_to_continue(self) -> None:
        """Let the instrument finish all pending commands before it executes the next one (*WAI)."""
        self.port.write("*WAI")

    @command
    def wait_for_operation_complete(self) -> None:
        """Wait until the instrument has executed all pending commands (*OPC?), within the timeout of the port."""
        self.port.query("*OPC?")

    @command(returns=("operation_status",), reads="state")
    def get_operation_status(self) -> int:
        """Return the operation status condition register; bit 4 is set while the instrument measures."""
        return int(self.port.query("STAT:OPER:COND?"))

    @command(returns=("frequency",), reads="setpoint")
    def get_frequencies(self, channel: Channel) -> Frequencies:
        """Return the frequencies of the sweep points."""
        self.port.write(f":SENS{channel}:FREQ:DATA?")
        return self._read_values()

    @command
    def select_trace(self, channel: Channel, trace: Trace) -> None:
        """Make a trace the active one of its channel."""
        self.port.write(f"CALC{channel}:PAR{trace}:SEL")

    @command(returns=("trace_data",), reads="last")
    def get_trace_data(self, channel: Channel) -> TraceValues:
        """Return the complex data of the active trace of the last sweep as pairs of real and imaginary part."""
        self.port.write(f"CALC{channel}:DATA:SDAT?")
        return self._read_values()


def parse_error_code(answer: str) -> int:
    """Return the leading error number of a SYSTem:ERRor? answer such as '+0,"No error"'."""
    try:
        return int(answer.split(",", 1)[0])
    except ValueError:
        return -1 if answer.strip() else 0
