# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: SMU
# * Instrument: Keithley 4200-SCS

from __future__ import annotations

import contextlib
import importlib
import re
import time
from pathlib import Path
from typing import Annotated, Any, Literal

import numpy as np
import ProxyClass  # libraries/libs_common, the client of the LPTlib server on the 4200-SCS
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# sys.modules is shared by all drivers: reload so that this driver uses its own copy of the client
importlib.reload(ProxyClass)
Proxy = ProxyClass.Proxy

# Debug a warning when a KXCI reading reports that the SMU channel is in compliance (status letter "C")
WARN_ON_COMPLIANCE = True

SmuChannel = Annotated[int, Selector()]
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
CommandMode = Literal["US", "UL"]
Speed = Literal["Fast", "Short", "Medium", "Slow", "Long", "Custom"]
Factor = Annotated[float, Range(0, 100)]
Nplc = Annotated[float, Unit("PLC"), Range(0.01, 10)]
Seconds = Annotated[float, Unit("s")]
SweepDelay = Annotated[float, Unit("s"), Range(0, 6.553)]  # KXCI_MAX_SWEEP_DELAY

# Speed names -> KXCI IT command: IT1 short, IT2 medium, IT3 long, IT4 custom
KXCI_SPEEDS: dict[str, str] = {"fast": "1", "short": "1", "medium": "2", "slow": "3", "long": "3", "custom": "4"}

# Fixed current range name -> KXCI range index of RI and DI. Keyed by name, as the range values are computed floats:
# 100 * 10**-6 is 9.999999999999999e-05 and never equals the 1e-4 of a float-keyed table
KXCI_CURRENT_RANGE_INDEX: dict[str, int] = {
    "100 mA": 9,
    "10 mA": 8,
    "1 mA": 7,
    "100 µA": 6,
    "10 µA": 5,
    "1 µA": 4,
    "100 nA": 3,
}

# KXCI list sweeps (system mode, commands VL/IL): limits from the KXCI manual
KXCI_MAX_LIST_POINTS = 4096
KXCI_MAX_SWEEP_DELAY = 6.553  # s, command DT
KXCI_MAX_LIST_FUNCTIONS = 6  # number of names the LI command accepts
KXCI_LIST_POLL_INTERVAL = 0.2  # s between two checks whether the list sweep finished

# Speed names -> NPLC of the LPTlib integration
SPEEDS: dict[str, float] = {"Very fast": 0.01, "Fast": 0.1, "Medium": 1.0, "Slow": 10.0, "Custom": 10}

CHANNELS = ["SMU1", "SMU2", "SMU3", "SMU4", "PMU1 - CH1", "PMU1 - CH2"]


def make_current_ranges() -> dict[str, float]:
    """Return the current range labels and their values: Auto, then Fixed and Limited from 100 mA to 1 pA."""
    # Unclear whether all ranges exist, as the documentation is not clear about it
    current_ranges: dict[str, float] = {"Auto": 0}
    for mode in ["Fixed", "Limited"]:
        for prefix, exponent in (("m", -3), ("µ", -6), ("n", -9), ("p", -12)):
            for number in [100, 10, 1]:
                current_ranges[f"{mode} {number} {prefix}A"] = number * 10**exponent
    return current_ranges


CURRENT_RANGES = make_current_ranges()

LPTLIB_DLL = Path(r"C:\s4200\sys\bin\lptlib.dll")
LPTLIB_SERVER_PORT = 8888
OVERFLOW_VALUE = 1e37
MIN_PULSE_DELAY = 20e-9


def format_kxci_number(value: float) -> str:
    """Format a number for a KXCI command, which accepts at most 12 characters per value."""
    return f"{float(value):.6g}"


