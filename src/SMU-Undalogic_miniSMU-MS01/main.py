# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2026 Undalogic Ltd, SweepMe! GmbH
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
# * Instrument: Undalogic miniSMU MS01

"""Driver for the Undalogic miniSMU MS01, a dual-channel USB and WiFi source measure unit."""

from __future__ import annotations

import json
import math
import re
import time
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Label, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# What the communication commands take and answer (checked by @command on every call)
Channel = Annotated[int, Selector(), Range(1, 2)]
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Celsius = Annotated[float, Unit("°C")]
SourceCurrent = Annotated[Amperes, Range(-0.18, 0.18)]  # the 180 mA range is the largest
SourceMode = Literal["FVMI", "FIMV"]
ComplianceMode = Literal["Voltage in V", "Current in A"]
VoltageRange = Literal["AUTO", "LOW", "HIGH"]
CurrentRangeIndex = Annotated[int, Range(0, 4), Label("Current range index")]
OversamplingRatio = Annotated[int, Range(0, 15), Label("Oversampling ratio")]
SweepPoints = Annotated[int, Range(1, 1000)]
DwellTime = Annotated[int, Unit("ms"), Range(0, 10000), Label("Dwell time")]
SweepFormat = Literal["CSV", "JSON"]

# Limits the run checks before anything is sent (the sourced voltage is +/-12 V, the largest current range 180 mA)
MAX_SOURCE_VOLTAGE_V = 12.0
MAX_SOURCE_CURRENT_A = 0.18
CHANNELS = (1, 2)

# Current range indices mapped to their maximum current magnitude in amperes
CURRENT_RANGE_LIMITS = {
    0: 1e-6,  # Range 0: +/- 1 uA
    1: 25e-6,  # Range 1: +/- 25 uA
    2: 650e-6,  # Range 2: +/- 650 uA
    3: 15e-3,  # Range 3: +/- 15 mA
    4: 180e-3,  # Range 4: +/- 180 mA
}


