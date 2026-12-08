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
# * Module: NetworkAnalyzer
# * Instrument: Keysight PNA


from __future__ import annotations

import datetime
from pathlib import Path
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme import debug, error
from pysweepme.commands import Elements, Label, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# What the communication commands take and answer (checked by @command on every call). Online command reference:
# http://na.support.keysight.com/pna/help/latest/Programming/GP-IB_Command_Finder/SCPI_Command_Tree.htm
# Window, trace and port numbers have no Range, as their maximum depends on the model and its options.
# The PNA has up to 200 channels (32 before firmware A.09.00)
Channel = Annotated[int, Selector(), Range(1, 200)]  # the channel <cnum> of CALCulate, SENSe, SOURce and INITiate
TestPort = Annotated[int, Selector(), Label("Port")]  # the test port of SOURce<cnum>:POWer<port>
Window = Annotated[int, Selector()]  # DISPlay:WINDow<wnum>
Trace = Annotated[int, Selector()]  # DISPlay:WINDow<wnum>:TRACe<tnum>
Measurement = Annotated[str, Selector()]  # the name of a measurement, e.g. "MeasS21"
AveragingRegister = Annotated[int, Selector()]  # STATus:OPERation:AVERaging<n>
Hertz = Annotated[float, Unit("Hz")]
IfBandwidth = Annotated[float, Unit("Hz"), Label("IF bandwidth")]
IfBandwidthTracking = Annotated[bool, Label("IF bandwidth tracking")]
DecibelMilliwatts = Annotated[float, Unit("dBm")]
Decibels = Annotated[float, Unit("dB")]
DecibelsPerGigahertz = Annotated[float, Unit("dB/GHz")]
Seconds = Annotated[float, Unit("s")]
Frequencies = Annotated[np.ndarray, Elements(Hertz)]
TraceValues = Annotated[np.ndarray, Elements(float)]
DataFormat = Literal["ASC", "REAL,32", "REAL,64"]  # FORMat:DATA
ByteOrder = Literal["NORM", "SWAP"]  # FORMat:BORDer
SweepType = Literal["LIN", "LOG"]  # SENSe<cnum>:SWEep:TYPE
TraceCoupling = Literal["OFF", "WIND", "ALL"]  # DISPlay:WINDow<wnum>:TRACe:Y:COUPle:METHod
AverageMode = Literal["POINT", "SWEEP"]  # SENSe<cnum>:AVERage:MODE
TriggerSource = Literal["IMM", "EXT", "MAN"]  # TRIGger:SOURce
TriggerScope = Literal["ALL", "CURR"]  # TRIGger:SCOPe
PowerLimit = Literal["MIN", "MAX"]  # SOURce<cnum>:POWer<port> MIN|MAX

# Data format of the transfer of frequencies and traces; the binary formats need the byte order SWAP
DATA_FORMAT: DataFormat = "REAL,64"
BINARY_TYPES = {"REAL,32": "f4", "REAL,64": "f8"}
# The measurement of an S-parameter is named "Meas" + S-parameter, e.g. "MeasS21"
MEASUREMENT_PREFIX = "Meas"
# Power slope set at test port 1 for every terminal, as in all earlier versions of the driver
POWER_SLOPE = 0.1
# Number of STATus:OPERation:AVERaging<n> registers that are polled at most
AVERAGING_REGISTERS = 41
# A calibration with one of these extensions is a file on the computer; any other name is a cal set on the PNA
CALIBRATION_FILE_EXTENSIONS = [".csa", ".cst", ".sta", ".cal"]
# An S-parameter typed by the user is "S" and two port numbers, e.g. "S21".
S_PARAMETER_LENGTH = 3

