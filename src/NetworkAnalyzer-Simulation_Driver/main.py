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
# * Instrument: Simulated Network Analyzer

from __future__ import annotations

from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Hertz = Annotated[float, Unit("Hz")]
DecibelMilliwatts = Annotated[float, Unit("dBm")]
HertzList = list[Hertz]
Decibels = Annotated[float, Unit("dB")]
DecibelsList = list[Decibels]
Degrees = Annotated[float, Unit("deg")]
DegreesList = list[Degrees]
SParameter = Literal["S11", "S12", "S21", "S22"]

FREQUENCY_STEP_TYPES = ("Frequency step in Hz", "Logarithmic points")


def parse_terminals(terminals: str) -> list[int]:
    """Return the terminal numbers of a comma-separated text; spaces, empty and non-numeric tokens are skipped."""
    return [int(token) for token in str(terminals).replace(" ", "").split(",") if token.isdigit()]


class Device(EmptyDevice):
    """Device class to implement a simulated network analyzer."""

    # Complex S-parameter noise standard deviation at 0 dBm source power.
    REFERENCE_NOISE_STD: float = 0.01

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        # Sequencer Parameters
        self.shortname = "Simulation"

        self.variables = ["Frequency"]
        self.units = ["Hz"]
        self.plottype = [True]
        self.savetype = [True]

        # Measurement Parameters
        self.gui_parameters: dict[str, Any] = {}
        self.frequency_start: float = 1e9
        self.frequency_end: float = 5e9
        self.frequency_type: str = "Frequency step in Hz"
        self.f_steps_points: float = 0.1e9
        self._points: int = 51

        self.terminals: list[int] = []
        self.s_parameter: str = ""

        self.power: float = 0.0  # dBm
        self.no_noise: bool = False

    # check_driver: ignore DC004 - a hook of the NetworkAnalyzer module
    def find_ports(self) -> list[str]:
        """Return the port items offered when the user presses the 'Find ports' button."""
        return ["Port1", "Port2"]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Terminals": "1,2",
            "Sparameters": "",
            "SourcePower": ["0", "10", "20", "-10", "-20", "No Noise"],
            # All frequencies in Hz
            "FrequencyStart": 1e9,
            "FrequencyEnd": 5e9,
            "FrequencyStepPointsType": list(FREQUENCY_STEP_TYPES),
            "FrequencyStepPoints": 0.1e9,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned S-parameters; configure() converts the numbers."""
        self.gui_parameters = parameters
        self.s_parameter = parameters.get("Sparameters", "")
        self.terminals = parse_terminals(parameters.get("Terminals", "1,2"))

        # The returned variables depend on the selected S-parameters or terminals
        self.variables = ["Frequency"]
        self.units = ["Hz"]
        self.plottype = [True]
        self.savetype = [True]

        if self.s_parameter != "":
            self.variables += self.s_parameter.replace(" ", "").split(",")
        else:
            # create variable and units depending on the number of terminals
            for i in self.terminals:
                for j in self.terminals:
                    self.variables.append(f"S{i}{j}")

        self.units += [""] * (len(self.variables) - 1)
        self.plottype += [False] * (len(self.variables) - 1)
        self.savetype += [True] * (len(self.variables) - 1)

    def configure(self) -> None:
        """Convert and validate the GUI parameters."""
        parameters = self.gui_parameters
        self.frequency_start = float(parameters.get("FrequencyStart", 1e9))
        self.frequency_end = float(parameters.get("FrequencyEnd", 5e9))
        self.frequency_type = parameters.get("FrequencyStepPointsType", "Frequency step in Hz")
        if self.frequency_type not in FREQUENCY_STEP_TYPES:
            allowed = list(FREQUENCY_STEP_TYPES)
            msg = f"Frequency step type '{self.frequency_type}' is not supported. Use one of {allowed}."
            raise ValueError(msg)
        self.f_steps_points = float(parameters.get("FrequencyStepPoints", 0.1e9))
        if self.f_steps_points <= 0:
            msg = f"Frequency step or number of points must be greater than 0, not {self.f_steps_points}."
            raise ValueError(msg)

        terminals = str(parameters.get("Terminals", "1,2"))
        tokens = [token for token in terminals.replace(" ", "").split(",") if token]
        if self.s_parameter == "" and not all(token.isdigit() for token in tokens):
            msg = f"Terminals must be a comma-separated list of numbers such as '1,2', not '{terminals}'."
            raise ValueError(msg)

        # SourcePower is a dropdown of dBm levels plus "No Noise"; the power sets the SNR/noise floor.
        source_power = str(parameters.get("SourcePower", "0"))
        self.no_noise = source_power == "No Noise"
        try:
            self.power = 0.0 if self.no_noise else float(source_power)
        except ValueError:
            msg = f"Source power must be a number in dBm or 'No Noise', not '{source_power}'."
            raise ValueError(msg) from None

    def call(self) -> list[float]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        # simulate frequencies
        if self.frequency_type == "Frequency step in Hz":
            frequencies = np.arange(self.frequency_start, self.frequency_end, self.f_steps_points)
        else:
            frequencies = np.linspace(self.frequency_start, self.frequency_end, int(self.f_steps_points))
        results = [frequencies]

        # S-parameters simulation
        for counter, _var in enumerate(self.variables[1:]):
            simulated_parameter = self.simulate_s_parameter(len(frequencies), phase=counter)
            results.append(simulated_parameter)

        return results

    # check_driver: ignore DC004 - a hook of the NetworkAnalyzer module
    def find_calibrations(self, *args: object, **kwargs: object) -> list:  # noqa: ARG002
        """Return the names of the simulated calibrations; called by the NetworkAnalyzer module, arguments ignored."""
        return ["Calibration1", "Calibration2", "Calibration3"]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    # The commands do not need 'initialize' or 'configure'.

    # check_driver: ignore DC012 - Range is inclusive, but 0 Hz must be refused, and start must be below stop
    @command
    def set_frequency_range(
        self,
        start_frequency: Annotated[Hertz, Range(0.0, None)],
        stop_frequency: Annotated[Hertz, Range(0.0, None)],
        points: Annotated[int, Range(2, 10001)],
    ) -> None:
        """Set the sweep to 'points' linearly spaced frequencies from start to stop in Hz."""
        if start_frequency <= 0 or stop_frequency <= start_frequency:
            msg = "The start frequency must be greater than 0 Hz and lower than the stop frequency."
            raise ValueError(msg)
        self.frequency_start = start_frequency
        self.frequency_end = stop_frequency
        self._points = points

    @command(returns=("start_frequency", "stop_frequency", "points"), reads="setpoint")
    def get_frequency_range(self) -> tuple[Hertz, Hertz, int]:
        """Return (start frequency in Hz, stop frequency in Hz, number of points) of the sweep."""
        return float(self.frequency_start), float(self.frequency_end), int(self._points)

    @command
    def set_source_power(self, source_power: Annotated[DecibelMilliwatts, Range(-60.0, 30.0)]) -> None:
        """Set the source power in dBm. A higher power lowers the noise of the traces."""
        self.power = source_power

    @command(returns=("source_power",), reads="setpoint")
    def get_source_power(self) -> DecibelMilliwatts:
        """Return the source power in dBm."""
        return float(self.power)

    @command
    def set_noise(self, noise: bool) -> None:
        """Switch the simulated noise on (True) or off (False). Without noise the traces are reproducible."""
        self.no_noise = not noise

    @command(returns=("noise",), reads="setpoint")
    def get_noise(self) -> bool:
        """Return True if the simulated noise is on."""
        return not self.no_noise

    @command(returns=("frequency", "magnitude", "phase"))
    def measure_s_parameter(self, s_parameter: SParameter = "S21") -> tuple[HertzList, DecibelsList, DegreesList]:
        """Measure one S-parameter over the sweep.

        Returns the lists of the frequencies in Hz, the magnitudes in dB and the phases in degrees.
        """
        frequencies = np.linspace(self.frequency_start, self.frequency_end, self._points)
        trace = self.simulate_s_parameter(len(frequencies), phase=float(int(s_parameter[1]) + int(s_parameter[2])))
        return (
            frequencies.tolist(),
            (20 * np.log10(np.abs(trace) + 1e-12)).tolist(),
            np.angle(trace, deg=True).tolist(),
        )

    # --- Helpers: the simulated device under test ---

    def simulate_s_parameter(self, array_length: int, phase: float) -> np.ndarray:
        """Simulate an S-parameter trace of length *array_length*.

        S-parameters are dimensionless wave ratios and do not scale with the source power.
        A higher source power instead improves the SNR, so the additive measurement noise
        floor shrinks as the power increases. In "No Noise" mode the clean trace is returned
        for reproducible tests.
        """
        # A passive device: the magnitude stays between 0.05 and 0.95 (-26 dB to -0.4 dB) and the phase rolls off
        # linearly over the sweep, wrapping around +/-180 deg, as for a line with a delay.
        x = np.arange(array_length) / 5
        magnitude = 0.05 + 0.9 * np.sin(x - phase) ** 2
        s_param = magnitude * np.exp(-1j * (x + phase))

        if self.no_noise:
            return s_param

        # Source power sets the noise floor: higher power -> higher SNR -> smaller noise.
        noise_std = self.REFERENCE_NOISE_STD * 10 ** (-self.power / 20)
        rng = np.random.default_rng()
        noise = rng.normal(0.0, noise_std, array_length) + 1j * rng.normal(0.0, noise_std, array_length)
        return s_param + noise
