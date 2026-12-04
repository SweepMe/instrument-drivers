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

# SweepMe! driver
# * Module: Temperature
# * Instrument: Oxford Instruments Mercury iTC

"""SweepMe! driver of the Oxford Instruments Mercury iTC temperature controller (SCPI command set)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import CommandError, Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Kelvin = Annotated[float, Unit("K")]
KelvinPerMinute = Annotated[float, Unit("K/min")]
Percent = Annotated[float, Unit("%")]
Watts = Annotated[float, Unit("W")]
Ohms = Annotated[float, Unit("Ω")]
Volts = Annotated[float, Unit("V")]
Lock = Literal["OFF", "SOFT", "ON"]

TEMPERATURE_UNITS: list[str] = ["K", "°C", "°F"]
"""The units offered for the temperature; the controller itself works in K."""


class Device(EmptyDevice):
    """Driver for the Oxford Instruments Mercury iTC temperature controller."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Mercury iTC"

        self.variables = ["Temperature", "Power"]
        self.units = ["K", "W"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM", "GPIB", "TCPIP"]
        self.port_properties = {
            "timeout": 1,
            "EOL": "\n",
            "baudrate": 9600,  # 9600, 19200, 38400, 57600, 115200
            "stopbits": 1,
            "parity": "N",
            "delay": 0.05,
        }

        self.sweep_mode: str = "None"
        self.temperature_unit: str = "K"
        self.zero_power_afterwards: bool = True
        self.measure_t: bool = True
        self.reach_temperature: bool = False

        # boards found in the catalogue at connect, e.g. "MB1.T1:TEMP" and "MB0.H1:HTR"
        self.board_temp: str = ""
        self.board_heater: str = ""
        self.board_aux: str = ""

        self.temperature: float = float("nan")
        self.output_power: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["None", "Temperature", "Output in %"],
            "TemperatureUnit": list(TEMPERATURE_UNITS),
            "ZeroPowerAfterSweep": True,
            "MeasureT": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections; the variable unit follows the selected temperature unit."""
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.temperature_unit = parameters.get("TemperatureUnit", "K")
        self.zero_power_afterwards = bool(parameters.get("ZeroPowerAfterSweep", True))
        self.measure_t = bool(parameters.get("MeasureT", True))
        # A field of the Temperature module, which waits for the setpoint itself through measure_temperature().
        self.reach_temperature = bool(parameters.get("ReachT", False))

        self.variables = ["Temperature", "Power"]
        self.units = [self.temperature_unit, "W"]
        self.plottype = [True, True]
        self.savetype = [True, True]

    def connect(self) -> None:
        """Identify the controller and find its temperature and heater boards in the catalogue."""
        self.get_identification()

        # typical answer: STAT:SYS:CAT:DEV:MB0.H1:HTR:DEV:MB1.T1:TEMP
        catalogue = self.get_catalogue()
        for board in catalogue.split(":DEV:")[1:]:  # the first element is "STAT:SYS:CAT"
            if board.startswith("MB"):  # a mother board; daughter boards ("DB...") are not supported yet
                if board.endswith("HTR"):
                    self.board_heater = board
                elif board.endswith("TEMP"):
                    self.board_temp = board
                elif board.endswith("AUX"):
                    self.board_aux = board

        if not self.board_temp:
            msg = f"The Mercury iTC reports no temperature board on its mother board. Catalogue: '{catalogue}'."
            raise ValueError(msg)

    def initialize(self) -> None:
        """Lock the front panel softly for the run."""
        self.set_lock("SOFT")

    def deinitialize(self) -> None:
        """Unlock the front panel."""
        self.set_lock("OFF")

    def configure(self) -> None:
        """Check the GUI values and switch the control loop on for a temperature sweep, off for an output sweep."""
        if self.temperature_unit not in TEMPERATURE_UNITS:
            msg = f"Temperature unit '{self.temperature_unit}' is not supported. Choose one of {TEMPERATURE_UNITS}."
            raise ValueError(msg)

        if self.sweep_mode == "Temperature":
            self.set_loop(True)
        elif self.sweep_mode == "Output in %":
            self.set_loop(False)

    def unconfigure(self) -> None:
        """Switch the control loop off and the heater output to 0 %, if 'ZeroPowerAfterSweep' is checked."""
        if self.zero_power_afterwards:
            self.set_loop(False)
            self.set_heater_loop(0.0)

    def apply(self) -> None:
        """Set the new temperature in K, or the heater output in %."""
        if self.sweep_mode == "Temperature":
            self.set_temperature_loop(self.to_kelvin(float(self.value)))
        elif self.sweep_mode == "Output in %":
            self.set_heater_loop(float(self.value))

    def read_result(self) -> None:
        """Read the temperature, converted to the selected unit, and the heater power."""
        self.temperature = self.from_kelvin(self.get_temperature())
        self.output_power = self.get_power()

    def call(self) -> list[float]:
        """Return the temperature in the selected unit and the heater power in W."""
        return [self.temperature, self.output_power]

    # A hook of the Temperature module, which polls it until the setpoint is reached ('Get T' button, ReachT).
    # check_driver: ignore DC004 - a hook of the Temperature module
    def measure_temperature(self) -> float:
        """Return the temperature in the selected unit."""
        return self.from_kelvin(self.get_temperature())

    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the controller."""
        return self.port.query("*IDN?")

    @command(returns=("catalogue",), reads="state")
    def get_catalogue(self) -> str:
        """Return the catalogue of the boards, e.g. 'STAT:SYS:CAT:DEV:MB0.H1:HTR:DEV:MB1.T1:TEMP'."""
        return self.port.query("READ:SYS:CAT")

    @command
    def set_lock(self, lock: Lock) -> None:
        """Lock the front panel: OFF, SOFT (lockable from the panel) or ON."""
        self.check_reply(self.port.query(f"SET:SYS:LOCK:{lock}"))

    @command
    def enable_ramp_rate(self) -> None:
        """Ramp the setpoint of the control loop with the set ramp rate."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('temp')}:LOOP:RENA:ON"))

    @command
    def disable_ramp_rate(self) -> None:
        """Change the setpoint of the control loop without a ramp."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('temp')}:LOOP:RENA:OFF"))

    @command(composite=True)
    def set_ramp(self, ramp: bool) -> None:
        """Switch the ramp of the control loop on or off."""
        if ramp:
            self.enable_ramp_rate()
        else:
            self.disable_ramp_rate()

    @command
    def set_ramp_rate(self, ramp_rate: KelvinPerMinute) -> None:
        """Set the ramp rate of the control loop."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('temp')}:LOOP:RSET:{ramp_rate:1.2f}"))

    @command(returns=("temperature",))
    def get_temperature(self) -> Kelvin:
        """Measure the temperature of the temperature board."""
        # answer: STAT:DEV:MB1.T1:TEMP:SIG:TEMP:295.1234K
        reply = self.port.query(f"READ:DEV:{self.board('temp')}:SIG:TEMP")
        return float(reply[reply.rfind(":") + 1 : -1])

    @command
    def set_temperature(self, temperature: Kelvin) -> None:
        """Set the temperature setpoint of the temperature board (TSET)."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('temp')}:TSET:{temperature:1.4f}"))

    @command
    def set_heater_loop(self, heater_output: Annotated[Percent, Range(0.0, 100.0)]) -> None:
        """Set the heater output of the control loop, used while the loop is off."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('temp')}:LOOP:HSET:{heater_output:1.4f}"))

    @command
    def set_temperature_loop(self, loop_temperature: Kelvin) -> None:
        """Set the temperature setpoint of the control loop."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('temp')}:LOOP:TSET:{loop_temperature:1.4f}"))

    @command
    def enable_loop(self) -> None:
        """Switch the control loop on: the heater follows the temperature setpoint."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('temp')}:LOOP:ENAB:ON"))

    @command
    def disable_loop(self) -> None:
        """Switch the control loop off: the heater follows the heater output."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('temp')}:LOOP:ENAB:OFF"))

    @command(composite=True)
    def set_loop(self, loop: bool) -> None:
        """Switch the control loop on or off."""
        if loop:
            self.enable_loop()
        else:
            self.disable_loop()

    @command
    def set_power(self, power: Watts) -> None:
        """Set the power of the heater board."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('heater')}:SIG:POWR:{power:1.4f}"))

    @command(returns=("power",))
    def get_power(self) -> Watts:
        """Measure the power of the heater board; NaN if the board answers N/A."""
        reply = self.port.query(f"READ:DEV:{self.board('heater')}:SIG:POWR")
        power = reply[reply.rfind(":") + 1 :]
        return float("nan") if power == "N/A" else float(power[:-1])

    @command(returns=("power_max",), reads="setpoint")
    def get_power_max(self) -> Watts:
        """Return the maximum power of the heater board; NaN if the board answers N/A."""
        reply = self.port.query(f"READ:DEV:{self.board('heater')}:PMAX")
        power_max = reply[reply.rfind(":") + 1 :]
        return float("nan") if power_max == "N/A" else float(power_max[:-1])

    @command
    def set_power_max(self, power_max: Watts) -> None:
        """Set the maximum power of the heater board."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('heater')}:PMAX:{power_max:1.4f}"))

    @command(returns=("heater_resistance",), reads="setpoint")
    def get_heater_resistance(self) -> Ohms:
        """Return the heater resistance; NaN if the board answers N/A."""
        reply = self.port.query(f"READ:DEV:{self.board('heater')}:RES")
        heater_resistance = reply[reply.rfind(":") + 1 :]
        return float("nan") if heater_resistance == "N/A" else float(heater_resistance)

    @command
    def set_heater_resistance(self, heater_resistance: Ohms) -> None:
        """Set the heater resistance."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('heater')}:RES:{heater_resistance:1.4f}"))

    @command(returns=("heater_voltage_limit",), reads="setpoint")
    def get_heater_voltage_limit(self) -> Volts:
        """Return the voltage limit of the heater; NaN if the board answers N/A."""
        reply = self.port.query(f"READ:DEV:{self.board('heater')}:VLIM")
        heater_voltage_limit = reply[reply.rfind(":") + 1 :]
        return float("nan") if heater_voltage_limit == "N/A" else float(heater_voltage_limit)

    @command
    def set_heater_voltage_limit(self, heater_voltage_limit: Volts) -> None:
        """Set the voltage limit of the heater."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('heater')}:VLIM:{heater_voltage_limit:1.4f}"))

    @command
    def calibrate_heater(self) -> None:
        """Calibrate the hardware of the heater board."""
        self.check_reply(self.port.query(f"SET:DEV:{self.board('heater')}:CAL"))

    # Helpers

    def board(self, kind: Literal["temp", "heater"]) -> str:
        """Return the address of the temperature or heater board found at connect."""
        address = self.board_temp if kind == "temp" else self.board_heater
        if not address:
            name = "temperature" if kind == "temp" else "heater"
            msg = f"No {name} board of the Mercury iTC is known. It is read from the catalogue at connect."
            raise ValueError(msg)
        return address

    @staticmethod
    def check_reply(reply: str) -> None:
        """Raise if the controller refused a SET command: it answers ...:INVALID instead of ...:VALID."""
        if reply.endswith(":INVALID"):
            msg = f"The Mercury iTC refused the command: '{reply}'."
            raise CommandError(msg)

    def to_kelvin(self, temperature: float) -> float:
        """Convert a temperature from the selected unit to K."""
        if self.temperature_unit == "°C":
            return temperature + 273.15
        if self.temperature_unit == "°F":
            return 5.0 / 9.0 * (temperature - 32.0) + 273.15
        return temperature

    def from_kelvin(self, temperature: float) -> float:
        """Convert a temperature in K to the selected unit."""
        if self.temperature_unit == "°C":
            return temperature - 273.15
        if self.temperature_unit == "°F":
            return 9.0 / 5.0 * (temperature - 273.15) + 32.0
        return temperature