class Device(EmptyDevice):
    """Driver for the Undalogic miniSMU MS01 dual-channel source measure unit.

    Supports voltage and current sourcing with measurement, hardware-accelerated
    I-V sweeps, 4-wire Kelvin sensing, and both USB and WiFi connectivity.
    """

    def __init__(self) -> None:
        """Set the return values, the port and the driver's own state."""
        super().__init__()

        self.shortname = "miniSMU"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM", "TCPIP"]
        self.port_properties = {
            "timeout": 1,
            "baudrate": 115200,
            "EOL": "\n",
            # Firmware TCP parser uses strcmp() without stripping, so writes must
            # carry no terminator. Responses still include \n over both transports.
            "TCPIP_EOLwrite": "",
            "TCPIP_EOLread": "\n",
        }

        # Source mode command mapping
        self.source_modes: dict[str, str] = {
            "Voltage in V": "FVMI",
            "Current in A": "FIMV",
        }

        # Source set commands per mode
        self.source_commands: dict[str, str] = {
            "Voltage in V": "VOLT",
            "Current in A": "CURR",
        }

        # Voltage range mapping
        self.voltage_ranges: dict[str, str] = {
            "Auto": "AUTO",
            "Low": "LOW",
            "High": "HIGH",
        }

        # Current range mapping (display name -> range index)
        self.current_ranges: dict[str, int] = {
            "Auto": -1,
            "1 uA": 0,
            "25 uA": 1,
            "650 uA": 2,
            "15 mA": 3,
            "180 mA": 4,
        }

        # Raw GUI selection as the module passes it
        self.gui_parameters: dict[str, Any] = {}

        # State
        self.source: str = "Voltage in V"
        self.channel: int = 1
        self.compliance: float = 0.01
        self.voltage_range: str = "Auto"
        self.current_range: str = "Auto"
        self.oversampling: int = 0
        self.four_wire: bool = False
        self.four_wire_was_enabled: bool = False

        # List sweep state
        self.use_list_sweep: bool = False
        self.listsweep_start: float = 0.0
        self.listsweep_end: float = 1.0
        self.listsweep_points: int = 100
        self.listsweep_dwell_ms: int = 50
        # Sweep points configured per channel by set_sweep_parameters; get_sweep_data reads
        # that many lines for the channel it is asked about
        self._sweep_points: dict[int, int] = {}

        # Measurement result buffer
        self._measured_voltage: float = 0.0
        self._measured_current: float = 0.0
        self._sweep_voltages: np.ndarray = np.array([])
        self._sweep_currents: np.ndarray = np.array([])
        self._sweep_timestamps: np.ndarray = np.array([])

        # The firmware autoranger converges across a large setpoint step over
        # several MEAS calls (down-steps are debounced to one range per call),
        # and the output stage needs time to slew. Without an explicit settle
        # pass, the points right after a large step report the wrong-range
        # zero floor (~1e-5 A on the 180 mA range) or clipped transients.
        #
        # Two triggers cover all observed cases:
        #  - _needs_first_apply_settle: armed in configure()/poweron() for the
        #    first apply of a pass.
        #  - a large jump between consecutive setpoints: SweepMe! repeats
        #    sweeps with NO lifecycle call in between (apply(2.5) is followed
        #    directly by apply(0.0)), so the wrap can only be detected from
        #    the setpoint sequence itself.
        self._needs_first_apply_settle: bool = True
        self._last_applied_value: float | None = None

    # --- GUI interaction -------------------------------------------------------

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields of the SMU module with their defaults.

        Uses the SMU module's built-in GUI fields where possible:
        - "Range" for current measurement ranges
        - "RangeVoltage" for voltage source ranges
        - "Compliance", "4wire", "Channel" are standard SMU keys
        - "Oversampling" is miniSMU-specific (custom parameter)
        """
        return {
            "SweepMode": ["Voltage in V", "Current in A"],
            "Channel": ["1", "2"],
            "Compliance": parameters.get("Compliance", 0.01),
            "RangeVoltage": list(self.voltage_ranges.keys()),
            "Range": list(self.current_ranges.keys()),
            "4wire": False,
            "Oversampling": [str(i) for i in range(16)],
            # List sweep parameters for hardware I-V sweep
            "ListSweepCheck": True,
            "ListSweepType": ["Sweep"],
            "ListSweepStart": 0.0,
            "ListSweepEnd": 1.0,
            "ListSweepStepPointsType": ["Points (lin.):"],
            "ListSweepStepPointsValue": 100,
            "ListSweepDual": False,
            "ListSweepHoldtime": 0.05,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Keep the user's selections and set the returned variables, which depend on the list sweep.

        The numbers are converted in _convert_gui_parameters, since the dict may hold empty fields here.
        """
        self.gui_parameters = parameters

        self.port_string = str(parameters.get("Port", ""))

        # Determine if using list sweep
        self.sweepvalue = parameters.get("SweepValue", "SweepEditor")
        self.use_list_sweep = self.sweepvalue == "List sweep"

        if self.use_list_sweep:
            self.variables = ["Voltage", "Current", "Timestamp"]
            self.units = ["V", "A", "s"]
            self.plottype = [True, True, True]
            self.savetype = [True, True, True]
        else:
            self.variables = ["Voltage", "Current"]
            self.units = ["V", "A"]
            self.plottype = [True, True]
            self.savetype = [True, True]

    def _number(self, key: str, default: float) -> float:
        """Return a number field of the GUI; an entry that is no number stops with a message for the user."""
        value = self.gui_parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"The field '{key}' must be a number, not '{value}'."
            raise ValueError(msg) from None

    @staticmethod
    def _lookup[T](options: dict[str, T], key: str, name: str) -> T:
        """Return the entry of a selection; a label that is not offered stops with the labels that are."""
        if key not in options:
            msg = f"The {name} '{key}' is not available. Choose one of: {', '.join(options)}."
            raise ValueError(msg)
        return options[key]

    def _check_source_value(self, value: float, name: str) -> None:
        """Refuse a value to source that is no finite number or beyond what the selected source mode can output."""
        if self.source == "Voltage in V":
            limit, unit = MAX_SOURCE_VOLTAGE_V, "V"
        else:
            limit, unit = MAX_SOURCE_CURRENT_A, "A"
        if not math.isfinite(value) or abs(value) > limit:
            msg = f"The {name} {value} {unit} is outside the range of the miniSMU: -{limit} {unit} ... {limit} {unit}."
            raise ValueError(msg)

    def _check_compliance(self) -> None:
        """Refuse a compliance that is negative or larger than the instrument can limit to."""
        if self.source == "Voltage in V":
            limit, unit, quantity = MAX_SOURCE_CURRENT_A, "A", "current"
        else:
            limit, unit, quantity = MAX_SOURCE_VOLTAGE_V, "V", "voltage"
        if not 0 <= self.compliance <= limit:
            msg = f"The {quantity} compliance {self.compliance} {unit} must be between 0 {unit} and {limit} {unit}."
            raise ValueError(msg)

    def _convert_gui_parameters(self) -> None:
        """Convert the selections kept by apply_gui_parameters into the typed attributes the run uses."""
        parameters = self.gui_parameters

        self.source = str(parameters.get("SweepMode", "Voltage in V"))
        self.channel = int(self._number("Channel", 1))
        if self.channel not in CHANNELS:
            msg = f"The channel {self.channel} does not exist. The miniSMU has the channels 1 and 2."
            raise ValueError(msg)
        self.compliance = self._number("Compliance", 0.01)
        self.voltage_range = str(parameters.get("RangeVoltage", "Auto"))
        self.current_range = str(parameters.get("Range", "Auto"))
        self.oversampling = int(self._number("Oversampling", 0))
        self.four_wire = bool(parameters.get("4wire", False))

        if self.use_list_sweep:
            self.listsweep_start = self._number("ListSweepStart", 0.0)
            self.listsweep_end = self._number("ListSweepEnd", 1.0)
            self.listsweep_points = int(self._number("ListSweepStepPointsValue", 100))
            self.listsweep_dwell_ms = int(self._number("ListSweepHoldtime", 0.05) * 1000)

    # --- Connection management -------------------------------------------------

    def apply_selectors(self, channel: int) -> None:
        """Take over the channel a bench entry binds, so that the stages act on it (Instrument Control)."""
        self.channel = int(channel)

    def connect(self) -> None:
        """Open a connection to the miniSMU and verify the device identity.

        The SweepMe! port manager handles both USB (COM) and WiFi (TCPIP)
        connections automatically based on the user's port selection.
        """
        identity = self.get_identification()
        if "miniSMU" not in identity and "MS01" not in identity:
            msg = (
                f"The instrument on this port answered {identity!r}, which is not an Undalogic miniSMU MS01. "
                f"Please check the selected port."
            )
            raise ValueError(msg)

    # --- Standard semantic functions -------------------------------------------

    def initialize(self) -> None:
        """Validate settings and set up the operating mode once per run.

        Sets the source mode (FVMI/FIMV) and optionally enables 4-wire mode.
        Settings that the user can change during a running sequence (ranges,
        oversampling, compliance) are applied in configure() instead.
        """
        self._convert_gui_parameters()

        # Validate 4-wire mode constraints
        if self.four_wire and self.channel != 1:
            msg = "4-wire mode is only available on Channel 1 (CH1 forces, CH2 senses)."
            raise ValueError(msg)

        # Set source mode
        self.set_source_mode(self.channel, self._lookup(self.source_modes, self.source, "sweep mode"))

        # Enable 4-wire Kelvin mode if requested
        if self.four_wire:
            self.set_four_wire(True)
            self.four_wire_was_enabled = True

    def deinitialize(self) -> None:
        """Restore the miniSMU to a safe default state."""
        try:
            # Disable 4-wire mode if we enabled it
            if self.four_wire_was_enabled:
                self.set_four_wire(False)
        finally:
            # Re-enable autoranging even if leaving 4-wire mode failed; the error still propagates.
            # Not for a channel the miniSMU does not have: the run was refused for it in the first place.
            if self.channel in CHANNELS:
                self.set_current_autorange(self.channel, True)

    def configure(self) -> None:
        """Apply the measurement settings for the current pass.

        Ranges, oversampling, and compliance live here (not in initialize)
        so SweepMe! re-applies them whenever they change during a running
        sequence, e.g. a compliance limit driven by a GUI widget via the
        parameter syntax. For list sweep mode, additionally uploads the
        hardware sweep configuration to the device.
        """
        self._convert_gui_parameters()

        # Validate the list sweep parameters here, so that values changed during a run are checked too
        if self.use_list_sweep:
            if self.source == "Current in A":
                msg = (
                    "The onboard hardware I-V sweep only supports voltage sourcing. "
                    "Please use 'Voltage in V' mode with List Sweep, or switch to "
                    "the standard SweepEditor for current sweeps."
                )
                raise ValueError(msg)
            if self.listsweep_points < 1 or self.listsweep_points > 1000:
                msg = f"The number of sweep points must be between 1 and 1000, not {self.listsweep_points}."
                raise ValueError(msg)
            if self.listsweep_dwell_ms < 0 or self.listsweep_dwell_ms > 10000:
                msg = f"The sweep dwell time must be between 0 and 10000 ms, not {self.listsweep_dwell_ms} ms."
                raise ValueError(msg)

        # Look up the selections before anything is sent, so that a wrong one stops the run without half a setup
        voltage_range = self._lookup(self.voltage_ranges, self.voltage_range, "voltage range")
        range_idx = self._lookup(self.current_ranges, self.current_range, "current range")
        self._check_compliance()
        if self.use_list_sweep:
            self._check_source_value(self.listsweep_start, "sweep start voltage")
            self._check_source_value(self.listsweep_end, "sweep end voltage")

        # Re-arm the settle pass for the first apply of this pass, and drop
        # the setpoint history so the large-step detector starts fresh.
        self._needs_first_apply_settle = True
        self._last_applied_value = None

        # Configure voltage range
        self.set_voltage_range_cmd(self.channel, voltage_range)

        # Configure current range
        if range_idx == -1:
            self.set_current_autorange(self.channel, True)
        else:
            self.set_current_autorange(self.channel, False)
            self.set_current_range_cmd(self.channel, range_idx)

        # Set oversampling ratio
        self.set_oversampling(self.channel, self.oversampling)

        # Set compliance / protection limits
        self.set_compliance(self.channel, self.compliance, self.source)

        if self.use_list_sweep:
            self.set_sweep_parameters(
                self.channel,
                self.listsweep_start,
                self.listsweep_end,
                self.listsweep_points,
                self.listsweep_dwell_ms,
            )

    def poweron(self) -> None:
        """Enable the output of the selected channel."""
        self.set_output(self.channel, True)
        self._needs_first_apply_settle = True
        self._last_applied_value = None

    def poweroff(self) -> None:
        """Disable the output of the selected channel."""
        self.set_output(self.channel, False)

    def apply(self) -> None:
        """Apply the current sweep value to the source.

        Sets the voltage or current depending on the selected sweep mode.
        Not called during list sweep mode.
        """
        if self.use_list_sweep:
            return

        # A setpoint jump big enough to plausibly cross multiple current
        # ranges (e.g. the 2.5 V -> 0 V wrap when SweepMe! repeats a sweep
        # without any lifecycle call, or a +2.5 V -> -2.5 V polarity flip)
        # needs the same settle pass as the first apply of a run. Normal
        # sweep steps stay well below this threshold, so mid-sweep timing is
        # unaffected. In current mode the setpoint never steps this far
        # (ranges end at 180 mA) and FIMV sets its range from the setpoint
        # anyway, so the detector is effectively voltage-mode only.
        LARGE_SETPOINT_STEP = 0.5

        value = float(self.value)
        self._check_source_value(value, "sweep value")
        large_step = (
            self._last_applied_value is not None and abs(value - self._last_applied_value) >= LARGE_SETPOINT_STEP
        )

        if self.source == "Voltage in V":
            self.set_voltage(self.channel, value)
        else:
            self.set_current(self.channel, value)

        if self._needs_first_apply_settle or large_step:
            self._settle_after_initial_step()
            self._needs_first_apply_settle = False

        self._last_applied_value = value

    def _settle_after_initial_step(self) -> None:
        """Absorb the source/autorange transient after a large setpoint step.

        The firmware autoranger steps down at most one current range per
        measurement call and (as of FW 1.4.6) debounces each down-step over
        several consecutive low readings. After a large downward step - e.g.
        a repetition starting at 0 V right after the previous sweep ended at
        high current - the first readings are taken on a too-coarse range and
        report that range's zero-current floor (~1e-5 A on the 180 mA range)
        instead of the true current.

        Discard readings until the autoranger has converged. The reading
        plateaus for a few calls while each down-step debounces, so two
        similar consecutive reads do NOT mean converged; convergence is "no
        further drop over the last STABLE_WINDOW reads". Readings below
        CONVERGED_FLOOR_A count as stable outright: noise at the bottom
        ranges spans several decades (5e-12..1e-9 A observed), so the
        relative-improvement test alone would keep "improving" forever
        there. The floor sits between the range-2 zero offset (~2e-8 A) and
        the range-1 noise (~5e-10 A), so it can only trigger once the
        autoranger has reached the bottom ranges, where the reading is
        honest. Worst case (180 mA range walking down to 1 uA with a
        debounce of 3) is ~12 walk-down reads plus the confirmation window;
        readings already on the correct range exit after STABLE_WINDOW + 1
        reads.
        """
        SETTLE_DELAY_S = 0.1
        MAX_WARMUP_READS = 18
        STABLE_WINDOW = 4  # must exceed the firmware range-down debounce (3)
        IMPROVEMENT_FACTOR = 2.0  # drop by more than this = still converging
        CONVERGED_FLOOR_A = 5e-9  # below this the bottom ranges are reached

        time.sleep(SETTLE_DELAY_S)

        lowest = float("inf")
        stable_reads = 0
        for _ in range(MAX_WARMUP_READS):
            if self.is_run_stopped():
                return
            try:
                _, current = self.get_voltage_and_current(self.channel)
            except Exception:
                return

            magnitude = abs(current)
            if magnitude >= CONVERGED_FLOOR_A and magnitude < lowest / IMPROVEMENT_FACTOR:
                # Reading dropped well below anything seen so far: the
                # autoranger is still walking down through range floors.
                lowest = magnitude
                stable_reads = 0
            else:
                stable_reads += 1
                if stable_reads >= STABLE_WINDOW:
                    return

    def measure(self) -> None:
        """Trigger a measurement or execute a hardware sweep.

        In normal mode, sends an atomic voltage+current query.
        In list sweep mode, executes the onboard sweep and polls until complete.
        """
        if self.use_list_sweep:
            # Prime the source and the firmware autoranger before EXECUTE.
            # The onboard sweep starts measuring at point 0 immediately, with
            # no margin for the autoranger to converge (it moves at most one
            # current range per measurement, and down-steps are debounced).
            # Manually setting the start voltage and discarding reads until
            # the reading stabilizes gets both the output and the autoranger
            # to the correct state, so point 0 captures clean data instead of
            # the transient/clipped/wrong-range-floor values seen otherwise.
            self.set_voltage(self.channel, self.listsweep_start)
            self._settle_after_initial_step()

            self.execute_sweep(self.channel)

            # Poll for completion with a generous timeout derived from sweep
            # parameters plus overhead.
            expected_duration_s = (self.listsweep_points * self.listsweep_dwell_ms) / 1000.0
            timeout_s = expected_duration_s + 30.0
            start_time = time.time()

            while True:
                if self.is_run_stopped():
                    # Tell the device to stop so the next sweep starts from a
                    # clean state; otherwise a half-finished run can leave stale
                    # data in the onboard buffer.
                    try:
                        self.abort_sweep(self.channel)
                    except Exception:
                        pass
                    return

                elapsed = time.time() - start_time
                if elapsed > timeout_s:
                    msg = (
                        f"Hardware I-V sweep timed out after {elapsed:.1f} s "
                        f"(expected ~{expected_duration_s:.1f} s). "
                        f"Device may be unresponsive."
                    )
                    raise TimeoutError(msg)

                status_str = self.get_sweep_status(self.channel)
                parts = status_str.split(",")
                status = parts[0] if parts else ""

                if status == "COMPLETED":
                    break
                if status == "ABORTED":
                    msg = "Hardware I-V sweep was aborted."
                    raise RuntimeError(msg)
                if status == "RUNNING":
                    time.sleep(0.1)
                else:
                    msg = f"Unexpected sweep status '{status}' (full response: '{status_str}')."
                    raise RuntimeError(msg)
        else:
            voltage, current = self.get_voltage_and_current(self.channel)
            self._measured_voltage = voltage
            self._measured_current = current

    def call(self) -> list:
        """Return measured data.

        In normal mode, returns [voltage, current].
        In list sweep mode, retrieves CSV sweep data from the device and returns
        [voltage_array, current_array, timestamp_array].

        Returns:
            List of measurement values matching the defined variables.
        """
        if self.use_list_sweep:
            raw_data = self.get_sweep_data(self.channel)

            timestamps: list[float] = []
            voltages: list[float] = []
            currents: list[float] = []
            for line in raw_data.splitlines():
                parts = line.strip().split(",")
                if len(parts) != 3:
                    # CSV is line-framed, so a malformed line only loses one
                    # point; skip and keep parsing rather than aborting.
                    continue
                try:
                    t = float(parts[0]) / 1000000.0
                    v = float(parts[1])
                    i = float(parts[2])
                except ValueError:
                    continue
                timestamps.append(t)
                voltages.append(v)
                currents.append(i)

            if not timestamps:
                msg = "The sweep data answer of the device contained no readable points."
                raise RuntimeError(msg)

            self._sweep_voltages = np.array(voltages)
            self._sweep_currents = np.array(currents)
            self._sweep_timestamps = np.array(timestamps)

            return [self._sweep_voltages, self._sweep_currents, self._sweep_timestamps]
        return [self._measured_voltage, self._measured_current]

    # --- Communication layer ---------------------------------------------------

    def _send_command(self, command: str) -> str:
        """Send a command to the device and return the response.

        Uses the SweepMe! port manager for both USB (COM) and WiFi (TCPIP)
        connections. The port manager handles EOL differences between the two
        transports via the port_properties configured in __init__.

        The miniSMU may return chunked JSON responses that span multiple reads,
        so non-trivial responses are accumulated by _read_response.

        Args:
            command: Command string to send (e.g. "SOUR1:VOLT 3.3" or "MEAS1:VOLT?").

        Returns:
            Response string from the device.
        """
        self.port.write(command)
        return self._read_response(command)

    def _read_response(self, command: str) -> str:
        """Read the device response, handling chunked JSON data.

        The miniSMU may split large JSON responses (e.g. sweep data, WiFi status)
        across multiple packets. This method accumulates chunks until a complete
        JSON object is received or a timeout is reached.

        Args:
            command: Original command sent (used to detect expected response type).

        Returns:
            Complete response string from the device.
        """
        initial_response = self.port.read()

        # Simple non-JSON responses can be returned immediately. Account for any
        # leading whitespace the transport may introduce so JSON is not missed.
        stripped_initial = initial_response.lstrip()
        if not stripped_initial.startswith("{") and not stripped_initial.startswith("["):
            return initial_response

        # JSON response - may need to accumulate chunks
        response_buffer = [initial_response]
        current_response = initial_response

        if self._is_likely_complete_json(current_response):
            try:
                json.loads(current_response)
                return current_response
            except json.JSONDecodeError:
                pass

        # Read additional chunks until complete or timeout
        max_timeout_iterations = 10
        timeout_count = 0

        while timeout_count < max_timeout_iterations:
            if self.is_run_stopped():
                return "".join(response_buffer)

            try:
                chunk = self.port.read()
                if chunk:
                    # Append every non-empty chunk. Whitespace (including inter-
                    # chunk newlines) is part of the payload structure and
                    # dropping it can silently corrupt the reassembled JSON.
                    if self._is_valid_chunk(chunk):
                        response_buffer.append(chunk)
                    timeout_count = 0

                    current_response = "".join(response_buffer)

                    # Only attempt json.loads when braces/brackets balance,
                    # avoiding redundant parsing on every chunk.
                    if not self._is_likely_complete_json(current_response):
                        continue

                    try:
                        json.loads(current_response)
                        return current_response
                    except json.JSONDecodeError:
                        # Only run the cleanup pass once structure looks complete
                        # but parsing still fails - a known-corruption signature.
                        cleaned = self._clean_json_response(current_response)
                        if cleaned != current_response:
                            try:
                                json.loads(cleaned)
                                return cleaned
                            except json.JSONDecodeError:
                                pass
                        continue
                else:
                    timeout_count += 1
            except Exception:
                timeout_count += 1

        # Final attempt
        final_response = "".join(response_buffer)
        stripped_final = final_response.lstrip()
        if stripped_final.startswith("{") or stripped_final.startswith("["):
            try:
                json.loads(final_response)
                return final_response
            except json.JSONDecodeError:
                cleaned = self._clean_json_response(final_response)
                if cleaned != final_response:
                    try:
                        json.loads(cleaned)
                        return cleaned
                    except json.JSONDecodeError:
                        pass

        return final_response

    def _is_likely_complete_json(self, text: str) -> bool:
        """Check if a JSON string appears structurally complete.

        Scans the text character-by-character so braces and brackets that appear
        inside string literals (including escaped quotes) don't skew the count.

        Args:
            text: Text to check.

        Returns:
            True if JSON appears structurally complete.
        """
        if not text:
            return False

        text = text.strip()
        if not text or text[0] not in "{[":
            return True

        brace_depth = 0
        bracket_depth = 0
        in_string = False
        escape = False

        for ch in text:
            if escape:
                escape = False
                continue
            if in_string:
                if ch == "\\":
                    escape = True
                elif ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
            elif ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth -= 1
            elif ch == "[":
                bracket_depth += 1
            elif ch == "]":
                bracket_depth -= 1

        return not in_string and brace_depth == 0 and bracket_depth == 0

    def _is_valid_chunk(self, chunk: str) -> bool:
        """Validate that a data chunk contains reasonable text.

        Rejects chunks with excessive control characters or Unicode replacement
        characters that indicate corrupted data.

        Args:
            chunk: Text chunk to validate.

        Returns:
            True if the chunk appears valid.
        """
        if not chunk:
            return False

        control_count = sum(1 for c in chunk if ord(c) < 32 and c not in "\t\n\r")
        replacement_count = chunk.count("\ufffd")
        total = len(chunk)

        if total > 0 and (control_count + replacement_count) / total > 0.2:
            return False

        return True

    def _clean_json_response(self, json_str: str) -> str:
        """Clean corrupted JSON response fields.

        Handles known corruption patterns in WiFi status responses where IP
        addresses and other fields may contain invalid characters.

        Args:
            json_str: Raw JSON string that may contain corrupted data.

        Returns:
            Cleaned JSON string.
        """
        json_str = re.sub(
            r'"ip":\s*"[^"]*[\u0000-\u001f\u007f-\u009f][^"]*"',
            '"ip": "0.0.0.0"',
            json_str,
        )
        json_str = re.sub(
            r'"gateway":\s*"[^"]*[\u0000-\u001f\u007f-\u009f][^"]*"',
            '"gateway": "0.0.0.0"',
            json_str,
        )
        for field in ["subnet", "ssid"]:
            pattern = f'"{field}":\\s*"[^"]*[\\u0000-\\u001f\\u007f-\\u009f][^"]*"'
            json_str = re.sub(pattern, f'"{field}": ""', json_str)

        return json_str

    # --- Communication commands ------------------------------------------------

    @command
    def set_source_mode(self, channel: Channel, source_mode: SourceMode) -> None:
        """Set the source mode on a channel.

        Args:
            channel: Channel number (1 or 2).
            source_mode: "FVMI" forces voltage and measures current, "FIMV" the reverse.
        """
        self._send_command(f"SOUR{channel}:{source_mode} ENA")

    # check_driver: ignore DC009 - set_sweep_format's warning concerns JSON; this always selects CSV
    @command(composite=True)
    def set_sweep_parameters(
        self,
        channel: Channel,
        start: Volts,
        end: Volts,
        points: SweepPoints,
        dwell_ms: DwellTime,
    ) -> None:
        """Configure hardware sweep parameters on a channel.

        Sets start, end, points and dwell time, enables autoranging during the sweep and
        selects the CSV format that get_sweep_data reads.

        Args:
            channel: Channel number (1 or 2).
            start: Start voltage in volts.
            end: End voltage in volts.
            points: Number of sweep points (1-1000).
            dwell_ms: Dwell time per point in milliseconds (0-10000).
        """
        self.set_sweep_start(channel, start)
        self.set_sweep_end(channel, end)
        self.set_sweep_points(channel, points)
        self.set_sweep_dwell(channel, dwell_ms)
        self.set_sweep_autorange(channel, True)
        # CSV (one "timestamp_us,voltage,current" line per point) instead of
        # JSON: the firmware's JSON serializer can drop bytes mid-stream on
        # large responses (observed ~23700 chars in), and the single missing
        # byte poisons the whole document. CSV is line-framed, so a damaged
        # row only loses one point. Switch back to JSON once the firmware
        # serializer is fixed.
        self.set_sweep_format(channel, "CSV")

    @command
    def set_sweep_start(self, channel: Channel, start: Volts) -> None:
        """Set the start voltage of the hardware sweep on a channel.

        Args:
            channel: Channel number (1 or 2).
            start: Start voltage in volts.
        """
        self._send_command(f"SOUR{channel}:SWEEP:VOLT:START {start}")

    @command
    def set_sweep_end(self, channel: Channel, end: Volts) -> None:
        """Set the end voltage of the hardware sweep on a channel.

        Args:
            channel: Channel number (1 or 2).
            end: End voltage in volts.
        """
        self._send_command(f"SOUR{channel}:SWEEP:VOLT:END {end}")

    @command
    def set_sweep_points(self, channel: Channel, points: SweepPoints) -> None:
        """Set the number of points of the hardware sweep on a channel.

        Args:
            channel: Channel number (1 or 2).
            points: Number of sweep points (1-1000).
        """
        self._send_command(f"SOUR{channel}:SWEEP:POINTS {points}")
        # get_sweep_data reads exactly this many lines for this channel. The device keeps the
        # sweep configuration per channel, so the count is kept per channel too: reading too
        # few lines leaves the rest in the port buffer and every later answer one line behind.
        self._sweep_points[int(channel)] = int(points)

    @command
    def set_sweep_dwell(self, channel: Channel, dwell_ms: DwellTime) -> None:
        """Set the dwell time per point of the hardware sweep on a channel.

        Args:
            channel: Channel number (1 or 2).
            dwell_ms: Dwell time per point in milliseconds (0-10000).
        """
        self._send_command(f"SOUR{channel}:SWEEP:DWELL {dwell_ms}")

    @command
    def execute_sweep(self, channel: Channel) -> None:
        """Start a hardware sweep on a channel.

        Args:
            channel: Channel number (1 or 2).
        """
        self._send_command(f"SOUR{channel}:SWEEP:EXECUTE")

    @command
    def abort_sweep(self, channel: Channel) -> None:
        """Abort an in-progress hardware sweep on a channel.

        Args:
            channel: Channel number (1 or 2).
        """
        self._send_command(f"SOUR{channel}:SWEEP:ABORT")

    @command(returns=("sweep_status",), reads="state")
    def get_sweep_status(self, channel: Channel) -> str:
        """Query the sweep status on a channel.

        Args:
            channel: Channel number (1 or 2).

        Returns:
            Status string "STATE,done,total,elapsed_ms,remaining_ms" (e.g. "RUNNING,50,100,...").
        """
        return self._send_command(f"SOUR{channel}:SWEEP:STATUS?")

    @command(returns=("sweep_data",), reads="last")
    def get_sweep_data(self, channel: Channel) -> str:
        """Retrieve the sweep data from a completed hardware sweep.

        The response is multi-line CSV with one "timestamp_us,voltage,current"
        line per point. We bypass _send_command (which only returns the first
        line) and instead read exactly as many lines as set_sweep_parameters
        configured for this channel (listsweep_points if it has not been called
        for the channel), then return them joined with newlines.

        Args:
            channel: Channel number (1 or 2).

        Returns:
            Newline-separated CSV string, one line per sweep point.
        """
        self.port.write(f"SOUR{channel}:SWEEP:DATA?")

        points = self._sweep_points.get(int(channel), self.listsweep_points)
        lines = []
        for _ in range(points):
            if self.is_run_stopped():
                break
            try:
                line = self.port.read()
            except Exception:
                break
            if not line:
                break
            lines.append(line.strip())

        return "\n".join(lines)

    @command(composite=True)
    def enable_output(self, channel: Channel) -> None:
        """Enable the output on a channel; released before set_output and kept for the scripts that call it.

        Args:
            channel: Channel number (1 or 2).
        """
        self.set_output(channel, True)

    @command(composite=True)
    def disable_output(self, channel: Channel) -> None:
        """Disable the output on a channel; released before set_output and kept for the scripts that call it.

        Args:
            channel: Channel number (1 or 2).
        """
        self.set_output(channel, False)

    @command
    def set_output(self, channel: Channel, output: bool) -> None:
        """Switch the output on a channel on or off.

        Args:
            channel: Channel number (1 or 2).
            output: True switches the output on, False switches it off.
        """
        self._send_command(f"OUTP{channel} {'ON' if output else 'OFF'}")

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Query the device identification string.

        Returns:
            Device identification string from *IDN? query.
        """
        return self._send_command("*IDN?")

    @command(
        warnings=(
            "Reboots the device: USB re-enumerates and the open port handle is lost, so commands fail until "
            "the port is reconnected.",
            "Afterwards the driver still believes its old configuration: set source mode, compliance and "
            "autorange again.",
        ),
    )
    def reset(self) -> None:
        """Reset the device to factory defaults."""
        self._send_command("*RST")

    @command
    def set_voltage(self, channel: Channel, voltage: Volts) -> None:
        """Set the output voltage on a channel.

        Args:
            channel: Channel number (1 or 2).
            voltage: Voltage value in volts.
        """
        self._send_command(f"SOUR{channel}:VOLT {voltage}")

    @command
    def set_current(self, channel: Channel, current: SourceCurrent) -> None:
        """Set the output current on a channel.

        Args:
            channel: Channel number (1 or 2).
            current: Current value in amperes (at most +/- 180 mA).
        """
        self._send_command(f"SOUR{channel}:CURR {current}")

    @command(returns=("voltage", "current"))
    def get_voltage_and_current(self, channel: Channel) -> tuple[Volts, Amperes]:
        """Query both voltage and current on a channel atomically.

        Args:
            channel: Channel number (1 or 2).

        Returns:
            Tuple of two floats in this order: the first value is the voltage
            in V, the second value is the current in A.
        """
        response = self._send_command(f"MEAS{channel}:VOLT:CURR?")
        parts = response.split(",")
        if len(parts) != 2:
            msg = f"Unexpected measurement response format: '{response}'. " f"Expected 'voltage,current'."
            raise RuntimeError(msg)
        return float(parts[0]), float(parts[1])

    # check_driver: ignore DC010 - source_mode is a choice beside the value: it qualifies the compliance series
    @command
    def set_compliance(self, channel: Channel, compliance: float, source_mode: ComplianceMode) -> None:
        """Set the protection/compliance limit for a channel.

        Args:
            channel: Channel number (1 or 2).
            compliance: Compliance limit: a current in A when sourcing voltage, a voltage in V when sourcing current.
            source_mode: Source mode string ("Voltage in V" or "Current in A").
        """
        if source_mode == "Voltage in V":
            self._send_command(f"SOUR{channel}:CURR:PROT {compliance}")
        else:
            self._send_command(f"SOUR{channel}:VOLT:PROT {compliance}")

    @command
    def set_oversampling(self, channel: Channel, osr: OversamplingRatio) -> None:
        """Set the measurement oversampling ratio.

        Args:
            channel: Channel number (1 or 2).
            osr: Oversampling ratio (0-15, represents 2^osr samples averaged).
        """
        self._send_command(f"MEAS{channel}:OSR {osr}")

    @command(
        warnings=(
            "HIGH drives an applied output up to the current compliance within about 0.3 s, although the "
            "setpoint is unchanged.",
            "In HIGH and LOW a new set_voltage is answered OK but the output goes to about 0 V; only AUTO "
            "followed by a fresh set_voltage recovers it. No error is returned.",
        ),
    )
    def set_voltage_range_cmd(self, channel: Channel, range_type: VoltageRange) -> None:
        """Set the voltage range on a channel.

        Args:
            channel: Channel number (1 or 2).
            range_type: Range type string ("AUTO", "LOW", or "HIGH").
        """
        self._send_command(f"SOUR{channel}:VOLT:RANGE {range_type}")

    @command
    def set_current_range_cmd(self, channel: Channel, range_index: CurrentRangeIndex) -> None:
        """Manually set the current measurement range.

        Autoranging must be disabled first for this to take effect.

        Args:
            channel: Channel number (1 or 2).
            range_index: Range index (0-4: 1 uA, 25 uA, 650 uA, 15 mA, 180 mA).
        """
        self._send_command(f"CH{channel}:IRANGE {range_index}")

    @command(returns=("adc_temperature", "ch1_temperature", "ch2_temperature"))
    def get_temperatures(self) -> tuple[Celsius, Celsius, Celsius]:
        """Query the device temperature sensors.

        Returns:
            Tuple of (ADC temperature, CH1 temperature, CH2 temperature) in degrees C.
        """
        response = self._send_command("SYST:TEMP?")
        return tuple(float(x) for x in response.split(","))

    @command(returns=("voltage",))
    def get_voltage(self, channel: Channel) -> Volts:
        """Measure only the voltage on a channel.

        Prefer get_voltage_and_current when both quantities are needed - that is a
        single round trip instead of two.

        Args:
            channel: Channel number (1 or 2).

        Returns:
            Measured voltage in volts.
        """
        return float(self._send_command(f"MEAS{channel}:VOLT?"))

    @command(returns=("current",))
    def get_current(self, channel: Channel) -> Amperes:
        """Measure only the current on a channel.

        Prefer get_voltage_and_current when both quantities are needed - that is a
        single round trip instead of two.

        Args:
            channel: Channel number (1 or 2).

        Returns:
            Measured current in amperes.
        """
        return float(self._send_command(f"MEAS{channel}:CURR?"))

    @command
    def set_current_autorange(self, channel: Channel, current_autorange: bool) -> None:
        """Enable or disable current autoranging on a channel.

        Autoranging must be disabled before a range set via set_current_range_cmd
        takes effect.

        Args:
            channel: Channel number (1 or 2).
            current_autorange: True enables autoranging, False disables it.
        """
        state = "ENA" if current_autorange else "DIS"
        self._send_command(f"CH{channel}:AUTORANGE:{state}")

    @command
    def set_four_wire(self, four_wire: bool) -> None:
        """Enable or disable 4-wire (Kelvin) sensing.

        This is a device-wide setting, not a per-channel one: channel 1 forces and
        channel 2 senses, so 4-wire mode is only meaningful when measuring on
        channel 1 and requires the sense leads to be connected.

        Args:
            four_wire: True enables 4-wire mode, False returns to 2-wire.
        """
        state = "ENA" if four_wire else "DIS"
        response = self._send_command(f"SYST:4WIR {state}")
        if isinstance(response, str) and response.lstrip().startswith("ERROR"):
            msg = f"The device refused to set 4-wire mode to {state}: {response}"
            raise RuntimeError(msg)

    @command(returns=("four_wire",), reads="setpoint")
    def get_four_wire(self) -> bool:
        """Query whether 4-wire (Kelvin) sensing is enabled.

        Returns:
            True if 4-wire mode is enabled, False otherwise. An unrecognised reply
            is reported as False, so an unexpected response never claims that
            Kelvin sensing is active.
        """
        response = self._send_command("SYST:4WIR?")
        return response.strip().upper() in ("1", "ENA", "ENABLED", "ON")

    @command
    def set_sweep_autorange(self, channel: Channel, sweep_autorange: bool) -> None:
        """Enable or disable autoranging during a hardware sweep.

        set_sweep_parameters enables it as part of the sweep configuration, so call
        this afterwards to run a sweep on a fixed range instead.

        Args:
            channel: Channel number (1 or 2).
            sweep_autorange: True enables autoranging during the sweep, False disables it.
        """
        state = "ENA" if sweep_autorange else "DIS"
        self._send_command(f"SOUR{channel}:SWEEP:AUTO:{state}")

    @command(
        warnings=(
            "JSON spans several lines, so get_sweep_data stops reading it early and the rest stays in the port "
            "buffer: every later answer is out of step until the port is reconnected.",
        ),
    )
    def set_sweep_format(self, channel: Channel, data_format: SweepFormat) -> None:
        """Set the format in which the device returns hardware sweep data.

        set_sweep_parameters selects CSV, which is what get_sweep_data reads: one line per
        point. The JSON answer of the device spans several lines (header, one line per
        point, closing brackets), so get_sweep_data would stop reading it too early and
        leave the rest in the port buffer, which puts every later answer out of step. Only
        select JSON when reading the whole raw response yourself, and switch back to CSV
        (or call set_sweep_parameters again) before using get_sweep_data.

        Args:
            channel: Channel number (1 or 2).
            data_format: "JSON" or "CSV".
        """
        self._send_command(f"SOUR{channel}:SWEEP:FORMAT {data_format}")

    @command(returns=("wifi_status",), reads="state")
    def get_wifi_status(self) -> dict:
        """Query the network status of the device.

        Works over both transports - the status can be read via USB to find out
        which IP address the device would be reachable at over WiFi.

        Returns:
            Dict with the keys radio, status, ip_mode, ip, gateway, subnet, dns1,
            dns2, mac and autoconnect.
        """
        response = self._send_command("SYST:WIFI?")
        return json.loads(self._clean_json_response(response))
