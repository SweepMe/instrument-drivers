# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2019-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Hameg HM8118

from __future__ import annotations

from typing import Annotated, Any

import numpy as np
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Hertz = Annotated[float, Unit("Hz"), Range(20, 200e3)]
AcVoltage = Annotated[float, Unit("V"), Range(0.05, 1.5)]
BiasVoltage = Annotated[float, Unit("V"), Range(0, 5)]
TriggerDelay = Annotated[float, Unit("s"), Range(0, 40)]
AverageCount = Annotated[int, Range(1, 99)]
# PMOD: 0 AUTO, 1 L-Q, 2 L-R, 3 C-D, 4 C-R, 5 R-Q, 6 Z-Theta, 7 Y-Theta, 8 R-X, 9 G-B, 10 N-Theta, 11 M
ParameterMode = Annotated[int, Range(0, 11)]
# MMOD: 0 continuous, 1 triggered by software (*TRG), 2 triggered externally by a TTL pulse
TriggerMode = Annotated[int, Range(0, 2)]

ALLOWED_FREQUENCIES = np.asarray(
    [
        20, 24, 25, 30, 36, 40, 45, 50, 60, 72, 75, 80, 90, 100, 120, 150, 180, 200, 240, 250, 300, 360, 400, 450, 500,
        600, 720, 750, 800, 900, 1e3, 1200, 1500, 1800, 2e3, 2400, 2500, 3e3, 3600, 4e3, 4500, 5e3, 6e3, 7200, 7500,
        8e3, 9e3, 10e3, 12e3, 15e3, 18e3, 20e3, 24e3, 25e3, 30e3, 36e3, 40e3, 45e3, 50e3, 60e3, 72e3, 75e3, 80e3,
        90e3, 100e3, 120e3, 150e3, 180e3, 200e3,
    ],
)  # fmt: skip
INTEGRATIONS = {
    "Fast": 0,
    "Medium": 1,
    "Slow": 2,
}
TRIGGER_MODES = {
    "Internal": 1,
    "External": 2,
}
SWEEP_MODES = ["None", "Frequency in Hz", "Voltage bias in V"]
PMOD_RX = 8
PMOD_CD = 3


