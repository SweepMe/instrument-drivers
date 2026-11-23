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
# * Instrument: FormFactor Velox

"""SweepMe! driver for the temperature control of FormFactor Velox wafer probers."""

from __future__ import annotations

import contextlib
import time
from enum import Enum
from typing import Annotated, Any, Literal

import velox
from pysweepme.commands import CommandError, Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# Temperature units as Velox spells them
VeloxUnit = Literal["C", "F", "K"]

# Temperature sensors of the thermal chuck; Velox addresses them as ExternalHeaterID
SensorName = Annotated[Literal["Main", "PT100A", "PT100B"], Selector()]
SENSORS: dict[str, int] = {"Main": 0, "PT100A": 1, "PT100B": 2}

# Units offered in the GUI -> Velox unit; the label is also the unit of the returned temperature
TEMPERATURE_UNITS: dict[str, str] = {"C": "C", "F": "F", "K": "K"}
# Offered units plus hidden aliases of labels that sequences saved with an earlier version may hold -> Velox unit
TEMPERATURE_UNIT_LABELS: dict[str, str] = {**TEMPERATURE_UNITS, "°C": "C", "°F": "F"}

# Status code of GetAutomationTemperatureStatus and GetReAlignTemperatureStatus when ramping failed
RAMPING_ERROR = 2


class TemperatureMode(Enum):
    """Temperature modes, with their SweepMode labels as values."""

    SET_TEMPERATURE = "Temperature"
    AUTOMATION_TEMPERATURE = "Ramping using Autonomous Assistant"
    REALIGN_TEMPERATURE = "Ramping using ReAlign"


# SweepMode label -> temperature mode; "None" is used by the Get T and Set T buttons of the module
SWEEP_MODES: dict[str, TemperatureMode] = {
    "None": TemperatureMode.SET_TEMPERATURE,
    **{mode.value: mode for mode in TemperatureMode},
}


class Status(Enum):
    """Status byte of the thermal chuck, as returned by ReadTemperatureChuckStatus."""

    UNKNOWN = 0
    HEATING = 1
    COOLING = 2
    AT_TEMPERATURE = 4
    HOLD_READY = 8
    HOLD_MOVE = 16
    POWER_SAVE = 32
    SOAKING = 64
    INTERMEDIATE = 128


