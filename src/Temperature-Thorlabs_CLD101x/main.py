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
# * Instrument: Thorlabs CLD101x (CLD1010LP, CLD1011LP, CLD1015)

# The TEC commands of the CLD101x (SOURce2, OUTPut2, SENSe2) are shared with the ITC4000 series, which is supported by
# the Temperature-Thorlabs_Series4000 driver. Fixes to the TEC communication may apply to both drivers.
# The laser diode output of the CLD101x is controlled by the Switch-Thorlabs_CLD101x driver.

from __future__ import annotations

import contextlib
import time
from typing import Any

from pysweepme.EmptyDeviceClass import EmptyDevice


class Device(EmptyDevice):
    """Driver for the TEC temperature controller of the Thorlabs CLD101x laser diode and temperature controllers."""

    def __init__(self) -> None:
        """Initialize measurement and analysis parameter."""
        EmptyDevice.__init__(self)

        self.shortname = "CLD101x TEC"
        self.variables = ["Temperature"]
        self.units = ["°C"]
        self.plottype = [True]
        self.savetype = [True]

        # Device Communication
        self.port_manager = True
        self.port_types = ["USB"]
        self.port_properties = {
            "timeout": 1,
        }

        # Measurement Parameter
        self.sweep_mode: str = "None"
        self.use_reach: bool = True  # use the SweepMe! reach temperature feature of the Temperature module
        self.temperature_units = {
            "°C": "C",
            "°F": "F",
            "K": "K",
        }
        self.temperature_unit: str = "C"
        self.temperature_max: float = 0.0
        self.temperature_min: float = 0.0
        self.measured_temperature: float = 0.0
        self.idle_temperature: str = ""  # temperature set in unconfigure, empty string means no action
        self.zero_power_after_sweep: bool = False  # whether to switch off the TEC output after the sweep

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        del parameters
        return {
            "SweepMode": ["Temperature", "None"],
            "TemperatureUnit": list(self.temperature_units.keys()),
            "ReachT": True,
            "IdleTemperature": "",
            "ZeroPowerAfterSweep": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Apply the parameters received from the SweepMe GUI or the pysweepme instance to the driver instance."""
        self.sweep_mode = parameters.get("SweepMode", "None")

        unit = parameters.get("TemperatureUnit", "°C")
        self.temperature_unit = self.temperature_units.get(unit, "C")
        self.units = [unit]

        self.idle_temperature = str(parameters.get("IdleTemperature", "")).strip()
        self.zero_power_after_sweep = bool(parameters.get("ZeroPowerAfterSweep", False))

        self.use_reach = bool(parameters.get("ReachT", True))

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

    def configure(self) -> None:
        """Configure the device."""
        self.set_temperature_unit(self.temperature_unit)

        # The TEC source function can only be changed while the TEC output is off
        if not self.get_source_function().startswith("TEMP"):
            self.set_output_state(False)
            self.set_source_function("TEMP")

        self.update_temperature_limits()

    def unconfigure(self) -> None:
        """Set the idle temperature if given."""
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
        self.wait_for_operation_complete()

    def read_result(self) -> None:
        """Read the measured temperature."""
        self.measured_temperature = self.measure_temperature()

    def call(self) -> float:
        """Return the current temperature."""
        return self.measured_temperature

    """ here, communication commands are wrapped into python convenience functions """

    def get_identification(self) -> str:
        """Return the device identification string."""
        return str(self.port.query("*IDN?").strip())

    def set_temperature_unit(self, unit: str) -> None:
        """Set the temperature unit. Possible values: C, F, K."""
        self.port.write(f"UNIT:TEMP {unit}")

    def set_source_function(self, function: str) -> None:
        """Set the TEC source function. Possible values: TEMP, CURR."""
        self.port.write(f"SOUR2:FUNC {function}")

    def get_source_function(self) -> str:
        """Return the TEC source function, e.g. TEMP or CURR."""
        return str(self.port.query("SOUR2:FUNC?").strip().upper())

    def set_output_state(self, output_state: bool) -> None:
        """Switch the TEC output on or off."""
        self.port.write(f"OUTP2 {'ON' if output_state else 'OFF'}")

    def get_max_temperature(self) -> float:
        """Return the upper limit of the temperature setpoint."""
        return float(self.port.query("SOUR2:TEMP:LIM:UPP?"))

    def get_min_temperature(self) -> float:
        """Return the lower limit of the temperature setpoint."""
        return float(self.port.query("SOUR2:TEMP:LIM:LOW?"))

    def update_temperature_limits(self) -> None:
        """Update the upper and lower limit of the temperature setpoint."""
        self.temperature_max = self.get_max_temperature()
        self.temperature_min = self.get_min_temperature()

    def set_temperature(self, temperature: float) -> None:
        """Set the TEC temperature setpoint within the limits set at the device."""
        if not self.temperature_min <= temperature <= self.temperature_max:
            msg = (
                f"Temperature setpoint {temperature} is out of limits. "
                f"MIN: {self.temperature_min} MAX: {self.temperature_max}."
            )
            raise ValueError(msg)

        self.port.write(f"SOUR2:TEMP {temperature}")

    def measure_temperature(self) -> float:
        """Perform a temperature measurement and return the result."""
        return float(self.port.query("MEAS:TEMP?"))

    def wait_for_operation_complete(self, timeout: float = 10.0) -> bool:
        """Wait until the operation complete query returns 1."""
        start_time = time.time()
        while not self.is_run_stopped():
            if self.port.query("*OPC?").strip() == "1":
                return True

            if time.time() - start_time > timeout:
                return False

            time.sleep(0.01)

        return False
