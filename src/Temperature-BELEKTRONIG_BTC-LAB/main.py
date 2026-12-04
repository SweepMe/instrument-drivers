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
# * Instrument: BelektroniG BTC-LAB

"""SweepMe! Temperature driver for the BelektroniG BTC-LAB temperature controller."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Celsius = Annotated[float, Unit("°C")]
Percent = Annotated[float, Unit("%")]
Volts = Annotated[float, Unit("V")]
ProportionalGain = Annotated[float, Unit("V/°C")]
IntegralGain = Annotated[float, Unit("V/(s°C)")]
DerivativeGain = Annotated[float, Unit("Vs/°C")]

# 0 = read only, 1 = heat only, 2 = cool only, 3 = heat and cool
ControlMode = Literal[0, 1, 2, 3]

FULL_SCALE = 2**16 - 1
"""Output and voltage values are transferred as fractions of this number."""

KELVIN_OFFSET = 273.15
"""0 °C in K."""

# Sweep modes offered in the GUI
SWEEP_MODES: list[str] = ["None", "Temperature", "Temperature, heat-only", "Output in %", "Voltage in V"]

# Sweep mode -> control mode set in configure(); None keeps the mode of the instrument (used by the "Get T" button).
# "Temperature, cool-only" is not offered in the GUI, but kept for completeness.
CONTROL_MODES: dict[str, int | None] = {
    "None": None,
    "Temperature": 3,
    "Temperature, cool-only": 2,
    "Temperature, heat-only": 1,
    "Output in %": 0,
    "Voltage in V": 0,
}

# Sweep modes in which the sweep value is the setpoint temperature
TEMPERATURE_SWEEP_MODES: tuple[str, ...] = ("Temperature", "Temperature, cool-only", "Temperature, heat-only")

TEMPERATURE_UNITS: list[str] = ["°C", "K", "°F"]


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """SweepMe! Temperature driver for the BelektroniG BTC-LAB temperature controller."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "BTC"

        self.variables = ["Temperature", "Output"]
        self.units = ["°C", "%"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]

        self.port_properties = {
            "timeout": 1,
            "EOL": "\r",
            "baudrate": 9600,
            "delay": 0.001,  # a 1 ms delay between sending two commands already helps to get a proper response
        }

        # GUI parameters
        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "None"
        self.temperature_unit: str = "°C"
        self.control_mode: int | None = None
        self.zero_power_afterwards: bool = True
        self.idle_temperature: float | None = None
        self.idle_temperature_given: bool = True

        # Instrument properties read in connect()
        self._is_connected: bool = False
        self._primary_sensor: int = 0
        self._output_min: float = -100.0
        self._output_max: float = 100.0
        self._voltage_max: float = float("nan")

        # Measured values
        self.temperature_value: float = float("nan")
        self.output_value: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002 - no dependencies
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "TemperatureUnit": TEMPERATURE_UNITS,
            "ZeroPowerAfterSweep": True,
            "IdleTemperature": "",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.temperature_unit = parameters.get("TemperatureUnit", "°C")

        self.variables = ["Temperature", "Output"]
        self.units = [self.temperature_unit, "%"]
        self.plottype = [True, True]
        self.savetype = [True, True]

    # --- Semantic standard functions ---

    def connect(self) -> None:
        """Read the instrument properties that the commands need."""
        self._primary_sensor = self.get_primary_sensor()  # used by get_temperature and measure
        self._output_min, self._output_max = self.get_output_limits()  # used by set_output and set_voltage
        self._voltage_max = self.get_rated_voltage()
        self._is_connected = True

    def initialize(self) -> None:
        """Check that a BTC is connected and read its serial number, firmware version and features."""
        identification = self.get_identification()
        if "BTC" not in identification:
            msg = f"You are not connected to a BelektroniG BTC (device configuration '{identification}'). "
            msg += "Please check the COM port."
            raise ValueError(msg)

        self.get_serial_number()
        self.get_firmware_version()
        self.get_device_features()

    def configure(self) -> None:
        """Convert and check the GUI values, then set the control mode of the sweep mode."""
        parameters = self.gui_parameters

        self.control_mode = lookup(CONTROL_MODES, "SweepMode", self.sweep_mode)
        if self.temperature_unit not in TEMPERATURE_UNITS:
            msg = f"TemperatureUnit '{self.temperature_unit}' is not supported. Choose one of {TEMPERATURE_UNITS}."
            raise ValueError(msg)
        self.zero_power_afterwards = bool(parameters.get("ZeroPowerAfterSweep", True))

        # A Temperature module without the IdleTemperature field passes no key: the setpoint then goes back to 20 °C
        idle_temperature = parameters.get("IdleTemperature")
        self.idle_temperature_given = idle_temperature is not None
        if not self.idle_temperature_given:
            debug(
                "To support all functions of the BELEKTRONIG BTC-LAB driver, please update to the latest version of "
                "the Temperature module.",
            )
        self.idle_temperature = None
        if idle_temperature not in ("", None):
            try:
                self.idle_temperature = float(idle_temperature)
            except (TypeError, ValueError) as e:
                msg = f"IdleTemperature must be a number in {self.temperature_unit} or empty, not '{idle_temperature}'."
                raise ValueError(msg) from e

        if self.control_mode is not None:
            self.set_mode(self.control_mode)

    def unconfigure(self) -> None:
        """Switch off the output if requested and set the idle temperature."""
        if self.zero_power_afterwards:
            if not self.idle_temperature_given:
                self.set_temperature(20)  # back to room temperature

            self.set_mode(0)  # read only, must be sent before the output is changed to 0
            self.set_output(0)

        if self.idle_temperature is not None:
            self._set_temperature_in_unit(self.idle_temperature)

    def apply(self) -> None:
        """Set the sweep value as setpoint temperature, output or voltage."""
        if self.sweep_mode in TEMPERATURE_SWEEP_MODES:
            self._set_temperature_in_unit(float(self.value))

        elif self.sweep_mode == "Output in %":
            self.set_output(float(self.value))

        elif self.sweep_mode == "Voltage in V":
            self.set_voltage(float(self.value))

    # check_driver: ignore DC014 - the temperature request is split over measure and read_result, so that other
    # instruments measure in between; get_temperature sends it in one call
    def measure(self) -> None:
        """Request the temperature of the primary sensor."""
        self.port.write("T" + str(self._primary_sensor))

    def read_result(self) -> None:
        """Read the temperature of the primary sensor and the output."""
        answer = self.port.read_bytes(4)
        temperature = int.from_bytes(answer, "big", signed=True) / 1000.0

        if self.temperature_unit == "K":
            self.temperature_value = float(temperature) + KELVIN_OFFSET
        elif self.temperature_unit == "°C":
            self.temperature_value = float(temperature)
        elif self.temperature_unit == "°F":
            self.temperature_value = (9.0 / 5 * float(temperature)) + 32.0

        self.output_value = self.get_output()

    def call(self) -> list[float]:
        """Return the temperature in the selected unit and the output in %."""
        return [self.temperature_value, self.output_value]

    # check_driver: ignore DC004 - a hook of the Temperature module, which polls it in its own reach
    def measure_temperature(self) -> float:
        """Return the temperature in the selected unit, used by the 'reach' functionality of the Temperature module."""
        if self.temperature_unit == "K":
            return self.get_temperature_K()
        if self.temperature_unit == "°C":
            return self.get_temperature_C()
        if self.temperature_unit == "°F":
            return self.get_temperature_F()
        return float("nan")

    # --- Helpers ---

    def _set_temperature_in_unit(self, temperature: float) -> None:
        """Set the setpoint temperature given in the selected temperature unit."""
        if self.temperature_unit == "K":
            self.set_temperature(temperature - KELVIN_OFFSET)
        elif self.temperature_unit == "°C":
            self.set_temperature(temperature)
        elif self.temperature_unit == "°F":
            self.set_temperature(5 / 9 * (temperature - 32.0))

    def _connect_if_needed(self) -> None:
        """Read the instrument properties when a command is used outside the measurement, e.g. from a script."""
        if not self._is_connected:
            self.connect()

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # The commands that need the primary sensor, the output limits or the rated voltage read them on first use if
    # 'connect' has not run yet.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the device configuration of the instrument (N1), which names the model, e.g. BTC."""
        return self.port.query("N1")

    @command(returns=("serial_number",), reads="state")
    def get_serial_number(self) -> int:
        """Return the serial number of the instrument."""
        self.port.write("N2")
        answer = self.port.read_bytes(4)
        return int.from_bytes(answer, "big")

    @command(returns=("firmware_version",), reads="state")
    def get_firmware_version(self) -> int:
        """Return the firmware version of the instrument."""
        self.port.write("N3")
        answer = self.port.read_bytes(4)
        return int.from_bytes(answer, "big")

    @command(returns=("device_features",), reads="state")
    def get_device_features(self) -> list[bool]:
        """Return the device features of the instrument as a list of 32 flags, starting with bit 0."""
        self.port.write("N5")
        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big")
        bit_string = f"{value:32b}"
        return [x == "1" for x in bit_string][::-1]

    @command(returns=("control_mode",), reads="setpoint")
    def get_mode(self) -> int:
        """Return the control mode: 0 read only, 1 heat only, 2 cool only, 3 heat and cool."""
        self.port.write("B1")
        answer = self.port.read_bytes(1)
        return int.from_bytes(answer, "big")

    @command
    def set_mode(self, control_mode: ControlMode) -> None:
        """Set the control mode: 0 read only, 1 heat only, 2 cool only, 3 heat and cool.

        The output can only be set directly in mode 0 (read only).
        """
        mode_byte = int(control_mode).to_bytes(1, "big")
        self.port.write("b1" + mode_byte.decode("latin-1"))
        self.port.read_bytes(1)

    @command(returns=("output_limit_min", "output_limit_max"), reads="setpoint")
    def get_output_limits(self) -> tuple[Percent, Percent]:
        """Return the minimum and the maximum output limit in %."""
        self.port.write("G8")

        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big", signed=True)
        output_limit_min = value / FULL_SCALE * 100

        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big", signed=True)
        output_limit_max = value / FULL_SCALE * 100

        return output_limit_min, output_limit_max

    @command(composite=True)
    def set_output_limits(
        self,
        output_limit_min: Annotated[Percent, Range(-100.0, 0.0)],
        output_limit_max: Annotated[Percent, Range(0.0, 100.0)],
    ) -> None:
        """Set the minimum (-100 to 0) and the maximum (0 to 100) output limit in %."""
        value_min = int(output_limit_min / 100 * FULL_SCALE)
        value_min_bytes = value_min.to_bytes(4, "big", signed=True)

        value_max = int(output_limit_max / 100 * FULL_SCALE)
        value_max_bytes = value_max.to_bytes(4, "big", signed=True)

        # g8 is sent here, as only this command sets the limits; get_output_limits reads them back below
        self.port.write("g8" + value_min_bytes.decode("latin-1") + value_max_bytes.decode("latin-1"))
        self.port.read_bytes(1)

        self._output_min, self._output_max = self.get_output_limits()

    @command(returns=("voltage_limit_min", "voltage_limit_max"), reads="setpoint")
    def get_voltage_limits(self) -> tuple[Volts, Volts]:
        """Return the minimum and the maximum voltage limit in V."""
        self._connect_if_needed()

        self.port.write("G8")

        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big", signed=True)
        voltage_limit_min = value / FULL_SCALE * self._voltage_max

        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big", signed=True)
        voltage_limit_max = value / FULL_SCALE * self._voltage_max

        return voltage_limit_min, voltage_limit_max

    @command(composite=True)
    def set_voltage_limits(
        self,
        voltage_limit_min: Annotated[Volts, Range(None, 0.0)],
        voltage_limit_max: Annotated[Volts, Range(0.0, None)],
    ) -> None:
        """Set the minimum (at most 0 V) and the maximum (at least 0 V) voltage limit in V, within the rated voltage."""
        self._connect_if_needed()

        if abs(voltage_limit_min) > self._voltage_max:
            msg = f"Voltage limit minimum {voltage_limit_min} V exceeds the rated voltage of {self._voltage_max} V."
            raise ValueError(msg)

        if abs(voltage_limit_max) > self._voltage_max:
            msg = f"Voltage limit maximum {voltage_limit_max} V exceeds the rated voltage of {self._voltage_max} V."
            raise ValueError(msg)

        value_min = int(voltage_limit_min / self._voltage_max * FULL_SCALE)
        value_min_bytes = value_min.to_bytes(4, "big", signed=True)

        value_max = int(voltage_limit_max / self._voltage_max * FULL_SCALE)
        value_max_bytes = value_max.to_bytes(4, "big", signed=True)

        # g8 is sent here, as only this command sets the limits; get_output_limits reads them back below
        self.port.write("g8" + value_min_bytes.decode("latin-1") + value_max_bytes.decode("latin-1"))
        self.port.read_bytes(1)

        self._output_min, self._output_max = self.get_output_limits()

    @command(returns=("primary_sensor",), reads="setpoint")
    def get_primary_sensor(self) -> int:
        """Return the number of the primary sensor, which the controller uses."""
        self.port.write("R7")
        answer = self.port.read_bytes(1)
        return int.from_bytes(answer, "big")

    @command(composite=True)
    def set_primary_sensor(self, primary_sensor: int) -> None:
        """Set the number of the primary sensor, which the controller uses."""
        sensor_byte = primary_sensor.to_bytes(1, "big")
        # r7 is sent here, as only this command sets the sensor; get_primary_sensor reads it back below
        self.port.write("r7" + sensor_byte.decode("latin-1"))
        self.port.read_bytes(1)

        self._primary_sensor = self.get_primary_sensor()

    @command(returns=("temperature",))
    def get_temperature(self, sensor: int = 0) -> Celsius:
        """Return the temperature in °C of the given sensor, or of the primary sensor for 0."""
        self._connect_if_needed()

        if sensor == 0:
            sensor = self._primary_sensor

        self.port.write("T" + str(sensor))
        answer = self.port.read_bytes(4)
        return int.from_bytes(answer, "big", signed=True) / 1000

    @command(returns=("permanent_setpoint",), reads="setpoint")
    def get_setpoint_temperature_permanent(self) -> Celsius:
        """Return the permanent setpoint temperature in °C, which is kept in the non-volatile memory."""
        self.port.write("S1")
        answer = self.port.read_bytes(4)
        return int.from_bytes(answer, "big", signed=True) / 1000

    @command(returns=("temperature",), reads="setpoint")
    def get_setpoint_temperature_actual(self) -> Celsius:
        """Return the actual setpoint temperature in °C, which set_temperature sets."""
        self.port.write("S2")
        answer = self.port.read_bytes(4)
        return int.from_bytes(answer, "big", signed=True) / 1000

    @command
    def set_temperature(self, temperature: Celsius) -> None:
        """Set the actual setpoint temperature in °C; it is not written to the non-volatile memory."""
        value = int(float(temperature) * 1000)
        value_bytes = value.to_bytes(4, "big", signed=True)
        self.port.write("s2" + value_bytes.decode("latin-1"))
        self.port.read_bytes(1)

    @command(returns=("output",))
    def get_output(self) -> Percent:
        """Return the output in % (-100 to 100)."""
        self.port.write("A1")
        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big", signed=True)
        return value / FULL_SCALE * 100

    @command
    def set_output(self, output: Percent) -> None:
        """Set the output in %; it is limited to -100 to 100 % and to the output limits. Needs control mode 0."""
        output = float(output)

        if output > 100:  # noqa: PLR2004 - the full output in %
            output = 100
        elif output < -100:  # noqa: PLR2004 - the full output in %
            output = -100

        self._connect_if_needed()

        if output > self._output_max:
            debug(
                f"Belektronig BTC: Requested output level ({output:1.1f}) exceeds output max limit "
                f"({self._output_max:1.1f}).",
            )
            output = self._output_max

        elif output < self._output_min:
            debug(
                f"Belektronig BTC: Requested output level ({output:1.1f}) exceeds output min limit "
                f"({self._output_min:1.1f}).",
            )
            output = self._output_min

        value = int(output * FULL_SCALE / 100)
        value_bytes = value.to_bytes(4, "big", signed=True)
        self.port.write("a1" + value_bytes.decode("latin-1"))
        self.port.read_bytes(1)

    @command(returns=("voltage",))
    def get_voltage(self) -> Volts:
        """Return the output voltage in V."""
        self._connect_if_needed()

        self.port.write("A1")
        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big", signed=True)
        return value / FULL_SCALE * self._voltage_max

    @command
    def set_voltage(self, voltage: Volts) -> None:
        """Set the output voltage in V, limited to the rated voltage and to the output limits. Needs control mode 0."""
        voltage = float(voltage)

        self._connect_if_needed()

        if voltage > self._voltage_max:
            voltage = self._voltage_max
        elif voltage < -self._voltage_max:
            voltage = -self._voltage_max

        voltage_max = self._output_max / 100 * self._voltage_max
        voltage_min = self._output_min / 100 * self._voltage_max
        if voltage > voltage_max:
            debug(
                f"Belektronig BTC: Requested output level ({voltage:1.1f}) exceeds output max limit "
                f"({voltage_max:1.1f}).",
            )
            voltage = voltage_max

        elif voltage < voltage_min:
            debug(
                f"Belektronig BTC: Requested output level ({voltage:1.1f}) exceeds output min limit "
                f"({voltage_min:1.1f}).",
            )
            voltage = voltage_min

        value = int(voltage * FULL_SCALE / self._voltage_max)
        value_bytes = value.to_bytes(4, "big", signed=True)
        self.port.write("a1" + value_bytes.decode("latin-1"))
        self.port.read_bytes(1)

    @command(returns=("rated_voltage",), reads="state")
    def get_rated_voltage(self) -> Volts:
        """Return the rated output voltage in V."""
        self.port.write("U1")
        answer = self.port.read_bytes(2)
        value = int.from_bytes(answer, "big", signed=True)
        return round(value / 10.0, 0)

    @command(returns=("p_heating",), reads="setpoint")
    def get_P_heating(self) -> ProportionalGain:  # noqa: N802 - existing command name
        """Return the proportional gain for heating in V/°C."""
        self.port.write("P1")
        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big", signed=True)
        return round(value / 1000.0, 3)

    @command(returns=("p_cooling",), reads="setpoint")
    def get_P_cooling(self) -> ProportionalGain:  # noqa: N802 - existing command name
        """Return the proportional gain for cooling in V/°C."""
        self.port.write("P2")
        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big", signed=True)
        return round(value / 1000.0, 3)

    @command
    def set_P_heating(self, p_heating: ProportionalGain) -> None:  # noqa: N802 - existing command name
        """Set the proportional gain for heating in V/°C."""
        value = int(float(p_heating) * 1000)
        value_bytes = value.to_bytes(4, "big", signed=True)
        self.port.write("p1" + value_bytes.decode("latin-1"))
        self.port.read_bytes(1)

    @command
    def set_P_cooling(self, p_cooling: ProportionalGain) -> None:  # noqa: N802 - existing command name
        """Set the proportional gain for cooling in V/°C."""
        value = int(float(p_cooling) * 1000)
        value_bytes = value.to_bytes(4, "big", signed=True)
        self.port.write("p2" + value_bytes.decode("latin-1"))
        self.port.read_bytes(1)

    @command(returns=("i_heating",), reads="setpoint")
    def get_I_heating(self) -> IntegralGain:  # noqa: N802 - existing command name
        """Return the integral gain for heating in V/(s°C)."""
        self.port.write("I1")
        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big", signed=True)
        return round(value / 1000.0, 3)

    @command(returns=("i_cooling",), reads="setpoint")
    def get_I_cooling(self) -> IntegralGain:  # noqa: N802 - existing command name
        """Return the integral gain for cooling in V/(s°C)."""
        self.port.write("I2")
        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big", signed=True)
        return round(value / 1000.0, 3)

    @command
    def set_I_heating(self, i_heating: IntegralGain) -> None:  # noqa: N802 - existing command name
        """Set the integral gain for heating in V/(s°C)."""
        value = int(float(i_heating) * 1000)
        value_bytes = value.to_bytes(4, "big", signed=True)
        self.port.write("i1" + value_bytes.decode("latin-1"))
        self.port.read_bytes(1)

    @command
    def set_I_cooling(self, i_cooling: IntegralGain) -> None:  # noqa: N802 - existing command name
        """Set the integral gain for cooling in V/(s°C)."""
        value = int(float(i_cooling) * 1000)
        value_bytes = value.to_bytes(4, "big", signed=True)
        self.port.write("i2" + value_bytes.decode("latin-1"))
        self.port.read_bytes(1)

    @command(returns=("d_heating",), reads="setpoint")
    def get_D_heating(self) -> DerivativeGain:  # noqa: N802 - existing command name
        """Return the derivative gain for heating in Vs/°C."""
        self.port.write("D1")
        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big", signed=True)
        return round(value / 1000.0, 3)

    @command(returns=("d_cooling",), reads="setpoint")
    def get_D_cooling(self) -> DerivativeGain:  # noqa: N802 - existing command name
        """Return the derivative gain for cooling in Vs/°C."""
        self.port.write("D2")
        answer = self.port.read_bytes(4)
        value = int.from_bytes(answer, "big", signed=True)
        return round(value / 1000.0, 3)

    @command
    def set_D_heating(self, d_heating: DerivativeGain) -> None:  # noqa: N802 - existing command name
        """Set the derivative gain for heating in Vs/°C."""
        value = int(float(d_heating) * 1000)
        value_bytes = value.to_bytes(4, "big", signed=True)
        self.port.write("d1" + value_bytes.decode("latin-1"))
        self.port.read_bytes(1)

    @command
    def set_D_cooling(self, d_cooling: DerivativeGain) -> None:  # noqa: N802 - existing command name
        """Set the derivative gain for cooling in Vs/°C."""
        value = int(float(d_cooling) * 1000)
        value_bytes = value.to_bytes(4, "big", signed=True)
        self.port.write("d2" + value_bytes.decode("latin-1"))
        self.port.read_bytes(1)

    # --- Aliases and unit conversions of the commands above, kept for existing scripts ---

    # check_driver: ignore DC004 - an alias of get_identification, kept for existing scripts
    def get_device_configuration(self) -> str:
        """Return the device configuration of the instrument (N1); the same as get_identification."""
        return self.get_identification()

    # check_driver: ignore DC004 - a unit conversion of get_temperature, kept for existing scripts
    def get_temperature_C(self, sensor: int = 0) -> float:  # noqa: N802 - existing name
        """Return the temperature in °C of the given sensor, or of the primary sensor for 0."""
        return self.get_temperature(sensor)

    # check_driver: ignore DC004 - a unit conversion of get_temperature, kept for existing scripts
    def get_temperature_K(self, sensor: int = 0) -> float:  # noqa: N802 - existing name
        """Return the temperature in K of the given sensor, or of the primary sensor for 0."""
        return self.get_temperature(sensor) + KELVIN_OFFSET

    # check_driver: ignore DC004 - a unit conversion of get_temperature, kept for existing scripts
    def get_temperature_F(self, sensor: int = 0) -> float:  # noqa: N802 - existing name
        """Return the temperature in °F of the given sensor, or of the primary sensor for 0."""
        return 9.0 / 5 * self.get_temperature(sensor) + 32.0

    # check_driver: ignore DC004 - an alias of get_setpoint_temperature_permanent, kept for existing scripts
    def get_setpoint_temperature(self) -> float:
        """Return the permanent setpoint temperature in °C."""
        return self.get_setpoint_temperature_permanent()

    # check_driver: ignore DC004 - a unit conversion of get_setpoint_temperature_permanent, kept for existing scripts
    def get_setpoint_temperature_C(self) -> float:  # noqa: N802 - existing name
        """Return the permanent setpoint temperature in °C."""
        return self.get_setpoint_temperature_permanent()

    # check_driver: ignore DC004 - a unit conversion of get_setpoint_temperature_permanent, kept for existing scripts
    def get_setpoint_temperature_K(self) -> float:  # noqa: N802 - existing name
        """Return the permanent setpoint temperature in K."""
        return self.get_setpoint_temperature_permanent() + KELVIN_OFFSET

    # check_driver: ignore DC004 - a unit conversion of get_setpoint_temperature_permanent, kept for existing scripts
    def get_setpoint_temperature_F(self) -> float:  # noqa: N802 - existing name
        """Return the permanent setpoint temperature in °F."""
        return 9.0 / 5 * self.get_setpoint_temperature_permanent() + 32.0

    # check_driver: ignore DC004 - a unit conversion of get_setpoint_temperature_actual, kept for existing scripts
    def get_setpoint_temperature_actual_C(self) -> float:  # noqa: N802 - existing name
        """Return the actual setpoint temperature in °C."""
        return self.get_setpoint_temperature_actual()

    # check_driver: ignore DC004 - a unit conversion of get_setpoint_temperature_actual, kept for existing scripts
    def get_setpoint_temperature_actual_K(self) -> float:  # noqa: N802 - existing name
        """Return the actual setpoint temperature in K."""
        return self.get_setpoint_temperature_actual() + KELVIN_OFFSET

    # check_driver: ignore DC004 - a unit conversion of get_setpoint_temperature_actual, kept for existing scripts
    def get_setpoint_temperature_actual_F(self) -> float:  # noqa: N802 - existing name
        """Return the actual setpoint temperature in °F."""
        return 9.0 / 5 * self.get_setpoint_temperature_actual() + 32.0

    # check_driver: ignore DC004 - a unit conversion of set_temperature, kept for existing scripts
    def set_temperature_C(self, temperature: float) -> None:  # noqa: N802 - existing name
        """Set the actual setpoint temperature in °C."""
        self.set_temperature(temperature)

    # check_driver: ignore DC004 - a unit conversion of set_temperature, kept for existing scripts
    def set_temperature_K(self, temperature: float) -> None:  # noqa: N802 - existing name
        """Set the actual setpoint temperature in K."""
        self.set_temperature(temperature - KELVIN_OFFSET)

    # check_driver: ignore DC004 - a unit conversion of set_temperature, kept for existing scripts
    def set_temperature_F(self, temperature: float) -> None:  # noqa: N802 - existing name
        """Set the actual setpoint temperature in °F."""
        self.set_temperature(5 / 9 * (temperature - 32.0))

    # check_driver: ignore DC004 - an alias of set_temperature, kept for existing scripts
    def set_setpoint_temperature(self, temperature: float) -> None:
        """Set the actual setpoint temperature in °C."""
        self.set_temperature(temperature)

    # check_driver: ignore DC004 - a unit conversion of set_temperature, kept for existing scripts
    def set_setpoint_temperature_C(self, temperature: float) -> None:  # noqa: N802 - existing name
        """Set the actual setpoint temperature in °C."""
        self.set_temperature(temperature)

    # check_driver: ignore DC004 - a unit conversion of set_temperature, kept for existing scripts
    def set_setpoint_temperature_K(self, temperature: float) -> None:  # noqa: N802 - existing name
        """Set the actual setpoint temperature in K."""
        self.set_temperature(temperature - KELVIN_OFFSET)

    # check_driver: ignore DC004 - a unit conversion of set_temperature, kept for existing scripts
    def set_setpoint_temperature_F(self, temperature: float) -> None:  # noqa: N802 - existing name
        """Set the actual setpoint temperature in °F."""
        self.set_temperature(5 / 9 * (temperature - 32.0))
