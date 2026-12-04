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

# SweepMe! driver
# * Module: NetworkAnalyzer
# * Instrument: Rohde & Schwarz ZNLE/ZNL

"""SweepMe! NetworkAnalyzer driver for the Rohde & Schwarz ZNL and ZNLE vector network analyzers (VNA mode).

VNA nomenclature:
    Trace: a data container, filled with the measured S-parameter versus frequency (data trace), a stored copy of it
        (memory trace) or a math operation on a data trace (math trace).
    Channel: a measurement recipe containing one or more traces.
    Window: a portion of the screen that displays a diagram.
    Diagram: traces and their display format from one or more channels.
    Terminal or port: a hardware measurement and power port (2).
    Marker: a label for a point in a diagram.
"""

from __future__ import annotations

import datetime
import re
from pathlib import PureWindowsPath
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Elements, Label, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

ZNL_DEFAULT_CAL_DIR = r"C:\Users\Public\Documents\Rohde-Schwarz\ZNL\Calibration\Data"
DATA_FMT = "REAL,32"  # valid: "ASCII", "REAL,64", "REAL,32"

CHANNEL = 1
"""The instrument channel the driver measures in."""

WINDOW = 1
"""The diagram window the driver displays its traces in."""

Channel = Annotated[int, Selector()]
Window = Annotated[int, Selector()]
Hertz = Annotated[float, Unit("Hz")]
IfBandwidth = Annotated[float, Unit("Hz"), Label("IF bandwidth")]
Seconds = Annotated[float, Unit("s")]
PowerLevel = Annotated[float | Literal["Min", "Max"], Unit("dBm")]
Frequencies = Annotated[np.ndarray, Elements(Hertz)]
TraceData = Annotated[np.ndarray, Elements(float)]
DataFormat = Literal["ASCII", "REAL,64", "REAL,32"]
SweepType = Literal["LIN", "LOG", "CW", "POIN", "SEGM"]
IfSelectivity = Literal["NORMal", "MEDium", "HIGH"]
TriggerSource = Literal["IMMediate", "IMM", "EXTernal", "EXT", "External", "MANual", "MAN", "MULTiple", "MULT"]
SweepDuration = Literal["Auto"]

# Intermediate frequency filter bandwidths in Hz; the GUI shows them as whole numbers
IF_BANDWIDTHS: list[float] = [
    1, 1.5, 2, 3, 5, 7, 10, 15, 20, 30, 50, 70, 100, 150, 200, 300, 500, 700, 1e3, 1.5e3,
    2e3, 3e3, 5e3, 7e3, 10e3, 15e3, 20e3, 30e3, 50e3, 70e3, 100e3, 150e3, 200e3, 300e3,
    500e3,
]  # fmt: skip

SOURCE_POWERS: list[str] = ["Min", "Max"] + [f"{i}" for i in range(-95, 30, 5)]
SOURCE_ATTENUATIONS: list[str] = ["Auto"] + [f"{i}" for i in range(0, 70, 5)]

# GUI label -> correction on
CORRECTIONS: dict[str, bool] = {"On": True, "Off": False}

# GUI label -> instrument trigger source
TRIGGER_SOURCES: dict[str, TriggerSource] = {"Internal": "IMM", "External": "External"}

# GUI label -> (instrument sweep type, whether FrequencyStepPoints is a number of points or a step in Hz)
FREQUENCY_STEP_TYPES: dict[str, tuple[SweepType, str]] = {
    "Linear (points)": ("LIN", "points"),
    "Linear (steps in Hz)": ("LIN", "steps"),
    "Logarithmic (points)": ("LOG", "points"),  # offered by earlier versions, kept for saved sequences
}
FREQUENCY_STEP_TYPES_OFFERED: list[str] = ["Linear (points)", "Linear (steps in Hz)"]

S_PARAMETER_NAME_LENGTH = 3
"""Length of an S-parameter name such as 'S21'."""

