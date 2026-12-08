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
# * Module: Temperature
# * Instrument: Lake Shore Model 32x

"""SweepMe! Temperature driver for the Lake Shore Model 32x temperature controllers."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Percent = Annotated[float, Unit("%")]
TemperatureUnit = Literal["K", "C"]

SWEEP_MODES: list[str] = ["None", "Temperature"]

# GUI temperature unit -> argument of CUNI
TEMPERATURE_UNITS: dict[str, str] = {"K": "K", "°C": "C"}

# GUI heater range -> argument of RANG
HEATER_RANGES: dict[str, int] = {
    "Off": 0,
    "Low": 2,
    "High": 3,
}


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the Lake Shore Model 32x temperature controllers."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "Lake Shore 32x"

        self.variables = ["Temperature", "Power"]
        self.units = ["K", "%"]
        self.plottype = [True, True]  # True to plot data
        self.savetype = [True, True]  # True to save data

        self.port_manager = True
        self.port_types = ["COM"]

        self.port_properties = {
            "timeout": 5,
            "EOL": "\r\n",
            "baudrate": 1200,
            "bytesize": 7,
            "stopbits": 1,
            "parity": "O",
            "delay": 0.5,  # needed to avoid problems with reading temperature
        }

        # GUI parameters, converted and checked in configure()
        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "None"
        self.temperature_unit: str = "K"
        self.cuni_unit: str = "K"
        self.ramp: bool = False
        self.ramp_rate: float = 0.0
        self.heater_range: int = 0
        self.zero_power_afterwards: bool = False
        self.idle_temperature: float | None = None

        # Measured values
        self.temperature_measured: float = 0
        self.output_power: float = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": SWEEP_MODES,  # "Output in %", not implemented yet
            "TemperatureUnit": list(TEMPERATURE_UNITS),  # "Output" would use Volts additionally
            "HeaterRange": list(HEATER_RANGES),
            "ZeroPowerAfterSweep": True,
            "IdleTemperature": "",
            "MeasureT": True,
            "ReachT": True,
            "Rate": "",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.temperature_unit = parameters.get("TemperatureUnit", "K")

        self.variables = ["Temperature", "Power"]
        self.units = [self.temperature_unit, "%"]
        self.plottype = [True, True]  # True to plot data
        self.savetype = [True, True]  # True to save data

    def initialize(self) -> None:
        """Read the identification at the start of the run."""
        self.get_identification()

    def deinitialize(self) -> None:
        """Switch the heater off and set the idle temperature, if selected, at the end of the run."""
        if self.zero_power_afterwards:
            self.set_heater_range(0)  # Off

        if self.idle_temperature is not None:
            self.set_temperature(self.idle_temperature)

    def configure(self) -> None:
        """Convert and check the GUI values, then set the setpoint ramp and the temperature unit."""
        parameters = self.gui_parameters

        # Converted first, so that the teardown can use them even if a later value is invalid
        self.zero_power_afterwards = bool(parameters.get("ZeroPowerAfterSweep", True))
        idle_temperature = parameters.get("IdleTemperature", "")
        if str(idle_temperature).strip() == "":
            self.idle_temperature = None
        else:
            try:
                self.idle_temperature = float(idle_temperature)
            except (ValueError, TypeError) as e:
                msg = f"The idle temperature must be a number or empty, not '{idle_temperature}'."
                raise ValueError(msg) from e

        if self.sweep_mode not in SWEEP_MODES:
            msg = f"SweepMode '{self.sweep_mode}' is not supported. Choose one of {SWEEP_MODES}."
            raise ValueError(msg)
        self.cuni_unit = lookup(TEMPERATURE_UNITS, "TemperatureUnit", self.temperature_unit)
        self.heater_range = lookup(HEATER_RANGES, "HeaterRange", parameters.get("HeaterRange", "Off"))

        if self.sweep_mode == "Temperature":
            # Optional ramp of the setpoint; without a rate the setpoint is set directly
            rate = parameters.get("Rate", "")
            if str(rate).strip() == "":
                self.ramp = False
                self.ramp_rate = 0.0
            else:
                try:
                    self.ramp_rate = float(rate)
                except (ValueError, TypeError) as e:
                    msg = f"The rate must be a number or empty, not '{rate}'."
                    raise ValueError(msg) from e
                self.ramp = True
            self.set_setpoint_ramp_parameter(self.ramp, self.ramp_rate)

        self.set_temperature_unit(self.cuni_unit)

    def unconfigure(self) -> None:
        """Switch the heater off and set the idle temperature, if selected, when leaving the branch."""
        if self.zero_power_afterwards:
            self.set_heater_range(0)  # Off

        if self.idle_temperature is not None:
            self.set_temperature(self.idle_temperature)

    def apply(self) -> None:
        """Set the heater range and, in SweepMode Temperature, the sweep value as setpoint."""
        self.set_heater_range(self.heater_range)

        if self.sweep_mode == "Temperature":
            try:
                temperature = float(self.value)
            except (ValueError, TypeError) as e:
                msg = f"The temperature setpoint must be a number, not '{self.value}'."
                raise ValueError(msg) from e
            self.set_temperature(temperature)

    def read_result(self) -> None:
        """Read the temperature and the heater output."""
        self.temperature_measured = self.get_temperature()
        self.output_power = self.get_heater_output()

    def call(self) -> list[float]:
        """Return the temperature and the heater output in the order of self.variables."""
        return [self.temperature_measured, self.output_power]

    # check_driver: ignore DC004 - a hook of the Temperature module
    def measure_temperature(self) -> float:
        """Return the temperature in the selected unit for the module's reach check."""
        return self.get_temperature()

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # Temperatures are in the unit set with set_temperature_unit (K or °C), so they carry no Unit marker.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST)."""
        self.port.write("*RST")

    @command
    def clear(self) -> None:
        """Clear the status registers of the instrument (*CLS)."""
        self.port.write("*CLS")

    @command
    def set_temperature_unit(self, temperature_unit: TemperatureUnit) -> None:
        """Set the unit of the control sensor readings and the setpoint: K (Kelvin) or C (Celsius)."""
        self.port.write(f"CUNI {temperature_unit}")

    @command(returns=("temperature",))
    def get_temperature(self) -> float:
        """Return the temperature of the control sensor in the selected unit."""
        temperature = self.port.query("CDAT?")

        # sometimes a ";" is returned accidentally; in this case the temperature is read again
        if temperature == ";":
            temperature = self.port.query("CDAT?")

        return float(temperature)

    @command
    def set_temperature(self, temperature: float) -> None:
        """Set the temperature setpoint in the selected unit."""
        self.port.write(f"SETP {temperature:1.3f}")

    @command(returns=("temperature",), reads="setpoint")
    def get_temperature_setpoint(self) -> float:
        """Return the temperature setpoint in the selected unit."""
        return float(self.port.query("SETP?"))

    @command
    def set_manual_output(self, manual_output: Percent) -> None:
        """Set the manual heater output in %."""
        self.port.write(f"MOUT {manual_output:1.2f}")

    @command(returns=("manual_output",), reads="setpoint")
    def get_manual_output(self) -> Percent:
        """Return the manual heater output in %."""
        return float(self.port.query("MOUT?"))

    @command(returns=("heater_output",))
    def get_heater_output(self) -> Percent:
        """Return the heater output in %."""
        return float(self.port.query("HEAT?"))

    @command
    def set_heater_range(self, heater_range: int) -> None:
        """Set the heater range: 0 = Off, 2 = Low, 3 = High."""
        self.port.write(f"RANG {heater_range}")

    @command(returns=("heater_range",), reads="setpoint")
    def get_heater_range(self) -> int:
        """Return the heater range: 0 = Off, 2 = Low, 3 = High."""
        return int(self.port.query("RANG?"))

    @command
    def set_ramp_rate(self, ramp_rate: float) -> None:
        """Set the rate of the setpoint ramp in units of the selected temperature unit per minute."""
        self.port.write(f"RAMPR {ramp_rate:1.2f}")

    @command(returns=("ramp_rate",), reads="setpoint")
    def get_ramp_rate(self) -> float:
        """Return the rate of the setpoint ramp."""
        return float(self.port.query("RAMPR?"))

    @command
    def set_ramp(self, ramp: bool) -> None:
        """Switch the setpoint ramp on or off."""
        self.port.write(f"RAMP {int(ramp)}")

    @command(returns=("ramping",), reads="state")
    def is_ramping(self) -> bool:
        """Return whether the setpoint is ramping at the moment (RAMPS?)."""
        return bool(int(self.port.query("RAMPS?")))

    @command(composite=True)
    def set_setpoint_ramp_parameter(self, ramp: bool, ramp_rate: float) -> None:
        """Set the rate of the setpoint ramp and switch the ramp on or off."""
        self.set_ramp_rate(ramp_rate)
        self.set_ramp(ramp)

    @command(returns=("ramping", "ramp_rate"), reads="state", composite=True)
    def get_setpoint_ramp_parameter(self) -> tuple[int, float]:
        """Return the ramp status (1 = ramping, 0 = not ramping) and the rate of the setpoint ramp."""
        ramp_rate = self.get_ramp_rate()
        ramping = self.is_ramping()
        return int(ramping), ramp_rate