def parse_kxci_number(reading: str) -> float:
    """Convert a KXCI reading like 'N+1.2345E-03' (status letter, then the value) to a float; overflow becomes NaN."""
    value = float(reading.strip().lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ").replace(" ", ""))
    if abs(value) > OVERFLOW_VALUE:
        return float("nan")
    return value


class Device(EmptyDevice):
    """Driver for the SMU and PMU cards of the Keithley 4200-SCS, through KXCI (GPIB, LAN) or the LPTlib server."""

    def __init__(self) -> None:  # noqa: PLR0915
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "4200-SCS"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # KXCI uses the port manager, the LPTlib server does not; apply_gui_parameters() decides by the port.
        # True here, as pysweepme reads port_manager right after creating the instance
        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP"]
        self.port_properties = {
            "EOL": "\r\n",
            "timeout": 10.0,
            "TCPIP_EOLwrite": "\x00",
            "TCPIP_EOLread": "\x00",
        }

        self.current_ranges = CURRENT_RANGES
        self.speed_dict = SPEEDS

        # Communication
        self.port_string: str = ""
        self.identifier: str = "Keithley_4200-SCS_"
        self.command_set: str = "LPTlib"
        self.card_id: int = 1
        self.lpt: Any = None
        self.param: Any = None

        # GUI parameters, as given
        self.gui_parameters: dict[str, Any] = {}
        self.route_out: str = "Rear"
        self.source: str = "Voltage in V"
        self.protection: Any = 100e-6
        self.channel: str = "SMU1"
        self.current_range: str = "Auto"
        self.speed: str = "Very fast"
        self.delay_factor: str = "0"
        self.filter_factor: str = "0"
        self.ad_aperture_time: str = "0.01"
        self.averages: str = "1"

        self.card_name: str = "SMU1"
        self.pulse_channel: int | None = None

        # Values that configure() converts from the GUI parameters
        self.compliance: float = 100e-6
        self.average_count: int = 1

        self.measured_voltage: float = 0.0
        self.measured_current: float = 0.0

        self.reading_status: str = "N"
        """Status letter of the last KXCI reading.

        N: Normal, L: Interval too short, V: Overflow reading (A/D converter saturated), X: Oscillation,
        C: This channel in compliance, T: Other channel in compliance
        """

        self.setvalue_is_fresh: bool = False
        """KXCI only: True if DV/DI was sent since the last TI/TV reading, so the next reading returns a fresh value.

        Re-sending DV/DI right before reading is avoided when possible, because it resets devices whose state depends
        on their history, e.g. after a hold time.
        """

        self.last_applied_value: float | None = None
        """KXCI only: the set value of the last DV/DI, to re-send it in start() when SweepMe! skips apply()."""

        self.kxci_current_range_index: int = 0
        """KXCI only: index of the fixed current range, used for RI and as the DI source range. 0 means auto."""

        # Pulse mode
        self.pulse_master: bool = False
        self.pulse_mode: bool = False
        self.pulse_count: Any = 1
        self.pulse_meas_start: Any = 50
        self.pulse_meas_duration: Any = 20
        self.pulse_width: Any = 0.5e-6
        self.pulse_period: Any = 2e-6
        self.pulse_delay: Any = 20e-9
        self.pulse_base_level: Any = 0.0
        self.pulse_rise_time: Any = 100e-9
        self.pulse_fall_time: Any = 100e-9
        self.pulse_impedance: Any = 1e6

        # List mode
        self.list_master: bool = False
        """Only one channel can run the list sweep and is the master."""

        self.list_receiver: bool = False
        """If another channel runs a list sweep, the measurement must be done as list receiver."""

        self.list_sweep_values: list[float] = []
        self.list_measurement_keys = {
            "voltage": "voltage",
            "current": "current",
            "time": "time",
        }
        """The keys are used to register and receive the list sweep values."""

        self.list_delay_single: float = 0.0
        """The constant delay in seconds between each step and the measurement of a list sweep."""

        self.list_delay_list: list[float] = []
        """A list of delays in seconds between each step and the measurement of a list sweep."""

    @staticmethod
    def find_ports() -> list[str]:
        """Offer the LPTlib server on this computer if the LPTlib DLL exists, otherwise a template for its address."""
        # The DLL also exists on a PC with Clarius installed
        return ["LPTlib via localhost"] if LPTLIB_DLL.exists() else ["LPTlib via xxx.xxx.xxx.xxx"]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields with their defaults; the custom speed fields only for speed Custom."""
        new_parameters = {
            "SweepMode": ["Voltage in V", "Current in A"],
            "RouteOut": ["Rear"],
            "Channel": CHANNELS,
            "Speed": list(SPEEDS),
            "Compliance": 100e-6,
            "Range": list(CURRENT_RANGES),
            "Average": "1",
            # Pulse mode
            "CheckPulse": False,
            "PulseCount": 1,
            "PulseMeasStart": 50,
            "PulseMeasTime": 20,
            "PulseOnTime": 0.5e-6,
            "PulsePeriod": 2e-6,
            "PulseDelay": 20e-9,
            "PulseOffLevel": 0.0,
            "PulseRiseTime": 100e-9,
            "PulseFallTime": 100e-9,
            "PulseImpedance": 1e6,
            # List mode
            "ListSweepCheck": False,
            "ListSweepType": ["Sweep", "Custom"],
            "ListSweepCustomValues": "",
            "ListSweepStart": 0.0,
            "ListSweepEnd": 1.0,
            "ListSweepStepPointsType": ["Step width:", "Points (lin.):", "Points (log.):"],
            "ListSweepStepPointsValue": 0.1,
            "ListSweepDual": False,
            "ListSweepDelaytime": "0.0",
        }

        if parameters.get("Speed", "Slow") == "Custom":
            new_parameters["Delay factor"] = "0"
            new_parameters["Filter factor"] = "0"
            new_parameters["A/D aperture time"] = "0.01"

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI; they are converted and checked in configure()."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.identifier = "Keithley_4200-SCS_" + self.port_string
        self.port_manager = "lptlib" not in self.port_string.lower()

        self.route_out = parameters.get("RouteOut", "Rear")
        self.current_range = parameters.get("Range", "Auto")
        self.source = parameters.get("SweepMode", "Voltage in V")
        self.protection = parameters.get("Compliance", 100e-6)
        self.speed = parameters.get("Speed", "Very fast")
        self.averages = parameters.get("Average", "1")

        self.channel = parameters.get("Channel", "SMU1")
        self.shortname = f"4200-SCS {self.channel}"

        if self.speed == "Custom":
            self.delay_factor = parameters.get("Delay factor", "0")
            self.filter_factor = parameters.get("Filter factor", "0")
            self.ad_aperture_time = parameters.get("A/D aperture time", "0.01")

        # The list sweep adds time stamps to the returned values
        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.pulse_master = False
        self.pulse_mode = bool(parameters.get("CheckPulse", False))
        if self.pulse_mode:
            self.pulse_count = parameters.get("PulseCount", 1)
            self.pulse_meas_start = parameters.get("PulseMeasStart", 50)
            self.pulse_meas_duration = parameters.get("PulseMeasTime", 20)
            self.pulse_width = parameters.get("PulseOnTime", 0.5e-6)
            self.pulse_period = parameters.get("PulsePeriod", 2e-6)
            self.pulse_delay = parameters.get("PulseDelay", 20e-9)
            self.pulse_base_level = parameters.get("PulseOffLevel", 0.0)
            self.pulse_rise_time = parameters.get("PulseRiseTime", 100e-9)
            self.pulse_fall_time = parameters.get("PulseFallTime", 100e-9)
            self.pulse_impedance = parameters.get("PulseImpedance", 1e6)

        # "SweepValue" is missing when the driver is used with pysweepme. Reset the flags, so that a channel switched
        # back from "List sweep" is no longer the list master
        self.list_master = parameters.get("SweepValue", "") == "List sweep"
        self.list_receiver = False
        if self.list_master:
            self.variables.extend(["Time stamp", "Time stamp zeroed"])
            self.units.extend(["s", "s"])
            self.plottype.extend([True, True])
            self.savetype.extend([True, True])

        # The list keys must be unique per channel
        self.list_measurement_keys = {
            "voltage": f"voltage_{self.channel}",
            "current": f"current_{self.channel}",
            "time": f"time_{self.channel}",
        }

    def connect(self) -> None:
        """Open the KXCI session or connect to the LPTlib server, depending on the port."""
        self.handle_card_name()
        if self.port_manager:
            self.command_set = "US"  # KXCI user mode

            # Device clear (DCL); essential for KXCI to return correct values
            self.port.port.clear()

            if self.pulse_mode:
                msg = "Pulse mode is not supported with KXCI. Use the LPTlib server instead."
                raise ValueError(msg)
        else:
            self.command_set = "LPTlib"
            self.connect_to_lptlib_server()
            self.card_id = self.lpt.getinstid(self.card_name)

    def initialize(self) -> None:
        """Reset the instrument once per port, and register the channel running a list sweep."""
        if self.identifier not in self.device_communication:
            installed_smus: list[str] = []
            if self.command_set == "LPTlib":
                if self.pulse_mode:
                    self.lpt.dev_abort()  # stops running pulses
                self.lpt.tstsel(1)  # select test station 1 and load the instrument configuration
                # Reset all active instruments to their default states (devclr, clrcon, clrtrg, clrscn, kibdefint)
                self.lpt.devint()

            elif self.command_set == "US":
                installed_smus = self._installed_smu_channels()

                self.clear_buffer()
                self.set_to_4200()
                self.set_command_mode("US")
                self.set_data_service()
                self.set_resolution(7)

            self.device_communication[self.identifier] = {}

            if self.command_set == "US":
                # A KXCI list sweep switches off every installed SMU that does not take part in it
                self.device_communication[self.identifier]["Installed SMUs"] = installed_smus

        # A list sweep channel registers as list master; trigger_ready() checks whether other channels receive lists.
        # Via KXCI, configure_kxci_list_sweep() registers the master per branch instead.
        if self.list_master and self.command_set == "LPTlib":
            if "List master" in self.device_communication[self.identifier]:
                msg = "Only one channel can run a list sweep."
                raise ValueError(msg)

            self.device_communication[self.identifier]["List master"] = self.channel
            self.device_communication[self.identifier]["List length"] = len(self.list_sweep_values)
            # Reset the list results before all channels register their arrays in trigger_ready()
            self.lpt.reset_measurement_cache()

    def deinitialize(self) -> None:
        """Reset all instruments and deselect the test station."""
        if self.identifier in self.device_communication:
            if self.command_set == "LPTlib" and self.lpt is not None:
                self.lpt.devint()
                self.lpt.tstdsl()

            del self.device_communication[self.identifier]

    def configure(self) -> None:
        """Convert and check the GUI values, then set compliance, speed and current range, or the pulses."""
        self.check_gui_values()

        if self.pulse_mode:
            # Pulse mode is only supported with the LPTlib server
            if "Pulse master" not in self.device_communication[self.identifier]:
                self.pulse_master = True
                self.device_communication[self.identifier]["Pulse master"] = self.channel
            else:
                if self.device_communication[self.identifier]["Pulse master"] == self.channel:
                    msg = "Use two different channels to combine several pulse units of the 4200-SCS."
                    raise ValueError(msg)
                self.pulse_master = False

            self.configure_pulse()

        elif self.average_count > 1:
            # KXCI would need a DV/DI right before every reading, which resets devices whose state depends on their
            # history, e.g. after a hold time
            msg = "Averaging is not supported by the 4200-SCS driver. Set Average to 1 and repeat points with a Loop."
            raise ValueError(msg)

        elif self.command_set == "LPTlib":
            if self.list_master:
                self.handle_list_sweep_parameter(self.gui_parameters)
                self.device_communication[self.identifier]["List length"] = len(self.list_sweep_values)
            self.configure_lptlib()

        elif self.command_set == "US":
            if self.list_master:
                self.handle_list_sweep_parameter(self.gui_parameters)
            self.configure_kxci()

    def unconfigure(self) -> None:
        """Release the pulse master and the list results."""
        if self.pulse_mode and self.pulse_master:
            del self.device_communication[self.identifier]["Pulse master"]

        if self.list_master:
            if self.command_set == "LPTlib":
                self.lpt.reset_measurement_cache()
            else:
                communication = self.device_communication.get(self.identifier, {})
                for key in ("List master", "List receivers", "List length", "List names"):
                    communication.pop(key, None)

    def poweroff(self) -> None:
        """Switch the output off."""
        if self.pulse_mode:
            self.lpt.pulse_output(self.card_id, self.pulse_channel, out_state=0)
        elif self.command_set == "LPTlib":
            self.lpt.forcev(self.card_id, 0.0)
        elif self.command_set == "US":
            # After a list sweep, KXCI is in system mode, where the user mode command DV is not valid
            self.set_command_mode("US")
            self.switch_off(self.card_name[-1])

    def start(self) -> None:
        """Prepare a list sweep, register a KXCI list receiver, or re-send a repeated KXCI set value."""
        if self.list_master:
            if self.command_set == "LPTlib":
                self.lpt.clrscn()

            # The list may change from point to point, e.g. through {...} parameters
            list_length = len(self.list_sweep_values)
            if list_length == 0:
                msg = "The list of the list sweep is empty."
                raise ValueError(msg)

            if self.command_set == "US" and list_length > KXCI_MAX_LIST_POINTS:
                msg = f"A list sweep via KXCI can have at most {KXCI_MAX_LIST_POINTS} points, not {list_length}."
                raise ValueError(msg)

            self.device_communication[self.identifier]["List length"] = list_length

        elif self.command_set == "US" and not self.pulse_mode:
            communication = self.device_communication[self.identifier]
            self.list_receiver = "List master" in communication

            if self.list_receiver:
                # Another channel runs a list sweep in this branch: this channel takes part as a constant source, which
                # the list master defines in measure(). It registers at every point, as SweepMe! calls apply() only if
                # the set value changed.
                communication["List receivers"][self.card_name[-1]] = {
                    "source": self.source,
                    "value": float(self.value),
                    "compliance": self.compliance,
                    "source_range": self._kxci_fixed_source_range(),
                }

            elif not self.setvalue_is_fresh and float(self.value) == self.last_applied_value:
                # SweepMe! calls apply() only if the set value changed. For a repeated value, re-send DV/DI here,
                # before the hold time, so that call() needs no DV/DI right before the reading and the hold time stays
                # effective
                self.apply()

    def apply(self) -> None:
        """Source the sweep value; in pulse mode it is applied in trigger_ready()."""
        if self.pulse_mode:
            return

        if self.command_set == "US" and (self.list_master or self.list_receiver):
            # Via KXCI, the list master defines the sources of all channels and runs the whole sweep in measure()
            return

        self.value = float(self.value)

        if self.command_set == "LPTlib":
            if self.source == "Voltage in V":
                self.lpt.forcev(self.card_id, self.value)
            elif self.source == "Current in A":
                self.lpt.forcei(self.card_id, self.value)

        elif self.command_set == "US":
            # Source ranges, not compliance or measurement ranges. The voltage is always sourced with auto range. A
            # current source uses the fixed current range, as with auto range it drops to its lowest range at 0 A and
            # the next step reads mid-transient while it ranges up again.
            voltage_source_range = 0
            current_source_range = self.kxci_current_range_index  # 0 = auto, unless a fixed range is selected

            if self.source == "Voltage in V":
                self.set_voltage(self.card_name[-1], voltage_source_range, self.value, self.compliance)
            elif self.source == "Current in A":
                self.set_current(self.card_name[-1], current_source_range, self.value, self.compliance)
            self.setvalue_is_fresh = True
            self.last_applied_value = self.value

    def trigger_ready(self) -> None:
        """Set up a single pulse in pulse mode, and register the result arrays in list mode."""
        if self.pulse_mode:
            # SweepMe! may hand over the value as numpy float64
            self.value = float(self.value)

            # a single pulse
            self.lpt.pulse_sweep_linear(
                self.card_id,
                self.pulse_channel,
                sweep_type=self.param.PULSE_AMPLITUDE_SP,
                start=self.value,
                stop=self.value,
                step=0.0,
            )

            # needed, otherwise no voltage is applied
            self.lpt.pulse_output(self.card_id, self.pulse_channel, out_state=1)

        # Via KXCI, the list master reads the results in call() instead
        if self.command_set != "LPTlib":
            return

        if self.list_master:
            self.configure_list_sweep(len(self.list_sweep_values))
        elif "List master" in self.device_communication[self.identifier]:
            # Another channel runs a list sweep
            self.list_receiver = True
            self.configure_list_sweep(self.device_communication[self.identifier]["List length"])

    def measure(self) -> None:
        """Start the pulse or the list measurement; apply() cannot, as the sweep value does not change."""
        if self.pulse_mode and self.pulse_master:
            self.lpt.pulse_exec(mode=self.param.PULSE_MODE_SIMPLE)  # alternatively self.param.PULSE_MODE_ADVANCED

        if self.list_master and self.command_set == "US":
            self._run_kxci_list_sweep()

        elif self.list_master:
            if self.list_delay_list:
                if len(self.list_delay_list) != len(self.list_sweep_values):
                    msg = (
                        f"The number of delay times ({len(self.list_delay_list)}) must match the number of list "
                        f"values ({len(self.list_sweep_values)})."
                    )
                    raise ValueError(msg)
                if any((not isinstance(delay, (float, int)) or delay < 0) for delay in self.list_delay_list):
                    msg = "All delay times must be numbers of at least 0."
                    raise ValueError(msg)
                self.lpt.adelay(self.list_delay_list)

            if self.source == "Voltage in V":
                self.lpt.asweepv(self.card_id, self.list_sweep_values, self.list_delay_single)
            elif self.source == "Current in A":
                self.lpt.asweepi(self.card_id, self.list_sweep_values, self.list_delay_single)

    def request_result(self) -> None:
        """Wait for the pulse measurement to finish, at most 30 s, or for a KXCI list sweep."""
        if self.list_master and self.command_set == "US":
            self._wait_for_kxci_list_sweep()

        if self.pulse_mode and self.pulse_master:
            timeout = 30.0
            while not self.is_run_stopped():
                time.sleep(0.1)
                status, elapsed_time = self.lpt.pulse_exec_status()

                if status != self.param.PMU_TEST_STATUS_RUNNING:
                    break
                if elapsed_time > timeout:
                    self.lpt.dev_abort()
                    break

    def read_result(self) -> None:
        """Read the results of the pulse measurement."""
        if self.pulse_mode:
            buffer_size = self.lpt.pulse_chan_status(
                self.card_id,
                self.pulse_channel,
            )

            v_meas, i_meas, _timestamp, _status_dict = self.lpt.pulse_fetch(
                instr_id=self.card_id,
                chan=self.pulse_channel,
                start_index=0,
                stop_index=buffer_size,
            )

            self.measured_voltage = np.average(v_meas)
            self.measured_current = np.average(i_meas)

    def call(self) -> list[Any]:
        """Return voltage and current, in list mode as lists and with the time stamps of the list master."""
        if (self.list_master or self.list_receiver) and self.command_set == "US":
            return self._read_kxci_list_sweep()

        if self.list_master or self.list_receiver:
            voltage = self.lpt.read_measurement(self.list_measurement_keys["voltage"])
            current = self.lpt.read_measurement(self.list_measurement_keys["current"])
            if self.list_master:
                time_stamps = self.lpt.read_measurement(self.list_measurement_keys["time"])
                time_stamps_zeroed = [stamp - time_stamps[0] for stamp in time_stamps]  # start at 0
                return [voltage, current, time_stamps, time_stamps_zeroed]
            return [voltage, current]

        if not self.pulse_mode:
            if self.command_set == "LPTlib":
                self.measured_voltage = self.lpt.intgv(self.card_id)
                self.measured_current = self.lpt.intgi(self.card_id)

                # gives the plot some time to update, as the LPTlib access seems to block the program
                time.sleep(0.001)

            elif self.command_set == "US":
                self._measure_kxci()

        return [self.measured_voltage, self.measured_current]

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _measure_kxci(self) -> None:
        """Measure voltage and current with KXCI.

        Only the first TV/TI after DV/DI returns a fresh value of the measured quantity; later ones return the
        99.09999E+36 sentinel. apply() or start() sent DV/DI before the hold time; it is re-sent here only as a
        fallback, as re-sending it after the hold time resets devices whose state depends on their history. The
        sourced quantity reads back in any order, so the measured one is queried first.
        """
        if not self.setvalue_is_fresh:
            self.apply()
        self.setvalue_is_fresh = False

        if self.source == "Voltage in V":
            self.measured_current = self.get_current(self.card_name[-1])
            self.measured_voltage = self.get_voltage(self.card_name[-1])
        else:
            self.measured_voltage = self.get_voltage(self.card_name[-1])
            self.measured_current = self.get_current(self.card_name[-1])

        if WARN_ON_COMPLIANCE and self.reading_status == "C":
            unit = "A" if self.source == "Voltage in V" else "V"
            debug(f"Warning: 4200-SCS {self.channel} is in compliance at {self.protection} {unit}.")

    def handle_card_name(self) -> None:
        """Take the card name and the pulse channel from the selected channel.

        The channel is "SMU1" ... "SMU4", "PMU1 - CH1" or "PMU1 - CH2"; for a PMU the pulse channel follows the card
        name. Older sequences may hold only the channel number "1" ... "4" of an SMU.
        """
        try:
            if "PMU" in self.channel:
                self.card_name = self.channel.split("-")[0].strip()
                self.pulse_channel = int(self.channel.split("-")[1][-1])
            elif "SMU" in self.channel:
                self.card_name = self.channel.strip()
                self.pulse_channel = None
            else:
                self.card_name = "SMU" + self.channel[-1]
                self.pulse_channel = None
        except (IndexError, ValueError) as e:
            msg = f"Channel '{self.channel}' is not supported. Choose one of {', '.join(CHANNELS)}."
            raise ValueError(msg) from e

    def check_gui_values(self) -> None:
        """Convert the GUI values and check them together with the selected channel and port."""
        self.check_test_parameter()
        self.compliance = float(self.protection)
        averages = float(self.averages)
        if averages < 1 or not averages.is_integer():
            msg = f"Average must be a whole number of at least 1, not {self.averages}."
            raise ValueError(msg)
        self.average_count = int(averages)
        if self.current_range not in CURRENT_RANGES:
            msg = f"Range '{self.current_range}' is not supported. Choose one of {', '.join(CURRENT_RANGES)}."
            raise ValueError(msg)
        if self.speed not in SPEEDS:
            msg = f"Speed '{self.speed}' is not supported. Choose one of {', '.join(SPEEDS)}."
            raise ValueError(msg)

    def configure_kxci(self) -> None:
        """Set speed and current range with KXCI, and set up the list sweep of the list master."""
        self.setvalue_is_fresh = False
        self.last_applied_value = None

        if self.speed == "Very fast":
            msg = "Speed 'Very fast' is not supported with KXCI. Use the LPTlib server or another speed."
            raise ValueError(msg)

        if self.speed == "Custom":
            self.set_speed_mode(
                self.speed,
                float(self.delay_factor),
                float(self.filter_factor),
                float(self.ad_aperture_time),
            )
        else:
            self.set_speed_mode(self.speed)

        # Current range
        self.kxci_current_range_index = 0
        current_range_float = CURRENT_RANGES[self.current_range]
        if "limited" in self.current_range.lower():
            self.set_current_range_limited(self.card_name[-1], current_range_float)
        elif "auto" in self.current_range.lower():
            # Use the lowest current range for auto-ranging
            self.set_current_range_limited(self.card_name[-1], 0)
        else:
            self.kxci_current_range_index = self._kxci_current_range_index(self.current_range)
            self.set_current_range(self.card_name[-1], self.kxci_current_range_index, self.compliance)

        # A list sweep in a previous branch left KXCI in system mode, where DV/DI/TV/TI are not valid
        self.set_command_mode("US")
        self.list_receiver = False

        if self.list_master:
            self.configure_kxci_list_sweep()

    def configure_kxci_list_sweep(self) -> None:
        """Check the list sweep parameters for KXCI and register this channel as list master for this branch.

        The other channels of the instrument find out in start() whether they take part in the list sweep as receivers.
        The master is registered per branch, so that the channels of another branch run in user mode again.
        """
        if self.list_delay_list:
            msg = (
                "A list of delay times is not supported with KXCI, which uses one delay time for all points. Enter a "
                "single value or use the LPTlib server."
            )
            raise ValueError(msg)

        if not 0.0 <= self.list_delay_single <= KXCI_MAX_SWEEP_DELAY:
            msg = f"The list sweep delay time must be between 0 and {KXCI_MAX_SWEEP_DELAY} s with KXCI."
            raise ValueError(msg)

        communication = self.device_communication[self.identifier]
        if "List master" in communication:
            msg = "Only one channel can run a list sweep."
            raise ValueError(msg)

        communication["List master"] = self.channel
        communication["List receivers"] = {}

    def check_test_parameter(self) -> None:
        """Check that the selected parameters can run with the selected channel and port."""
        if "PMU" in self.card_name and not self.pulse_mode:
            msg = f"Select pulse mode to use the PMU channel {self.channel}."
            raise ValueError(msg)

        if self.pulse_mode:
            if "PMU" not in self.card_name:
                msg = f"Pulse mode needs a PMU channel, not {self.channel}."
                raise ValueError(msg)
            if self.command_set != "LPTlib":
                msg = "Pulse mode is only supported with the LPTlib server."
                raise ValueError(msg)
            if float(self.pulse_width) >= float(self.pulse_period):
                msg = f"Pulse width {self.pulse_width} s must be smaller than the pulse period {self.pulse_period} s."
                raise ValueError(msg)
            if float(self.pulse_delay) < MIN_PULSE_DELAY:
                msg = f"Pulse delay {self.pulse_delay} s is too short. It must be at least 20 ns."
                raise ValueError(msg)

    def handle_list_sweep_parameter(self, parameter: dict[str, Any]) -> None:
        """Create the list sweep values and delays from the list sweep parameters."""
        list_sweep_type = parameter.get("ListSweepType", "Sweep")
        dual = parameter.get("ListSweepDual", False)

        if list_sweep_type == "Sweep":
            list_sweep_values = self._create_range_sweep_values(parameter, dual)

        elif list_sweep_type == "Custom":
            custom_values = parameter.get("ListSweepCustomValues", "")
            if custom_values == "":
                list_sweep_values = np.array([])
            else:
                # Remove leading and trailing quotes and commas
                custom_values = custom_values.strip('"').strip("',")
                list_sweep_values = np.array([float(value) for value in custom_values.split(",")])

        else:
            msg = f"Unknown list sweep type '{list_sweep_type}'."
            raise ValueError(msg)

        # Add the returning values in reverse order to the list
        if dual:
            list_sweep_values = np.append(list_sweep_values, list_sweep_values[::-1])

        self.list_sweep_values = list_sweep_values.tolist()

        # A single value is the delay of all points, several values are the delay of each point
        delay_values = str(parameter.get("ListSweepDelaytime", "0.0"))
        if len(delay_values.split(",")) > 1:
            self.list_delay_single = 0.0
            delay_values = delay_values.strip(",")
            self.list_delay_list = [float(value) for value in delay_values.split(",")]
        else:
            self.list_delay_single = float(delay_values)
            self.list_delay_list = []

    def _create_range_sweep_values(self, parameter: dict[str, Any], dual: bool) -> np.ndarray:
        """Return the values of a list sweep from start to end, by step width or by a number of points.

        The number of points is checked against the KXCI limit before the values are created, including the appended end
        value and the return of a dual sweep.
        """
        start = float(parameter.get("ListSweepStart", 0.0))
        end = float(parameter.get("ListSweepEnd", 1.0))
        step_points_type = parameter.get("ListSweepStepPointsType", "Step width:")
        step_points_value = float(parameter.get("ListSweepStepPointsValue", 0.1))

        if step_points_type == "Step width:":
            if step_points_value == 0 or (end - start) * step_points_value < 0:
                msg = f"The step width {step_points_value} does not lead from {start} to {end}."
                raise ValueError(msg)
            # arange creates ceil((end - start) / step) values, and the end value is appended
            point_count = max(int(np.ceil((end - start) / step_points_value)), 0) + 1
            self._check_kxci_list_length(point_count * 2 if dual else point_count)
            # Round away the float error that arange accumulates, e.g. 8.7e-19 instead of 0
            values = np.round(np.arange(start, end, step_points_value), 15)
            return np.append(values, end)  # include the end value

        if step_points_type in ("Points (lin.):", "Points (log.):"):
            point_count = int(step_points_value)
            self._check_kxci_list_length(point_count * 2 if dual else point_count)
            if step_points_type == "Points (lin.):":
                return np.linspace(start, end, point_count)
            return np.logspace(np.log10(start), np.log10(end), point_count)

        msg = f"Unknown step points type '{step_points_type}'."
        raise ValueError(msg)

    def _check_kxci_list_length(self, point_count: int) -> None:
        """Refuse a KXCI list sweep with more points than KXCI accepts, before its values are created."""
        if self.command_set == "US" and point_count > KXCI_MAX_LIST_POINTS:
            msg = f"A list sweep via KXCI can have at most {KXCI_MAX_LIST_POINTS} points, not {point_count}."
            raise ValueError(msg)

    def configure_lptlib(self) -> None:
        """Set compliance, integration and current range with LPTlib."""
        # After installing PMU cards or running the auto-configuration, the instrument may answer forcing a voltage or
        # current with "K4200Error('Cannot force when not connected.')". Running rpm_config seems to solve it.
        with contextlib.suppress(Exception):
            self.lpt.rpm_config(
                instr_id=self.card_id,
                chan=self.card_id,
                modifier=self.param.KI_RPM_PATHWAY,
                value=self.param.KI_RPM_SMU,
            )

        # return the real measured value in compliance, not an indicator value like 7.0e22
        self.lpt.setmode(self.card_id, self.param.KI_LIM_MODE, self.param.KI_VALUE)

        if self.source == "Voltage in V":
            # The instrument refuses a current compliance above the current measure range, so set auto range first
            self.lpt.rangei(self.card_id, 0)
            self.lpt.limiti(self.card_id, self.compliance)
        elif self.source == "Current in A":
            self.lpt.limitv(self.card_id, self.compliance)

        if self.speed == "Custom":
            msg = "Speed 'Custom' is only supported with KXCI."
            raise ValueError(msg)

        # LPTlib allows NPLC from 0.01 to 10, but no filter factor (only for CVU cards)
        self.lpt.setmode(self.card_id, self.param.KI_INTGPLC, SPEEDS[self.speed])

        # Current measure range
        current_range_value = CURRENT_RANGES[self.current_range]
        if "auto" in self.current_range.lower() or "limited" in self.current_range.lower():
            self.lpt.rangei(self.card_id, 0)  # auto-ranging
            if "limited" in self.current_range.lower():
                self.lpt.lorangei(self.card_id, current_range_value)  # lowest range of the auto-ranging
        else:
            self.lpt.rangei(self.card_id, current_range_value)  # fixed range

        # Range delay off
        self.lpt.setmode(self.card_id, self.param.KI_RANGE_DELAY, 0.0)

    def configure_pulse(self) -> None:
        """Set up the pulses of the PMU channel with LPTlib."""
        self.lpt.pg2_init(
            instr_id=self.card_id,
            mode_id=0,  # Standard pulse mode
        )

        self.lpt.rpm_config(
            instr_id=self.card_id,
            chan=self.pulse_channel,
            modifier=self.param.KI_RPM_PATHWAY,
            value=self.param.KI_RPM_PULSE,
        )

        self.lpt.pulse_meas_sm(
            instr_id=self.card_id,
            chan=self.pulse_channel,
            acquire_type=0,
            acquire_meas_v_ampl=1,
            acquire_meas_v_base=0,
            acquire_meas_i_ampl=1,
            acquire_meas_i_base=0,
            acquire_time_stamp=1,
            llecomp=1,
        )

        self.lpt.pulse_ranges(
            self.card_id,
            self.pulse_channel,
            v_src_range=10.0,
            v_range_type=0,
            v_range=10.0,
            i_range_type=0,
            i_range=0.2,
        )

        self.lpt.pulse_limits(
            self.card_id,
            self.pulse_channel,
            v_limit=5.0,
            i_limit=1.0,
            power_limit=10.0,
        )

        self.lpt.pulse_meas_timing(
            self.card_id,
            self.pulse_channel,
            start_percent=float(self.pulse_meas_start) / 100.0,
            stop_percent=(float(self.pulse_meas_start) + float(self.pulse_meas_duration)) / 100.0,
            num_pulses=int(self.pulse_count),
        )

        self.lpt.pulse_source_timing(
            self.card_id,
            self.pulse_channel,
            period=float(self.pulse_period),
            delay=float(self.pulse_delay),
            width=float(self.pulse_width),
            rise=float(self.pulse_rise_time),
            fall=float(self.pulse_fall_time),
        )

        self.lpt.pulse_load(
            self.card_id,
            self.pulse_channel,
            load=float(self.pulse_impedance),
        )

    def configure_list_sweep(self, array_size: int) -> None:
        """Register the result arrays of the list sweep, to be read out in parallel."""
        # Do not reset the results, as another channel may have registered its arrays already
        current_key = self.list_measurement_keys["current"]
        self.lpt.prepare_measurement("smeasi", current_key, self.card_id, array_size=array_size)

        voltage_key = self.list_measurement_keys["voltage"]
        self.lpt.prepare_measurement("smeasv", voltage_key, self.card_id, array_size=array_size)

        # Only the list master returns time stamps, as the receivers cannot change their number of returned values
        if self.list_master:
            time_key = self.list_measurement_keys["time"]
            self.lpt.prepare_measurement("smeast", time_key, self.card_id, array_size=array_size)

    def _run_kxci_list_sweep(self) -> None:
        """Define the list sweep and all other channels of the instrument in KXCI system mode and start it.

        The list master sweeps (VL/IL); every channel that registered as receiver in start() becomes a constant source
        (VC/IC); every other installed SMU is switched off, because in system mode all SMUs take part in a test.
        """
        communication = self.device_communication[self.identifier]
        receivers: dict[str, dict[str, Any]] = communication.get("List receivers", {})
        master = self.card_name[-1]

        channels: dict[str, dict[str, Any]] = {
            master: {
                "source": self.source,
                "compliance": self.compliance,
                "source_range": self._kxci_fixed_source_range(),
            },
            **receivers,
        }

        # Channel definition page: source mode 1 = voltage, 2 = current; source function 1 = VAR1, 3 = constant
        self.set_kxci_page("DE")
        for channel, setup in channels.items():
            source_mode = 1 if setup["source"] == "Voltage in V" else 2
            source_function = 1 if channel == master else 3
            self.define_kxci_channel(channel, f"V{channel}", f"I{channel}", source_mode, source_function)

        for channel in communication.get("Installed SMUs", []):
            if channel not in channels:
                self.switch_off_kxci_channel(channel)

        for channel, setup in channels.items():
            self.set_kxci_source_range(channel, setup["source_range"])

        # Source setup page
        self.set_kxci_page("SS")
        self.set_kxci_list_sweep(master, self.source, self.compliance, self.list_sweep_values)
        for channel, setup in receivers.items():
            self.set_kxci_constant_source(channel, setup["source"], setup["value"], setup["compliance"])
        self.set_kxci_sweep_delay(self.list_delay_single)
        # The list values are sourced only when the test starts in measure(), so the hold time of SweepMe! does not
        # settle them; the sweep delay is the settling time of every point, including the first
        self.set_kxci_sweep_hold_time(0.0)

        # Measurement setup page: list display mode and the measured functions. LI accepts at most 6 names, so the
        # measured quantities come first; a sourced quantity that does not fit is returned as its set value.
        measured_names = []
        sourced_names = []
        for channel, setup in channels.items():
            if setup["source"] == "Voltage in V":
                measured_names.append(f"I{channel}")
                sourced_names.append(f"V{channel}")
            else:
                measured_names.append(f"V{channel}")
                sourced_names.append(f"I{channel}")
        list_names = (measured_names + sourced_names)[:KXCI_MAX_LIST_FUNCTIONS]
        communication["List names"] = list_names

        self.set_kxci_page("SM")
        self.set_kxci_display_mode(2)
        self.set_kxci_list_functions(list_names)

        # Measurement control page
        self.set_kxci_page("MD")
        self.start_kxci_test()

    def _wait_for_kxci_list_sweep(self) -> None:
        """Wait until the last point of the list sweep is measured, as KXCI offers no service request via TCPIP.

        DO returns 0 for a point that is not measured yet. RD, which returns a single reading, was answered with ACK
        instead of a reading on a 4200A-SCS via TCPIP, so the whole list of the measured quantity is polled with DO.
        """
        list_length = len(self.list_sweep_values)
        measured_name = self._kxci_measured_name()

        # Generous upper limit: delay plus up to 1 s for integration and ranging per point
        timeout = 30.0 + list_length * (self.list_delay_single + 1.0)
        start_time = time.time()

        while not self.is_run_stopped():
            readings = self.get_kxci_readings(measured_name)
            if len(readings) >= list_length and readings[list_length - 1] != 0.0:
                return

            if time.time() - start_time > timeout:
                self.abort_kxci_test()
                msg = f"The KXCI list sweep of {list_length} points did not finish within {timeout:.0f} s."
                raise TimeoutError(msg)

            time.sleep(KXCI_LIST_POLL_INTERVAL)

        self.abort_kxci_test()

    def _read_kxci_list_sweep(self) -> list[Any]:
        """Return the lists of voltage and current (and the time stamps for the master) of a KXCI list sweep."""
        communication = self.device_communication[self.identifier]
        list_names = communication.get("List names", [])
        list_length = communication.get("List length", len(self.list_sweep_values))
        channel = self.card_name[-1]

        if self.list_master:
            set_values = list(self.list_sweep_values)
        else:
            set_values = [communication["List receivers"][channel]["value"]] * list_length

        voltage_name = f"V{channel}"
        current_name = f"I{channel}"
        voltage = self.get_kxci_readings(voltage_name) if voltage_name in list_names else set_values
        current = self.get_kxci_readings(current_name) if current_name in list_names else set_values

        if not self.list_master:
            return [voltage, current]

        time_stamps = self._kxci_time_stamps(len(voltage))
        time_stamps_zeroed = [stamp - time_stamps[0] for stamp in time_stamps] if time_stamps else []
        return [voltage, current, time_stamps, time_stamps_zeroed]

    def _kxci_time_stamps(self, list_length: int) -> list[float]:
        """Return the time stamps of the list sweep, or NaN if KXCI returns none.

        On a 4200A-SCS via TCPIP, a name with the suffix T ('V1T') was answered with ACK. The real-time example of the
        manual uses the channel name instead ('CH1T'), so that is tried first. The time stamps are an addition to the
        measured lists, so a missing one must not stop the run.
        """
        channel = self.card_name[-1]
        for timestamp_name in (f"CH{channel}T", self._kxci_measured_name() + "T"):
            try:
                time_stamps = self.get_kxci_readings(timestamp_name)
            except ValueError:
                continue
            if len(time_stamps) == list_length:
                return time_stamps

        debug("Warning: KXCI returned no time stamps for the list sweep. Returning NaN instead.")
        return [float("nan")] * list_length

    def _kxci_measured_name(self) -> str:
        """Return the KXCI name of the quantity this channel measures: the current of a voltage source and v.v."""
        channel = self.card_name[-1]
        return f"I{channel}" if self.source == "Voltage in V" else f"V{channel}"

    def _kxci_fixed_source_range(self) -> float:
        """Return the fixed source range in A for a current source with a 'Fixed' range KXCI has, else 0 (auto range).

        A fixed range KXCI does not have (below 100 nA) falls back to auto range, as in configure_kxci().
        """
        range_name = self.current_range.removeprefix("Fixed").strip()
        if (
            self.source == "Current in A"
            and self.current_range.startswith("Fixed")
            and range_name in KXCI_CURRENT_RANGE_INDEX
        ):
            return float(CURRENT_RANGES[self.current_range])
        return 0.0

    @staticmethod
    def _kxci_current_range_index(current_range: str) -> int:
        """Return the KXCI index of a fixed current range such as 'Fixed 100 µA', or 0 (auto) if KXCI has none."""
        range_name = current_range.removeprefix("Fixed").strip()
        if range_name in KXCI_CURRENT_RANGE_INDEX:
            return KXCI_CURRENT_RANGE_INDEX[range_name]

        debug(f"Warning: Current range {current_range} is not supported with KXCI. Using auto range instead.")
        return 0

    def _installed_smu_channels(self) -> list[str]:
        """Return the channel numbers of the installed SMUs from *OPT?, e.g. ['1', '2'] for 'SMU1,HPSMUPA2,CVU1'."""
        channels = []
        for slot in self.get_options().split(","):
            match = re.fullmatch(r"(?:HP)?SMU(?:PA)?(\d)", slot.strip())
            if match:
                channels.append(match.group(1))
        return channels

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

    def require_kxci(self) -> None:
        """Raise if the driver is not connected through KXCI, as the KXCI commands need the port."""
        if self.command_set != "US":
            msg = "This command needs a KXCI connection (GPIB or LAN port), not the LPTlib server."
            raise RuntimeError(msg)

    def _read_acknowledgement(self) -> None:
        """Read the answer KXCI sends to every command over LAN; GPIB sends none."""
        if self.port_string.startswith("TCPIP"):
            self.port.read()

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands (KXCI)

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification (*IDN?)."""
        self.require_kxci()
        return self.port.query("*IDN?")

    @command(returns=("options",), reads="state")
    def get_options(self) -> str:
        """Return the installed options (*OPT?)."""
        self.require_kxci()
        return self.port.query("*OPT?")

    @command
    def set_command_mode(self, command_mode: CommandMode) -> None:
        """Set the command mode: user mode (US) or user library (UL)."""
        self.require_kxci()
        self.port.write(f"{command_mode}")
        self._read_acknowledgement()

    @command
    def enable_user_mode(self) -> None:
        """Switch to user mode (US)."""
        self.require_kxci()
        self.port.write("US")
        self._read_acknowledgement()

    @command
    def set_resolution(self, resolution: int) -> None:
        """Set the number of digits of the readings."""
        self.require_kxci()
        self.port.write(f"RS {int(resolution)}")
        self._read_acknowledgement()

    @command
    def set_current_range(self, channel: SmuChannel, current_range_index: int, compliance: float) -> None:
        """Set a fixed current measure range by its index (3 100 nA ... 9 100 mA, 0 auto), together with the compliance.

        When the channel sources a voltage, setting the voltage overwrites the compliance.
        """
        self.require_kxci()
        self.port.write(f"RI {channel}, {current_range_index}, {compliance}")
        self._read_acknowledgement()

    @command
    def set_current_range_limited(self, channel: SmuChannel, lowest_current_range: Amperes) -> None:
        """Set the lowest current range the auto range of the channel uses."""
        self.require_kxci()
        # 0 (auto range) is sent as an integer, as before the conversion of the argument to float
        lowest = 0 if lowest_current_range == 0 else lowest_current_range
        self.port.write(f"RG {channel}, {lowest}")
        self._read_acknowledgement()

    @command
    def switch_off(self, channel: SmuChannel) -> None:
        """Switch the channel off (DV without arguments)."""
        self.require_kxci()
        self.port.write(f"DV{channel}")
        self._read_acknowledgement()

    @command
    def clear_buffer(self) -> None:
        """Clear the reading buffer."""
        self.require_kxci()
        self.port.write("BC")
        self._read_acknowledgement()

    @command
    def set_to_4200(self) -> None:
        """Use the 4200A command set (not the 4145 emulation) for this session."""
        self.require_kxci()
        # First parameter: 0 - 4145 emulation, 1 - 4200A; second: 0 - this session only, 1 - permanently (KCON)
        self.port.write("EM 1,0")
        self._read_acknowledgement()

    @command
    def set_data_service(self) -> None:
        """Enable the data ready service request, to wait for operations to complete before reading data."""
        self.require_kxci()
        self.port.write("DR0")
        self._read_acknowledgement()

    @command
    def set_speed_mode(
        self,
        speed: Speed,
        delay_factor: Factor = 1.0,
        filter_factor: Factor = 1.0,
        ad_integration_time: Nplc = 1.0,
    ) -> None:
        """Set the integration speed: Fast (= Short, 0.1 PLC), Medium (1 PLC), Slow (= Long, 10 PLC) or Custom.

        Only Custom uses the delay factor, the filter factor and the A/D integration time.
        """
        self.require_kxci()
        if speed == "Custom":
            self.port.write(f"IT4, {delay_factor}, {filter_factor}, {ad_integration_time}")
        else:
            self.port.write("IT" + KXCI_SPEEDS[speed.lower()])
        self._read_acknowledgement()

    @command
    def set_current(
        self,
        channel: SmuChannel,
        current_source_range: int,
        current: Amperes,
        voltage_compliance: Volts,
    ) -> None:
        """Source a current, with the source range index (0 auto, 3 100 nA ... 9 100 mA) and the voltage compliance.

        Source range indices: 0 auto, 1 1 nA, 2 10 nA (both with preamplifier), 3 100 nA, 4 1 uA, 5 10 uA, 6 100 uA,
        7 1 mA, 8 10 mA, 9 100 mA, 10 1 A (4210 or 4211-SMU only), 11 1 pA, 12 10 pA, 13 100 pA (with preamplifier).
        """
        self.require_kxci()
        self.port.write(f"DI{channel}, {current_source_range}, {current}, {voltage_compliance}")
        self._read_acknowledgement()

    @command
    def set_voltage(
        self,
        channel: SmuChannel,
        voltage_source_range: int,
        voltage: Volts,
        current_compliance: Amperes,
    ) -> None:
        """Source a voltage, with the source range index (0 auto, 1 20 V, 2 200 V) and the current compliance."""
        self.require_kxci()
        self.port.write(f"DV{channel}, {voltage_source_range}, {voltage}, {current_compliance}")
        self._read_acknowledgement()

    @command(returns=("voltage",), reads="last")
    def get_voltage(self, channel: SmuChannel) -> Volts:
        """Return the voltage of the last source-measure cycle; NaN on overflow or when already read."""
        self.require_kxci()
        answer = self.port.query(f"TV{channel}")
        self.reading_status = answer[0]
        voltage = float(answer[3:])
        return float("nan") if voltage > OVERFLOW_VALUE else voltage

    @command(returns=("current",), reads="last")
    def get_current(self, channel: SmuChannel) -> Amperes:
        """Return the current of the last source-measure cycle; NaN on overflow or when already read."""
        self.require_kxci()
        answer = self.port.query(f"TI{channel}")
        self.reading_status = answer[0]
        current = float(answer[3:])
        return float("nan") if current > OVERFLOW_VALUE else current

    # KXCI system mode, used for list sweeps

    @command
    def set_kxci_page(self, page: Literal["DE", "SS", "SM", "MD"]) -> None:
        """Select a page of the KXCI system mode: DE (channels), SS (sources), SM (measurement), MD (control)."""
        self.require_kxci()
        self.port.write(page)
        self._read_acknowledgement()

    @command
    def define_kxci_channel(
        self,
        channel: SmuChannel,
        voltage_name: str,
        current_name: str,
        source_mode: int,
        source_function: int,
    ) -> None:
        """Define an SMU channel on the DE page (CH).

        Source mode: 1 voltage, 2 current, 3 common. Source function: 1 VAR1, 2 VAR2, 3 constant, 4 VAR1'.
        """
        self.require_kxci()
        self.port.write(f"CH{channel},'{voltage_name}','{current_name}',{source_mode},{source_function}")
        self._read_acknowledgement()

    @command
    def switch_off_kxci_channel(self, channel: SmuChannel) -> None:
        """Remove an SMU channel from the test on the DE page (CH without parameters)."""
        self.require_kxci()
        self.port.write(f"CH{channel}")
        self._read_acknowledgement()

    @command
    def set_kxci_source_range(self, channel: SmuChannel, source_range: Amperes) -> None:
        """Set a fixed source range on any system mode page (SR); 0 is auto range."""
        self.require_kxci()
        self.port.write(f"SR {channel}, {format_kxci_number(source_range)}")
        self._read_acknowledgement()

    @command
    def set_kxci_list_sweep(
        self,
        channel: SmuChannel,
        list_source: str,
        list_compliance: float,
        list_values: list[float],
    ) -> None:
        """Set up the list sweep of the master channel on the SS page (VL or IL, master mode 1).

        The list source is "Voltage in V" (VL) or "Current in A" (IL); the compliance is in the other quantity.
        """
        self.require_kxci()
        list_command = "VL" if list_source == "Voltage in V" else "IL"
        values = ",".join(format_kxci_number(value) for value in list_values)
        self.port.write(f"{list_command}{channel},1,{format_kxci_number(list_compliance)},{values}")
        self._read_acknowledgement()

    @command
    def set_kxci_constant_source(
        self,
        channel: SmuChannel,
        constant_source: str,
        constant_value: float,
        constant_compliance: float,
    ) -> None:
        """Set a channel to a constant voltage or current on the SS page (VC or IC).

        The constant source is "Voltage in V" (VC) or "Current in A" (IC); the compliance is in the other quantity.
        """
        self.require_kxci()
        source_command = "VC" if constant_source == "Voltage in V" else "IC"
        value = format_kxci_number(constant_value)
        self.port.write(f"{source_command}{channel},{value},{format_kxci_number(constant_compliance)}")
        self._read_acknowledgement()

    @command
    def set_kxci_sweep_delay(self, delay: SweepDelay) -> None:
        """Set the delay between setting a sweep step and measuring it on the SS page (DT)."""
        self.require_kxci()
        self.port.write(f"DT {format_kxci_number(delay)}")
        self._read_acknowledgement()

    @command
    def set_kxci_sweep_hold_time(self, hold_time: Seconds) -> None:
        """Set the hold time before the first sweep step on the SS page (HT)."""
        self.require_kxci()
        self.port.write(f"HT {format_kxci_number(hold_time)}")
        self._read_acknowledgement()

    @command
    def set_kxci_display_mode(self, display_mode: Literal[1, 2]) -> None:
        """Select the display mode on the SM page (DM): 1 graphics, 2 list."""
        self.require_kxci()
        self.port.write(f"DM{display_mode}")
        self._read_acknowledgement()

    @command
    def set_kxci_list_functions(self, names: list[str]) -> None:
        """Select the voltages and currents (by their CH names) that are measured in list display mode (LI)."""
        self.require_kxci()
        self.port.write("LI " + ",".join(f"'{name}'" for name in names))
        self._read_acknowledgement()

    @command
    def start_kxci_test(self) -> None:
        """Run a single trigger test into the cleared buffer on the MD page (ME1)."""
        self.require_kxci()
        self.port.write("ME1")
        self._read_acknowledgement()

    @command
    def abort_kxci_test(self) -> None:
        """Abort a running test (ME4)."""
        self.require_kxci()
        self.port.write("ME4")
        self._read_acknowledgement()

    @command(returns=("readings",), reads="last")
    def get_kxci_readings(self, name: str) -> list[float]:
        """Return all readings of the named function (DO), 0 for a point not measured yet.

        Via TCPIP, KXCI answers a command that it does not accept as a data query with ACK instead of the data.
        """
        self.require_kxci()
        answer = self.port.query(f"DO '{name}'")
        if answer.strip() == "ACK":
            msg = f"KXCI answered DO '{name}' with ACK instead of readings. See the KXCI console on the 4200-SCS."
            raise ValueError(msg)
        return [parse_kxci_number(reading) for reading in answer.split(",") if reading.strip()]
