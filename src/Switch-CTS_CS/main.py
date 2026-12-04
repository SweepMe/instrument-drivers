# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2024-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: CTS CS climate chambers

"""SweepMe! driver for CTS CS climate chambers over the ASCII TCP/IP protocol."""

from __future__ import annotations

import socket
import time
from typing import Annotated, Any, Literal

from pysweepme import EmptyDevice, debug
from pysweepme.commands import Range, Selector, Unit, command

TCP_PORT = 1080  # the TCP port of the ASCII protocol of the chamber
SOCKET_TIMEOUT_S = 3
RECEIVE_BUFFER_SIZE = 1024

MAX_RAMP_RATE = 999.9  # the highest ramp rate the chamber accepts; it means "as fast as possible"
MIN_RAMP_RATE = 0.1  # the lowest ramp rate the driver sends

# Each CS chamber comes with its own register configuration: adapt these tables to the programming manual of the
# chamber. The order of ANALOG_CHANNELS and DIGITAL_CHANNELS is the order of the returned variables in __init__.
# Analog channel -> read command (A<x>). Limits of the reference chamber: Temperature, Pt100 movable, TempSupplyAir,
# TempExhAir -48 to 185 °C; Humidity 0 to 98 %rF; HumidSupplAir, HumidExhAir 5 to 98 %rF; Dew point -50 to 150 °C.
ANALOG_CHANNELS: dict[str, str] = {
    "Temperature": "A0",
    "Humidity": "A1",
    "Pt100 movable": "A2",
    "TempSupplyAir": "A3",
    "TempExhAir": "A4",
    "HumidSupplAir": "A5",
    "HumidExhAir": "A6",
    "Water storage": "A7",
    "Dew point": "A8",
}
# Analog channel -> number of its set value (a<x>, E<x>, u<x>, d<x>, R<x>, U<x>)
TEMPERATURE_CHANNEL = 0
HUMIDITY_CHANNEL = 1
# Digital channel -> position of its state in the answer of the command 'O' (the answer starts with 'O')
DIGITAL_CHANNELS: dict[str, int] = {
    "Compressed air": 8,
}
# Digital channels set with the command s<x>
START_STOP_CHANNEL = "s1"
COMPRESSED_AIR_CHANNEL = "s7"

# GUI value of "Reference temperature" -> index of the analog channel in the measured values
REFERENCE_TEMPERATURES: dict[str, int] = {
    "Temper": 0,
    "Pt100 movable": 2,
}
# GUI value of "Compressed air" -> state
COMPRESSED_AIR_STATES: dict[str, bool] = {
    "On": True,
    "on": True,
    "1": True,
    "Off": False,
    "off": False,
    "0": False,
}
REACH_HUMIDITY_VALUES = ("1", "True", True)
EMPTY_VALUES = ("", "-")  # an optional field left empty or "-" is not sent to the chamber

Celsius = Annotated[float, Unit("°C")]
RelativeHumidity = Annotated[float, Unit("%rF")]
TemperatureRate = Annotated[float, Unit("K/min")]
HumidityRate = Annotated[float, Unit("%rF/min")]
AnalogChannel = Annotated[
    Literal[
        "Temperature",
        "Humidity",
        "Pt100 movable",
        "TempSupplyAir",
        "TempExhAir",
        "HumidSupplAir",
        "HumidExhAir",
        "Water storage",
        "Dew point",
    ],
    Selector(),
]
SetValueChannel = Annotated[int, Selector()]  # the number x of the commands a<x>, E<x>, ...
DigitalChannel = Annotated[str, Selector()]  # the command s<x> of a digital channel, e.g. "s7"