# GUI labels -> instrument spelling; the first key is the default of the dropdown
TRIGGER_SOURCES: dict[str, TriggerSource] = {
    "Internal": "MAN",  # INITiate:IMMediate, which starts each sweep, needs the trigger source MANual
    "External": "EXT",
}
# Source power options of the GUI that are no number in dBm
SOURCE_POWER_LIMITS: dict[str, PowerLimit] = {
    "Min": "MIN",
    "Max": "MAX",
}
# GUI label -> sweep type and whether FrequencyStepPoints is the number of points (else the step in Hz)
SWEEP_TYPES: dict[str, tuple[SweepType, bool]] = {
    "Linear (points)": ("LIN", True),
    "Linear (steps in Hz)": ("LIN", False),
    "Logarithmic (points)": ("LOG", True),
}
IF_BANDWIDTHS = [
    1, 2, 3, 5, 7, 10, 15, 20, 30, 50, 70, 100, 150, 200, 300, 500, 700, 1e3, 1.5e3, 2e3, 3e3, 5e3, 7e3, 10e3, 15e3,
    20e3, 30e3, 50e3, 70e3, 100e3, 150e3, 200e3, 280e3, 360e3, 600e3, 1e6, 1.5e6, 2e6, 3e6, 5e6, 7e6, 10e6, 15e6,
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
    """Driver for the Keysight (Agilent) PNA series of vector network analyzers."""

    def __init__(self) -> None:
        """Define the returned variables, the port and the default values of every attribute."""
        super().__init__()

        self.shortname = "PNA"

        self.variables = ["Frequency"]
        self.units = ["Hz"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP", "USB"]
        self.port_properties = {"timeout": 20.0}
        self.port_identification = ["Agilent Technologies"]

        self.calibration_file_extensions = CALIBRATION_FILE_EXTENSIONS

        # GUI selections as given, converted in configure()
        self.gui_parameters: dict[str, Any] = {}
        self.terminals: list[int] = []
        self.s_parameters: list[str] = []
        self.calibration_file_name: str = "None"

        # converted values
        self.frequency_start: float = 10e6
        self.frequency_end: float = 50e6
        self.sweep_type: SweepType = "LIN"
        self.number_points: int = 41
        self.frequency_values: np.ndarray = np.array([])
        self.source_power: float | PowerLimit = "MIN"
        self.source_attenuation: str = "Auto"
        self.if_bandwidth: float = 1.0
        self.number_averages: int = 1
        self.correction: bool = True
        self.trigger_source: TriggerSource = "MAN"
        self.trigger_delay: float = 0.0
        self.update_display: bool = True
        self.window_number: int = 1
        self.results: list[Any] = []
        # False until configure() is done: unconfigure() then skips its queries, so that a PNA that does not answer
        # gives one message, not a second one from the teardown
        self.setup_complete: bool = False

    # check_driver: ignore DC004 - a hook of the NetworkAnalyzer module
    def find_calibrations(self) -> list[str]:
        """Return the cal sets stored on the PNA and "None", which deselects a calibration."""
        calibration_files = []
        try:
            calibration_files += self.get_cal_set_catalog()
        except Exception:  # the list then offers "None" only, and the reason goes to the debug log
            error("Failed to retrieve the calibrations from the Keysight/Agilent PNA.")
        calibration_files.append("None")
        return calibration_files

    # check_driver: ignore DC004 - a hook of the NetworkAnalyzer module
    def get_calibrationfile_properties(self, port: str = "") -> tuple[list[str], list[str]]:
        """Return the file extensions of calibration files and the required parts of their names (any name)."""
        del port  # the same for every port
        return self.calibration_file_extensions, [""]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields with their defaults; Average and Calibration come from the module."""
        del parameters  # the fields do not depend on the selections
        return {
            "Terminals": "1,2",
            "Sparameters": "",
            "SourcePower": ["Min", "Max"] + [f"{i}" for i in range(-95, 30, 5)],
            "SourceAttenuation": ["Auto"] + [f"{i}" for i in range(0, 70, 5)],
            "IFBandwidth": [f"{int(x)}" for x in IF_BANDWIDTHS],
            "Correction": ["On", "Off"],
            "Trigger": list(TRIGGER_SOURCES),
            "TriggerDelay": 0.0,
            "FrequencyStart": 10e6,
            "FrequencyEnd": 50e6,
            "FrequencyStepPointsType": list(SWEEP_TYPES),
            "FrequencyStepPoints": 1e6,
            "Display": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections and define one returned variable per S-parameter."""
        self.gui_parameters = parameters
        self.calibration_file_name = parameters.get("Calibration", "None")

        try:
            self.terminals = [int(x) for x in parse_numbers(str(parameters.get("Terminals", "1,2")))]
        except ValueError:
            self.terminals = []
        self.s_parameters = s_parameters_of(self.terminals, str(parameters.get("Sparameters", "")))

        self.variables = ["Frequency", *self.s_parameters]
        self.units = ["Hz"] + [""] * len(self.s_parameters)
        self.plottype = [True] + [False] * len(self.s_parameters)
        self.savetype = [True] * (1 + len(self.s_parameters))

    def initialize(self) -> None:
        """Clear the status and set the binary data format of the transfer."""
        self.clear_status()
        self.set_data_format(DATA_FORMAT)
        self.set_byte_order("SWAP")

    def configure(self) -> None:
        """Convert and check the GUI values, then preset the PNA and set up measurements, sweep and calibration."""
        self.setup_complete = False
        self.convert_gui_parameters()

        # a full preset deletes the default measurement, trace and window too: the screen of the PNA is blank
        self.full_preset()
        self.delete_all_measurements()

        self.window_number = 1
        channel = 1

        # the measurements must be defined before the sweep is set up
        for s_parameter in self.s_parameters:
            self.define_measurement(channel, MEASUREMENT_PREFIX + s_parameter, s_parameter)
            self.select_measurement(channel, MEASUREMENT_PREFIX + s_parameter)

        self.configure_source(channel)

        self.set_if_bandwidth(channel, self.if_bandwidth)
        self.set_if_bandwidth_tracking(channel, if_bandwidth_tracking=False)  # on by default, off in IC-CAP

        self.set_sweep_type(channel, self.sweep_type)
        self.set_frequency_start(channel, self.frequency_start)
        self.set_frequency_stop(channel, self.frequency_end)
        self.set_sweep_points(channel, self.number_points)
        self.set_dwell_time(channel, 0.0)
        self.set_sweep_time_auto(channel, sweep_time_auto=True)
        self.set_point_trigger(channel, point_trigger=False)

        self.configure_display()
        self.configure_averaging(channel)

        self.set_trigger_source(self.trigger_source)
        if self.trigger_source == "EXT":
            self.set_trigger_delay(self.trigger_delay)
        self.set_continuous_sweep(continuous_sweep=False)
        self.set_trigger_scope("ALL")

        self.configure_calibration(channel)

        self.set_calculate_correction(channel, calculate_correction=self.correction)
        self.set_correction(channel, correction=self.correction)
        self.setup_complete = True

    def unconfigure(self) -> None:
        """Report the errors of a completed setup and return to continuous sweeps with the display on."""
        if self.setup_complete:
            self.report_errors()
        self.set_trigger_source("IMM")
        self.set_continuous_sweep(continuous_sweep=True)
        self.set_display(display=True)

    def measure(self) -> None:
        """Start one sweep per average and wait until each is done."""
        channel = 1
        for _ in range(self.number_averages):
            self.initiate_and_wait(channel)

    def request_result(self) -> None:
        """Wait until all commands are done and read the averaging status."""
        self.wait_for_operation_complete()
        self.get_operation_status()  # 1280 when averaging and the instrument are fine; not evaluated
        for register in range(1, AVERAGING_REGISTERS + 1):
            # bits 1 and up: one per trace whose averaging is done; bit 0: further registers have to be read
            if not self.get_averaging_status(register) & 1:
                break

    def read_result(self) -> None:
        """Read the frequencies and the complex data of every S-parameter."""
        channel = 1
        self.results = [self.get_frequencies()]
        self.wait_to_continue()

        for s_parameter in self.s_parameters:
            self.select_measurement(channel, MEASUREMENT_PREFIX + s_parameter)
            data = self.get_trace_data(channel)
            if len(data) % 2:
                msg = f"The PNA answered an odd number of values ({len(data)}) for {s_parameter}."
                raise ValueError(msg)
            self.results.append(data[::2] + 1j * data[1::2])

    def call(self) -> list[Any]:
        """Return the frequencies and one complex array per S-parameter."""
        return self.results

    def finish(self) -> None:
        """Select the displayed traces and autoscale the window."""
        if self.update_display:
            for i in range(len(self.s_parameters)):
                self.select_display_trace(self.window_number, i + 1)
            self.autoscale_window(self.window_number)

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

        trigger = parameters.get("Trigger", "Internal")
        if trigger not in TRIGGER_SOURCES:
            msg = f"Trigger '{trigger}' is not supported. Choose one of {list(TRIGGER_SOURCES)}."
            raise ValueError(msg)
        self.trigger_source = TRIGGER_SOURCES[trigger]

        self.convert_frequencies(parameters)

        source_power = str(parameters.get("SourcePower", "Min"))
        if source_power in SOURCE_POWER_LIMITS:
            self.source_power = SOURCE_POWER_LIMITS[source_power]
        else:
            try:
                self.source_power = float(source_power)
            except ValueError:
                msg = f"Source power must be 'Min', 'Max' or a number in dBm, not '{source_power}'."
                raise ValueError(msg) from None
        self.source_attenuation = str(parameters.get("SourceAttenuation", "Auto"))
        if self.source_attenuation != "Auto":
            try:
                float(self.source_attenuation)
            except ValueError:
                msg = f"Source attenuation must be 'Auto' or a number in dB, not '{self.source_attenuation}'."
                raise ValueError(msg) from None
        self.if_bandwidth = float(parameters.get("IFBandwidth", "1"))

        self.number_averages = int(parameters.get("Average", 1))
        if self.number_averages < 1:
            msg = f"Average must be at least 1, not {self.number_averages}."
            raise ValueError(msg)

        self.correction = parameters.get("Correction", "On") == "On"
        self.trigger_delay = float(parameters.get("TriggerDelay", 0.0))
        self.update_display = bool(parameters.get("Display", True))

    def convert_frequencies(self, parameters: dict[str, Any]) -> None:
        """Convert the sweep type, the frequency range and the number of points or the step, and check them."""
        sweep = parameters.get("FrequencyStepPointsType", "Linear (points)")
        if sweep not in SWEEP_TYPES:
            msg = f"Frequency step type '{sweep}' is not supported. Choose one of {list(SWEEP_TYPES)}."
            raise ValueError(msg)
        self.sweep_type, by_points = SWEEP_TYPES[sweep]

        start = float(parameters.get("FrequencyStart", 10e6))
        end = float(parameters.get("FrequencyEnd", 50e6))
        step_points = float(parameters.get("FrequencyStepPoints", 1e6))
        if by_points:
            self.number_points = int(step_points)
            if self.number_points < 1:
                msg = f"The number of frequency points must be at least 1, not {self.number_points}."
                raise ValueError(msg)
            if self.sweep_type == "LIN":
                self.frequency_values = np.linspace(start, end, self.number_points)
            else:
                self.frequency_values = np.logspace(np.log10(start), np.log10(end), self.number_points)
            self.frequency_start = start
            self.frequency_end = end
        else:
            if step_points <= 0:
                msg = f"The frequency step must be larger than 0 Hz, not {step_points:g} Hz."
                raise ValueError(msg)
            self.frequency_values = np.arange(start, end + step_points, step_points)
            self.number_points = len(self.frequency_values)
            self.frequency_start = float(self.frequency_values[0])
            self.frequency_end = float(self.frequency_values[-1])

    def configure_source(self, channel: int) -> None:
        """Set power, power slope and attenuation of the source at every terminal."""
        for terminal in self.terminals:
            self.set_power_coupling(channel, terminal, power_coupling=False)
            if isinstance(self.source_power, str):
                self.set_source_power_limit(channel, terminal, self.source_power)
            else:
                self.set_source_power(channel, terminal, self.source_power)
            self.set_power_slope_correction(channel, 1, power_slope_correction=True)
            self.set_power_slope(channel, 1, POWER_SLOPE)
            if self.source_attenuation == "Auto":
                self.set_attenuation_auto(channel, terminal, attenuation_auto=True)
            else:
                self.set_source_attenuation(channel, terminal, float(self.source_attenuation))

    def configure_display(self) -> None:
        """Show one trace per measurement in window 1, or switch the display off."""
        if self.update_display:
            self.set_display_visible(display_visible=True)
            self.set_display(display=True)
            self.set_annotation(annotation=True)
            self.set_window_display(self.window_number, window_display=True)
            for i, s_parameter in enumerate(self.s_parameters):
                self.feed_trace(self.window_number, i + 1, MEASUREMENT_PREFIX + s_parameter)
                self.select_display_trace(self.window_number, i + 1)
                self.set_trace_display(self.window_number, i + 1, trace_display=True)
            self.set_trace_coupling(self.window_number, "WIND")
        else:
            self.set_display(display=False)
            self.set_display_visible(display_visible=False)

    def configure_averaging(self, channel: int) -> None:
        """Switch the sweep averaging on with the number of averages, or off."""
        if self.number_averages > 1:
            self.set_averaging(channel, averaging=True)
            self.set_average_count(channel, self.number_averages)
            self.set_average_mode(channel, "SWEEP")
            self.clear_average(channel)
        else:
            self.set_average_count(channel, 1)
            self.set_averaging(channel, averaging=False)

    def configure_calibration(self, channel: int) -> None:
        """Deactivate the calibration, load a calibration file, or activate a cal set stored on the PNA."""
        cal_state = self.get_correction_indicator()
        # an empty Calibration field (no calibration found) is treated like "None"
        if self.calibration_file_name in ("None", ""):
            if cal_state[:4] != "NONE":
                self.deactivate_cal_set(channel)
            return

        if self.calibration_file_name.endswith(tuple(self.calibration_file_extensions)):
            # a file in the public CalibrationFiles folder of the computer
            calibration_file_path = Path(self.get_folder("CALIBRATIONS")) / self.calibration_file_name
            if not calibration_file_path.exists():
                msg = (
                    f"Calibration file '{self.calibration_file_name}' not found in the public folder "
                    f"'CalibrationFiles'."
                )
                raise FileNotFoundError(msg)
            # http://na.support.keysight.com/vna/help/latest/S5_Output/SaveRecall.htm
            self.load_file(str(calibration_file_path))
            return

        # a cal set stored on the PNA
        self.set_cal_set(channel, self.calibration_file_name)
        cal_set_name = self.get_cal_set(channel)
        cal_set_description = self.get_cal_set_description(channel)
        year, month, day = (int(i) for i in self.get_cal_set_date(cal_set_name).split(","))
        hour, minute, second = (int(i) for i in self.get_cal_set_time(cal_set_name).split(","))
        created = datetime.datetime(year, month, day, hour, minute, second)  # noqa: DTZ001 - the PNA's local time
        self.message_log(
            f"Activated Cal Set: {cal_set_name} with description {cal_set_description} created on {created}",
        )

    def report_errors(self) -> None:
        """Read the errors the PNA collected and write each one to the debug log."""
        for i in range(self.get_error_count()):
            debug(f"Keysight PNA error {i} reported: {self.get_error()}")

    def _read_values(self) -> np.ndarray:
        """Read one answer of numbers in the data format the driver set."""
        if DATA_FORMAT == "ASC":
            return np.array([float(x) for x in self.port.read().split(",")])
        return self._read_binary_block(BINARY_TYPES[DATA_FORMAT])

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
    def full_preset(self) -> None:
        """Preset the PNA and delete the default measurement, trace and window (SYSTem:FPReset)."""
        self.port.write("SYST:FPR")

    @command(returns=("error_count",), reads="state")
    def get_error_count(self) -> int:
        """Return the number of entries in the error queue."""
        return int(self.port.query("SYST:ERR:COUN?"))

    @command(returns=("error",), reads="state")
    def get_error(self) -> str:
        """Return the oldest entry of the error queue."""
        return self.port.query("SYST:ERR?")

    @command
    def set_data_format(self, data_format: DataFormat) -> None:
        """Set the format in which the instrument transfers data."""
        self.port.write(f":FORM:DATA {data_format}")

    @command
    def set_byte_order(self, byte_order: ByteOrder) -> None:
        """Set the byte order of binary data transfers; SWAP is needed for the binary formats."""
        self.port.write(f":FORM:BORD {byte_order}")

    @command
    def delete_all_measurements(self) -> None:
        """Delete all measurements on the PNA."""
        self.port.write("CALC:PAR:DEL:ALL")

    @command(kind="run")
    def define_measurement(self, channel: Channel, measurement: Measurement, s_parameter: str) -> None:
        """Create a measurement of an S-parameter, e.g. measurement "MeasS21" of S21."""
        self.port.write(f"CALC{channel}:PAR:DEF:EXT '{measurement}','{s_parameter}'")

    @command
    def select_measurement(self, channel: Channel, measurement: Measurement) -> None:
        """Make a measurement the selected one of its channel."""
        self.port.write(f":CALC{channel}:PAR:SEL '{measurement}', FAST")

    @command
    def set_power_coupling(self, channel: Channel, test_port: TestPort, power_coupling: bool) -> None:
        """Couple the power levels of the test ports or set them separately."""
        self.port.write(f":SOUR{channel}:POW{test_port}:COUPLE {'ON' if power_coupling else 'OFF'}")

    @command
    def set_source_power(self, channel: Channel, test_port: TestPort, source_power: DecibelMilliwatts) -> None:
        """Set the source power of a test port."""
        self.port.write(f":SOUR{channel}:POW{test_port} {source_power}")

    @command
    def set_source_power_limit(self, channel: Channel, test_port: TestPort, power_limit: PowerLimit) -> None:
        """Set the source power of a test port to the minimum (MIN) or maximum (MAX) the PNA allows."""
        self.port.write(f":SOUR{channel}:POW{test_port} {power_limit}")

    @command
    def set_power_slope_correction(self, channel: Channel, test_port: TestPort, power_slope_correction: bool) -> None:
        """Switch the power slope, an increase of the source power with the frequency, on or off."""
        self.port.write(f":SOUR{channel}:POW{test_port}:SLOPE:STATE {'ON' if power_slope_correction else 'OFF'}")

    @command
    def set_power_slope(self, channel: Channel, test_port: TestPort, power_slope: DecibelsPerGigahertz) -> None:
        """Set the power slope, the increase of the source power with the frequency."""
        self.port.write(f":SOUR{channel}:POW{test_port}:SLOPE {power_slope}")

    @command
    def set_attenuation_auto(self, channel: Channel, test_port: TestPort, attenuation_auto: bool) -> None:
        """Switch the automatic source attenuation of a test port on or off."""
        self.port.write(f":SOUR{channel}:POW{test_port}:ATT:AUTO {'ON' if attenuation_auto else 'OFF'}")

    @command
    def set_source_attenuation(self, channel: Channel, test_port: TestPort, source_attenuation: Decibels) -> None:
        """Set the source attenuation of a test port."""
        self.port.write(f":SOUR{channel}:POW{test_port}:ATT {source_attenuation}")

    @command
    def set_if_bandwidth(self, channel: Channel, if_bandwidth: IfBandwidth) -> None:
        """Set the IF bandwidth."""
        self.port.write(f":SENS{channel}:BAND {if_bandwidth}")

    @command
    def set_if_bandwidth_tracking(self, channel: Channel, if_bandwidth_tracking: IfBandwidthTracking) -> None:
        """Switch the reduction of the IF bandwidth at low frequencies on or off."""
        self.port.write(f":SENS{channel}:BAND:TRAC {'ON' if if_bandwidth_tracking else 'OFF'}")

    @command
    def set_sweep_type(self, channel: Channel, sweep_type: SweepType) -> None:
        """Set a linear (LIN) or logarithmic (LOG) frequency sweep."""
        self.port.write(f":SENS{channel}:SWE:TYPE {sweep_type}")

    @command
    def set_frequency_start(self, channel: Channel, frequency_start: Hertz) -> None:
        """Set the start frequency of the sweep."""
        self.port.write(f":SENS{channel}:FREQ:START {frequency_start}")

    @command
    def set_frequency_stop(self, channel: Channel, frequency_stop: Hertz) -> None:
        """Set the stop frequency of the sweep."""
        self.port.write(f":SENS{channel}:FREQ:STOP {frequency_stop}")

    @command
    def set_sweep_points(self, channel: Channel, sweep_points: int) -> None:
        """Set the number of points of the sweep."""
        self.port.write(f":SENS{channel}:SWE:POIN {sweep_points}")

    @command
    def set_dwell_time(self, channel: Channel, dwell_time: Seconds) -> None:
        """Set the time the source stays at each point of the sweep."""
        self.port.write(f":SENS{channel}:SWE:DWELL {dwell_time}")

    @command
    def set_sweep_time_auto(self, channel: Channel, sweep_time_auto: bool) -> None:
        """Switch the automatic sweep time on or off."""
        self.port.write(f"SENS{channel}:SWE:TIME:AUTO {'ON' if sweep_time_auto else 'OFF'}")

    @command
    def set_point_trigger(self, channel: Channel, point_trigger: bool) -> None:
        """Switch between one trigger per point (on) and one trigger per sweep (off)."""
        self.port.write(f":SENS{channel}:SWE:TRIG:POIN {'ON' if point_trigger else 'OFF'}")

    @command
    def set_display(self, display: bool) -> None:
        """Switch the update of the display on or off."""
        self.port.write(f":DISP:ENAB {'ON' if display else 'OFF'}")

    @command
    def set_display_visible(self, display_visible: bool) -> None:
        """Show or hide the PNA application."""
        self.port.write(f":DISP:VIS {'ON' if display_visible else 'OFF'}")

    @command
    def set_annotation(self, annotation: bool) -> None:
        """Show or hide the status bar at the bottom of the display."""
        self.port.write(f":DISP:ANN {'ON' if annotation else 'OFF'}")

    @command
    def set_window_display(self, window: Window, window_display: bool) -> None:
        """Show or hide a window."""
        self.port.write(f":DISP:WIND{window}:STAT {'ON' if window_display else 'OFF'}")

    @command
    def feed_trace(self, window: Window, trace: Trace, measurement: Measurement) -> None:
        """Show a measurement as a trace in a window."""
        self.port.write(f"DISP:WIND{window}:TRAC{trace}:FEED '{measurement}'")

    @command
    def select_display_trace(self, window: Window, trace: Trace) -> None:
        """Make a trace the selected one of its window."""
        self.port.write(f"DISP:WIND{window}:TRAC{trace}:SEL")

    @command
    def set_trace_display(self, window: Window, trace: Trace, trace_display: bool) -> None:
        """Show or hide a trace in a window."""
        self.port.write(f"DISP:WIND{window}:TRAC{trace}:STAT {'ON' if trace_display else 'OFF'}")

    @command
    def set_trace_coupling(self, window: Window, trace_coupling: TraceCoupling) -> None:
        """Set how the y-axis scaling of the traces is coupled: not, within the window, or across all windows."""
        self.port.write(f"DISP:WIND{window}:TRAC:Y:COUP:METH {trace_coupling}")

    @command
    def autoscale_window(self, window: Window) -> None:
        """Scale the y-axis of all traces of a window automatically to their data."""
        self.port.write(f"DISP:WIND{window}:Y:AUTO")

    @command
    def set_averaging(self, channel: Channel, averaging: bool) -> None:
        """Switch the averaging on or off."""
        self.port.write(f":SENS{channel}:AVER:STAT {'ON' if averaging else 'OFF'};*WAI")

    @command
    def set_average_count(self, channel: Channel, average_count: int) -> None:
        """Set the number of sweeps that are averaged."""
        self.port.write(f":SENS{channel}:AVER:COUN {average_count};*WAI")

    @command
    def set_average_mode(self, channel: Channel, average_mode: AverageMode) -> None:
        """Average each point (POINT) or whole sweeps (SWEEP)."""
        self.port.write(f":SENS{channel}:AVER:MODE {average_mode};*WAI")

    @command
    def clear_average(self, channel: Channel) -> None:
        """Restart the averaging."""
        self.port.write(f":SENS{channel}:AVER:CLE;*WAI")

    @command
    def set_trigger_source(self, trigger_source: TriggerSource) -> None:
        """Set the trigger source: immediate (continuous), external or manual."""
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
    def set_trigger_scope(self, trigger_scope: TriggerScope) -> None:
        """Let a trigger act on all channels (ALL) or on the current channel (CURR)."""
        self.port.write(f":TRIG:SCOP {trigger_scope}")

    @command
    def initiate_and_wait(self, channel: Channel) -> None:
        """Start a sweep of a channel and wait until it is done (*OPC?), within the timeout of the port."""
        self.port.query(f":INIT{channel}:IMM;*OPC?")

    @command
    def wait_for_operation_complete(self) -> None:
        """Wait until the instrument has executed all pending commands (*OPC?), within the timeout of the port."""
        self.port.query("*OPC?")

    @command
    def wait_to_continue(self) -> None:
        """Let the instrument finish all pending commands before it executes the next one (*WAI)."""
        self.port.write("*WAI")

    @command(returns=("operation_status",), reads="state")
    def get_operation_status(self) -> int:
        """Return the operation status condition register."""
        return int(self.port.query("STAT:OPER:COND?"))

    @command(returns=("averaging_status",), reads="state")
    def get_averaging_status(self, register: AveragingRegister) -> int:
        """Return an averaging status register: one bit per trace whose averaging is done, bit 0 for the next one."""
        return int(self.port.query(f"STAT:OPER:AVER{register}:COND?"))

    @command(returns=("frequency",), reads="setpoint")
    def get_frequencies(self) -> Frequencies:
        """Return the frequencies of the sweep points of the selected measurement."""
        self.port.write("CALC:X?")
        return self._read_values()

    @command(returns=("trace_data",), reads="last")
    def get_trace_data(self, channel: Channel) -> TraceValues:
        """Return the complex data of the selected measurement as pairs of real and imaginary part."""
        self.port.write(f"CALC{channel}:DATA? SDATA;*WAI")
        return self._read_values()

    @command(returns=("correction_indicator",), reads="state")
    def get_correction_indicator(self) -> str:
        """Return the correction state of the selected measurement, e.g. NONE."""
        return self.port.query("CALC:CORR:IND?")

    @command
    def deactivate_cal_set(self, channel: Channel) -> None:
        """Deactivate the cal set of a channel."""
        self.port.write(f":SENS{channel}:CORR:CSET:DEAC")

    @command(kind="run")
    def load_file(self, file_path: str) -> None:
        """Load an instrument state or calibration file (MMEMory:LOAD)."""
        self.port.write(f":MMEM:LOAD '{file_path}'")

    @command
    def set_cal_set(self, channel: Channel, cal_set: str) -> None:
        """Activate a cal set stored on the PNA, keeping the stimulus settings of the channel."""
        self.port.write(f":SENS{channel}:CORR:CSET:ACT '{cal_set}', OFF")

    @command(returns=("cal_set",), reads="setpoint")
    def get_cal_set(self, channel: Channel) -> str:
        """Return the name of the active cal set of a channel."""
        return self.port.query(f":SENS{channel}:CORR:CSET:ACT? NAME")

    @command(returns=("cal_set_description",), reads="state")
    def get_cal_set_description(self, channel: Channel) -> str:
        """Return the description of the active cal set of a channel."""
        return self.port.query(f":SENS{channel}:CORR:CSET:DESC?")

    @command(returns=("cal_set_date",), reads="state")
    def get_cal_set_date(self, cal_set: str) -> str:
        """Return the date a cal set was created, as year,month,day."""
        return self.port.query(f":CSET:DATE? {cal_set}")

    @command(returns=("cal_set_time",), reads="state")
    def get_cal_set_time(self, cal_set: str) -> str:
        """Return the time of the day a cal set was created, as hour,minute,second."""
        return self.port.query(f":CSET:TIME? {cal_set}")

    @command(returns=("cal_sets",), reads="state")
    def get_cal_set_catalog(self) -> list[str]:
        """Return the names of the cal sets stored on the PNA."""
        return self.port.query(":CSET:CAT?").strip().strip('"').split(",")

    @command
    def set_correction(self, channel: Channel, correction: bool) -> None:
        """Switch the error correction of a channel on or off."""
        self.port.write(f":SENS{channel}:CORR {'ON' if correction else 'OFF'}")

    @command
    def set_calculate_correction(self, channel: Channel, calculate_correction: bool) -> None:
        """Switch the error correction of the selected measurement on or off."""
        self.port.write(f":CALC{channel}:CORR {'ON' if calculate_correction else 'OFF'}")
