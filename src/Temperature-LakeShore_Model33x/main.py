# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Lake Shore Model 33x

"""SweepMe! Temperature driver for the Lake Shore Model 33x temperature controllers."""

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Kelvin = Annotated[float, Unit("K")]
Celsius = Annotated[float, Unit("°C")]
Percent = Annotated[float, Unit("%")]
KelvinPerMinute = Annotated[float, Unit("K/min")]
Output = Annotated[int, Selector(), Range(1, 4)]
Sensor = Annotated[str, Selector()]
HeaterRange = Annotated[int, Range(0, 3)]
OutputMode = Annotated[int, Range(0, 5)]
AutotuneMode = Annotated[int, Range(0, 2)]
Zone = Annotated[int, Range(1, 10)]

SWEEP_MODES: list[str] = ["None", "Temperature", "Output in %"]

TEMPERATURE_UNITS: list[str] = ["K", "°C", "°F"]

# TemperatureUnit -> factor that converts a rate in that unit per minute to K/min
RATE_FACTORS: dict[str, float] = {"K": 1.0, "°C": 1.0, "°F": 5 / 9}

SENSORS: list[str] = ["A", "B", "C", "D"]

# GUI label -> heater range number of the RANGE command; "Zones" sets no range but uses the zone settings instead
HEATER_RANGES: dict[str, int | None] = {
    "Off": 0,
    "Low": 1,
    "Medium": 2,
    "High": 3,
    "On": 1,
    "Zones": None,
}

# Heater range numbers of RANGE for outputs 3 and 4, which are only switched on or off
SWITCHED_OUTPUTS: tuple[int, ...] = (3, 4)
SWITCHED_OUTPUT_MAX_RANGE = 1

# Sensor input given as number -> letter of the KRDG?/CRDG? queries
SENSOR_LETTERS: dict[str, str] = {"1": "A", "2": "B", "3": "C", "4": "D"}

# Sensor input given as letter -> number of the OUTMODE command
SENSOR_NUMBERS: dict[str, int] = {"A": 1, "B": 2, "C": 3, "D": 4}

# Heater output modes of the OUTMODE command
OUTPUT_MODE_CLOSED_LOOP = 1
OUTPUT_MODE_ZONE = 2
OUTPUT_MODE_OPEN_LOOP = 3

