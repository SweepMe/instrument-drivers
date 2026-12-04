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
# * Module: Logger
# * Instrument: Optris CT

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# The multidrop address prefix is 0xB0 plus the device address; it has to fit into one byte.
ADDRESS_PREFIX = 0xB0
MAX_ADDRESS = 0xFF - ADDRESS_PREFIX
# the largest number of the two data bytes of a set command
MAX_WORD = 0xFFFF

# GUI label -> unit of the returned temperatures
TEMPERATURE_UNITS = {"°C": "°C", "K": "K", "°F": "°F"}

# GUI label -> averaging mode
AVERAGING_MODES = {"Smart averaging": "smart", "Normal": "normal", "Off": "off"}

Celsius = Annotated[float, Unit("°C")]
Seconds = Annotated[float, Unit("s")]


class Device(EmptyDevice):
    """Driver for the Optris CT, CTlaser and CTvideo infrared thermometers."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Optris CT"

        self.variables = ["Temperature", "Temperature Head"]
        self.units = ["°C", "°C"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 5,
            "baudrate": 115200,
            "EOL": "",
            "rstrip": False,
        }

        self.gui_parameters: dict[str, Any] = {}
        self.address: int = 1
        self.epsilon: float = 1.0
        self.transmission: float = 1.0
        self.temperature_unit: str = "°C"
        self.averaging_mode: str = "smart"
        self.averaging_time: float = 0.2
        self.laser_on_during_run: bool = False
        self.laser_on_afterwards: bool = False

        self.temperature: float = float("nan")
        self.temperature_head: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Address": [str(address) for address in range(1, 256)],
            "": None,
            "Epsilon": 1.0,
            "Transmission": 1.0,
            "Temperature unit": list(TEMPERATURE_UNITS),
            "Averaging mode": list(AVERAGING_MODES),
            "Averaging time in s": 0.2,
            " ": None,
            "Laser on during run": False,
            "Laser on afterwards": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections and set the unit of the returned temperatures."""
        self.gui_parameters = parameters
        temperature_unit = str(parameters.get("Temperature unit", "°C"))
        self.units = [temperature_unit, temperature_unit]

    def initialize(self) -> None:
        """Set the address prefix, so that commands sent before configure() reach the selected device."""
        self._apply_address()

    def configure(self) -> None:
        """Convert and check the GUI parameters, then write them to the instrument."""
        self.laser_on_during_run = bool(self.gui_parameters.get("Laser on during run", False))
        self.laser_on_afterwards = bool(self.gui_parameters.get("Laser on afterwards", False))

        self._apply_address()
        self.epsilon = float(self.gui_parameters.get("Epsilon", 1.0))
        self.transmission = float(self.gui_parameters.get("Transmission", 1.0))
        self.averaging_time = float(self.gui_parameters.get("Averaging time in s", 0.2))

        temperature_unit = str(self.gui_parameters.get("Temperature unit", "°C"))
        if temperature_unit not in TEMPERATURE_UNITS:
            msg = f"Temperature unit '{temperature_unit}' is not supported. Choose one of {list(TEMPERATURE_UNITS)}."
            raise ValueError(msg)
        self.temperature_unit = TEMPERATURE_UNITS[temperature_unit]

        averaging_mode = str(self.gui_parameters.get("Averaging mode", "Smart averaging"))
        if averaging_mode not in AVERAGING_MODES:
            msg = f"Averaging mode '{averaging_mode}' is not supported. Choose one of {list(AVERAGING_MODES)}."
            raise ValueError(msg)
        self.averaging_mode = AVERAGING_MODES[averaging_mode]

        if self.averaging_mode != "off":
            self.set_smart_average_mode(self.averaging_mode == "smart")
            self.set_average_time(self.averaging_time)
        else:
            self.set_average_time(0.0)

        self.set_epsilon(self.epsilon)
        self.set_transmission(self.transmission)
        self.set_laser(self.laser_on_during_run)

    def unconfigure(self) -> None:
        """Switch the laser on or off as selected for the time after the run."""
        self.set_laser(self.laser_on_afterwards)

    def measure(self) -> None:
        """Read the object and the head temperature and convert them to the selected unit."""
        self.temperature = self.get_temperature()
        self.temperature_head = self.get_temperature_head()

        if self.temperature_unit == "K":
            self.temperature += 273.15
            self.temperature_head += 273.15
        elif self.temperature_unit == "°F":
            self.temperature = 9 / 5 * self.temperature + 32
            self.temperature_head = 9 / 5 * self.temperature_head + 32

    def call(self) -> list[float]:
        """Return the object and the head temperature."""
        return [self.temperature, self.temperature_head]

    # --- Communication commands ----------------------------------------------------------------------------------

    @command(returns=("identification",), reads="state", composite=True)
    def get_identification(self) -> str:
        """Return the serial number and the firmware revision of the instrument."""
        return f"Serial number {self.get_serial_number()}, firmware revision {self.get_firmware_revision()}"

    @command(returns=("serial_number",), reads="state")
    def get_serial_number(self) -> int:
        """Return the serial number of the instrument."""
        answer = self._query(0x0E, 3)
        return answer[0] * 65536 + answer[1] * 256 + answer[2]

    @command(returns=("firmware_revision",), reads="state")
    def get_firmware_revision(self) -> int:
        """Return the firmware revision of the instrument."""
        answer = self._query(0x0F, 2)
        return answer[0] * 256 + answer[1]

    @command(returns=("temperature",))
    def get_temperature(self) -> Celsius:
        """Measure the object temperature in °C."""
        answer = self._query(0x01, 2)
        return ((answer[0] * 256 + answer[1]) - 1000) / 10.0

    @command(returns=("temperature_head",))
    def get_temperature_head(self) -> Celsius:
        """Measure the temperature of the sensor head in °C."""
        answer = self._query(0x02, 2)
        return ((answer[0] * 256 + answer[1]) - 1000) / 10.0

    @command(returns=("temperature_box",))
    def get_temperature_box(self) -> Celsius:
        """Measure the temperature of the electronics box in °C."""
        answer = self._query(0x03, 2)
        return ((answer[0] * 256 + answer[1]) - 1000) / 10.0

    @command
    def set_epsilon(self, epsilon: float) -> None:
        """Set the emissivity of the measured object."""
        self._set(0x84, self._word(epsilon, 1000.0, "Epsilon"), 2)

    @command(returns=("epsilon",), reads="setpoint")
    def get_epsilon(self) -> float:
        """Read back the emissivity of the measured object."""
        answer = self._query(0x04, 2)
        return (answer[0] * 256 + answer[1]) / 1000.0

    @command
    def set_transmission(self, transmission: float) -> None:
        """Set the transmission of a medium between the sensor and the measured object."""
        self._set(0x85, self._word(transmission, 1000.0, "Transmission"), 2)

    @command(returns=("transmission",), reads="setpoint")
    def get_transmission(self) -> float:
        """Read back the transmission of a medium between the sensor and the measured object."""
        answer = self._query(0x05, 2)
        return (answer[0] * 256 + answer[1]) / 1000.0

    @command
    def activate_laser(self) -> None:
        """Switch the aiming laser on."""
        self._set(0xA5, b"\x01", 1)

    @command
    def deactivate_laser(self) -> None:
        """Switch the aiming laser off."""
        self._set(0xA5, b"\x00", 1)

    @command(composite=True)
    def set_laser(self, laser: bool) -> None:
        """Switch the aiming laser on or off."""
        if laser:
            self.activate_laser()
        else:
            self.deactivate_laser()

    @command(returns=("laser",), reads="setpoint")
    def is_laser_activated(self) -> bool:
        """Return whether the aiming laser is on."""
        answer = self._query(0x25, 1)
        return answer[0] == 0x01

    @command
    def set_average_time(self, average_time: Seconds) -> None:
        """Set the averaging time; 0 s switches averaging off."""
        self._set(0x86, self._word(average_time, 10.0, "Averaging time in s"), 2)

    @command(returns=("average_time",), reads="setpoint")
    def get_average_time(self) -> Seconds:
        """Read back the averaging time."""
        answer = self._query(0x06, 2)
        return (answer[0] * 256 + answer[1]) / 10.0

    @command
    def set_smart_average_mode(self, smart_average_mode: bool) -> None:
        """Switch between smart averaging (True) and normal averaging (False)."""
        self._set(0x9C, b"\x01" if smart_average_mode else b"\x00", 1)

    @command(composite=True)
    def set_normal_average_mode(self, normal_average_mode: bool) -> None:
        """Switch between normal averaging (True) and smart averaging (False)."""
        self.set_smart_average_mode(not normal_average_mode)

    @command(returns=("smart_average_mode",), reads="setpoint")
    def is_smart_average_mode(self) -> bool:
        """Return whether smart averaging is used instead of normal averaging."""
        answer = self._query(0x1C, 1)
        return answer[0] == 0x01

    # --- Helpers ---------------------------------------------------------------------------------------------------

    def _apply_address(self) -> None:
        """Convert and check the address of the GUI, which sets the multidrop prefix of every command."""
        address = int(self.gui_parameters.get("Address", "1"))
        if not 1 <= address <= MAX_ADDRESS:
            msg = f"Address must be between 1 and {MAX_ADDRESS}, not {address}."
            raise ValueError(msg)
        self.address = address

    def _prefix(self) -> bytes:
        """Return the multidrop address prefix, needed for RS-485 and accepted with any address by RS-232 and USB."""
        return bytes([ADDRESS_PREFIX + self.address])

    def _query(self, code: int, length: int) -> bytes:
        """Send a read command, which needs no checksum, and return its answer of length bytes."""
        self.port.write_raw(self._prefix() + bytes([code]))
        return self.port.read_bytes(length)

    def _set(self, code: int, data: bytes, length: int) -> None:
        """Send a set command with its checksum and read its echo of length bytes, which is not checked."""
        message = bytes([code]) + data
        checksum = 0
        for byte in message:
            checksum ^= byte
        self.port.write_raw(self._prefix() + message + bytes([checksum]))
        self.port.read_bytes(length)

    @staticmethod
    def _word(value: float, scale: float, name: str) -> bytes:
        """Return int(value * scale) as two bytes, high byte first, raising if it does not fit into them."""
        number = int(value * scale)
        if not 0 <= number <= MAX_WORD:
            msg = f"{name} must be between 0 and {MAX_WORD / scale}, not {value}."
            raise ValueError(msg)
        return bytes([number // 256, number % 256])
