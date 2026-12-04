# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: Temperature
# * Instrument: Thorlabs Series 4000

from __future__ import annotations

import time
from enum import Enum
from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice


class PIDState(Enum):
    """Enumeration for PID auto-tuning states."""

    NEVER_RUN = "Never run for this sensor/configuration"
    RUNNING = "Auto-PID currently running"
    CANCELED = "Canceled by user"
    FAILED = "Auto-PID failed"
    FINISHED = "Auto-PID finished successfully"


PID_STATES = {
    "0": PIDState.NEVER_RUN,
    "1": PIDState.RUNNING,
    "2": PIDState.CANCELED,
    "3": PIDState.FAILED,
    "4": PIDState.FINISHED,
}
PID_PHASES = {
    "0": "Full tuning Auto-PID procedure",
    "1": "Fine tuning Auto-PID procedure",
}
TEMPERATURE_UNITS = {
    "°C": "C",
    "°F": "F",
    "K": "K",
}
# For TED4000 Series instruments the command suffix is 1 (can be omitted), for ITC4000 Series instruments it is 2.
COMMAND_SUFFIXES = {
    "TED": "1",  # TED4000 Series
    "ITC": "2",  # ITC4000 Series
}
CONNECT_ATTEMPTS = 4


class Device(EmptyDevice):
    """Driver for the Thorlabs Series 4000 temperature controllers (TED4015, ITC40xx)."""

    def __init__(self) -> None:
        """Define the port and the default variables."""
        super().__init__()

        self.shortname = "Series 4000"
        self.variables = ["Temperature"]
        self.units = ["°C"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["USB"]
        self.port_properties = {
            "timeout": 1,
        }

        # the TEC channel used by the PID functions; there is no GUI parameter for it yet
        self.channel: str = "1"
        self.device_type: str = ""  # "TED" or "ITC"
        self.command_suffixes = COMMAND_SUFFIXES

        self.sweep_mode: str = "Temperature"
        # use the SweepMe! reach temperature feature, which measures the temperature until the target is reached
        self.use_reach: bool = True
        self.temperature_units = TEMPERATURE_UNITS
        self.temperature_unit: str = "C"
        self.temperature_max: float = -275.0
        self.temperature_min: float = -275.0
        self.measured_temperature: float = 0.0
        # temperature when unconfiguring, empty string means no action; can differ from the last sweep value
        self.idle_temperature: str = ""
        self.zero_power_after_sweep: bool = False  # whether to switch off after the sweep is finished

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["Temperature", "None"],
            "TemperatureUnit": list(TEMPERATURE_UNITS),
            "ReachT": True,
            "IdleTemperature": "",
            "ZeroPowerAfterSweep": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode, temperature unit, idle temperature and the power and reach options."""
        self.sweep_mode = str(parameters.get("SweepMode", "None"))
        self.channel = str(parameters.get("Channel", "1"))

        unit = str(parameters.get("TemperatureUnit", "°C"))
        self.temperature_unit = TEMPERATURE_UNITS.get(unit, "C")
        self.units = [unit]

        self.idle_temperature = str(parameters.get("IdleTemperature", ""))
        self.zero_power_after_sweep = bool(parameters.get("ZeroPowerAfterSweep", False))
        self.use_reach = bool(parameters.get("ReachT", True))

    def connect(self) -> None:
        """Read the identification to find out whether the controller is a TED or ITC."""
        # In some instances the device does not respond to the first command, so the IDN command is tried multiple times
        identification = ""
        for _ in range(CONNECT_ATTEMPTS):
            try:
                identification = self.get_identification()
            except Exception:  # noqa: S112 - an unanswered first command is retried
                continue
            break
        else:
            msg = "Failed to connect to the device after multiple attempts. Try restarting the device or SweepMe!."
            raise RuntimeError(msg)

        if "TED" in identification:
            self.device_type = "TED"
        elif "ITC" in identification:
            self.device_type = "ITC"
        else:
            msg = f"Unsupported device type: {identification}. Only TED and ITC series are supported."
            raise RuntimeError(msg)

    def configure(self) -> None:
        """Check the parameters, set temperature mode and unit and read the temperature limits."""
        if self.idle_temperature:
            try:
                float(self.idle_temperature)
            except ValueError:
                msg = f"IdleTemperature must be a number or empty, not '{self.idle_temperature}'."
                raise ValueError(msg) from None

        self.set_temperature_mode()
        self.set_temperature_unit(self.temperature_unit)  # also reads the temperature limits in this unit

    def unconfigure(self) -> None:
        """Set the idle temperature if one is given.

        The 'ABORt' command cancels ongoing measurement operations and returns the device to an idle state. It is not
        used, as it results in timeout errors sometimes.
        """
        if self.idle_temperature:
            self.set_temperature(float(self.idle_temperature))

    def poweron(self) -> None:
        """Switch on the TEC output."""
        self.set_output_state(True)

    def poweroff(self) -> None:
        """Switch off the TEC output if selected."""
        if self.zero_power_after_sweep:
            self.set_output_state(False)

    def apply(self) -> None:
        """Set the target temperature."""
        if self.sweep_mode == "Temperature":
            self.set_temperature(float(self.value))
        self._wait_for_operation_complete()

    def measure(self) -> None:
        """Trigger the acquisition of new data."""
        self.start_measurement()

    def read_result(self) -> None:
        """Read the measured temperature."""
        self.measured_temperature = self.fetch_temperature()

    def call(self) -> list[float]:
        """Return the temperature."""
        return [self.measured_temperature]

    # --- Helpers ---

    def _suffix(self) -> str:
        """Return the command suffix of the controller type: 1 for TED, 2 for ITC."""
        if self.device_type not in COMMAND_SUFFIXES:
            msg = f"Unsupported device type: {self.device_type}. Only TED and ITC series are supported."
            raise RuntimeError(msg)
        return COMMAND_SUFFIXES[self.device_type]

    def _update_temperature_limits(self) -> None:
        """Read the maximum and minimum allowed temperature setpoints; no setpoint is accepted if reading fails."""
        self.temperature_max = float("nan")
        self.temperature_min = float("nan")
        self.temperature_max = self.get_max_temperature()
        self.temperature_min = self.get_min_temperature()

    def _wait_for_operation_complete(self, timeout: float = 10.0) -> bool:
        """Query *OPC? until it returns 1 (completed), the timeout in s is over or the run is stopped."""
        start_time = time.time()
        while not self.is_run_stopped():
            self.port.write("*OPC?")
            time.sleep(0.01)
            if self.port.read() == "1":
                return True
            if time.time() - start_time > timeout:
                return False
        return False

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the controller."""
        return str(self.port.query("*IDN?").strip())

    @command(kind="run")
    def set_temperature_mode(self) -> None:
        """Set the controller to temperature mode."""
        self.port.write("CONF:TEMP")

    @command
    def set_temperature_unit(self, temperature_unit: str) -> None:
        """Set the temperature unit: C, F or K; the temperature limits are read again in the new unit."""
        if temperature_unit not in TEMPERATURE_UNITS.values():
            msg = f"Temperature unit must be one of {list(TEMPERATURE_UNITS.values())}, not '{temperature_unit}'."
            raise ValueError(msg)
        self.port.write(f"UNIT:TEMP {temperature_unit}")
        self.temperature_unit = temperature_unit
        self._update_temperature_limits()

    @command
    def set_temperature(self, temperature: float) -> None:
        """Set the TEC temperature setpoint (manual 3.11.5) in the selected unit, within the limits read before."""
        suffix = self._suffix()
        if not self.temperature_min <= temperature <= self.temperature_max:
            msg = (
                f"Temperature setpoint {temperature} is out of limits. "
                f"MIN: {self.temperature_min} MAX: {self.temperature_max}."
            )
            raise ValueError(msg)
        self.port.write(f"SOUR{suffix}:TEMP {temperature}")

    @command(returns=("maximum_temperature",), reads="state")
    def get_max_temperature(self) -> float:
        """Return the maximum allowed temperature setpoint."""
        return float(self.port.query(f"SOUR{self._suffix()}:TEMP:LIM:HIGH?"))

    @command(returns=("minimum_temperature",), reads="state")
    def get_min_temperature(self) -> float:
        """Return the minimum allowed temperature setpoint."""
        return float(self.port.query(f"SOUR{self._suffix()}:TEMP:LIM:LOW?"))

    @command
    def set_output_state(self, output_on: bool) -> None:
        """Switch the TEC output on or off; it is output 2 on an ITC and output without number on a TED."""
        channel_num = "2" if self.device_type == "ITC" else ""
        self.port.write(f"OUTPut{channel_num} {'ON' if output_on else 'OFF'}")

    @command(kind="run")
    def start_measurement(self) -> None:
        """Trigger the acquisition of new data."""
        self.port.write("INIT")

    @command(returns=("temperature",), reads="measurement")
    def fetch_temperature(self) -> float:
        """Return the temperature of the last acquisition."""
        return float(self.port.query("FETC:TEMP?"))

    @command(returns=("temperature",), reads="measurement")
    def measure_temperature(self) -> float:
        """Measure the temperature directly, without further configuration. LDC controllers cannot measure it."""
        return float(self.port.query("MEAS:TEMP?"))

    # --- PID control, currently not used ---

    @command
    def set_pid_constants(
        self,
        gain: float = 1.0,
        integral: float = 0.1,
        derivative: float = 0,
        period: float = 1,
    ) -> None:
        """Set the PID constants of the temperature control.

        The gain (proportional) is in A/K, default 1.0. The integral is in A/(K s), default 0.1. The derivative is in
        A s/K, default 0. The period is the thermal load oscillation period in s, default 1 s.
        """
        self.port.write(f"SOUR:TEMP:LCON:GAIN {gain}; INT {integral}; DER {derivative}; PER {period}")

    @command(kind="run")
    def start_pid_auto_tune(self) -> None:
        """Start the PID auto-tuning procedure."""
        self.port.write(f"SOUR{self.channel}:TEMP:ATUN:INIT")

    @command(kind="run")
    def stop_pid_auto_tune(self) -> None:
        """Stop the PID auto-tuning procedure."""
        self.port.write(f"SOUR{self.channel}:TEMP:ATUN:CANC")

    @command(returns=("pid_state",), reads="state")
    def get_pid_auto_tune_status(self) -> PIDState:
        """Return the state of the PID auto-tuning procedure."""
        status = self.port.query(f"SOUR{self.channel}:TEMP:ATUN:STAT?").strip()
        state, _phase, _loop = status.split(",")
        return PID_STATES[state]

    @command(kind="run", composite=True)
    def wait_for_pid_auto_tune(self) -> None:
        """Wait until the PID auto-tuning procedure is finished; raise if it failed or was canceled."""
        while not self.is_run_stopped():
            state = self.get_pid_auto_tune_status()
            if state == PIDState.FINISHED:
                break
            if state in [PIDState.FAILED, PIDState.CANCELED, PIDState.NEVER_RUN]:
                msg = f"PID auto-tuning failed or was canceled. Current state: {state}"
                raise RuntimeError(msg)
            time.sleep(0.5)