class Device(EmptyDevice):
    """Driver for CTS CS climate chambers."""

    def __init__(self) -> None:
        """Define the returned variables."""
        super().__init__()

        self.shortname = "CTS CS"

        # the analog channels, the digital channels, then hold time and reached state
        self.variables = [
            "Temperature",
            "Humidity",
            "Pt100 movable",
            "TempSupplyAir",
            "TempExhAir",
            "HumidSupplAir",
            "HumidExhAir",
            "Water storage",
            "Dew point",
            "Compressed air",
            "Remaining hold time",
            "reached",
        ]
        self.units = ["°C", "%rF", "°C", "°C", "°C", "%rF", "%rF", "l", "°C", "", "min", ""]
        self.plottype = [True, True, True, True, True, True, True, True, True, True, True, True]
        self.savetype = [True, True, True, True, True, True, True, True, True, True, True, True]

        self.client: socket.socket | None = None

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.hold_time_min: float = 0.0
        self.hold_starttime: float = 0.0
        self.reach_temperature: bool = False
        self.reach_humidity: bool = False
        self.reference_index: int = 0
        self._temperature_set_value: float | None = None
        self._humidity_set_value: float | None = None
        self._compressed_air: bool | None = None
        self._is_temperature_reached: bool = False
        self._is_humidity_reached: bool = False
        self.results: list[Any] = []

        self._temperature_tolerance = 2.0
        self._humidity_tolerance = 2.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["None"],
            "Port": "10.10.1.5",
            "Temperature in °C": "",
            "Humidity in %rF": "",
            "Reach humidity": "",
            "Compressed air": "",
            "Hold time in min": "",
            "Reference temperature": list(REFERENCE_TEMPERATURES),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections; they are converted in configure()."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")

    def connect(self) -> None:
        """Open the TCP connection to the chamber."""
        self.client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.client.connect((self.port_string, TCP_PORT))
            self.client.settimeout(SOCKET_TIMEOUT_S)
        except OSError:
            self.client.close()
            self.client = None
            raise

    def disconnect(self) -> None:
        """Close the TCP connection."""
        if self.client is not None:
            self.client.close()
            self.client = None

    def initialize(self) -> None:
        """Read time and software version, and switch off all programs."""
        self.get_instrument_time()
        self.get_software_version()
        self.set_program_number(0)

    def configure(self) -> None:
        """Convert the GUI values and send the optional set values, ramp rates and compressed air."""
        self.hold_starttime = time.time()
        self._convert_gui_parameters()

        if self._temperature_set_value is not None:
            if self.hold_time_min > 0.0:
                # the ramp brings the current set value to the new one within the hold time
                current_temperature_set = self.get_temperature_set()
                rate = (self._temperature_set_value - current_temperature_set) / self.hold_time_min
                self.set_temperature_ramp_rate(self._limit_ramp_rate(rate))
            else:
                self.set_temperature_ramp_rate(MAX_RAMP_RATE)
            # the set value is sent after the ramp rate, so that the ramp takes effect
            self.set_temperature(self._temperature_set_value)

        if self._humidity_set_value is not None:
            # humidity has no adjustable ramp: the chamber goes to the new set value immediately
            self.set_humidity_ramp_rate(MAX_RAMP_RATE)
            self.set_humidity(self._humidity_set_value)

        if self._compressed_air is not None:
            self.set_compressed_air(self._compressed_air)

    def poweron(self) -> None:
        """Start the chamber."""
        self.start_chamber()

    def poweroff(self) -> None:
        """Stop the chamber."""
        self.stop_chamber()

    def measure(self) -> None:
        """Read all analog channels and the digital channels."""
        self.results = [self.get_analog_channel(channel) for channel in ANALOG_CHANNELS]
        digital_channel_values = self.get_digital_channels()
        self.results += [digital_channel_values[position] == "1" for position in DIGITAL_CHANNELS.values()]

    def call(self) -> list[Any]:
        """Check the status and return the measured values, the remaining hold time and whether all is reached."""
        self.get_status()

        time_to_hold = self.hold_time_min - (time.time() - self.hold_starttime) / 60.0
        self.results.append(time_to_hold)

        # only a hold time larger than 0 must pass, otherwise it is reached at once
        reached = time_to_hold < 0.0 if self.hold_time_min > 0.0 else True

        if self.reach_temperature and self._temperature_set_value is not None:
            # the selected temperature sensor decides whether the temperature is reached
            temperature = self.results[self.reference_index]
            self._is_temperature_reached = abs(temperature - self._temperature_set_value) < self._temperature_tolerance
            reached = reached and self._is_temperature_reached

        if self.reach_humidity and self._humidity_set_value is not None:
            self._is_humidity_reached = abs(self.results[1] - self._humidity_set_value) < self._humidity_tolerance
            reached = reached and self._is_humidity_reached

        # once all is reached, the hold time starts again, so that a following step with the same hold time waits
        # again even if configure() is not called
        if reached:
            self.hold_starttime = time.time()

        self.results.append(reached)

        return self.results

    # --- communication commands ----------------------------------------------------------------------------------

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the answer of the software version query 'C' as it is."""
        return self._query("C")

    @command(returns=("software_version",), reads="state", composite=True)
    def get_software_version(self) -> list[str]:
        """Return the software versions: SPS version, ITC version and SPS number."""
        return self.get_identification()[1:].split(";")

    @command(returns=("instrument_time",), reads="state")
    def get_instrument_time(self) -> str:
        """Return the internal time of the chamber as answered."""
        return self._query("T")

    @command(returns=("program_number",), reads="setpoint")
    def get_program_number(self) -> str:
        """Return the number of the running program as answered."""
        return self._query("P")

    @command
    def set_program_number(self, program_number: int) -> None:
        """Start the program with the given number; 0 switches off any running program."""
        self._query(f"p{program_number:03d}")

    @command(returns=("analog_value",), reads="measurement")
    def get_analog_channel(self, channel: AnalogChannel) -> float:
        """Read the actual value of an analog channel."""
        return float(self._query(ANALOG_CHANNELS[channel]).split()[1])

    @command(returns=("analog_values",), reads="measurement")
    def get_analog_channels(self) -> list[str]:
        """Read all analog channels at once (command 'Aa', needs a firmware that supports it)."""
        return self._query("Aa")[1:].split()

    @command
    def set_analog_channel(self, channel: SetValueChannel, analog_set_value: float) -> None:
        """Set the set value of an analog channel by its number (0 temperature, 1 humidity)."""
        self._query(self._analog_set_value_message(channel, analog_set_value))

    @command
    def set_temperature(self, temperature: Celsius) -> None:
        """Set the temperature set value."""
        self._query(self._analog_set_value_message(TEMPERATURE_CHANNEL, temperature))

    @command
    def set_humidity(self, humidity: RelativeHumidity) -> None:
        """Set the humidity set value."""
        self._query(self._analog_set_value_message(HUMIDITY_CHANNEL, humidity))

    @command(returns=("temperature",), reads="setpoint")
    def get_temperature_set(self) -> Celsius:
        """Return the temperature set value."""
        return float(self._query(f"E{TEMPERATURE_CHANNEL}").split()[1])

    @command(returns=("temperature_ramp_parameters",), reads="setpoint")
    def get_temperature_ramp_parameters(self) -> list[str]:
        """Return channel number, ramp active and ramp control flags, ramp up, ramp down and set value."""
        return self._query(f"R{TEMPERATURE_CHANNEL}").split()

    @command(composite=True)
    def set_temperature_ramp_rate(
        self,
        temperature_ramp_rate: Annotated[TemperatureRate, Range(MIN_RAMP_RATE, MAX_RAMP_RATE)],
    ) -> None:
        """Set the temperature ramp rate for cooling and heating."""
        self.set_temperature_ramp_rate_cooling(temperature_ramp_rate)
        self.set_temperature_ramp_rate_heating(temperature_ramp_rate)

    @command(returns=("temperature_ramp_rates",), reads="setpoint")
    def get_temperature_ramp_rates(self) -> list[str]:
        """Return the temperature ramp rates for heating and cooling."""
        return self._query(f"U{TEMPERATURE_CHANNEL}")[2:].split()

    @command
    def set_temperature_ramp_rate_heating(
        self,
        temperature_ramp_rate_heating: Annotated[TemperatureRate, Range(MIN_RAMP_RATE, MAX_RAMP_RATE)],
    ) -> None:
        """Set the temperature ramp rate for heating."""
        self._query(f"u{TEMPERATURE_CHANNEL} {temperature_ramp_rate_heating:#05.1f}")

    @command
    def set_temperature_ramp_rate_cooling(
        self,
        temperature_ramp_rate_cooling: Annotated[TemperatureRate, Range(MIN_RAMP_RATE, MAX_RAMP_RATE)],
    ) -> None:
        """Set the temperature ramp rate for cooling."""
        self._query(f"d{TEMPERATURE_CHANNEL} {temperature_ramp_rate_cooling:#05.1f}")

    @command(returns=("humidity",), reads="setpoint")
    def get_humidity_set(self) -> RelativeHumidity:
        """Return the humidity set value."""
        return float(self._query(f"E{HUMIDITY_CHANNEL}").split()[1])

    @command(returns=("humidity_ramp_parameters",), reads="setpoint")
    def get_humidity_ramp_parameters(self) -> list[str]:
        """Return channel number, ramp active and ramp control flags, ramp up, ramp down and set value."""
        return self._query(f"R{HUMIDITY_CHANNEL}").split()

    @command(composite=True)
    def set_humidity_ramp_rate(
        self,
        humidity_ramp_rate: Annotated[HumidityRate, Range(MIN_RAMP_RATE, MAX_RAMP_RATE)],
    ) -> None:
        """Set the humidity ramp rate for falling and rising humidity."""
        self.set_humidity_ramp_rate_cooling(humidity_ramp_rate)
        self.set_humidity_ramp_rate_heating(humidity_ramp_rate)

    @command(returns=("humidity_ramp_rates",), reads="setpoint")
    def get_humidity_ramp_rates(self) -> list[str]:
        """Return the humidity ramp rates for rising and falling humidity."""
        return self._query(f"U{HUMIDITY_CHANNEL}")[2:].split()

    @command
    def set_humidity_ramp_rate_heating(
        self,
        humidity_ramp_rate_heating: Annotated[HumidityRate, Range(MIN_RAMP_RATE, MAX_RAMP_RATE)],
    ) -> None:
        """Set the humidity ramp rate for rising humidity."""
        self._query(f"u{HUMIDITY_CHANNEL} {humidity_ramp_rate_heating:#05.1f}")

    @command
    def set_humidity_ramp_rate_cooling(
        self,
        humidity_ramp_rate_cooling: Annotated[HumidityRate, Range(0.01, MAX_RAMP_RATE)],
    ) -> None:
        """Set the humidity ramp rate for falling humidity."""
        self._query(f"d{HUMIDITY_CHANNEL} {humidity_ramp_rate_cooling:#05.1f}")

    @command(returns=("status",), reads="state", composite=True)
    def get_status(self) -> dict[str, Any]:
        """Return whether the chamber is started, the error flag and number; logs the error messages if any."""
        answer = self._query("S")[1:]  # the status query itself, the error messages are read with their command
        status = {
            "Started": answer[0] == "1",
            "Error": answer[1] == "1",
            "Error number": ord(answer[8]),
            "Error message": "No error",
        }
        if status["Error"]:
            debug(f"CTS CS error messages: {self.read_error_messages()}")
        return status

    @command
    def set_digital_channel(self, digital_channel: DigitalChannel, digital_state: bool) -> None:
        """Switch a digital channel, given by its command s<x>, on or off."""
        self._query(self._digital_channel_message(digital_channel, digital_state))

    @command(returns=("digital_channels",), reads="state")
    def get_digital_channels(self) -> str:
        """Return the states of the digital channels as answered, starting with 'O'."""
        return self._query("O")

    @command
    def start_chamber(self) -> None:
        """Start the automatic control of the chamber."""
        self._query(self._digital_channel_message(START_STOP_CHANNEL, True))

    @command
    def stop_chamber(self) -> None:
        """Stop the automatic control of the chamber."""
        self._query(self._digital_channel_message(START_STOP_CHANNEL, False))

    @command
    def set_compressed_air(self, compressed_air: bool) -> None:
        """Switch the compressed air on or off."""
        self._query(self._digital_channel_message(COMPRESSED_AIR_CHANNEL, compressed_air))

    @command(returns=("error_number",), reads="state")
    def read_error_number(self) -> str:
        """Return the number of the current error."""
        return self._query("H01").split()[1]

    @command(returns=("error_messages",), reads="state")
    def read_error_messages(self) -> str:
        """Return the current error messages as answered."""
        return self._query("H02")

    # --- helpers -------------------------------------------------------------------------------------------------

    # check_driver: ignore DC004 - the transport helper of the commands, which sends one message over the socket
    def write_message(self, cmd: str) -> None:
        """Send a message to the chamber."""
        if self.client is None:
            msg = "CTS CS: not connected."
            raise ConnectionError(msg)
        self.client.send(cmd.encode("latin-1"))

    # check_driver: ignore DC004 - the transport helper of the commands, which receives one answer from the socket
    def read_message(self) -> bytes:
        """Receive one answer of the chamber."""
        if self.client is None:
            msg = "CTS CS: not connected."
            raise ConnectionError(msg)
        return self.client.recv(RECEIVE_BUFFER_SIZE)

    def _query(self, message: str) -> str:
        """Send a message and return the answer as text."""
        self.write_message(message)
        return self.read_message().decode("latin-1")

    def _convert_gui_parameters(self) -> None:
        """Convert and check the GUI values; an optional value left empty or '-' is None."""
        parameters = self.gui_parameters
        temperature_text = str(parameters.get("Temperature in °C", ""))
        humidity_text = str(parameters.get("Humidity in %rF", ""))
        hold_time_text = parameters.get("Hold time in min", "")
        compressed_air_text = str(parameters.get("Compressed air", ""))
        reference_temperature = parameters.get("Reference temperature", "Temper")
        self.reach_humidity = parameters.get("Reach humidity", "") in REACH_HUMIDITY_VALUES

        self.hold_time_min = (
            0.0 if hold_time_text in EMPTY_VALUES else self._to_float("Hold time in min", hold_time_text)
        )

        self.reach_temperature = False
        self._temperature_set_value = None
        if temperature_text not in EMPTY_VALUES:
            self._temperature_set_value = self._to_float("Temperature in °C", temperature_text)
            self.reach_temperature = True
            if reference_temperature not in REFERENCE_TEMPERATURES:
                msg = (
                    f"Reference temperature must be one of {', '.join(REFERENCE_TEMPERATURES)}, "
                    f"not '{reference_temperature}'."
                )
                raise ValueError(msg)
            self.reference_index = REFERENCE_TEMPERATURES[reference_temperature]

        self._humidity_set_value = None
        if humidity_text not in EMPTY_VALUES:
            self._humidity_set_value = self._to_float("Humidity in %rF", humidity_text)
        elif self.reach_humidity:
            msg = "Reach humidity needs a value in 'Humidity in %rF'."
            raise ValueError(msg)

        self._compressed_air = None
        if compressed_air_text not in EMPTY_VALUES:
            if compressed_air_text not in COMPRESSED_AIR_STATES:
                msg = (
                    f"Compressed air must be empty, '-' or one of {', '.join(COMPRESSED_AIR_STATES)}, "
                    f"not '{compressed_air_text}'."
                )
                raise ValueError(msg)
            self._compressed_air = COMPRESSED_AIR_STATES[compressed_air_text]

    @staticmethod
    def _analog_set_value_message(channel: int, analog_set_value: float) -> str:
        """Return the message a<x> yyy.y that sets an analog set value."""
        return f"a{int(channel)} {float(analog_set_value):#05.1f}"

    @staticmethod
    def _digital_channel_message(digital_channel: str, digital_state: bool) -> str:
        """Return the message s<x> y that switches a digital channel."""
        return f"{digital_channel} {int(digital_state)}"

    @staticmethod
    def _limit_ramp_rate(rate: float) -> float:
        """Return the magnitude of a ramp rate, limited to what the chamber accepts."""
        return min(max(abs(rate), MIN_RAMP_RATE), MAX_RAMP_RATE)

    @staticmethod
    def _to_float(key: str, text: str | float) -> float:
        """Convert a GUI value to a number, with a message naming the field."""
        try:
            return float(text)
        except (TypeError, ValueError):
            msg = f"{key} must be a number, empty or '-', not '{text}'."
            raise ValueError(msg) from None
