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
# * Module: SMU
# * Instrument: Simulation Driver

"""SweepMe! driver of a simulated SMU that measures a diode."""

from __future__ import annotations

import math
import random
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

MAX_VOLTAGE = 20.0
"""Largest voltage magnitude in V the simulated SMU can force."""

MAX_AVERAGE = 100
"""Most current readings that are averaged for one measurement."""

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Speed = Literal["Fast", "Medium", "Slow"]


def proof_average(average: str | float) -> int:
    """Return the average from the GUI as an integer from 1 to 100, or raise a ValueError."""
    try:
        avg = int(average)
    except ValueError as e:
        msg = f"Average must be an integer: {e}"
        raise ValueError(msg) from e
    if avg < 1:
        msg = "Average must be at least 1."
        raise ValueError(msg)
    if avg > MAX_AVERAGE:
        msg = f"Average must be at most {MAX_AVERAGE}."
        raise ValueError(msg)
    return avg


def proof_shunt(shunt: str | float) -> float:
    """Return the shunt resistance from the GUI in Ohm as a float greater than 0, or raise a ValueError."""
    try:
        shunt = float(shunt)
    except ValueError as e:
        msg = f"Shunt resistance must be a float: {e}"
        raise ValueError(msg) from e
    if not shunt > 0:
        msg = "Shunt resistance must be greater than 0."
        raise ValueError(msg)
    return shunt


