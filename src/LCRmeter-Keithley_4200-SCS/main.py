# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2024-2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: LCRmeter
# * Instrument: Keithley 4200-SCS

from __future__ import annotations

import importlib
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

import numpy as np
import ProxyClass  # libraries/libs_common, the client of the LPTlib server on the 4200-SCS
from pysweepme.commands import Label, Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# sys.modules is shared by all drivers: reload so that this driver uses its own copy of the client
importlib.reload(ProxyClass)
Proxy = ProxyClass.Proxy

Ohms = Annotated[float, Unit("Ohm")]
Hertz = Annotated[float, Unit("Hz"), Label("Frequency")]
Seconds = Annotated[float, Unit("s")]
DcBias = Annotated[float, Unit("V"), Label("DC bias")]
AcVoltage = Annotated[float, Unit("V"), Label("AC voltage")]
MeasureRange = Literal["Auto"]
Speed = Literal["Fast", "Normal", "Quiet"]
# measure_impedance answers resistance and reactance, so the driver selects no other model
MeasurementModel = Literal["RjX"]
CommandMode = Literal["User", "System"]
ListDcBias = Annotated[float, Unit("V"), Label("DC bias"), Range(-30.0, 30.0)]  # :CVU:SWEEP:LISTDCV
SweepDelay = Annotated[float, Unit("s"), Range(0.0, 999.0)]  # :CVU:DELAY:SWEEP
CableLength = Annotated[float, Unit("m"), Label("Cable length")]  # :CVU:LENGTH, 0, 1.5 or 3.0

# GUI label -> LPTlib measure range; only auto range is supported so far
MEASURE_RANGES: dict[str, MeasureRange] = {"Auto": "Auto"}

# GUI label -> LPTlib speed (KI_CVU_SPEED_FAST, _NORMAL, _QUIET), also the argument of the KXCI command :CVU:SPEED
SPEEDS: dict[str, int] = {"Fast": 0, "Normal": 1, "Quiet": 2}

# LPTlib measurement models (KI_CVU_TYPE_...), also the arguments of the KXCI command :CVU:MODEL; the driver measures
# RjX only
OPERATING_MODES: dict[str, int] = {"ZTH": 0, "RjX": 1, "CpGp": 2, "CsRs": 3, "CpD": 4, "CsD": 5, "YTH": 7}

SWEEP_MODES = ["None", "Frequency in Hz", "Voltage bias in V"]

# KXCI CVU modes: user mode measures single points, system mode runs the list sweep on the card
COMMAND_MODES: dict[str, int] = {"User": 0, "System": 1}

# Connection compensation, KXCI only. GUI label -> (open, short, load) of :CVU:CORRECT. The three corrections add up,
# so the drop-down offers the usual combinations; the data itself is recorded in KITE / Clarius (Tools > CVU Connection
# Compensation) for the cable length selected here
COMPENSATIONS: dict[str, tuple[int, int, int]] = {
    "None": (0, 0, 0),
    "Open": (1, 0, 0),
    "Short": (0, 1, 0),
    "Open + Short": (1, 1, 0),
    "Open + Short + Load": (1, 1, 1),
}
# GUI label -> argument of :CVU:LENGTH; these three exist on the 4200-SCS (KITE) and the 4200A-SCS (Clarius)
CABLE_LENGTHS: dict[str, float] = {"1.5 m": 1.5, "3.0 m": 3.0, "0 m": 0.0}

LPTLIB_DLL = Path(r"C:\s4200\sys\bin\lptlib.dll")
LPTLIB_SERVER_PORT = 8888
MIN_FREQUENCY = 1000
MAX_DC_BIAS = 30.0  # V, :CVU:DCV and :CVU:SWEEP:LISTDCV
OVERFLOW_VALUE = 1e37

# KXCI list sweeps (system mode): limits from the KXCI manual
KXCI_MAX_LIST_POINTS = 4096
KXCI_MAX_SWEEP_DELAY = 999.0  # s, :CVU:DELAY:SWEEP
KXCI_LIST_POLL_INTERVAL = 0.2  # s between two checks whether the list sweep finished
KXCI_LIST_TIME_PER_POINT = 2.0  # s per point on top of the delay for the timeout, generous for speed Quiet
# Answer of :CVU:TEST:COMPLETE? for a finished test; the manual gives no values, 1 follows the name of the query
KXCI_TEST_COMPLETE = 1


def format_kxci_number(value: float) -> str:
    """Format a number for a KXCI command, which accepts at most 12 characters per value."""
    return f"{float(value):.6g}"


