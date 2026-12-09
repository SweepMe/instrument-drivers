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
# * Module: Switch
# * Instrument: Thorlabs CLD101x (CLD1010LP, CLD1011LP, CLD1015)

# The TEC of the CLD101x is controlled by the Temperature-Thorlabs_CLD101x driver.

from __future__ import annotations

import contextlib
from typing import Any

from pysweepme.EmptyDeviceClass import EmptyDevice


class Device(EmptyDevice):
    """Driver for the laser diode output of the Thorlabs CLD101x laser diode and temperature controllers."""

    def __init__(self) -> None:
        """Initialize measurement and analysis parameter."""
        EmptyDevice.__init__(self)

        self.shortname = "CLD101x LD"
        self.variables = ["LD current", "LD voltage", "PD current", "Optical power"]
        self.units = ["A", "V", "A", "W"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        # Device Communication
        self.port_manager = True
        self.port_types = ["USB"]
        self.port_properties = {
            "timeout": 1,
        }

        # SweepMode to LD source function
        self.source_functions = {
            "Current in A": "CURR",
            "Power in W": "POW",
        }

        # Measurement Parameter
        self.sweep_mode: str = "None"
        self.current_limit: float = 0.0
        self.pd_response: str = ""  # PD response in A/W, empty string keeps the value set at the device
        self.pd_bias: bool = False
        self.pd_bias_voltage: float = 0.0
        self.modulation: bool = False

        # Measured values
        self.ld_current: float = float("nan")
        self.ld_voltage: float = float("nan")
        self.pd_current: float = float("nan")
        self.optical_power: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        new_parameters: dict[str, Any] = {
            "SweepMode": ["Current in A", "Power in W", "None"],
            "Current limit in A": "0.1",
        }

        if parameters.get("SweepMode", "Current in A") == "Power in W":
            new_parameters["PD response in A/W"] = ""

        new_parameters["PD bias"] = False
        if parameters.get("PD bias", False):
            new_parameters["PD bias voltage in V"] = "0.0"

        new_parameters["Modulation"] = False

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Apply the parameters received from the SweepMe GUI or the pysweepme instance to the driver instance."""
        self.sweep_mode = parameters.get("SweepMode", "Current in A")
        self.current_limit = float(parameters.get("Current limit in A", "0.1"))

        if self.sweep_mode == "Power in W":
            self.pd_response = str(parameters.get("PD response in A/W", "")).strip()

        self.pd_bias = bool(parameters.get("PD bias", False))
        if self.pd_bias:
            self.pd_bias_voltage = float(parameters.get("PD bias voltage in V", "0.0"))

        self.modulation = bool(parameters.get("Modulation", False))

    def connect(self) -> None:
        """Establish connection to device."""
        # In some instances Thorlabs 4000-type devices do not respond to the first command, so the IDN command is
        # tried multiple times
        identification = ""
        for _ in range(4):
            with contextlib.suppress(Exception):
                identification = self.get_identification()
                break

        if not identification:
            msg = "Failed to connect to the device after multiple attempts. Try restarting the device or SweepMe!."
            raise RuntimeError(msg)

        if "CLD101" not in identification:
            msg = f"Unsupported device: {identification}. Only the Thorlabs CLD101x series is supported."
            raise RuntimeError(msg)

    def initialize(self) -> None:
        """Clear the status and check the protection circuits."""
        self.clear_status()

        if self.is_interlock_tripped():
            msg = "The interlock circuit of the CLD101x is open. Close the interlock to use the laser diode output."
            raise RuntimeError(msg)

        if self.is_keylock_tripped():
            msg = "The key lock of the CLD101x is active. Unlock the key switch to use the laser diode output."
            raise RuntimeError(msg)

    def configure(self) -> None:
        """Configure the laser diode output."""
        # The source function can only be changed while the LD output is off
        self.set_output_state(False)

        max_current_limit = self.get_max_current_limit()
        if not 0 <= self.current_limit <= max_current_limit:
            msg = f"Current limit {self.current_limit} A is out of range. MIN: 0 MAX: {max_current_limit}."
            raise ValueError(msg)
        self.set_current_limit(self.current_limit)

        if self.sweep_mode in self.source_functions:
            self.set_source_function(self.source_functions[self.sweep_mode])

        # Start from zero so that switching on the output does not apply a previous setpoint
        if self.sweep_mode == "Current in A":
            self.set_current(0.0)
        elif self.sweep_mode == "Power in W":
            if self.pd_response:
                self.set_pd_response(float(self.pd_response))
            self.set_power(0.0)

        self.set_pd_bias_state(self.pd_bias)
        if self.pd_bias:
            self.set_pd_bias_voltage(self.pd_bias_voltage)

        self.set_modulation_state(self.modulation)

        self.check_errors()

    def poweron(self) -> None:
        """Switch on the laser diode output."""
        self.set_output_state(True)

    def poweroff(self) -> None:
        """Switch off the laser diode output."""
        self.set_output_state(False)

    def apply(self) -> None:
        """Set the laser diode current or optical power."""
        if self.sweep_mode == "Current in A":
            self.set_current(float(self.value))
        elif self.sweep_mode == "Power in W":
            self.set_power(float(self.value))

    def read_result(self) -> None:
        """Measure laser diode current and voltage, photodiode current and optical power."""
        self.ld_current = self.measure_ld_current()
        self.ld_voltage = self.measure_ld_voltage()
        self.pd_current = self.measure_pd_current()
        self.optical_power = self.measure_optical_power()

    def call(self) -> list[float]:
        """Return the measured values."""
        return [self.ld_current, self.ld_voltage, self.pd_current, self.optical_power]

    """ here, communication commands are wrapped into python convenience functions """

    def get_identification(self) -> str:
        """Return the device identification string."""
        return str(self.port.query("*IDN?").strip())

    def clear_status(self) -> None:
        """Clear all event registers and the error queue."""
        self.port.write("*CLS")

    def check_errors(self) -> None:
        """Read the error queue and raise an exception if the device reports an error."""
        errors = []
        for _ in range(10):  # the error queue holds up to 10 entries
            response = self.port.query("SYST:ERR?").strip()
            if int(response.split(",")[0]) == 0:
                break
            errors.append(response)

        if errors:
            msg = "The CLD101x reported errors: " + "; ".join(errors)
            raise RuntimeError(msg)

    def is_interlock_tripped(self) -> bool:
        """Return True if the interlock circuit protection is tripped."""
        return bool(self.port.query("OUTP:PROT:INTL?").strip() == "1")

    def is_keylock_tripped(self) -> bool:
        """Return True if the key lock protection is tripped."""
        return bool(self.port.query("OUTP:PROT:KEYL?").strip() == "1")

    def set_output_state(self, output_state: bool) -> None:
        """Switch the laser diode output on or off."""
        self.port.write(f"OUTP1 {'ON' if output_state else 'OFF'}")

    def set_source_function(self, function: str) -> None:
        """Set the laser diode source function. Possible values: CURR, POW."""
        self.port.write(f"SOUR:FUNC {function}")

    def get_max_current_limit(self) -> float:
        """Return the maximum settable laser diode current limit in A."""
        return float(self.port.query("SOUR:CURR:LIM? MAX"))

    def set_current_limit(self, current_limit: float) -> None:
        """Set the laser diode current limit in A."""
        self.port.write(f"SOUR:CURR:LIM {current_limit}")

    def set_current(self, current: float) -> None:
        """Set the laser diode current setpoint in A. The setpoint must not exceed the current limit."""
        if not 0 <= current <= self.current_limit:
            msg = f"Current setpoint {current} A is out of range. MIN: 0 MAX: {self.current_limit} (current limit)."
            raise ValueError(msg)

        self.port.write(f"SOUR:CURR {current}")

    def set_power(self, power: float) -> None:
        """Set the optical power setpoint in W."""
        if power < 0:
            msg = f"Power setpoint {power} W must not be negative."
            raise ValueError(msg)

        self.port.write(f"SOUR:POW {power}")

    def set_pd_response(self, response: float) -> None:
        """Set the photodiode response in A/W that is used to calculate the optical power."""
        self.port.write(f"SENS:CORR:POW:PDI:RESP {response}")

    def set_pd_bias_state(self, pd_bias: bool) -> None:
        """Switch the photodiode bias on or off."""
        self.port.write(f"INP:BIAS {'ON' if pd_bias else 'OFF'}")

    def set_pd_bias_voltage(self, voltage: float) -> None:
        """Set the photodiode bias voltage in V."""
        self.port.write(f"INP:BIAS:VOLT {voltage}")

    def set_modulation_state(self, modulation: bool) -> None:
        """Switch the analog modulation of the laser diode current on or off."""
        self.port.write(f"SOUR:AM {'ON' if modulation else 'OFF'}")

    def measure_ld_current(self) -> float:
        """Perform a laser diode current measurement and return the result in A."""
        return float(self.port.query("MEAS:CURR?"))

    def measure_ld_voltage(self) -> float:
        """Perform a laser diode voltage measurement and return the result in V."""
        return float(self.port.query("MEAS:VOLT?"))

    def measure_pd_current(self) -> float:
        """Perform a photodiode current measurement and return the result in A."""
        return float(self.port.query("MEAS:CURR2?"))

    def measure_optical_power(self) -> float:
        """Perform an optical power measurement via the photodiode current and return the result in W."""
        return float(self.port.query("MEAS:POW?"))