SEPARATORS = " |,|:|;"
"""Separators of the terminal numbers and S-parameter names in the GUI fields."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def split_entries(text: str) -> list[str]:
    """Split a GUI field into its entries at spaces, commas, colons and semicolons, without empty entries."""
    return [entry for entry in re.split(SEPARATORS, str(text)) if entry]


class Device(EmptyDevice):
    """SweepMe! driver for the R&S ZNL network analyzer (VNA mode only)."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "ZNL"  # short name will be shown in the sequencer
        self.port_manager = True
        # timeout only for write&read, SRQ&STB have own timeout
        self.timeout = 5
        self.port_properties = {
            # only for write&read messages, SRQ&STB commands have own timeout
            "timeout": self.timeout,
        }
        self.port_types = ["GPIB", "TCPIP"]

        self.data_format_type: DataFormat = DATA_FMT
        self.variables = ["Frequency"]
        self.units = ["Hz"]
        self.plottype = [True]
        self.savetype = [True]
        self.results: list[np.ndarray] = []

        self.calibration_file_extensions = [".cal"]

        # GUI parameters, converted and checked in configure()
        self.gui_parameters: dict[str, Any] = {}
        self.terminals: list[int] = []
        self.s_parameter_names: list[str] = []
        self.frequency_start: float = 10e6
        self.frequency_end: float = 50e6
        self.sweep_type: SweepType = "LIN"
        self.n_points: int = 0
        self.frequency_values: np.ndarray = np.array([])
        self.source_power: str = "Min"
        self.if_bandwidth: float = 1.0
        self.calibration_file_name: str = ""
        self.number_averages: int = 1
        self.correction: bool = True
        self.trigger_source: TriggerSource = "IMM"
        self.trigger_delay: float = 0.0
        self.update_display: bool = True

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return a dictionary with keys and values to generate GUI elements in the SweepMe! GUI."""
        return {
            "Terminals": "1,2",
            "Sparameters": "",
            "Average": 1,
            "SourcePower": SOURCE_POWERS,
            "SourceAttenuation": SOURCE_ATTENUATIONS,
            "IFBandwidth": [f"{int(x)!s}" for x in IF_BANDWIDTHS],
            "Correction": list(CORRECTIONS),
            "Trigger": list(TRIGGER_SOURCES),
            "TriggerDelay": 0.0,
            # All frequencies in Hz
            "FrequencyStart": 10e6,
            "FrequencyEnd": 50e6,
            "FrequencyStepPointsType": FREQUENCY_STEP_TYPES_OFFERED,
            "FrequencyStepPoints": 1e6,
            "Display": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables from the terminals or S-parameters."""
        self.gui_parameters = parameters

        # parse user inputs for terminals (measurement ports)
        try:
            self.terminals = [int(terminal) for terminal in split_entries(parameters.get("Terminals", "1,2"))]
        except ValueError:
            self.terminals = []

        # S-parameter names if specified directly by the user, e.g. "S11, S31"
        s_parameter_names = split_entries(parameters.get("Sparameters", ""))
        is_s_parameter = [
            x.startswith("S") and len(x) == S_PARAMETER_NAME_LENGTH and x[1:].isdigit() for x in s_parameter_names
        ]
        if len(is_s_parameter) > 0 and all(is_s_parameter):
            # all S-parameter names are correct: use those
            self.s_parameter_names = s_parameter_names
        elif not any(is_s_parameter):
            # no S-parameters given: construct all S-parameters from the terminals
            self.s_parameter_names = [f"S{i}{j}" for i in self.terminals for j in self.terminals]
        else:
            # some names are wrong: configure() raises, no error here to avoid spamming the debug log
            self.s_parameter_names = []

        self.variables = ["Frequency", *self.s_parameter_names]
        self.units = ["Hz"] + [""] * len(self.s_parameter_names)
        self.plottype = [True] + [False] * len(self.s_parameter_names)
        self.savetype = [True] * len(self.variables)

    def initialize(self) -> None:
        """Reset the instrument, delete all traces and set the data transfer format."""
        debug(f"Connected to ZNL: {self.get_identification()}")
        # Clear the event status registers and empty the error queue
        self.clear_status()
        self.reset()

        # Deletes all measurements on the instrument, probably excluding the calibration in the dynamic memory
        self.delete_all_traces()
        self.set_trigger_continuous(False)

        self.clear_all_errors()
        self.clear_remote_errors()

        self.set_data_transfer_format(self.data_format_type)

    def configure(self) -> None:  # noqa: C901, PLR0912, PLR0915 - converts and checks every GUI value
        """Convert and check the GUI values, then configure the traces, the sweep and the calibration."""
        parameters = self.gui_parameters

        # check whether S-parameters are correctly defined
        if len(self.s_parameter_names) == 0:
            msg = (
                "Unable to parse S-parameters. Please define S-parameters in the field 'S-parameters', e.g. "
                "'S11, S21', or check that the terminals are correctly defined, e.g. '1, 2'."
            )
            raise ValueError(msg)

        # check whether terminals are defined
        if len(self.terminals) == 0:
            msg = (
                "Unable to parse terminal numbers. Please define the terminals to be used in the field 'Terminals', "
                "e.g. '1, 2'."
            )
            raise ValueError(msg)

        frequency_start = self.to_float(parameters.get("FrequencyStart", 10e6), "Start frequency in Hz")
        frequency_end = self.to_float(parameters.get("FrequencyEnd", 50e6), "End frequency in Hz")
        frequency_step_points = self.to_float(parameters.get("FrequencyStepPoints", 1e6), "Frequency step or points")
        if frequency_step_points <= 0:
            msg = f"The frequency step or number of points must be positive, not {frequency_step_points}."
            raise ValueError(msg)
        self.sweep_type, step_type = lookup(
            FREQUENCY_STEP_TYPES,
            "FrequencyStepPointsType",
            parameters.get("FrequencyStepPointsType", "Linear (points)"),
        )

        self.source_power = str(parameters.get("SourcePower", "Min"))
        if self.source_power not in ("Min", "Max"):
            self.to_float(self.source_power, "Source power in dBm")
        self.if_bandwidth = self.to_float(parameters.get("IFBandwidth", "1"), "IF bandwidth in Hz")

        try:
            self.number_averages = int(parameters.get("Average", 1))
        except (TypeError, ValueError) as e:
            msg = f"Average must be a whole number, not '{parameters.get('Average')}'."
            raise ValueError(msg) from e
        if self.number_averages < 1:
            msg = f"Average must be at least 1, not {self.number_averages}."
            raise ValueError(msg)

        self.correction = lookup(CORRECTIONS, "Correction", parameters.get("Correction", "On"))
        self.calibration_file_name = parameters.get("Calibration", "")
        if self.correction and not self.calibration_file_name:
            msg = "Correction 'On' requested but no calibration file specified."
            raise ValueError(msg)

        self.trigger_source = lookup(TRIGGER_SOURCES, "Trigger", parameters.get("Trigger", "Internal"))
        self.trigger_delay = self.to_float(parameters.get("TriggerDelay", 0.0), "Trigger delay in s")
        self.update_display = bool(parameters.get("Display", True))

        # Define measurements before the sweep creation
        for s_parameter in self.s_parameter_names:
            # trace name "Auto" becomes f"TrC{channel}_{s_parameter}"
            self.make_param_trace(s_parameter, "Auto", CHANNEL)

        # instrument settings
        self.set_power_level(self.source_power, CHANNEL)  # on all terminals
        self.set_IF_bandwidth(self.if_bandwidth, CHANNEL)

        # configure the sweep from the GUI values (points or steps)
        self.frequency_start = frequency_start
        self.frequency_end = frequency_end
        if step_type == "points":
            self.n_points = int(frequency_step_points)
            if self.sweep_type == "LIN":
                self.frequency_values = np.linspace(frequency_start, frequency_end, self.n_points)
            else:
                self.frequency_values = np.logspace(
                    np.log10(frequency_start),
                    np.log10(frequency_end),
                    self.n_points,
                )
        else:
            self.frequency_values = np.arange(
                frequency_start,
                frequency_end + frequency_step_points,
                frequency_step_points,
            )
            self.n_points = len(self.frequency_values)
            self.frequency_start = self.frequency_values[0]
            self.frequency_end = self.frequency_values[-1]

        # apply sweep and sweep dwell times
        self.set_sweep_type(self.sweep_type, CHANNEL)
        self.set_sweep_frequency_limits(self.frequency_start, self.frequency_end, CHANNEL)
        self.set_sweep_num_points(self.n_points, CHANNEL)

        self.set_sweep_dwell_time(CHANNEL, 0)
        self.set_sweep_duration("Auto", CHANNEL)

        self.set_display_update(self.update_display)
        if self.update_display:
            self.set_display_window_enabled(True, WINDOW)
            trace_names = [f"TrC{CHANNEL}_{s_parameter}" for s_parameter in self.s_parameter_names]
            self.display_traces(True, trace_names, WINDOW, CHANNEL)

        self.set_averaging(self.number_averages, CHANNEL)
        self.clear_averages(CHANNEL)

        self.set_trigger_source(self.trigger_source, CHANNEL)
        self.set_trigger_delay(self.trigger_delay, CHANNEL)
        self.set_continuous_meas(CHANNEL, False)  # endless loop off

        calibration_state = self.get_calibration_state(CHANNEL)
        debug(f"ZNL calibration state: {calibration_state}")
        self.set_calibration_state(CHANNEL, self.correction)

        # load the calibration file the user selected
        if self.correction:
            self.apply_calibration(CHANNEL, self.calibration_file_name)

    def unconfigure(self) -> None:
        """Switch the instrument back to continuous measurements with internal trigger and display updates."""
        self.check_errors()

        self.set_trigger_source("IMMediate", CHANNEL)
        self.set_trigger_continuous(True)
        self.set_display_update(True)

    def poweron(self) -> None:
        """Switch the source power output on."""
        self.set_output_enabled(True)

    def poweroff(self) -> None:
        """Switch the source power output off."""
        self.set_output_enabled(False)

    def measure(self) -> None:
        """Start a sweep and wait until it is complete."""
        # the timeout must cover long sweeps and all averages
        sweep_duration = self.get_sweep_duration(CHANNEL)
        self.port.port.timeout = max(200.0, sweep_duration * float(self.number_averages) * 1.6 * 1000.0)  # ms

        self.start_sweep(CHANNEL)
        self.check_operation_complete()

        self.port.port.timeout = self.timeout * 1000  # ms

    def request_result(self) -> None:
        """Wait until all pending operations are complete."""
        self.check_operation_complete()

    def read_result(self) -> None:
        """Read the applied frequencies and the data of each S-parameter trace."""
        self.results = [self.combine_complex(self.get_applied_frequency_data(CHANNEL))]
        for s_parameter in self.s_parameter_names:
            trace_name = f"TrC{CHANNEL}_{s_parameter}"
            self.results.append(self.combine_complex(self.get_trace_data(CHANNEL, trace_name, "SDAT")))

    def call(self) -> list[np.ndarray]:
        """Return the frequencies and the complex data of each S-parameter."""
        return self.results

    def finish(self) -> None:
        """Update the display once after the measurement point if the display is not updated continuously."""
        if not self.update_display:
            self.update_display_once()

    # check_driver: ignore DC004 - a hook of the NetworkAnalyzer module, called by its 'Find Calibrations' button
    def find_calibrations(self, cal_dir: str = ZNL_DEFAULT_CAL_DIR) -> list[str]:
        """Return the calibrations available on the ZNL in the given directory of the instrument."""
        try:
            search_pattern = str(PureWindowsPath(cal_dir) / "*.cal")
            return self.list_available_calibrations(search_pattern)
        except AttributeError:
            # the port is not open yet
            debug("ZNL not yet connected - please choose a port.")
            return []

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def clear_averages(self, channel: Channel) -> None:
        """Restart the sweep averaging of the channel."""
        self.port.write(f":SENS{channel}:AVER:CLE;*WAI")

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command(kind="run")
    def apply_calibration(self, channel: Channel, calibration_file: str = "") -> None:
        """Apply a calibration: the acquired calibration data, or the given calibration file of the instrument.

        Without a file, the system error correction data is calculated from the acquired calibration measurements,
        stored and applied to the channel. The file name "None" applies nothing.
        """
        if not calibration_file:
            # use the calibration in the active memory
            self.port.write(f":SENSe{channel}:CORRection:COLLect:SAVE:SELected")
        elif calibration_file != "None":
            self.port.write(f":MMEM:LOAD:CORR {channel}, '{calibration_file}'")

    @command(returns=("calibrations",), reads="state")
    def list_available_calibrations(self, search_pattern: str = r"*.cal") -> list[str]:
        """Return the calibration files on the instrument that match the search pattern."""
        return self.port.query(f"MMEM:CAT? {search_pattern}").split(",")

    @command
    def delete_all_traces(self) -> None:
        """Delete the traces of all channels."""
        self.port.write("CALC:PAR:DEL:ALL")

    @command(kind="run")
    def del_specific_trace(self, channel: Channel, trace_name: str) -> None:
        """Delete the trace with the given name."""
        self.port.write(f"CALC{channel}:PAR:DEL {trace_name}")

    @command(kind="run")
    def load_calibration_from_file(self, calibration_file: str, channel: Channel) -> None:
        r"""Load a calibration file from the default calibration directory of the instrument.

        The analyzer always uses the default calibration pool directory
        C:\Users\Public\Documents\Rohde-Schwarz\ZNL\Calibration\Data. The file name "None" loads nothing.
        """
        if calibration_file != "None":
            self.port.write(f"MMEM:LOAD:CORR {channel}, {calibration_file}")

    @command(kind="run")
    def save_calibration(self, channel: Channel, calibration_file: str = "") -> None:
        r"""Save the calibration of the channel as .cal file in the calibration directory of the instrument.

        The directory is C:\Users\Public\Documents\Rohde-Schwarz\ZNL\Calibration\Data. Without a file name, the file
        is named after the date and time.
        """
        if not calibration_file:
            calibration_file = datetime.datetime.now().astimezone().strftime("%Y-%m-%d_%H-%M") + "sweepMe_ZNL"

        self.port.write(f"MMEMory:STORe:CORRection {channel},{calibration_file}")

    @command(kind="run")
    def make_param_trace(self, s_parameter: str, trace_name: str, channel: Channel) -> None:
        """Create a trace of the channel for an S-parameter, e.g. 'S21'; trace name 'Auto' names it TrC<ch>_<Sij>.

        CALCulate<Ch>:PARameter:SDEFine <TraceName>, <Result> creates a trace and assigns it a channel, a name and a
        measurement parameter. The trace is not displayed.
        """
        if trace_name == "Auto":
            trace_name = f"TrC{channel}_{s_parameter}"

        self.port.write(f"Calc{channel}:PAR:SDEF '{trace_name}', '{s_parameter}'")

    @command
    def set_active_trace(self, active_trace: str, channel: Channel) -> None:
        """Select the active trace of the channel by its name (CALCulate<Ch>:PARameter:SELect)."""
        self.port.write(f"Calc{channel}:PAR:SEL '{active_trace}'")

    @command(returns=("calibration_state",), reads="state")
    def get_calibration_state(self, channel: Channel) -> str:
        """Return the state of the system error correction of the channel."""
        return self.port.query(f"SENSe{channel}:CORRection:SSTate?")

    @command
    def set_calibration_state(self, channel: Channel, correction: bool) -> None:
        """Switch the system error correction of the channel on or off."""
        onoff = "ON" if correction else "OFF"
        self.port.write(f"SENSe{channel}:CORR {onoff}")

    @command
    def set_continuous_meas(self, channel: Channel, continuous_measurement: bool) -> None:
        """Switch the continuous measurement of the channel on or off."""
        onoff = "ON" if continuous_measurement else "OFF"
        self.port.write(f":INIT{channel}:CONT {onoff}")

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST)."""
        self.port.write("*RST")

    @command
    def clear_status(self) -> None:
        """Clear the event status registers and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command
    def clear_all_errors(self) -> None:
        """Clear all errors of the error log."""
        self.port.write("SYSTem:ERRor:CLEar:ALL")

    @command
    def clear_remote_errors(self) -> None:
        """Clear the errors of the remote error log."""
        self.port.write("SYSTem:ERRor:CLEar:REMote")

    @command
    def set_data_transfer_format(self, data_format: DataFormat) -> None:
        """Select the format of numeric data transferred to and from the analyzer."""
        self.port.write(f":FORM:DATA {data_format}")

    @command(returns=("data_format",), reads="setpoint")
    def get_data_transfer_format(self) -> str:
        """Return the format of numeric data transferred to and from the analyzer."""
        return self.port.query(":FORMat:DATA?")

    @command
    def set_default_data_directory(self, data_directory: str) -> None:
        """Set the default directory for data files of the instrument."""
        self.port.write(f"MMEMory:CDIRectory DEFault {data_directory}")

    @command(composite=True)
    def display_traces(self, traces_displayed: bool, trace_names: list[str], window: Window, channel: Channel) -> None:
        """Show or hide the traces with the given names in the diagram window."""
        onoff = "ON" if traces_displayed else "OFF"
        for name in trace_names:
            self.set_active_trace(name, channel)
            # switching the window on, feeding the trace and showing it are sent per trace, as in the tested driver
            self.port.write(f":DISP:WIND{window}:STAT ON")
            self.port.write(f"DISP:WIND{window}:TRACe:EFEED '{name}'")
            self.port.write(f"DISP:WIND{window}:TRACe:SHOW '{name}', {onoff}")

    @command
    def display_all_data_traces(self, window: Window) -> None:
        """Show all data traces in the diagram window."""
        self.port.write(f"DISP:WIND{window}:TRACe DALL")

    @command(returns=("displayed_traces",), reads="state")
    def get_displayed_traces(self, window: Window) -> str:
        """Return the traces displayed in the window, unparsed, as 'Tr_name, Tr_number, ...'."""
        return self.port.query(f"DISP:WIND{window}:TRAC:CAT?")

    @command
    def set_display_update(self, display_update: bool) -> None:
        """Switch the display update during remote control on or off."""
        self.port.write(f":SYSTEM:DISPLAY:UPDATE {int(display_update)}")

    @command
    def set_display_window_enabled(self, window_enabled: bool, window: Window) -> None:
        """Switch the diagram window on or off and name it 'SweepMe!'."""
        onoff = "ON" if window_enabled else "OFF"
        self.port.write(f":DISP:WIND{window}:STAT {onoff}")
        self.port.write(f":DISP:WIND{window}:NAME 'SweepMe!'")

    @command
    def set_IF_bandwidth(self, if_bandwidth: IfBandwidth, channel: Channel) -> None:  # noqa: N802
        """Set the bandwidth of the intermediate frequency filter."""
        self.port.write(f"SENS{channel}:BWID {if_bandwidth:g}")

    @command
    def set_IF_selectivity(self, if_selectivity: IfSelectivity, channel: Channel) -> None:  # noqa: N802
        """Set the selectivity of the intermediate frequency filter."""
        self.port.write(f"SENS{channel}:BWID:SEL {if_selectivity}")

    @command
    def set_output_enabled(self, output_enabled: bool) -> None:
        """Switch the source power output on or off and wait until the instrument is done."""
        onoff = "ON" if output_enabled else "OFF"
        self.port.write(f"OUTP {onoff}")
        self.port.query("*OPC?")

    @command(composite=True)
    def set_output_off(self) -> None:
        """Switch the source power output off."""
        self.set_output_enabled(False)

    @command(composite=True)
    def set_output_on(self) -> None:
        """Switch the source power output on."""
        self.set_output_enabled(True)

    @command
    def set_power_level(self, power_level: PowerLevel, channel: Channel) -> None:
        """Set the source power level of the channel in dBm, or 'Min' or 'Max', on all terminals."""
        self.port.write(f"SOUR{channel}:POW {power_level}")

    @command(returns=("frequency",), reads="last")
    def get_applied_frequency_data(self, channel: Channel) -> Frequencies:
        """Return the frequencies applied during the last sweep (as opposed to the requested frequencies)."""
        self.port.write(f"CALC{channel}:DATA:STIM?")
        raw = self.port.read() if self.data_format_type == "ASCII" else self.port.read_raw()
        return self.decode_data(raw)

    @command
    def set_averaging(self, averages: Annotated[int, Range(1, None)], channel: Channel) -> None:
        """Set the number of sweeps that are averaged; 1 switches the averaging off."""
        onoff = "OFF" if averages == 1 else "ON"
        self.port.write(f":SENS{channel}:AVER:COUN {averages}; :AVER {onoff}; *WAI")
        self.port.write(f"SENS{channel}:SWE:COUN {averages}")

    @command(composite=True)
    def set_sweep_frequency_limits(self, frequency_start: Hertz, frequency_end: Hertz, channel: Channel) -> None:
        """Set the start and end frequency of the sweep. Sweeps with several segments are not supported."""
        self.set_sweep_frequency_start(frequency_start, channel)
        self.set_sweep_frequency_end(frequency_end, channel)

    @command(returns=("frequency_limits",), reads="setpoint")
    def get_sweep_frequency_limits(self, channel: Channel) -> str:
        """Return the start and end frequency of the sweep, unparsed."""
        return self.port.query(f"SENS{channel}:FREQ:STAR?; STOP?")

    @command
    def set_sweep_frequency_start(self, frequency_start: Hertz, channel: Channel) -> None:
        """Set the start frequency of the sweep."""
        self.port.write(f"SENS{channel}:FREQ:START {frequency_start}")

    @command
    def set_sweep_frequency_end(self, frequency_end: Hertz, channel: Channel) -> None:
        """Set the end frequency of the sweep."""
        self.port.write(f"SENS{channel}:FREQ:STOP {frequency_end}")

    @command
    def set_sweep_num_points(self, sweep_points: Annotated[int, Range(1, None)], channel: Channel) -> None:
        """Set the number of points of the sweep."""
        self.port.write(f":SENS{channel}:SWE:POIN {sweep_points}")

    @command
    def set_sweep_duration(self, sweep_duration: SweepDuration, channel: Channel) -> None:  # noqa: ARG002
        """Set the sweep duration; only 'Auto' (the shortest possible duration) is supported."""
        self.port.write(f":SENS{channel}:SWE:TIME:AUTO ON")

    @command
    def set_sweep_dwell_time(self, channel: Channel, dwell_time: Annotated[Seconds, Range(0, None)]) -> None:
        """Set the delay before each partial measurement of a sweep point.

        If the S-parameters require two port configurations and the measurement mode is 'chopped', this delay is
        applied twice per frequency, else once.
        """
        self.port.write(f":SENS{channel}:SWE:DWELL {dwell_time:g}")

    @command
    def set_sweep_type(self, sweep_type: SweepType, channel: Channel) -> None:
        """Set the sweep type: LINear, LOGarithmic, CW, POINt or SEGMent."""
        self.port.write(f":SENS{channel}:SWE:TYPE {sweep_type}")

    @command(returns=("sweep_duration",), reads="setpoint")
    def get_sweep_duration(self, channel: Channel) -> Seconds:
        """Return the duration of one sweep."""
        return float(self.port.query(f"SENSE{channel}:SWE:TIME?"))

    @command(returns=("error",), reads="state")
    def get_error(self) -> str:
        """Return the oldest error of the error queue."""
        return self.port.query("SYST:ERR?")

    @command(returns=("errors",), reads="state")
    def get_error_list(self) -> list[str]:
        """Return all errors of the remote error queue as list, or ['No errors']."""
        errors_str = self.port.query("SYST:ERR:LIST? REMote")
        errors_str = errors_str.replace("'", "").replace('"', "")

        errors = [tuple(err.split("|")[0:3]) for err in errors_str.split(",")]  # (code, message, command)
        error_messages = [f"{err[1]} on command {err[2]}" for err in errors if int(err[0]) != 0]
        if not error_messages:
            return ["No errors"]
        return error_messages

    @command(returns=("operation_complete",), reads="state")
    def check_operation_complete(self) -> str:
        """Wait until the instrument has completed all pending commands and return '1' (*OPC?)."""
        return self.port.query("*OPC?")

    @command(returns=("trace_data",), reads="last")
    def get_trace_data(self, channel: Channel, trace_name: str, trace_format: str = "SDAT") -> TraceData:
        """Return the data of a trace of the last sweep; complex values as alternating real and imaginary parts.

        The trace format specifies the processing: SDAT unprocessed, MDAT SDAT with the mathematics of the CALCulate
        commands, UCData uncalibrated, FDATa formatted for the display (|Z|, Re(Z), etc.).
        """
        self.port.write(f":CALCULATE{channel}:DATA:TRAC? '{trace_name}', {trace_format}")
        raw = self.port.read() if self.data_format_type == "ASCII" else self.port.read_raw()
        self.port.query("*OPC?")
        return self.decode_data(raw)

    @command(returns=("trace_number",), reads="state")
    def get_trace_number(self, trace_name: str) -> str:
        """Return the number of the trace with the given name."""
        return self.port.query(f"CONFigure:TRACe:NAME:ID? {trace_name}")

    @command
    def set_trigger_delay(self, trigger_delay: Seconds, channel: Channel) -> None:
        """Set the delay between the trigger event and the start of the sweep."""
        self.port.write(f"TRIG{channel}:HOLD {trigger_delay}")

    @command(warnings="Also sends *TRG, which triggers a measurement.")
    def set_trigger_source(self, trigger_source: TriggerSource, channel: Channel) -> None:
        """Set the trigger source: IMMediate (internal), EXTernal, MANual or MULTiple."""
        self.port.write(f"TRIG{channel}:SOURCE {trigger_source}")
        self.port.write("*TRG;*OPC")

    @command(returns=("trigger_source",), reads="setpoint")
    def get_trigger_source(self, channel: Channel) -> str:
        """Return the trigger source of the channel."""
        return self.port.query(f"Trig{channel}:Sour?")

    @command
    def set_trigger_continuous(self, trigger_continuous: bool) -> None:
        """Switch the continuous measurement of all channels on or off."""
        onoff = "ON" if trigger_continuous else "0"
        self.port.write(f"INIT:CONT {onoff}")

    @command
    def start_sweep(self, channel: Channel) -> None:
        """Start a single sweep of the channel."""
        self.port.write(f":INIT{channel}:IMM")

    @command
    def update_display_once(self) -> None:
        """Update the display once while the display update is off."""
        self.port.write("SYSTem:DISPlay:UPDate ONCE")

    @command
    def set_vna_mode(self) -> None:
        """Switch to the network analyzer mode, needed if the spectrum analyzer option B1 is installed."""
        self.port.write("INST:SEL VNA")

    @command(returns=("working_directory",), reads="setpoint")
    def get_znl_working_dir(self) -> str:
        """Return the current working directory of the instrument."""
        return self.port.query("MMEMory:CDIRectory?")

    @command
    def set_znl_working_dir(self, working_directory: str = "") -> None:
        r"""Set the current working directory of the instrument, default C:\Users\Public\Documents\Rohde-Schwarz\Vna."""
        default_dir = r"C:\Users\Public\Documents\Rohde-Schwarz\Vna"
        if not working_directory:
            working_directory = default_dir
        self.port.write(f"MMEMory:CDIRectory {working_directory}")

    # --- Helpers ---

    def check_error(self) -> str | None:
        """Check for a single error; return it, or None if there is none."""
        error = self.get_error()
        errorcode = int(error.split(",")[0])
        if errorcode == 0:
            return None
        debug(f"ZNL error: {error}")
        return error

    def check_errors(self) -> list[str]:
        """Check for errors in the error queue and write them to the debug log."""
        errors = self.get_error_list()
        if errors:
            debug(f"ZNL errors: {'; '.join(errors)}")
        return errors

    def decode_data(self, raw: bytes | str) -> np.ndarray:
        """Decode the data the instrument sent in the data transfer format: ASCII or a binary block."""
        if self.data_format_type == "ASCII":
            # ASCII data is a flat string 'R1, Z1, R2, Z2, ...'
            return np.fromstring(raw, sep=",", dtype="d")
        dtype = "f8" if self.data_format_type == "REAL,64" else "f4"
        return self.decode_binary_block(bytes(raw), dtype)

    @staticmethod
    def decode_binary_block(data_in: bytes, dtype: str) -> np.ndarray:
        """Convert an IEEE 488.2 binary block '#<digits><length><data>' to numbers."""
        # The header is at the beginning of the data and starts with a '#'
        header = data_in[0:12]
        startpos = header.find(b"#")
        if startpos < 0:
            msg = "No start of a binary block found in the data of the instrument."
            raise ValueError(msg)

        # the number after '#' is the number of digits of the block length
        digits_block_length = int(header[startpos + 1 : startpos + 2])
        block_length = int(header[startpos + 2 : startpos + 2 + digits_block_length])
        offset = startpos + 2 + digits_block_length
        return np.frombuffer(data_in[offset : offset + block_length], dtype=np.dtype(dtype))

    def combine_complex(self, data: np.ndarray) -> np.ndarray:
        """Combine alternating real and imaginary parts to complex values; real data of the sweep length stays."""
        if len(data) == 2 * len(self.frequency_values):
            return data[::2] + 1.0j * data[1::2]
        if len(data) == len(self.frequency_values):
            return data
        msg = (
            f"The ZNL sent {len(data)} values, which does not fit the {len(self.frequency_values)} frequencies of "
            f"the sweep."
        )
        raise ValueError(msg)

    @staticmethod
    def to_float(value: Any, name: str) -> float:  # noqa: ANN401 - a GUI value of any type
        """Convert a GUI value to float, or raise a ValueError naming the field."""
        try:
            return float(value)
        except (TypeError, ValueError) as e:
            msg = f"{name} must be a number, not '{value}'."
            raise ValueError(msg) from e