def parse_kxci_values(answer: str) -> list[float]:
    """Return the values of a KXCI answer like '1.2345E+03;-5.6789E+04,2.5E+03;-4.1E+04'; overflow becomes NaN.

    The manual separates the two values of an impedance reading with ';' and readings with ',', so both count as
    separators. A leading status letter, as in the SMU readings, is removed.
    """
    values = []
    for part in re.split(r"[;,]", answer):
        text = part.strip().lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ").replace(" ", "")
        if text:
            value = float(text)
            values.append(float("nan") if abs(value) > OVERFLOW_VALUE else value)
    return values


def parse_kxci_impedance(answer: str) -> tuple[float, float]:
    """Return the two values of a KXCI impedance reading like '1.2345E+03;-5.6789E+04'; overflow becomes NaN."""
    try:
        values = parse_kxci_values(answer)
    except ValueError:
        values = []
    if len(values) < 2:  # noqa: PLR2004 - two values per reading
        msg = f"The CVU returned '{answer}' instead of an impedance reading of two values."
        raise ValueError(msg)
    return values[0], values[1]


class Device(EmptyDevice):
    """Driver for the CVU cards (4210-CVU, 4215-CVU) of the Keithley 4200-SCS, through the LPTlib server or KXCI."""

    def __init__(self) -> None:
        """Define the returned variables."""
        super().__init__()

        self.shortname = "Keithley 4200-SCS"

        self.variables = ["R", "X", "Frequency", "Voltage bias"]
        self.units = ["Ohm", "Ohm", "Hz", "V"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        # KXCI (GPIB, LAN) uses the port manager, the LPTlib server does not; apply_gui_parameters() decides by the
        # port. True here, as pysweepme reads port_manager right after creating the instance
        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP"]
        self.port_properties = {
            "EOL": "\r\n",
            "timeout": 10.0,
            "TCPIP_EOLwrite": "\x00",
            "TCPIP_EOLread": "\x00",
        }

        # Communication: "LPTlib" for the LPTlib server on the 4200-SCS, "KXCI" for KXCI user mode
        self.port_string: str = ""
        self.identifier: str = "Keithley_4200-SCS_"
        self.command_set: str = "LPTlib"
        self.lpt: Any = None
        self.param: Any = None

        # A second CVU card would need the Channel key, which the LCRmeter module does not offer yet
        self.card_name: str = "CVU1"
        self.card_id: int = 0
        self.kxci_initialized: bool = False

        # GUI parameters, as given
        self.gui_parameters: dict[str, Any] = {}
        self.sweepmode: str = "None"
        self.stepmode: str = "None"
        self.measure_range: str = "Auto"
        self.trigger_type: str = "Internal"

        # Values that configure() converts from the GUI parameters
        self.value_level_rms: float = 0.02
        self.value_bias: float = 0.0
        self.frequency: float = 1000.0
        self.integration: int = 0
        self.trigger_delay: float = 0.1
        self.operating_mode: str = "RjX"

        # Measured values; lists of all points in a list sweep
        self.resistance: float | list[float] = float("nan")
        self.reactance: float | list[float] = float("nan")
        self.measured_frequency: float | list[float] = float("nan")
        self.measured_dc_bias: float | list[float] = float("nan")
        self.time_stamps: list[float] = []

        # KXCI user mode cannot read back frequency and DC bias, so measure() returns the last set values
        self.frequency_setpoint: float = float("nan")
        self.dc_bias_setpoint: float = float("nan")

        # List sweep of the DC bias, KXCI only: the card runs it in system mode
        self.use_list_sweep: bool = False
        self.list_sweep_values: list[float] = []
        self.list_sweep_delay: float = 0.0

        # Connection compensation, KXCI only
        self.compensation: str = "None"
        self.cable_length: str = "1.5 m"

    @staticmethod
    def find_ports() -> list[str]:
        """Offer the LPTlib server on this computer if the LPTlib DLL exists, otherwise a template for its address."""
        # The DLL also exists on a PC with Clarius installed
        return ["LPTlib via localhost"] if LPTLIB_DLL.exists() else ["LPTlib via xxx.xxx.xxx.xxx"]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields with their defaults; the cable length only with a compensation."""
        fields = {
            "SweepMode": SWEEP_MODES,
            "StepMode": SWEEP_MODES,
            "ValueRMS": 0.02,
            "ValueBias": 0.0,
            "Frequency": 1000.0,
            "Integration": list(SPEEDS),
            "Trigger": ["Internal"],
            "TriggerDelay": "0.1",
            "Range": list(MEASURE_RANGES),
            # List sweep, KXCI only; the LCRmeter module offers the sweep value "List sweep" for these keys
            "ListSweepCheck": True,
            "ListSweepType": ["Sweep", "Custom"],
            "ListSweepStart": 0.0,
            "ListSweepEnd": 1.0,
            "ListSweepStepPointsType": ["Step width:", "Points (lin.):", "Points (log.):"],
            "ListSweepStepPointsValue": 0.1,
            "ListSweepDual": False,
            "ListSweepCustomValues": "",
            "ListSweepDelaytime": "0.0",
            # Free fields in the Parameters box of the module
            "Compensation": list(COMPENSATIONS),
        }
        if parameters.get("Compensation", "None") != "None":
            fields["Cable length"] = list(CABLE_LENGTHS)
        return fields

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI; they are converted and checked in configure()."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.identifier = "Keithley_4200-SCS_" + self.port_string
        self.port_manager = "lptlib" not in self.port_string.lower()

        self.sweepmode = parameters.get("SweepMode", "None")
        self.stepmode = parameters.get("StepMode", "None")
        self.trigger_type = parameters.get("Trigger", "Internal")  # only the internal trigger so far
        self.measure_range = parameters.get("Range", "Auto")
        self.compensation = parameters.get("Compensation", "None")
        self.cable_length = parameters.get("Cable length", "1.5 m")

        # "SweepValue" is missing when the driver is used with pysweepme
        self.use_list_sweep = parameters.get("SweepValue", "") == "List sweep"
        self.variables = ["R", "X", "Frequency", "Voltage bias"]
        self.units = ["Ohm", "Ohm", "Hz", "V"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]
        if self.use_list_sweep:
            self.variables.append("Time stamp")
            self.units.append("s")
            self.plottype.append(True)
            self.savetype.append(True)

    def connect(self) -> None:
        """Clear the KXCI session, or connect to the LPTlib server and look up the CVU card, depending on the port."""
        if self.port_manager:
            self.command_set = "KXCI"
            # Device clear, as SMU-Keithley_4200-SCS does: KXCI returns correct values only from a cleared session
            self.port.clear()
        else:
            self.command_set = "LPTlib"
            self.connect_to_lptlib_server()
            self.card_id = self.lpt.getinstid(self.card_name)

    def initialize(self) -> None:
        """Via LPTlib, select the test station and reset all instruments, once per port; via KXCI, reset the CVU."""
        if self.command_set == "KXCI":
            # Only the CVU card: the setup of the KXCI session for the SMUs belongs to SMU-Keithley_4200-SCS, which uses
            # the same device_communication key once per port
            self.set_cvu_card(int(self.card_name[-1]))
            self.set_command_mode("User")  # so that the reset acts on the card at once
            self.reset_cvu()
            self.kxci_initialized = True
            return

        if self.identifier not in self.device_communication:
            self.lpt.tstsel(1)
            self.lpt.devint()  # resets all active instruments of the system to their default states
            self.device_communication[self.identifier] = {}

    def deinitialize(self) -> None:
        """Via LPTlib, reset all instruments and deselect the test station; via KXCI, reset the CVU."""
        if self.command_set == "KXCI":
            if self.kxci_initialized:
                self.set_command_mode("User")
                self.reset_cvu()
                self.kxci_initialized = False
            return

        if self.identifier in self.device_communication:
            if self.lpt is not None:
                self.lpt.devint()
                self.lpt.tstdsl()
            del self.device_communication[self.identifier]

    def configure(self) -> None:
        """Convert and check the GUI values, then set bias and measurement parameters."""
        parameters = self.gui_parameters
        if self.stepmode != "None" and self.sweepmode == self.stepmode:
            msg = f"Sweep mode and step mode cannot both be '{self.sweepmode}'."
            raise ValueError(msg)

        self.value_level_rms = float(parameters.get("ValueRMS", 0.02))
        self.value_bias = float(parameters.get("ValueBias", 0.0))
        self.frequency = float(parameters.get("Frequency", 1000.0))
        self.trigger_delay = float(parameters.get("TriggerDelay", "0.1"))

        speed = parameters.get("Integration", "Fast")
        if speed not in SPEEDS:
            msg = f"Integration '{speed}' is not supported. Choose one of {', '.join(SPEEDS)}."
            raise ValueError(msg)
        self.integration = SPEEDS[speed]

        if self.measure_range not in MEASURE_RANGES:
            msg = f"Range '{self.measure_range}' is not supported. Choose one of {', '.join(MEASURE_RANGES)}."
            raise ValueError(msg)

        # The driver measures resistance and reactance only
        self.operating_mode = "RjX"

        if self.use_list_sweep:
            self.handle_list_sweep_parameter(parameters)

        self.check_compensation_parameters()

        if self.command_set == "KXCI":
            # In system mode, the card keeps this and the following settings for the list sweep and applies them when
            # the sweep starts in measure(). KXCI keeps model and speed as settings of the card, LPTlib passes them
            # with every measurement.
            self.set_command_mode("System" if self.use_list_sweep else "User")
            self.set_measurement_model("RjX")
            self.set_speed(speed)
            if self.compensation != "None":
                # Without a compensation nothing is sent: the reset in initialize() and unconfigure() switches the
                # corrections off, and :CVU:CORRECT 0,0,0 alone would not (KXCI manual, :CVU:CORRECT)
                self.set_cable_length(CABLE_LENGTHS[self.cable_length])
                self.set_compensation(*COMPENSATIONS[self.compensation])
            if self.use_list_sweep:
                self.set_standby(True)  # the DC bias is switched off at the end of every list sweep
                self.set_sweep_delay(self.list_sweep_delay)

        self.set_frequency(self.frequency)
        self.set_delay(self.trigger_delay)
        self.set_dc_bias(self.value_bias)
        self.set_ac_voltage(self.value_level_rms)
        self.set_measure_range(MEASURE_RANGES[self.measure_range])

    def unconfigure(self) -> None:
        """Reset the CVU."""
        self.reset_cvu()

    def apply(self) -> None:
        """Set the sweep and the step value; in a list sweep, the list replaces the sweep value."""
        if self.sweepmode != "None" and not self.use_list_sweep:
            self.handle_set_value(self.sweepmode, float(self.value))

        if self.stepmode != "None":
            self.handle_set_value(self.stepmode, float(self.stepvalue))

    def measure(self) -> None:
        """Measure resistance and reactance, then the frequency and the DC bias of that measurement.

        In a list sweep, send the list of DC bias values and start the sweep on the card instead.
        """
        if self.use_list_sweep:
            # The list may change from point to point through {...} parameters, so it is sent at every point
            self.set_dc_bias_list(self.list_sweep_values)
            self.start_test()
            return

        self.resistance, self.reactance = self.measure_impedance()
        if self.command_set == "KXCI":
            # KXCI user mode cannot read them back
            self.measured_frequency = self.frequency_setpoint
            self.measured_dc_bias = self.dc_bias_setpoint
        else:
            self.measured_frequency = self.measure_frequency()
            self.measured_dc_bias = self.measure_dc_bias()

    def request_result(self) -> None:
        """Wait until the list sweep is finished."""
        if self.use_list_sweep:
            self._wait_for_list_sweep()

    def read_result(self) -> None:
        """Read the results of the list sweep."""
        if self.use_list_sweep:
            self._read_list_sweep()

    def call(self) -> list[Any]:
        """Return resistance, reactance, frequency and DC bias; in a list sweep as lists, with the time stamps."""
        values = [self.resistance, self.reactance, self.measured_frequency, self.measured_dc_bias]
        if self.use_list_sweep:
            values.append(self.time_stamps)
        return values

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def connect_to_lptlib_server(self) -> None:
        """Connect to the LPTlib server running on the 4200-SCS."""
        if "localhost" in self.port_string.lower():
            # SweepMe! runs on the 4200-SCS itself
            tcp_ip = "localhost"
            tcp_port = LPTLIB_SERVER_PORT
        else:
            tcp_ip_port = self.port_string[11:].strip()  # removing "LPTlib via "
            tcp_ip_port_split = tcp_ip_port.split(":")  # in case a port is given
            tcp_ip = tcp_ip_port_split[0]
            tcp_port = int(tcp_ip_port_split[1]) if len(tcp_ip_port_split) == 2 else LPTLIB_SERVER_PORT  # noqa: PLR2004

        self.lpt = Proxy(tcp_ip, tcp_port, "lpt")
        self.param = Proxy(tcp_ip, tcp_port, "param")

        try:
            self.lpt.initialize()
        except ConnectionRefusedError as e:
            msg = (
                f"Cannot connect to the LPTlib server at {tcp_ip}:{tcp_port}. Check the network settings and that the "
                "LPTlib server application runs on the 4200-SCS."
            )
            raise ConnectionRefusedError(msg) from e
        except Exception as e:
            msg = f"The LPTlib server at {tcp_ip}:{tcp_port} failed to initialize: {e}"
            raise ConnectionError(msg) from e

    def handle_set_value(self, mode: str, value: float) -> None:
        """Set the value of the sweep or step mode."""
        if mode == "Voltage bias in V":
            self.set_dc_bias(value)
        elif mode == "Voltage level in V":
            self.set_ac_voltage(value)
        elif mode == "Frequency in Hz":
            self.set_frequency(value)

    def handle_list_sweep_parameter(self, parameters: dict[str, Any]) -> None:
        """Check that a list sweep can run, and create its DC bias values and its delay."""
        if self.command_set != "KXCI":
            msg = "A list sweep needs KXCI (GPIB or LAN port); it is not supported with the LPTlib server."
            raise ValueError(msg)

        if self.sweepmode != "Voltage bias in V":
            # KXCI sweeps the frequency only from start to stop (:CVU:SWEEP:FREQ), not along a list
            msg = "A list sweep sweeps the DC bias. Set SweepMode to 'Voltage bias in V'."
            raise ValueError(msg)

        values = self._create_list_sweep_values(parameters)
        if len(values) == 0:
            msg = "The list of the list sweep is empty."
            raise ValueError(msg)
        if any(not abs(value) <= MAX_DC_BIAS for value in values):
            msg = f"The DC bias values of a list sweep must be between -{MAX_DC_BIAS} V and {MAX_DC_BIAS} V."
            raise ValueError(msg)
        self.list_sweep_values = values

        delay = str(parameters.get("ListSweepDelaytime", "0.0")).strip() or "0.0"
        if "," in delay.strip(","):
            msg = "KXCI uses one delay time for all points of a list sweep. Enter a single value."
            raise ValueError(msg)
        self.list_sweep_delay = float(delay.strip(","))
        if not 0.0 <= self.list_sweep_delay <= KXCI_MAX_SWEEP_DELAY:
            msg = f"The delay time of a list sweep must be between 0 and {KXCI_MAX_SWEEP_DELAY} s."
            raise ValueError(msg)

    def check_compensation_parameters(self) -> None:
        """Check the selections for the connection compensation, which needs KXCI."""
        if self.compensation not in COMPENSATIONS:
            msg = f"Compensation '{self.compensation}' is not supported. Choose one of {', '.join(COMPENSATIONS)}."
            raise ValueError(msg)
        if self.compensation == "None":
            return

        if self.command_set != "KXCI":
            # The LPTlib server offers no setcvu() yet, through which LPTlib switches the corrections
            msg = (
                "Connection compensation needs KXCI (GPIB or LAN port); the LPTlib server does not support it yet. "
                "Set Compensation to 'None' or connect via KXCI."
            )
            raise ValueError(msg)
        if self.cable_length not in CABLE_LENGTHS:
            msg = f"Cable length '{self.cable_length}' is not supported. Choose one of {', '.join(CABLE_LENGTHS)}."
            raise ValueError(msg)

    def _create_list_sweep_values(self, parameters: dict[str, Any]) -> list[float]:
        """Return the values of the list sweep: from start to end by step width or points, or the custom values.

        The number of points is checked against the KXCI limit before the values are created, including the appended
        end value and the return of a dual sweep.
        """
        list_sweep_type = parameters.get("ListSweepType", "Sweep")
        dual = bool(parameters.get("ListSweepDual", False))
        factor = 2 if dual else 1

        if list_sweep_type == "Sweep":
            start = float(parameters.get("ListSweepStart", 0.0))
            end = float(parameters.get("ListSweepEnd", 1.0))
            step_points_type = parameters.get("ListSweepStepPointsType", "Step width:")
            step_points_value = float(parameters.get("ListSweepStepPointsValue", 0.1))

            if step_points_type == "Step width:":
                if step_points_value == 0 or (end - start) * step_points_value < 0:
                    msg = f"The step width {step_points_value} does not lead from {start} to {end}."
                    raise ValueError(msg)
                # arange creates ceil((end - start) / step) values, and the end value is appended
                self._check_list_length(factor * (max(int(np.ceil((end - start) / step_points_value)), 0) + 1))
                # Round away the float error that arange accumulates, e.g. 8.7e-19 instead of 0
                values = np.append(np.round(np.arange(start, end, step_points_value), 15), end)
            elif step_points_type == "Points (lin.):":
                self._check_list_length(factor * int(step_points_value))
                values = np.linspace(start, end, int(step_points_value))
            elif step_points_type == "Points (log.):":
                if start <= 0 or end <= 0:
                    msg = "A logarithmic list sweep needs a start and an end value above 0."
                    raise ValueError(msg)
                self._check_list_length(factor * int(step_points_value))
                values = np.logspace(np.log10(start), np.log10(end), int(step_points_value))
            else:
                msg = f"Unknown step points type '{step_points_type}'."
                raise ValueError(msg)

        elif list_sweep_type == "Custom":
            # Remove leading and trailing quotes and commas
            custom_values = str(parameters.get("ListSweepCustomValues", "")).strip().strip('"').strip("',")
            values = np.array([float(value) for value in custom_values.split(",")]) if custom_values else np.array([])
            self._check_list_length(factor * len(values))

        else:
            msg = f"Unknown list sweep type '{list_sweep_type}'."
            raise ValueError(msg)

        # Add the returning values in reverse order to the list
        if dual:
            values = np.append(values, values[::-1])
        return [float(value) for value in values]

    @staticmethod
    def _check_list_length(point_count: int) -> None:
        """Refuse a list sweep with more points than KXCI accepts, before its values are created."""
        if point_count > KXCI_MAX_LIST_POINTS:
            msg = f"A list sweep can have at most {KXCI_MAX_LIST_POINTS} points, not {point_count}."
            raise ValueError(msg)

    def _wait_for_list_sweep(self) -> None:
        """Wait until the card finished the list sweep, and abort it on stop or timeout.

        Over LAN, KXCI offers no service request, so the test status is polled.
        """
        point_count = len(self.list_sweep_values)
        # Generous upper limit: the delay plus up to KXCI_LIST_TIME_PER_POINT for each point
        timeout = 30.0 + point_count * (self.list_sweep_delay + KXCI_LIST_TIME_PER_POINT)
        start_time = time.time()

        while not self.is_run_stopped():
            test_status = self.get_test_status()
            if test_status == KXCI_TEST_COMPLETE:
                return

            if time.time() - start_time > timeout:
                self.abort_test()
                msg = (
                    f"The list sweep of {point_count} points did not finish within {timeout:.0f} s; the last answer "
                    f"to :CVU:TEST:COMPLETE? was {test_status}."
                )
                raise TimeoutError(msg)

            time.sleep(KXCI_LIST_POLL_INTERVAL)

        self.abort_test()

    def _read_list_sweep(self) -> None:
        """Read resistance, reactance, frequency, DC bias and time stamps of every point of the list sweep."""
        point_count = len(self.list_sweep_values)
        resistance, reactance = self.fetch_impedance_list()
        if len(resistance) != point_count:
            msg = f"The CVU returned {len(resistance)} impedance readings for a list sweep of {point_count} points."
            raise ValueError(msg)
        self.resistance = resistance
        self.reactance = reactance

        # Frequency, DC bias and time stamps complete the readings, so a missing one must not stop the run
        self.measured_frequency = self._fetch_list("frequency", self.fetch_frequency_list, self.frequency_setpoint)
        self.measured_dc_bias = self._fetch_list("DC bias", self.fetch_dc_bias_list, self.list_sweep_values)
        self.time_stamps = self._fetch_list("time stamps", self.fetch_time_stamps, float("nan"))

    def _fetch_list(self, name: str, fetch: Callable[[], list[float]], fallback: float | list[float]) -> list[float]:
        """Return the list a fetch command reads, or the fallback with a warning if it has not one value per point."""
        point_count = len(self.list_sweep_values)
        try:
            values = fetch()
        except ValueError:
            values = []
        if len(values) == point_count:
            return values

        fallback_values = list(fallback) if isinstance(fallback, list) else [fallback] * point_count
        replacement = "NaN" if name == "time stamps" else "the set values"
        debug(f"Warning: the CVU returned no {name} for the list sweep. Returning {replacement} instead.")
        return fallback_values

    def require_kxci(self) -> None:
        """Raise if the driver is not connected through KXCI, as the KXCI commands need the port."""
        if self.command_set != "KXCI":
            msg = "This command needs a KXCI connection (GPIB or LAN port), not the LPTlib server."
            raise RuntimeError(msg)

    def require_lptlib(self) -> None:
        """Raise if the driver is not connected through the LPTlib server."""
        if self.command_set != "LPTlib":
            msg = "This command needs the LPTlib server; KXCI user mode has no equivalent."
            raise RuntimeError(msg)

    def _send_kxci(self, kxci_command: str) -> None:
        """Send a KXCI command that returns no data; over LAN, KXCI answers it with ACK, over GPIB not at all."""
        if self.port_string.startswith("TCPIP"):
            self.port.query(kxci_command)
        else:
            self.port.write(kxci_command)

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands: LPTlib functions or KXCI commands of the CVU card, depending on the connection

    @command
    def set_dc_bias(self, dc_bias: DcBias) -> None:
        """Set the DC bias voltage."""
        if self.command_set == "KXCI":
            self._send_kxci(f":CVU:DCV {format_kxci_number(dc_bias)}")
        else:
            self.lpt.forcev(self.card_id, dc_bias)
        self.dc_bias_setpoint = dc_bias

    @command
    def set_ac_voltage(self, ac_voltage: AcVoltage) -> None:
        """Set the RMS level of the AC voltage."""
        if self.command_set == "KXCI":
            self._send_kxci(f":CVU:ACV {format_kxci_number(ac_voltage)}")
        else:
            self.lpt.setlevel(self.card_id, ac_voltage)

    @command
    def set_frequency(self, frequency: Hertz) -> None:
        """Set the AC frequency, 1 kHz or more."""
        if round(frequency, 0) == MIN_FREQUENCY:
            # Handle rounding errors like 999.999 Hz
            frequency = MIN_FREQUENCY
        elif frequency < MIN_FREQUENCY:
            msg = f"Frequency {frequency} Hz is not supported. It must be at least {MIN_FREQUENCY} Hz."
            raise ValueError(msg)

        if self.command_set == "KXCI":
            # A 4210-CVU coerces the frequency to the nearest of its discrete frequencies
            self._send_kxci(f":CVU:FREQ {format_kxci_number(frequency)}")
        else:
            self.lpt.setfreq(self.card_id, frequency)
        self.frequency_setpoint = frequency

    @command
    def set_delay(self, delay: Seconds) -> None:
        """Pause for the delay (LPTlib rdelay); KXCI has no such command, so the driver waits itself."""
        if self.command_set == "KXCI":
            time.sleep(delay)
        else:
            self.lpt.rdelay(delay)

    @command
    def set_measure_range(self, measure_range: MeasureRange) -> None:  # noqa: ARG002 - only auto range so far
        """Set the measure range; only auto range is supported."""
        if self.command_set == "KXCI":
            self._send_kxci(":CVU:ACZ:RANGE 0")  # 0 is auto range; the default after a reset is 1 mA
        else:
            self.lpt.setauto(self.card_id)

    @command(returns=("resistance", "reactance"))
    def measure_impedance(self) -> tuple[Ohms, Ohms]:
        """Measure the impedance as resistance and reactance."""
        if self.command_set == "KXCI":
            # The measurement model and the speed were set before with set_measurement_model and set_speed
            return parse_kxci_impedance(self.port.query(":CVU:MEASZ?"))
        operating_mode = OPERATING_MODES[self.operating_mode]
        resistance, reactance = self.lpt.measz(self.card_id, operating_mode, self.integration)
        return float(resistance), float(reactance)

    @command(returns=("frequency",), reads="last")
    def measure_frequency(self) -> Hertz:
        """Return the frequency sourced during the last measurement (LPTlib server only)."""
        self.require_lptlib()
        return float(self.lpt.measf(self.card_id))

    @command(returns=("dc_bias",), reads="last")
    def measure_dc_bias(self) -> DcBias:
        """Return the DC bias sourced during the last measurement (LPTlib server only)."""
        self.require_lptlib()
        return float(self.lpt.measv(self.card_id))

    @command
    def reset_cvu(self) -> None:
        """Reset to the default states: via LPTlib all instruments of the 4200-SCS, via KXCI only the CVU card."""
        if self.command_set == "KXCI":
            self._send_kxci(":CVU:RESET")
        else:
            self.lpt.devint()

    # KXCI only: LPTlib selects the card by its id and passes model and speed with every measurement

    @command
    def set_cvu_card(self, cvu_card: int) -> None:
        """Select the CVU card by its number (1 for CVU1) on which the following KXCI CVU commands act."""
        self.require_kxci()
        self._send_kxci(f":CVU:CHANNEL {int(cvu_card)}")

    @command
    def set_command_mode(self, command_mode: CommandMode) -> None:
        """Set the KXCI mode of the CVU.

        User: every command takes effect at once. System: the card keeps the settings and applies them when a test
        such as a list sweep starts.
        """
        self.require_kxci()
        self._send_kxci(f":CVU:MODE {COMMAND_MODES[command_mode]}")

    @command
    def set_measurement_model(self, measurement_model: MeasurementModel) -> None:
        """Set the measurement model; only RjX (resistance and reactance) is supported."""
        self.require_kxci()
        self._send_kxci(f":CVU:MODEL {OPERATING_MODES[measurement_model]}")

    @command
    def set_speed(self, speed: Speed) -> None:
        """Set the measurement speed: Fast, Normal or Quiet."""
        self.require_kxci()
        self._send_kxci(f":CVU:SPEED {SPEEDS[speed]}")

    @command
    def set_cable_length(self, cable_length: CableLength) -> None:
        """Set the cable length of the connection compensation: 0, 1.5 or 3.0 m, as when the data was recorded."""
        self.require_kxci()
        if cable_length not in CABLE_LENGTHS.values():
            msg = f"Cable length {cable_length} m is not supported. Choose one of {', '.join(CABLE_LENGTHS)}."
            raise ValueError(msg)
        self._send_kxci(f":CVU:LENGTH {format_kxci_number(cable_length)}")

    @command
    def set_compensation(self, open_correction: bool, short_correction: bool, load_correction: bool) -> None:
        """Switch the open, short and load correction on or off; to switch one off, reset the CVU first."""
        self.require_kxci()
        flags = ",".join(str(int(flag)) for flag in (open_correction, short_correction, load_correction))
        self._send_kxci(f":CVU:CORRECT {flags}")

    # KXCI system mode, used for list sweeps

    @command
    def set_standby(self, standby: bool) -> None:
        """Set whether the DC bias is switched off (True) or stays on (False) at the end of a system mode test."""
        self.require_kxci()
        self._send_kxci(f":CVU:STANDBY {int(standby)}")

    @command
    def set_sweep_delay(self, sweep_delay: SweepDelay) -> None:
        """Set the delay of every point of a system mode sweep."""
        self.require_kxci()
        self._send_kxci(f":CVU:DELAY:SWEEP {format_kxci_number(sweep_delay)}")

    @command
    def set_dc_bias_list(self, dc_bias_list: list[ListDcBias]) -> None:
        """Set the DC bias values of a list sweep, 1 to 4096 values; the sweep runs with start_test."""
        self.require_kxci()
        if not 1 <= len(dc_bias_list) <= KXCI_MAX_LIST_POINTS:
            msg = f"A list sweep needs 1 to {KXCI_MAX_LIST_POINTS} DC bias values, not {len(dc_bias_list)}."
            raise ValueError(msg)
        values = ",".join(format_kxci_number(value) for value in dc_bias_list)
        self._send_kxci(f":CVU:SWEEP:LISTDCV {values}")

    @command
    def start_test(self) -> None:
        """Start the system mode test, e.g. the list sweep; get_test_status tells when it is finished."""
        self.require_kxci()
        self._send_kxci(":CVU:TEST:RUN")

    @command
    def abort_test(self) -> None:
        """Abort a running system mode test."""
        self.require_kxci()
        self._send_kxci(":CVU:TEST:ABORT")

    @command(returns=("test_status",), reads="state")
    def get_test_status(self) -> int:
        """Return the status of the system mode test (:CVU:TEST:COMPLETE?), 1 when it is finished."""
        self.require_kxci()
        answer = self.port.query(":CVU:TEST:COMPLETE?")
        try:
            return int(float(answer.strip()))
        except ValueError as e:
            msg = f"The CVU answered '{answer}' to :CVU:TEST:COMPLETE? instead of a status number."
            raise ValueError(msg) from e

    @command(returns=("resistance", "reactance"), reads="last")
    def fetch_impedance_list(self) -> tuple[list[Ohms], list[Ohms]]:
        """Return resistance and reactance of every point of the last system mode test."""
        self.require_kxci()
        answer = self.port.query(":CVU:DATA:Z?")
        values = parse_kxci_values(answer)
        if len(values) % 2:
            msg = f"The CVU returned an odd number of impedance values ({len(values)}), not pairs of R and X."
            raise ValueError(msg)
        return values[0::2], values[1::2]

    @command(returns=("frequency",), reads="last")
    def fetch_frequency_list(self) -> list[Hertz]:
        """Return the frequency of every point of the last system mode test."""
        self.require_kxci()
        return parse_kxci_values(self.port.query(":CVU:DATA:FREQ?"))

    @command(returns=("dc_bias",), reads="last")
    def fetch_dc_bias_list(self) -> list[DcBias]:
        """Return the DC bias of every point of the last system mode test."""
        self.require_kxci()
        return parse_kxci_values(self.port.query(":CVU:DATA:VOLT?"))

    @command(returns=("time_stamp",), reads="last")
    def fetch_time_stamps(self) -> list[Seconds]:
        """Return the time stamp of every point of the last system mode test."""
        self.require_kxci()
        return parse_kxci_values(self.port.query(":CVU:DATA:TSTAMP?"))