class Device(EmptyDevice):
    """Driver for the Hameg HM8118 LCR bridge: resistance and reactance at frequency and voltage bias."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "HM8118"

        self.variables = ["R", "X", "Frequency", "Voltage bias"]
        self.units = ["V/A", "V/A", "Hz", "V"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.port_manager = True
        self.port_types = ["COM", "GPIB"]
        self.port_properties = {
            "timeout": 20,
            "EOL": "\r",
            "baudrate": 9600,
            "delay": 0.15,
        }

        self.allowed_frequencies = ALLOWED_FREQUENCIES

        self.gui_parameters: dict[str, Any] = {}
        self.sweepmode: str = "None"
        self.stepmode: str = "None"
        self.ValueTypeRMS: str = "Voltage RMS in V:"  # attribute names kept for scripts
        self.ValueRMS: float = 0.1
        self.ValueTypeBias: str = "Voltage bias in V:"
        self.ValueBias: float = 0.0
        self.ValueFrequency: float = 1000.0
        self.integration: str = "Fast"
        self.integration_index: int = 0
        self.average: int = 1
        self.trigger_type: str = "Internal"
        self.trigger_delay: float = 0.0
        self.external_bias: bool = False

        self.R: float = float("nan")
        self.X: float = float("nan")
        self.F: float = float("nan")
        self.Bias: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters of the LCRmeter module with their defaults."""
        return {
            "Average": ["1", "2", "4", "8", "16", "32", "64"],
            "SweepMode": SWEEP_MODES,
            "StepMode": SWEEP_MODES,
            "Integration": list(INTEGRATIONS),
            "ValueTypeRMS": ["Voltage RMS in V:"],
            "ValueRMS": 0.1,  # minimum possible signal
            "ValueTypeBias": ["Voltage bias in V:"],
            "ValueBias": 0.0,
            "Frequency": 1000.0,
            "Trigger": ["Internal", "External"],
            "TriggerDelay": 0.0,
            "ExternalBias": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; initialize() converts and checks the numbers."""
        self.gui_parameters = parameters
        self.sweepmode = str(parameters.get("SweepMode", "None"))
        self.stepmode = str(parameters.get("StepMode", "None"))
        self.ValueTypeRMS = str(parameters.get("ValueTypeRMS", "Voltage RMS in V:"))
        self.ValueTypeBias = str(parameters.get("ValueTypeBias", "Voltage bias in V:"))
        self.integration = str(parameters.get("Integration", "Fast"))
        self.trigger_type = str(parameters.get("Trigger", "Internal"))
        self.external_bias = bool(parameters.get("ExternalBias", False))

    def initialize(self) -> None:
        """Check the parameters, reset the LCR bridge, lock its display and set circuit, range and output."""
        self.ValueRMS = self._number("ValueRMS", 0.1)
        self.ValueBias = self._number("ValueBias", 0.0)
        self.ValueFrequency = self._number("Frequency", 1000.0)
        self.trigger_delay = self._number("TriggerDelay", 0.0)
        self.average = int(self._number("Average", 1))
        if self.integration not in INTEGRATIONS:
            msg = f"Integration '{self.integration}' is not supported. Use one of {list(INTEGRATIONS)}."
            raise ValueError(msg)
        self.integration_index = INTEGRATIONS[self.integration]

        if not 0.05 <= self.ValueRMS <= 1.5:  # noqa: PLR2004 - limits of the instrument
            msg = "The AC signal (Voltage RMS in V) of the Hameg HM8118 must be between 0.05 V and 1.5 V."
            raise ValueError(msg)
        if self.ValueTypeBias.startswith("Voltage bias") and not 0.0 <= self.ValueBias <= 5.0:  # noqa: PLR2004
            msg = "The voltage bias of the Hameg HM8118 must be between 0 V and 5 V."
            raise ValueError(msg)
        if not 20 <= self.ValueFrequency <= 200e3:  # noqa: PLR2004
            msg = "The frequency of the Hameg HM8118 must be between 20 Hz and 200 kHz."
            raise ValueError(msg)
        if self.trigger_type == "Internal" and not 0.0 <= self.trigger_delay <= 40:  # noqa: PLR2004
            msg = "The trigger delay of the Hameg HM8118 must be between 0 s and 40 s."
            raise ValueError(msg)

        # checks the communication
        self.get_identification()

        # reset to default values, so that the same configuration is always restored
        self.reset()
        # lock the display so that users cannot interfere with the measurement
        self.set_display_lock(True)
        self.set_parallel_circuit()
        # auto range applies to all measurement procedures, so it is set once
        self.set_autorange()
        self.set_normal_output()

    def deinitialize(self) -> None:
        """Unlock the display so that the front panel can be used again."""
        self.set_display_lock(False)

    def configure(self) -> None:
        """Set integration, averages, R-X mode, trigger, frequency, AC voltage and bias."""
        self.set_integration(self.integration)
        self.set_average_count(max(self.average, 1))
        # R-X measures real and imaginary part of the impedance
        self.set_parameter_mode(PMOD_RX)

        if self.trigger_type in TRIGGER_MODES:
            # a new triggered measurement per point makes sure that a former state does not influence the new point;
            # the continuous mode might lead to wrong values, e.g. if voltage or frequency quickly change
            self.set_trigger_mode(TRIGGER_MODES[self.trigger_type])
            if self.trigger_type == "External":
                self.set_trigger_delay(self.trigger_delay)
        else:
            self.set_trigger_mode(0)  # no trigger, measurement is running continuously

        # values of the GUI, they might be overwritten by sweep mode or step mode
        self.set_frequency(self.ValueFrequency)
        if self.ValueTypeRMS.startswith("Voltage RMS"):
            self.set_ac_voltage(self.ValueRMS)
        if self.ValueTypeBias.startswith("Voltage bias"):
            self.set_bias_voltage(self.ValueBias)

    def unconfigure(self) -> None:
        """Set 1 kHz, 100 mV, C-D mode, continuous measurement and 0 V bias."""
        self.set_frequency(1000)
        self.set_ac_voltage(0.1)
        self.set_parameter_mode(PMOD_CD)  # C-D shows the capacitance when no measurement is running
        self.set_trigger_mode(0)
        # 0 V bias, to not accidentally apply a voltage to a device
        self.set_bias_voltage(0)

    def poweron(self) -> None:
        """Switch on the bias."""
        self.set_bias(True)

    def poweroff(self) -> None:
        """Switch off the bias."""
        self.set_bias(False)

    def apply(self) -> None:
        """Apply the step value of an outer module and the sweep value of this module."""
        if self.stepmode.startswith("Voltage bias"):
            self.set_bias_voltage(float(self.stepvalue))
        elif self.stepmode.startswith("Frequency"):
            self.set_frequency(self.find_nearest_frequency(float(self.stepvalue)))

        if self.sweepmode.startswith("Voltage bias"):
            self.set_bias_voltage(float(self.value))
        elif self.sweepmode.startswith("Frequency"):
            self.set_frequency(self.find_nearest_frequency(float(self.value)))

    def measure(self) -> None:
        """Trigger a measurement by software if the trigger is internal."""
        if self.trigger_type == "Internal":
            self.trigger_measurement()

    def request_result(self) -> None:
        """Wait for the triggered measurement and request R and X."""
        if self.trigger_type == "Internal":
            # the answer of *OPC? arrives when the measurement is completed
            self.port.read()
        self.port.write("XALL?")

    def read_result(self) -> None:
        """Read R and X, frequency and bias."""
        values = [float(value) for value in self.port.read().split(",")]
        self.R, self.X = values[0:2]
        self.F = self.get_frequency()
        self.Bias = self.get_bias_voltage()

    def call(self) -> list[float]:
        """Return R, X, frequency and voltage bias."""
        return [self.R, self.X, self.F, self.Bias]

    # --- Helpers ---

    def _number(self, key: str, default: float) -> float:
        """Return a GUI parameter as number."""
        value = self.gui_parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number, not '{value}'."
            raise ValueError(msg) from None

    def find_nearest_frequency(self, frequency: float) -> float:
        """Return the frequency of the HM8118 closest to the given one."""
        return float(ALLOWED_FREQUENCIES[np.abs(ALLOWED_FREQUENCIES - frequency).argmin()])

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string."""
        return self.port.query("*IDN?")

    @command(kind="run")
    def reset(self) -> None:
        """Reset the LCR bridge to its default values."""
        self.port.write("*RST")

    @command
    def set_display_lock(self, display_lock: bool) -> None:
        """Lock or unlock the front panel."""
        self.port.write(f"LOCK {int(display_lock)}")

    @command(kind="run")
    def set_parallel_circuit(self) -> None:
        """Set the equivalent circuit to parallel."""
        self.port.write("CIRC 1")

    @command(kind="run")
    def set_autorange(self) -> None:
        """Set the measurement range to auto."""
        self.port.write("RNGH 0")

    @command(kind="run")
    def set_normal_output(self) -> None:
        """Display normal values (no deviation or percentage)."""
        self.port.write("OUTP 0")

    @command
    def set_integration(self, integration: str) -> None:
        """Set the measurement rate: Fast, Medium or Slow."""
        if integration not in INTEGRATIONS:
            msg = f"Integration '{integration}' is not supported. Use one of {list(INTEGRATIONS)}."
            raise ValueError(msg)
        self.port.write(f"RATE {INTEGRATIONS[integration]}")

    @command
    def set_average_count(self, average_count: AverageCount) -> None:
        """Set the number of averages; 1 switches the average mode off."""
        if average_count <= 1:
            self.port.write("AVGM 0")
        else:
            self.port.write("AVGM 1")
            self.port.write(f"NAVG {average_count}")

    @command
    def set_parameter_mode(self, parameter_mode: ParameterMode) -> None:
        """Set the measured parameters, e.g. 3 for C-D or 8 for R-X."""
        self.port.write(f"PMOD {parameter_mode}")

    @command
    def set_trigger_mode(self, trigger_mode: TriggerMode) -> None:
        """Set the trigger: 0 continuous, 1 by software (*TRG), 2 external TTL pulse."""
        self.port.write(f"MMOD {trigger_mode}")

    @command
    def set_trigger_delay(self, trigger_delay: TriggerDelay) -> None:
        """Set the delay of the external trigger in s."""
        self.port.write(f"$STL {int(float(trigger_delay) * 1000)}")  # sent in ms

    @command
    def set_frequency(self, frequency: Hertz) -> None:
        """Set the frequency; only the frequencies of the HM8118 are possible, see find_nearest_frequency."""
        self.port.write(f"FREQ {frequency:1.5e}")

    @command(returns=("frequency",), reads="setpoint")
    def get_frequency(self) -> Hertz:
        """Return the frequency."""
        return float(self.port.query("FREQ?"))

    @command
    def set_ac_voltage(self, ac_voltage: AcVoltage) -> None:
        """Set the RMS voltage of the AC signal, 0.05 to 1.5 V."""
        self.port.write(f"VOLT {ac_voltage:1.3f}")

    @command
    def set_bias_voltage(self, bias_voltage: BiasVoltage) -> None:
        """Set the voltage bias, 0 to 5 V."""
        self.port.write(f"VBIA {bias_voltage:1.3e}")

    @command(returns=("bias_voltage",), reads="setpoint")
    def get_bias_voltage(self) -> BiasVoltage:
        """Return the voltage bias."""
        return float(self.port.query("VBIA?"))

    @command
    def set_bias(self, bias_on: bool) -> None:
        """Switch the internal bias on or off; an external bias (BIAS 2) is not supported yet."""
        self.port.write(f"BIAS {int(bias_on)}")

    @command(kind="run")
    def trigger_measurement(self) -> None:
        """Trigger a measurement; the answer of *OPC? arrives when it is completed and is read in request_result."""
        self.port.write("*TRG; *OPC?")