class Device(EmptyDevice):
    """Driver for a simulated SMU that measures a diode. Can be used to test the SMU module."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname: str = "Simulation Driver"

        self.variables: list[str] = ["Voltage", "Current"]
        self.units: list[str] = ["V", "A"]
        self.plottype: list[bool] = [True, True]  # True to plot data
        self.savetype: list[bool] = [True, True]  # True to save data

        self.idlevalue: float = 0.0

        self.speedvalues: dict[str, float] = {
            "Fast": 1.0,
            "Medium": 3.0,
            "Slow": 10.0,
        }
        self.k: float = 1.38e-23  # Boltzmann constant, J/K
        self.q: float = 1.6e-19  # Elementary charge, C
        # Converted GUI values with sensible defaults: configure() overwrites them before a measurement, the defaults
        # avoid an AttributeError and document the expected types.
        self.gui_parameters: dict[str, Any] = {}
        self.source: str = "Voltage in V"
        self.protection: float = 1e-3
        self.speed: str = "Fast"
        self.average: int = 1
        self.saturation_current: float = 1e-15
        self.ideality_factor: float = 1.4
        self.temperature: float = 300.0
        self.photocurrent: float = 0.0
        self.noise: float = 1.0
        self.shunt_resistance: float = float("inf")
        self.leakage: float = 1.0
        self.hysteresis: float = 0.0  # time constant (a.u.). 0 = no hysteresis
        self.v_t: float = 0.025

        # Measurement state / last setpoint
        self.value: float = (
            0.0  # applied source value (voltage or current depending on mode)
        )
        self.v: float = 0.0  # last measured voltage
        self.i: float = 0.0  # last measured current

        # State of the communication commands
        self._voltage_setpoint: float = 0.0
        self._output: bool = False

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": ["Voltage in V"],
            "Compliance": 1e-3,
            "Average": 1,
            "Speed": ["Fast", "Medium", "Slow"],
            "Saturation Current in A": 1e-15,
            "Ideality Factor": 1.4,
            "Temperature in K": 300,
            "Parallel Shunt in Ohm": [float("inf"), 100, 1000, 1e4, 1e5],
            "Photocurrent in A": 0.0,
            "Random Noise factor": 1.0,
            "Linear Leakage factor": 1.0,
            "Hysteresis time constant": 0.0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and checks them."""
        self.gui_parameters = parameters

    def configure(self) -> None:
        """Convert and check the GUI parameters.

        This runs at the start of a measurement and again on every reconfigure() (e.g. when a Control Widget changes a
        value during a running loop), so the values are converted again after each live update.
        """
        parameters = self.gui_parameters
        self.source = parameters.get("SweepMode", "Voltage in V")
        if self.source != "Voltage in V":
            msg = f"SweepMode '{self.source}' is not supported: this simulation driver only forces a voltage."
            raise ValueError(msg)
        self.protection = float(parameters.get("Compliance", 1e-3))
        max_compliance = 1.0
        if self.protection > max_compliance:
            msg = f"Compliance {self.protection} A is higher than the maximum compliance of {max_compliance} A."
            raise ValueError(msg)
        speed = parameters.get("Speed", "Fast")
        if speed not in self.speedvalues:
            msg = f"Speed '{speed}' is not supported. Choose one of {list(self.speedvalues)}."
            raise ValueError(msg)
        self.speed = speed
        self.average = proof_average(parameters.get("Average", 1))
        self.saturation_current = float(parameters.get("Saturation Current in A", 1e-15))
        self.ideality_factor = float(parameters.get("Ideality Factor", 1.4))
        if self.ideality_factor <= 0:
            msg = f"Ideality factor must be greater than 0, not {self.ideality_factor}."
            raise ValueError(msg)
        self.temperature = float(parameters.get("Temperature in K", 300))
        if self.temperature <= 0:
            msg = f"Temperature must be greater than 0 K, not {self.temperature} K."
            raise ValueError(msg)
        self.v_t = self.k * self.temperature / self.q
        self.photocurrent = float(parameters.get("Photocurrent in A", 0.0))
        self.noise = float(parameters.get("Random Noise factor", 1.0))
        self.shunt_resistance = proof_shunt(parameters.get("Parallel Shunt in Ohm", float("inf")))
        self.leakage = float(parameters.get("Linear Leakage factor", 1.0))
        self.hysteresis = float(parameters.get("Hysteresis time constant", 0.0))

    def call(self) -> list[float]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        # configure() allows only "Voltage in V": the value is always the forced voltage
        applied_voltage = float(self.value)
        measured_currents = []
        for _ in range(self.average):
            measured_current = self.simulate_current(applied_voltage)
            measured_currents.append(measured_current)
            self.i = measured_current
        self.v = self.simulate_voltage(applied_voltage)
        # store mean as float
        self.i = float(np.mean(measured_currents))

        return [float(self.v), float(self.i)]

    # --- Simulated diode ---

    def simulate_current(self, applied_voltage: float) -> float:
        """Simulate the current of a diode with linear leakage and some resolution noise."""
        # equilibrium current (no hysteresis)
        equilibrium = (
            (
                self.saturation_current
                * (np.exp(applied_voltage / self.ideality_factor / self.v_t) - 1)
                + applied_voltage / 1e10 * (10**self.leakage - 1)
                + (random.random() - 0.5) / 1e11 * (10**self.noise - 1)  # noqa: S311 - simulated noise
            )
            - self.photocurrent
        ) + applied_voltage / self.shunt_resistance

        # Apply first-order lag (exponential relaxation) to model hysteresis/lag.
        # Measured current relaxes from previous measured value (self.i) to the
        # new equilibrium with time constant tau = self.hysteresis. The effective
        # time step is approximated by the speed values: slower measurement ->
        # larger dt -> more relaxation (less hysteresis).
        if self.hysteresis > 0:
            # previous measured current (memory). Use self.i which stores the
            # last reported mean current from previous call; default 0.0.
            prev = float(self.i)
            tau = float(self.hysteresis)
            dt = float(self.speedvalues.get(self.speed, 1.0))
            # alpha = exp(-dt/tau) -> fraction of previous value remaining
            try:
                alpha = math.exp(-dt / tau)
            except OverflowError:
                alpha = 0.0
            current = equilibrium + (prev - equilibrium) * alpha
        else:
            current = equilibrium

        if applied_voltage == 0:
            current = 0 - self.photocurrent

        # Compliance clipping
        if current > self.protection:
            current = self.protection
        elif current < -self.protection:
            current = -self.protection

        return float(current)

    def simulate_voltage(self, applied_voltage: float) -> float:
        """Simulate the measured voltage including some noise depending on the measurement speed."""
        return (
            applied_voltage
            + (random.random() - 0.5) * 1e-2 / self.speedvalues[self.speed]  # noqa: S311 - simulated noise
        )

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # The simulated SMU forces a voltage on a simulated diode and measures voltage and current. The commands do not need
    # 'initialize' or 'configure' and therefore also work when the instrument was only connected. As on a real SMU, the
    # output is off after connecting: switch it on with 'set_output' to measure the diode, otherwise 0 V is forced.

    # check_driver: ignore DC012 - a Range is inclusive, but a compliance of 0 A must be refused
    @command
    def set_compliance(self, compliance: Annotated[Amperes, Range(0.0, 1.0)]) -> None:
        """Set the current compliance in A. It must be greater than 0 A and at most 1 A."""
        if compliance <= 0:
            msg = f"Compliance {compliance} A must be greater than 0 A."
            raise ValueError(msg)
        self.protection = compliance

    @command(returns=("compliance",), reads="setpoint")
    def get_compliance(self) -> Amperes:
        """Return the current compliance in A."""
        return float(self.protection)

    @command
    def set_speed(self, speed: Speed) -> None:
        """Set the measurement speed, which defines the voltage noise."""
        self.speed = speed

    @command(returns=("speed",), reads="setpoint")
    def get_speed(self) -> Speed:
        """Return the measurement speed."""
        return self.speed  # type: ignore[return-value]  # set from the GUI or set_speed, both one of Speed

    @command
    def set_average(self, average: Annotated[int, Range(1, 100)]) -> None:
        """Set the number of current readings that are averaged for one measurement."""
        self.average = average

    @command(returns=("average",), reads="setpoint")
    def get_average(self) -> int:
        """Return the number of current readings that are averaged for one measurement."""
        return int(self.average)

    @command
    def set_voltage(self, voltage: Annotated[Volts, Range(-MAX_VOLTAGE, MAX_VOLTAGE)]) -> None:
        """Force a voltage in V. The voltage reaches the diode only while the output is enabled."""
        self.source = "Voltage in V"
        self._voltage_setpoint = voltage

    @command(returns=("voltage",), reads="setpoint")
    def get_voltage_setpoint(self) -> Volts:
        """Return the voltage in V that was set with 'set_voltage'."""
        return float(self._voltage_setpoint)

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output on (True) or off (False). While it is off, the simulated diode sees 0 V."""
        self._output = output

    @command(returns=("output",), reads="setpoint")
    def get_output(self) -> bool:
        """Return True if the output is on."""
        return bool(self._output)

    @command(returns=("voltage", "current"))
    def get_voltage_and_current(self) -> tuple[Volts, Amperes]:
        """Measure (voltage in V, current in A) of the diode; about 0 V while the output is off.

        With the output off the current is 0 A, or minus the photocurrent if one is set. The current is limited by the
        compliance. Switch the output on with 'set_output'.
        """
        self.source = "Voltage in V"
        self.value = self._voltage_setpoint if self._output else 0.0
        voltage, current = self.call()
        return float(voltage), float(current)
