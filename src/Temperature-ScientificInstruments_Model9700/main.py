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
# * Instrument: Scientific Instruments Model 9700

"""SweepMe! driver for the Scientific Instruments Model 9700 temperature controller."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# What the communication commands take and answer
Kelvin = Annotated[float, Unit("K")]
SensorName = Literal["A", "B"]
Channel = Annotated[SensorName, Selector()]
# Control mode: 1 = Stop, 2 = Manual, 3 = Program, 4 = AutoTune, 5 = Fixed Output
ControlMode = Annotated[int, Range(1, 5)]
# PID control type: 1 = Normal (single PID settings), 2 = Zone (multiple PID settings)
ControlType = Annotated[int, Range(1, 2)]

CONTROL_MODE_STOP = 1
CONTROL_MODE_MANUAL = 2
CONTROL_TYPE_NORMAL = 1


class Device(EmptyDevice):
    """Driver for the Scientific Instruments Model 9700 temperature controller."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Model 9700"

        self.variables = ["Temperature"]
        self.units = ["K"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB", "COM"]
        self.port_properties = {
            "timeout": 1,
            "EOL": "\r",
            "baudrate": 9600,
        }

        # GUI parameters
        self.sweepmode: str = "Temperature"
        self.channel: str = "A"
        self.is_zero_power_after_run: bool = True
        self.idle_temperature_text: str = ""

        # the idle temperature as converted by configure
        self.idle_temperature: float | None = None

        # measured values
        self.temperature: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI parameters with their defaults."""
        del parameters
        return {
            "SweepMode": ["Temperature", "None"],
            "Channel": ["A", "B"],
            "ZeroPowerAfterSweep": True,
            "IdleTemperature": "",
            "TemperatureUnit": ["K"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters selected by the user."""
        self.sweepmode = parameters.get("SweepMode", "Temperature")
        self.channel = parameters.get("Channel", "A")
        self.is_zero_power_after_run = parameters.get("ZeroPowerAfterSweep", True)
        self.idle_temperature_text = parameters.get("IdleTemperature", "")

    def initialize(self) -> None:
        """Query the identification of the instrument."""
        self.get_identification()

    def configure(self) -> None:
        """Select and enable the control sensor and set the control mode."""
        idle_temperature = str(self.idle_temperature_text).strip()
        if idle_temperature == "":
            self.idle_temperature = None
        else:
            try:
                self.idle_temperature = float(idle_temperature)
            except ValueError as exc:
                msg = f"IdleTemperature must be a temperature in K or empty, not '{idle_temperature}'."
                raise ValueError(msg) from exc

        self.set_sensor(self.channel)
        self.enable_channel(self.channel)
        self.set_control_type(CONTROL_TYPE_NORMAL)

        if self.sweepmode == "Temperature":
            self.set_mode(CONTROL_MODE_MANUAL)
        else:
            self.set_mode(CONTROL_MODE_STOP)

    def unconfigure(self) -> None:
        """Disable the channel, set the idle temperature and stop the control if selected."""
        self.disable_channel(self.channel)

        if self.idle_temperature is not None:
            self.set_temperature(self.idle_temperature)

        if self.is_zero_power_after_run:
            self.set_mode(CONTROL_MODE_STOP)

    def apply(self) -> None:
        """Set the sweep value as temperature setpoint."""
        if self.sweepmode == "Temperature":
            self.set_temperature(float(self.value))

    def measure(self) -> None:
        """Measure the temperature of the selected channel."""
        self.temperature = self.get_temperature(self.channel)

    def call(self) -> list[float]:
        """Return the measured temperature."""
        return [self.temperature]

    # check_driver: ignore DC004 - a hook of the Temperature module, used by its built-in reach
    def measure_temperature(self) -> float:
        """Return the temperature of the selected channel in K, polled by the Temperature module."""
        return self.get_temperature(self.channel)

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        self.port.write("*IDN?")
        return self.port.read()

    @command(returns=("model",), reads="state")
    def get_model(self) -> str:
        """Return the model name (N1)."""
        self.port.write("N1")
        return self.port.read()

    @command(returns=("serial_number",), reads="state")
    def get_serialnumber(self) -> str:
        """Return the serial number (N2)."""
        self.port.write("N2")
        return self.port.read()

    @command
    def set_mode(self, control_mode: ControlMode) -> None:
        """Set the control mode: 1 Stop, 2 Manual, 3 Program, 4 AutoTune, 5 Fixed Output."""
        self.port.write(f"MODE {int(control_mode)}")

    @command
    def set_temperature(self, temperature: Kelvin) -> None:
        """Set the temperature setpoint."""
        self.port.write(f"SET {float(temperature):1.3f}")

    @command(returns=("temperature",), reads="setpoint")
    def get_setpoint_temperature(self) -> Kelvin:
        """Return the temperature setpoint."""
        self.port.write("SET?")
        return float(self.port.read())

    @command(returns=("temperature",))
    def get_temperature(self, channel: Channel) -> Kelvin:
        """Measure the temperature of a channel."""
        self.port.write(f"T{channel}?")
        return float(self.port.read()[3:])

    @command(returns=("heater_output",))
    def get_output(self) -> float:
        """Return the heater output (HTR?)."""
        self.port.write("HTR?")
        return float(self.port.read())

    @command
    def set_sensor(self, control_sensor: SensorName) -> None:
        """Select the sensor the control loop uses (CSEN)."""
        self.port.write(f"CSEN {control_sensor}")

    # check_driver: ignore DC004 - a former name of set_sensor, kept for existing scripts
    def set_channel(self, channel: str) -> None:
        """Select the sensor the control loop uses; same as set_sensor."""
        self.set_sensor(channel)

    @command
    def enable_channel(self, channel: Channel) -> None:
        """Enable a channel."""
        self.port.write(f"CHEN {channel},1")

    @command
    def disable_channel(self, channel: Channel) -> None:
        """Disable a channel."""
        self.port.write(f"CHEN {channel},0")

    @command
    def set_control_type(self, control_type: ControlType) -> None:
        """Set the PID control type: 1 Normal (single PID settings), 2 Zone (multiple PID settings)."""
        self.port.write(f"CTYP {int(control_type)}")