class Device(EmptyDevice):
    """Driver for the temperature control of FormFactor Velox wafer probers."""

    def __init__(self) -> None:
        """Define the returned variables and the default connection."""
        super().__init__()

        self.shortname = "Velox"
        self.variables = ["Temperature"]
        self.units = ["C"]
        self.plottype = [True]
        self.savetype = [True]

        # Device communication
        self.ip_address: str = "localhost"
        self.target_socket: int = 1412
        self.msg_server: velox.MessageServerInterface | None = None

        # GUI parameters as given by the user
        self.sweep_mode_label: str = TemperatureMode.SET_TEMPERATURE.value
        self.temperature_unit_label: str = "C"
        self.sensor_label: str = "Main"
        self.use_reach: bool = True
        self.measure_t: bool = True

        # Measurement parameters, converted in configure()
        self.sweep_mode: TemperatureMode = TemperatureMode.SET_TEMPERATURE
        self.temperature_unit: str = "C"
        self.sensor: str = "Main"

    def __del__(self) -> None:
        """Close the connection to Velox before the instance is deleted."""
        self.disconnect_from_velox()

    @staticmethod
    def find_ports() -> list[str]:
        """Return a placeholder to enter an IP address and socket."""
        return ["localhost", "IP:xxx.xxx.xxx.xxx; Port:xxxx"]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": [mode.value for mode in TemperatureMode],
            "TemperatureUnit": list(TEMPERATURE_UNITS),
            "MeasureT": True,
            "ReachT": True,
            "Sensor": list(SENSORS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections."""
        self.handle_port_string(parameters.get("Port", "localhost"))
        self.sweep_mode_label = str(parameters.get("SweepMode", TemperatureMode.SET_TEMPERATURE.value))
        self.temperature_unit_label = str(parameters.get("TemperatureUnit", "C"))
        self.sensor_label = str(parameters.get("Sensor", "Main"))
        self.measure_t = bool(parameters.get("MeasureT", True))
        self.use_reach = bool(parameters.get("ReachT", True))

        self.units = [TEMPERATURE_UNIT_LABELS.get(self.temperature_unit_label, self.temperature_unit_label)]

    def handle_port_string(self, port_string: str) -> None:
        """Extract IP address and socket from the port string."""
        port_string = port_string.strip().lower()
        self.target_socket = 1412

        if "localhost" in port_string:
            self.ip_address = "localhost"
        elif "port" in port_string:
            self.ip_address = port_string.split(";")[0].split(":")[1].strip()
            self.target_socket = int(port_string.split(";")[1].split(":")[1].strip())
        elif "ip" in port_string:
            self.ip_address = port_string.split("ip:")[1].strip()
        else:
            # Try to interpret the port string as an IP address
            self.ip_address = port_string.strip()

    def connect(self) -> None:
        """Connect to the Velox message server."""
        self.connect_to_velox()

    def disconnect(self) -> None:
        """Disconnect from the Velox message server."""
        self.disconnect_from_velox()

    def configure(self) -> None:
        """Check and convert the GUI selections and switch off the standby mode."""
        if self.sweep_mode_label not in SWEEP_MODES:
            modes = ", ".join(mode.value for mode in TemperatureMode)
            msg = f"SweepMode '{self.sweep_mode_label}' is not supported. Choose one of: {modes}."
            raise ValueError(msg)
        self.sweep_mode = SWEEP_MODES[self.sweep_mode_label]

        if self.temperature_unit_label not in TEMPERATURE_UNIT_LABELS:
            units = ", ".join(TEMPERATURE_UNITS)
            msg = f"Temperature unit '{self.temperature_unit_label}' is not supported. Choose one of: {units}."
            raise ValueError(msg)
        self.temperature_unit = TEMPERATURE_UNIT_LABELS[self.temperature_unit_label]

        if self.sensor_label not in SENSORS:
            msg = f"Sensor '{self.sensor_label}' is not supported. Choose one of: {', '.join(SENSORS)}."
            raise ValueError(msg)
        self.sensor = self.sensor_label

        # Without 'Reach temperature', Velox would go to the next setpoint before the current one is reached.
        if not self.use_reach:
            msg = "This driver works only with 'Reach temperature' switched on. Switch it on in the Temperature module."
            raise ValueError(msg)

        # Stations without a standby mode refuse the command, which is fine
        with contextlib.suppress(velox.SciException):
            self.set_heater_standby(heater_standby=False)

    def unconfigure(self) -> None:
        """Stop a pending heating or cooling process; the current temperature becomes the setpoint."""
        self.stop_heating()

    def apply(self) -> None:
        """Set the new setpoint and start heating or cooling."""
        # Stop the previous heating process
        self.stop_heat_chuck()

        temperature = float(self.value)
        if self.sweep_mode == TemperatureMode.SET_TEMPERATURE:
            # SetHeaterTemp returns at once, while HeatChuck would block all communication until the setpoint is reached
            self.set_temperature_setpoint(temperature, self.temperature_unit)

        elif self.sweep_mode == TemperatureMode.AUTOMATION_TEMPERATURE:
            self.start_automation_temperature(temperature)
            # Velox asks for a polling interval of at least 5 s in this mode
            time.sleep(5.0)

        elif self.sweep_mode == TemperatureMode.REALIGN_TEMPERATURE:
            self.start_realign_temperature(temperature)
            # Velox asks for a polling interval of at least 5 s in this mode
            time.sleep(5.0)

    def reach(self) -> None:
        """Wait until the setpoint is reached."""
        # Velox updates its status every 0.5 s; the ramping modes ask for a polling interval of at least 5 s
        polling_interval = 0.5 if self.sweep_mode == TemperatureMode.SET_TEMPERATURE else 5.0
        while not self.is_temperature_reached() and not self.is_run_stopped():
            time.sleep(polling_interval)

    def call(self) -> float:
        """Return the current temperature."""
        return float(self.get_temperature(self.sensor, self.temperature_unit))

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the version of the Velox software."""
        return str(velox.ReportSoftwareVersion())

    @command
    def set_heater_standby(self, heater_standby: bool) -> None:
        """Switch the power save (standby) mode of the thermal chuck on or off."""
        velox.EnableHeaterStandby(int(heater_standby))

    @command
    def set_temperature_setpoint(self, temperature: float, unit: VeloxUnit) -> None:
        """Set the target temperature of the chuck and start heating or cooling, without waiting."""
        velox.SetHeaterTemp(temperature, unit)

    @command(returns=("temperature",), reads="setpoint")
    def get_target_temperature(self, unit: VeloxUnit) -> float:
        """Read the target temperature of the chuck."""
        return float(velox.GetTargetTemp(unit)[0])

    @command(returns=("temperature",))
    def get_temperature(self, sensor: SensorName, unit: VeloxUnit) -> float:
        """Measure the temperature of the chuck with a sensor."""
        return float(velox.GetHeaterTemp(unit, SENSORS[sensor])[0])

    @command
    def stop_heat_chuck(self) -> None:
        """Stop heating or cooling; if the chuck is not at temperature, its current temperature becomes the setpoint."""
        velox.StopHeatChuck()

    @command(returns=("chuck_status",), reads="state")
    def get_chuck_status(self) -> int:
        """Read the status byte of the thermal chuck: 1 heating, 2 cooling, 4 at temperature, 8 hold ready, ..."""
        return int(velox.ReadTemperatureChuckStatus()[0])

    @command(kind="run")
    def start_automation_temperature(self, target_temperature: float) -> None:
        """Start ramping to a temperature with the Autonomous Assistant, which re-adjusts probes and wafer."""
        velox.StartAutomationTemperature(target_temperature)

    @command
    def stop_automation_temperature(self) -> None:
        """Stop ramping with the Autonomous Assistant."""
        velox.StopAutomationTemperature()

    @command(returns=("automation_status", "automation_message"), reads="state")
    def get_automation_temperature_status(self) -> tuple[int, str]:
        """Read the status of ramping with the Autonomous Assistant: 0 done, 1 running, 2 error, and its message."""
        status = velox.GetAutomationTemperatureStatus()
        return int(status[0]), str(status[1])

    @command(kind="run")
    def start_realign_temperature(self, target_temperature: float) -> None:
        """Start ramping to a temperature with ReAlign, which re-adjusts probes and wafer."""
        velox.StartReAlignTemperature(target_temperature)

    @command
    def stop_realign_temperature(self) -> None:
        """Stop ramping with ReAlign."""
        velox.StopReAlignTemperature()

    @command(returns=("realign_status", "realign_message"), reads="state")
    def get_realign_temperature_status(self) -> tuple[int, str]:
        """Read the status of ramping with ReAlign: 0 done, 1 running, 2 error, and its message."""
        status = velox.GetReAlignTemperatureStatus()
        return int(status[0]), str(status[1])

    @command(returns=("temperature_reached",), reads="state", composite=True)
    def is_temperature_reached(self) -> bool:
        """Return whether the setpoint of the selected temperature mode is reached."""
        if self.sweep_mode == TemperatureMode.AUTOMATION_TEMPERATURE:
            status, message = self.get_automation_temperature_status()
            if status == RAMPING_ERROR:
                msg = f"Ramping with the Autonomous Assistant failed: {message}"
                raise CommandError(msg, code=status)
            return bool(status == 0)

        if self.sweep_mode == TemperatureMode.REALIGN_TEMPERATURE:
            status, message = self.get_realign_temperature_status()
            if status == RAMPING_ERROR:
                msg = f"Ramping with ReAlign failed: {message}"
                raise CommandError(msg, code=status)
            return bool(status == 0)

        return self.get_chuck_status() in (Status.AT_TEMPERATURE.value, Status.HOLD_READY.value)

    @command(composite=True)
    def stop_heating(self) -> None:
        """Stop heating or cooling in the selected temperature mode."""
        if self.sweep_mode == TemperatureMode.SET_TEMPERATURE:
            self.stop_heat_chuck()
        elif self.sweep_mode == TemperatureMode.AUTOMATION_TEMPERATURE:
            self.stop_automation_temperature()
        elif self.sweep_mode == TemperatureMode.REALIGN_TEMPERATURE:
            self.stop_realign_temperature()

    # --- Helpers ---

    def connect_to_velox(self) -> None:
        """Open the connection to the Velox message server, if it is not open yet."""
        if self.msg_server is not None:
            return

        try:
            self.msg_server = velox.MessageServerInterface(self.ip_address, self.target_socket).__enter__()
        except Exception as e:
            if "The connection to the Velox Message Server was refused." in str(e):
                msg = "Unable to connect to the Velox software. Start Velox and try again."
                raise ConnectionError(msg) from e

            if isinstance(e, OSError):
                # Any other socket error, e.g. WinError 10049 for an address that does not exist on this computer.
                msg = (
                    f"Unable to reach the Velox message server at '{self.ip_address}:{self.target_socket}'. "
                    "Check the Port field: use 'localhost' if Velox runs on this computer, or "
                    "'IP:xxx.xxx.xxx.xxx; Port:xxxx' for a remote Velox PC."
                )
                raise ConnectionError(msg) from e

            raise

    def disconnect_from_velox(self) -> None:
        """Close the connection to the Velox message server."""
        if self.msg_server is not None:
            self.msg_server.__exit__(None, None, None)
            self.msg_server = None