ZONES_HEATER_RANGE = 1
"""Heater range (Low) set to switch on the output in zone mode."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def to_kelvin(temperature: float, temperature_unit: str) -> float:
    """Convert a temperature from the given unit to K."""
    if temperature_unit == "K":
        return temperature
    if temperature_unit == "°C":
        return temperature + 273.15
    if temperature_unit == "°F":
        return 5 / 9 * (temperature - 32.0) + 273.15
    msg = f"Temperature unit '{temperature_unit}' is not supported. Choose one of {TEMPERATURE_UNITS}."
    raise ValueError(msg)


def from_kelvin(temperature: float, temperature_unit: str) -> float:
    """Convert a temperature from K to the given unit."""
    if temperature_unit == "K":
        return temperature
    if temperature_unit == "°C":
        return temperature - 273.15
    if temperature_unit == "°F":
        return (9.0 / 5 * (temperature - 273.15)) + 32.0
    msg = f"Temperature unit '{temperature_unit}' is not supported. Choose one of {TEMPERATURE_UNITS}."
    raise ValueError(msg)


def to_number(parameters: dict[str, Any], key: str) -> float | None:
    """Return the number of an optional text field, None if it is empty; raise a ValueError if it is no number."""
    text = str(parameters.get(key, "")).strip()
    if text == "":
        return None
    try:
        return float(text)
    except ValueError as e:
        msg = f"{key} must be a number or empty, not '{text}'."
        raise ValueError(msg) from e


class Device(EmptyDevice):
    """SweepMe! driver for the Lake Shore Model 33x temperature controllers (RS-232 or GPIB)."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Lake Shore 33x"

        self.variables = ["Temperature", "Power"]
        self.units = ["K", "%"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM", "GPIB"]

        self.port_properties = {
            "timeout": 1,
            "EOL": "\r\n",
            "baudrate": 57600,
            "bytesize": 7,
            "stopbits": 1,
            "parity": "O",
            "delay": 0.01,  # needed to avoid problems with reading temperature
        }

        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "None"
        self.temperature_unit: str = "K"
        self.channel: int = 1
        self.sensor: str = "A"
        self.heater_range: int | None = 0
        self.ramp_rate: float | None = None  # in K/min, None to switch the ramp off

        self.temperature_measured: float = float("nan")
        self.output_power: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields of the Temperature module with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "Channel": [1, 2, 3, 4],
            "TemperatureUnit": TEMPERATURE_UNITS,
            "Sensor": SENSORS,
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
        self.sensor = parameters.get("Sensor", "A")

        self.variables = ["Temperature", "Power"]
        self.units = [self.temperature_unit, "%"]
        self.plottype = [True, True]
        self.savetype = [True, True]

    # --- semantic standard functions called by SweepMe! during a measurement ---

    def initialize(self) -> None:
        """Read the identification to check the communication."""
        self.get_identification()

    def deinitialize(self) -> None:
        """Switch off the heater and set the idle temperature, if selected."""
        self.go_idle()

    def configure(self) -> None:
        """Convert and check the GUI values, then set heater range, ramp and output mode."""
        parameters = self.gui_parameters
        self.channel = int(parameters.get("Channel", 1))
        if self.temperature_unit not in TEMPERATURE_UNITS:
            msg = f"Temperature unit '{self.temperature_unit}' is not supported. Choose one of {TEMPERATURE_UNITS}."
            raise ValueError(msg)
        if self.sensor not in SENSORS:
            msg = f"Sensor '{self.sensor}' is not supported. Choose one of {SENSORS}."
            raise ValueError(msg)
        self.heater_range = lookup(HEATER_RANGES, "HeaterRange", parameters.get("HeaterRange", "Off"))

        ramp_rate = to_number(parameters, "Rate")
        if ramp_rate is not None and ramp_rate < 0:
            msg = f"Rate must not be negative, not {ramp_rate}."
            raise ValueError(msg)
        # the rate is entered in TemperatureUnit/min, the instrument takes K/min
        self.ramp_rate = None if ramp_rate is None else ramp_rate * RATE_FACTORS[self.temperature_unit]

        to_number(parameters, "IdleTemperature")  # checked here already, go_idle() uses it at the end

        if self.heater_range is not None:
            self.set_heater_range(self.channel, self.heater_range)

        if self.sweep_mode.startswith("Temperature"):
            if self.ramp_rate is None:
                self.set_setpoint_ramp_parameter(self.channel, ramp=False, ramp_rate=0.0)
            else:
                self.set_setpoint_ramp_parameter(self.channel, ramp=True, ramp_rate=self.ramp_rate)

            if self.heater_range is None:
                # zone mode needs a heater range to switch on the output
                self.set_heater_range(self.channel, ZONES_HEATER_RANGE)
                output_mode = OUTPUT_MODE_ZONE
            else:
                output_mode = OUTPUT_MODE_CLOSED_LOOP
            self.set_heater_output_mode(self.channel, output_mode, self.sensor, powerup_enable=False)

        elif self.sweep_mode.startswith("Output"):
            self.set_heater_output_mode(self.channel, OUTPUT_MODE_OPEN_LOOP, self.sensor, powerup_enable=False)

    def unconfigure(self) -> None:
        """Switch off the heater and set the idle temperature, if selected."""
        self.go_idle()

    def apply(self) -> None:
        """Set the temperature setpoint or the manual heater output."""
        value = float(self.value)

        if self.sweep_mode.startswith("Temperature"):
            self.set_temperature(self.channel, to_kelvin(value, self.temperature_unit))

        elif self.sweep_mode.startswith("Output"):
            self.set_manual_output(self.channel, value)

    def read_result(self) -> None:
        """Read the temperature of the sensor and the heater output."""
        self.temperature_measured = self.get_temperature(self.sensor)
        self.output_power = self.get_heater_output(self.channel)

    def call(self) -> list[float]:
        """Return the temperature in the selected unit and the heater output in %."""
        return [self.temperature_measured, self.output_power]

    # check_driver: ignore DC004 - a hook of the Temperature module, which polls it in its own reach
    def measure_temperature(self) -> float:
        """Return the temperature of the selected sensor in the selected unit."""
        return self.get_temperature(self.sensor)

    # --- helpers ---

    def go_idle(self) -> None:
        """Switch off the heater if ZeroPowerAfterSweep is selected, then set the idle temperature if one is given.

        Reads the GUI values itself: the module's 'Zero power' button calls unconfigure and deinitialize without
        configure.
        """
        parameters = self.gui_parameters
        channel = int(parameters.get("Channel", 1))
        if parameters.get("ZeroPowerAfterSweep", True):
            self.set_heater_range(channel, 0)  # Off

        idle_temperature = to_number(parameters, "IdleTemperature")
        if idle_temperature is not None:
            self.set_temperature(channel, to_kelvin(idle_temperature, self.temperature_unit))

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # 'output' is the heater output (control loop) 1 to 4, 'sensor' the sensor input A to D (1 to 4 are accepted too).

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument to its power-up settings (*RST)."""
        self.port.write("*RST")

    @command
    def clear(self) -> None:
        """Clear the status registers of the instrument (*CLS)."""
        self.port.write("*CLS")

    @command(returns=("temperature",), composite=True)
    def get_temperature(self, sensor: Sensor) -> float:
        """Measure the temperature of a sensor input in the selected TemperatureUnit (K, °C or °F)."""
        return from_kelvin(self.get_temperature_kelvin(sensor), self.temperature_unit)

    @command(returns=("temperature",))
    def get_temperature_kelvin(self, sensor: Sensor) -> Kelvin:
        """Measure the temperature of a sensor input in K."""
        sensor = SENSOR_LETTERS.get(str(sensor), sensor)
        answer = self.port.query(f"KRDG? {sensor}")
        # sometimes a ";" is returned by accident: the temperature is then read again
        if answer == ";":
            answer = self.port.query(f"KRDG? {sensor}")
        return float(answer)

    @command(returns=("temperature",))
    def get_temperature_celsius(self, sensor: Sensor) -> Celsius:
        """Measure the temperature of a sensor input in °C."""
        sensor = SENSOR_LETTERS.get(str(sensor), sensor)
        answer = self.port.query(f"CRDG? {sensor}")
        # sometimes a ";" is returned by accident: the temperature is then read again
        if answer == ";":
            answer = self.port.query(f"CRDG? {sensor}")
        return float(answer)

    @command
    def set_temperature(self, output: Output, temperature: Kelvin) -> None:
        """Set the temperature setpoint of an output, in K as the driver uses the sensor inputs in K."""
        self.port.write(f"SETP {output} {temperature:1.3f}")

    @command(returns=("temperature",), reads="setpoint")
    def get_temperature_setpoint(self, output: Output) -> Kelvin:
        """Return the temperature setpoint of an output."""
        return float(self.port.query(f"SETP? {output}"))

    @command
    def set_manual_output(self, output: Output, manual_output: Annotated[Percent, Range(0.0, 100.0)]) -> None:
        """Set the manual (open loop) heater output in % of an output."""
        self.port.write(f"MOUT {output} {manual_output:1.2f}")

    @command(returns=("manual_output",), reads="setpoint")
    def get_manual_output(self, output: Output) -> Percent:
        """Return the manual (open loop) heater output in % of an output."""
        return float(self.port.query(f"MOUT? {output}"))

    @command(returns=("heater_output",))
    def get_heater_output(self, output: Output) -> Percent:
        """Measure the heater output in % of an output."""
        return float(self.port.query(f"HTR? {output}"))

    @command
    def set_heater_range(self, output: Output, heater_range: HeaterRange) -> None:
        """Set the heater range: 0 = Off, 1 = Low, 2 = Medium, 3 = High; outputs 3 and 4 take 0 = Off, 1 = On."""
        if output in SWITCHED_OUTPUTS and heater_range > SWITCHED_OUTPUT_MAX_RANGE:
            msg = f"Output {output} takes the heater range 0 (Off) or 1 (On), not {heater_range}."
            raise ValueError(msg)
        self.port.write(f"RANGE {output},{heater_range}")

    @command(returns=("heater_range",), reads="setpoint")
    def get_heater_range(self, output: Output) -> int:
        """Return the heater range of an output: 0 = Off, 1 = Low (On), 2 = Medium, 3 = High."""
        return int(self.port.query(f"RANGE? {output}"))

    @command
    def set_heater_output_mode(
        self,
        output: Output,
        output_mode: OutputMode,
        control_input: str,
        powerup_enable: bool,
    ) -> None:
        """Set the output mode (0 Off, 1 Closed loop PID, 2 Zone, 3 Open loop, 4 Monitor out, 5 Warmup supply).

        The control input is the sensor input A to D (or its number 1 to 4); powerup_enable keeps the output on after
        a power cycle.
        """
        control_input_number = SENSOR_NUMBERS.get(control_input, control_input)
        self.port.write(f"OUTMODE {output},{output_mode},{int(control_input_number)},{int(powerup_enable)}")

    @command(returns=("output_mode", "control_input", "powerup_enable"), reads="setpoint")
    def get_heater_output_mode(self, output: Output) -> tuple[int, int, int]:
        """Return the output mode, the control input number (1 to 4 = A to D) and powerup enable (0 or 1)."""
        output_mode, control_input, powerup_enable = (
            int(part) for part in self.port.query(f"OUTMODE? {output}").split(",")
        )
        return output_mode, control_input, powerup_enable

    @command
    def set_setpoint_ramp_parameter(self, output: Output, ramp: bool, ramp_rate: KelvinPerMinute) -> None:
        """Switch the setpoint ramp of an output on or off and set its rate in K/min."""
        self.port.write(f"RAMP {output},{int(ramp)},{ramp_rate:1.2f}")

    @command(returns=("ramp_rate",), reads="setpoint")
    def get_setpoint_ramp_parameter(self, output: Output) -> KelvinPerMinute:
        """Return the setpoint ramp rate in K/min of an output."""
        return float(self.port.query(f"RAMP? {output}").split(",")[1])

    @command
    def set_heater_pid(self, output: Output, proportional: float, integral: float, derivative: float) -> None:
        """Set the PID control parameters of an output: P (gain), I (reset) and D (rate)."""
        self.port.write(f"PID {output},{proportional:1.3f},{integral:1.3f},{derivative:1.3f}")

    @command(returns=("proportional", "integral", "derivative"), reads="setpoint")
    def get_heater_pid(self, output: Output) -> tuple[float, float, float]:
        """Return the PID control parameters of an output: P (gain), I (reset) and D (rate)."""
        proportional, integral, derivative = (float(part) for part in self.port.query(f"PID? {output}").split(","))
        return proportional, integral, derivative

    @command(kind="run")
    def set_autotune(self, output: Output, autotune_mode: AutotuneMode) -> None:
        """Start the autotuning of an output: 0 = P only, 1 = P and I, 2 = P, I and D."""
        self.port.write(f"ATUNE {output},{autotune_mode}")

    @command(returns=("tuning_status",), reads="state")
    def get_tuning_control_status(self) -> list[str]:
        """Return the status of the autotuning as the list of fields of the TUNEST? answer."""
        return self.port.query("TUNEST?").split(",")

    @command(returns=("zone",), reads="setpoint")
    def get_zone(self, output: Output, zone: Zone) -> str:
        """Return the settings of a zone (1 to 10) of an output as the text of the ZONE? answer."""
        return self.port.query(f"ZONE? {output},{zone}")
