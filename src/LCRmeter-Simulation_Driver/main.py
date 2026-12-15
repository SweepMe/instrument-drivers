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
# * Instrument: Simulated LCRmeter
from __future__ import annotations

from random import random
from typing import TYPE_CHECKING, Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

if TYPE_CHECKING:
    from pysweepme.instrument_info import InstrumentInfo

Hertz = Annotated[float, Unit("Hz")]
Ohms = Annotated[float, Unit("Ohm")]
HertzList = list[Hertz]
OhmsList = list[Ohms]
BiasMode = Literal["Voltage bias", "Current bias"]

# SweepMode and StepMode label -> the simulated quantity that the sweep or step value sets
SET_MODES: dict[str, str] = {
    "None": "none",
    "Frequency in Hz": "frequency",
    "Voltage bias in V": "bias",
}


class Device(EmptyDevice):
    """Simulated LCRmeter driver."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "Simulation"
        self.port_manager = False

        self.variables = ["R", "X", "Frequency", "Voltage bias"]
        self.units = ["Ohm", "Ohm", "Hz", "V"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.sweepmode: str = "Frequency in Hz"
        self.stepmode: str = "None"
        self.frequency: float = 1000.0
        self.bias_mode: str = "Voltage bias"
        self.bias: float = 1.0
        self.average: int = 1
        self.use_list_sweep: bool = False
        self.list_sweep_values: np.ndarray = np.empty((0,))

        # Device under test parameters
        self.inductance = 4e-9  # H
        self.capacitance = 4e-9  # F
        self.resistance = 50  # Ohm
        self.noise_level: float = 0.05  # relative, 0.05 = 5 %
        self.bias_coefficient = 0.05

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["Frequency in Hz", "Voltage bias in V"],
            "StepMode": ["None"],
            "Frequency": 1000,
            "OperatingMode": ["R-X"],
            "ValueTypeBias": ["Voltage bias", "Current bias"],
            "ValueBias": 1,
            "Average": "1",
            "Noise level": 0.05,
            # List Sweep Parameters
            "ListSweepCheck": True,
            "ListSweepType": ["Sweep"],
            "ListSweepStart": 20,
            "ListSweepEnd": 120,
            "ListSweepStepPointsType": ["Points (lin.):"],
            "ListSweepStepPointsValue": 10,
            "ListSweepCustomValues": "",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and validates them."""
        self.gui_parameters = parameters
        self.sweepmode = parameters.get("SweepMode", "Frequency in Hz")
        self.stepmode = parameters.get("StepMode", "None")

    def configure(self) -> None:
        """Convert and validate the GUI parameters."""
        for label in (self.sweepmode, self.stepmode):
            if label not in SET_MODES:
                msg = f"Sweep or step mode '{label}' is not supported. Use one of {list(SET_MODES)}."
                raise ValueError(msg)

        parameters = self.gui_parameters
        self.frequency = float(parameters.get("Frequency", 1000))
        self.bias_mode = parameters.get("ValueTypeBias", "Voltage bias")
        if self.bias_mode not in ("Voltage bias", "Current bias"):
            msg = f"Bias type '{self.bias_mode}' is not supported. Use 'Voltage bias' or 'Current bias'."
            raise ValueError(msg)
        self.bias = float(parameters.get("ValueBias", 1))
        self.average = int(float(parameters.get("Average", 1)))
        if self.average < 1:
            msg = f"Average must be at least 1, not {self.average}."
            raise ValueError(msg)
        self.noise_level = float(parameters.get("Noise level", 0.05))
        if self.noise_level < 0:
            msg = f"Noise level must be 0 or more, not {self.noise_level}."
            raise ValueError(msg)

        # List Mode
        self.use_list_sweep = parameters.get("SweepValue", "None") == "List sweep"
        if self.use_list_sweep:
            # linspace includes the end value
            self.list_sweep_values = np.linspace(
                float(parameters.get("ListSweepStart", 20)),
                float(parameters.get("ListSweepEnd", 120)),
                int(float(parameters.get("ListSweepStepPointsValue", 10))),
            )

    def apply(self) -> None:
        """Set the device to the sweep and/or step value."""
        if SET_MODES[self.sweepmode] != "none":
            self.handle_set_value(self.sweepmode, float(self.value))

        if SET_MODES[self.stepmode] != "none":
            self.handle_set_value(self.stepmode, float(self.stepvalue))

    def call(self) -> list:
        """Simulate data and return as a list."""
        if self.use_list_sweep:
            measured_frequency = self.list_sweep_values
            measured_resistance = self.simulate_resistance(measured_frequency)
            measured_reactance = self.simulate_reactance(measured_frequency)

        else:
            measured_frequency = self.frequency
            measured_resistance = np.mean([self.simulate_resistance(measured_frequency) for _ in range(self.average)])
            measured_reactance = np.mean([self.simulate_reactance(measured_frequency) for _ in range(self.average)])

        return [measured_resistance, measured_reactance, measured_frequency, self.bias]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    # The simulated LCR meter measures a series resonant circuit. The commands do not need 'initialize' or 'configure'.

    # check_driver: ignore DC012 - Range is inclusive, but 0 Hz must be refused as well
    @command
    def set_frequency(self, frequency: Annotated[Hertz, Range(0.0, None)]) -> None:
        """Set the measurement frequency in Hz. It must be greater than 0 Hz."""
        if frequency <= 0:
            msg = f"Frequency {frequency} Hz must be greater than 0 Hz."
            raise ValueError(msg)
        self.frequency = frequency

    @command(returns=("frequency",), reads="setpoint")
    def get_frequency(self) -> Hertz:
        """Return the measurement frequency in Hz."""
        return float(self.frequency)

    @command
    def set_bias(self, bias: float) -> None:
        """Set the bias value. Its unit is V for the mode 'Voltage bias' and A for 'Current bias'."""
        self.bias = bias

    @command(returns=("bias",), reads="setpoint")
    def get_bias(self) -> float:
        """Return the bias value."""
        return float(self.bias)

    @command
    def set_bias_mode(self, bias_mode: BiasMode) -> None:
        """Set the bias mode."""
        self.bias_mode = bias_mode

    @command(returns=("bias_mode",), reads="setpoint")
    def get_bias_mode(self) -> BiasMode:
        """Return the bias mode."""
        return self.bias_mode  # type: ignore[return-value]  # set from the GUI or set_bias_mode, both one of BiasMode

    @command
    def set_average(self, average: Annotated[int, Range(1, None)]) -> None:
        """Set the number of readings that are averaged for one measurement."""
        self.average = average

    @command(returns=("average",), reads="setpoint")
    def get_average(self) -> int:
        """Return the number of readings that are averaged for one measurement."""
        return int(self.average)

    @command
    def set_noise_level(self, noise_level: Annotated[float, Range(0.0, None)]) -> None:
        """Set the relative noise of the simulated readings as a fraction, e.g. 0.05 for 5 %. Use 0 for no noise."""
        self.noise_level = noise_level

    @command(returns=("noise_level",), reads="setpoint")
    def get_noise_level(self) -> float:
        """Return the relative noise of the simulated readings as a fraction."""
        return float(self.noise_level)

    @command(returns=("resistance", "reactance"))
    def get_resistance_and_reactance(self) -> tuple[Ohms, Ohms]:
        """Measure at the set frequency and bias and return (resistance R in Ohm, reactance X in Ohm)."""
        resistance = np.mean([self.simulate_resistance(self.frequency) for _ in range(self.average)])
        reactance = np.mean([self.simulate_reactance(self.frequency) for _ in range(self.average)])
        return float(resistance), float(reactance)

    # check_driver: ignore DC012 - Range is inclusive, but 0 Hz must be refused as well
    @command(returns=("frequency", "resistance", "reactance"))
    def measure_frequency_sweep(
        self,
        start_frequency: Annotated[Hertz, Range(0.0, None)],
        stop_frequency: Annotated[Hertz, Range(0.0, None)],
        points: Annotated[int, Range(2, 10000)],
    ) -> tuple[HertzList, OhmsList, OhmsList]:
        """Measure R and X at 'points' linearly spaced frequencies from start to stop in Hz.

        Returns the lists of the frequencies in Hz, the resistances R in Ohm and the reactances X in Ohm.
        """
        if start_frequency <= 0 or stop_frequency <= 0:
            msg = "Start and stop frequency must be greater than 0 Hz."
            raise ValueError(msg)
        frequencies = np.linspace(start_frequency, stop_frequency, points)
        return (
            frequencies.tolist(),
            np.asarray(self.simulate_resistance(frequencies), dtype=float).tolist(),
            np.asarray(self.simulate_reactance(frequencies), dtype=float).tolist(),
        )

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return a made-up identification in the four fields of *IDN?: manufacturer, model, serial number, firmware.

        The values say "Simulation", so a session file written with this driver cannot be mistaken for one of a real
        instrument. get_instrument_info() parses them into their keys.
        """
        return "Simulation,LCRmeter Simulation,SIM-0000,0.0.0-simulated"

    @command(returns=("instrument_info",), reads="state", composite=True)
    def get_instrument_info(self) -> InstrumentInfo:
        """Return the parsed identification with a fixed manufacturer, plus made-up values for the other keys."""
        info = self.parse_scpi_identification(self.get_identification())
        # a fixed text, so the manufacturer is spelled the same whatever the identification says
        info["manufacturer"] = "Simulation"
        info["hardware_version"] = "0.0-simulated"
        info["calibration"] = {"date": "2026-01-01", "due": "2027-01-01", "count": 1, "note": "simulated calibration"}
        info["other"] = {"simulated_circuit": "50 Ohm, 4 nH and 4 nF in series"}
        return info

    # --- Helpers: the simulated device under test ---

    def handle_set_value(self, mode: str, value: float) -> None:
        """Set the quantity that the sweep or step mode names to the value."""
        quantity = SET_MODES[mode]
        if quantity == "bias":
            self.bias = value
        elif quantity == "frequency":
            self.frequency = value

    def simulate_resistance(self, frequency: float | np.ndarray) -> float | np.ndarray:
        """Simulate the resistance of the device under test: 50 Ohm plus 1 Ohm per kHz, scaled by the bias."""
        # Calculate the base resistance, rising linearly with the frequency
        base_resistance = self.resistance + frequency / 1000.0
        # Adjust resistance based on the bias (using the arbitrary bias_coefficient)
        adjusted_resistance = base_resistance * (1 + self.bias_coefficient * self.bias)
        return self.simulate_noise(adjusted_resistance)

    def simulate_reactance(self, frequency: float | np.ndarray) -> float | np.ndarray:
        """Simulate reactance of the device under test."""
        angular_frequency = 2 * np.pi * frequency

        # Calculate inductive reactance (Inductance) and capacitive reactance
        x_l = angular_frequency * self.inductance
        x_c = -1 / (angular_frequency * self.capacitance)
        base_reactance = x_l + x_c

        # Adjust reactance based on the bias (using the arbitrary bias_coefficient)
        adjusted_reactance = base_reactance * (1 + self.bias_coefficient * self.bias)

        return self.simulate_noise(adjusted_reactance)

    def simulate_noise(self, value: float | np.ndarray) -> float | np.ndarray:
        """Add relative noise of up to +/- noise_level to the value; the mean stays at the value."""
        return value * (1 + self.noise_level * (2 * random() - 1))  # noqa: S311 - simulated noise
