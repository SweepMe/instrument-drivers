# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2021-2026 SweepMe! GmbH (sweep-me.net)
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
#
# Contribution: We like to thank Shayan Miri A. S. for providing the initial version of this driver.
#
# SweepMe! driver
# * Module: Logger
# * Instrument: Lauda Ecoline RE3xx

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Celsius = Annotated[float, Unit("°C")]
PumpPower = Annotated[int, Range(0, 5)]

# Operating mode label -> value of OUT SP 02
OPERATING_MODES: dict[str, int] = {"Off": 0, "On 50%": 1, "On 100%": 2, "Auto": 3}
OperatingMode = Literal[0, 1, 2, 3]

DEFAULT_TEMPERATURE_UNIT = "°C"


class Device(EmptyDevice):
    """Driver for the Lauda Ecoline Staredition RE 3xx thermostats: sets pump, cooling and bath temperature."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "RE3xx"

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 9600,
            "timeout": 1,
            "EOL": "\r\n",
        }

        self.variables = ["Outflow temperature", "Diagnosis"]
        self.units = ["°C", ""]  # literal: the static driver check does not resolve constants
        self.plottype = [True, True]
        self.savetype = [True, True]

        # GUI values as entered; configure converts them
        self.pump_power_text: Any = 0
        self.operating_mode_label: str = "Auto"
        self.temperature_text: Any = 0

        self.outflow_temperature: str = ""
        self.diagnosis: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Pump power": [0, 1, 2, 3, 4, 5],
            "Operating mode": ["Auto", "Off", "On 50%", "On 100%"],
            "Temperature": 0,
            "Temperature unit": [DEFAULT_TEMPERATURE_UNIT],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI values and set the unit of the outflow temperature."""
        self.pump_power_text = parameters.get("Pump power", 0)
        self.operating_mode_label = parameters.get("Operating mode", "Auto")
        self.temperature_text = parameters.get("Temperature", 0)

        temperature_unit = parameters.get("Temperature unit", DEFAULT_TEMPERATURE_UNIT)
        self.variables = ["Outflow temperature", "Diagnosis"]
        self.units = [temperature_unit, ""]
        self.plottype = [True, True]
        self.savetype = [True, True]

    def configure(self) -> None:
        """Set pump power, operating mode and bath temperature."""
        if self.operating_mode_label not in OPERATING_MODES:
            msg = f"Operating mode '{self.operating_mode_label}' is not one of {', '.join(OPERATING_MODES)}."
            raise ValueError(msg)

        try:
            pump_power = int(self.pump_power_text)
            temperature = float(self.temperature_text)
        except ValueError as e:
            msg = f"Pump power '{self.pump_power_text}' or temperature '{self.temperature_text}' is not a number."
            raise ValueError(msg) from e

        self.set_pump_power(pump_power)
        self.set_operating_mode(OPERATING_MODES[self.operating_mode_label])  # type: ignore[arg-type]
        self.set_temperature(temperature)

    def measure(self) -> None:
        """Read outflow temperature and diagnosis."""
        self.outflow_temperature = self.get_outflow_temperature()
        self.diagnosis = self.get_diagnosis()

    def call(self) -> list[str]:
        """Return outflow temperature and diagnosis as the instrument answers them."""
        return [self.outflow_temperature, self.diagnosis]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def set_pump_power(self, pump_power: PumpPower) -> None:
        """Set the pump power level, 0 switches the pump off."""
        self.port.write(f"OUT SP 01 {pump_power}")
        # confirmation of the thermostat, not evaluated
        self.port.read()

    @command
    def set_operating_mode(self, operating_mode: OperatingMode) -> None:
        """Set the cooling: 0 off, 1 on 50%, 2 on 100%, 3 automatic, which is needed to reach the bath temperature."""
        self.port.write(f"OUT SP 02 {operating_mode}")
        # confirmation of the thermostat, not evaluated
        self.port.read()

    @command
    def set_temperature(self, temperature: Celsius) -> None:
        """Set the bath temperature in °C, sent in the shortest form, e.g. 25 or 25.5."""
        self.port.write(f"OUT SP 00 {temperature:g}")
        # confirmation of the thermostat, not evaluated
        self.port.read()

    @command(returns=("outflow_temperature",), reads="measurement")
    def get_outflow_temperature(self) -> str:
        """Return the outflow or bath temperature (PV 00) in °C, as the instrument answers it."""
        self.port.write("IN PV 00")
        return self.port.read()

    @command(returns=("diagnosis",), reads="measurement")
    def get_diagnosis(self) -> str:
        """Return the status of the thermostat, see page 70 of the operating instructions."""
        self.port.write("STAT")
        return self.port.read()
