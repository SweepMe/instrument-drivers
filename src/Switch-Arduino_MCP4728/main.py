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
# * Instrument: Arduino MCP4728

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import CommandError, Label, Range, Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Pin = Annotated[int, Selector(), Range(0, 3)]
I2cAddress = Annotated[int, Range(0, 7), Label("I2C address")]
DacCode = Annotated[int, Range(0, 4095), Label("DAC code")]
VoltageReference = Literal["Internal", "External"]
Gain = Literal[1, 2]

# Options of the GUI field "Channel"
CHANNELS = ["0", "1", "2", "3", "all"]

# SweepMode -> unit of the returned variables
SWEEP_MODE_UNITS: dict[str, str] = {
    "Voltage in V": "V",
    "Output in %": "%",
}

# Voltage reference -> (gain, maximum output voltage in V), or None for the external reference whose voltage is entered
VOLTAGE_REFERENCES: dict[str, tuple[int, float] | None] = {
    "Internal 2.048 V": (1, 2.048),
    "Internal 4.096 V": (2, 4.096),
    "External": None,
}

# Voltage reference -> firmware spelling in the VR command
VOLTAGE_REFERENCE_CODES: dict[str, str] = {
    "Internal": "I",
    "External": "E",
}

# Highest code of the 12-bit DAC, the maximum output voltage
MAX_DAC_CODE = 4095

# Highest I2C address 0x67 of an MCP4728 board, counted from 0x60
MAX_ADDRESS = 7

# Number of output pins of one MCP4728 board
PINS_PER_BOARD = 4


class Device(EmptyDevice):
    """Driver for MCP4728 DAC boards driven by an Arduino with the firmware Switch-Arduino_MCP4728.ino."""

    def __init__(self) -> None:
        """Define the port and the attributes; the returned variables depend on the GUI."""
        super().__init__()

        self.shortname = "Arduino MCP4728"
        # Variable of the default selection (Channel 0 in V); apply_gui_parameters sets the selected ones
        self.variables = ["Channel0"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "EOL": "\n",
            "timeout": 5,
            "baudrate": 115200,
        }

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.driver_name: str = ""
        self.instance_key: str = ""

        # Converted from the GUI values in configure()
        self.pin: int = 0
        self.multi_pins: bool = False
        self.addresses: list[int] = []
        self.multi_mcp: bool = False
        self.relative_output: bool = False
        self.max_voltage: float = 0.0

        # Applied sweep values, returned by call()
        self.applied_value: float = 0.0
        self.applied_values: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Channel": list(CHANNELS),
            "I2C Address": "0",
            "SweepMode": list(SWEEP_MODE_UNITS),
            "Voltage reference": list(VOLTAGE_REFERENCES),
            "External voltage in V": 5.0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections and define one returned variable per selected pin."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.driver_name = parameters.get("Device", "")

        channel = str(parameters.get("Channel", "0"))
        number_of_addresses = len(str(parameters.get("I2C Address", "0")).split(","))
        unit = SWEEP_MODE_UNITS.get(str(parameters.get("SweepMode", "Voltage in V")), "")

        if channel == "all":
            names = [f"Channel{pin}" for pin in range(PINS_PER_BOARD * number_of_addresses)]
        else:
            names = [f"Channel{channel}"]

        self.variables = names
        self.units = [unit] * len(names)
        self.plottype = [True] * len(names)
        self.savetype = [True] * len(names)

    def connect(self) -> None:
        """Wait once per port for the start message of the Arduino and register the port."""
        self.instance_key = f"{self.driver_name}_{self.port_string}"

        if self.instance_key not in self.device_communication:
            # Opening the port resets the Arduino, which sends "Ready" when its setup has finished
            self.port.read()
            self.device_communication[self.instance_key] = "Connected"

    def disconnect(self) -> None:
        """Unregister the port."""
        if self.instance_key in self.device_communication:
            self.device_communication.pop(self.instance_key)

    def configure(self) -> None:
        """Convert and check the GUI values, select a single board and set the voltage reference."""
        self._convert_gui_parameters()

        # A single board is selected once here, several boards in apply()
        if not self.multi_mcp:
            self.set_address(self.addresses[0])

        reference = str(self.gui_parameters.get("Voltage reference", "Internal 4.096 V"))
        internal_reference = VOLTAGE_REFERENCES[reference]
        if internal_reference is None:
            self.set_voltage_reference("External")
        else:
            gain, self.max_voltage = internal_reference
            self.set_voltage_reference("Internal")
            self.set_gain(gain)

    def unconfigure(self) -> None:
        """Set the used outputs to 0 V."""
        if self.multi_pins:
            for address in self.addresses:
                self.set_address(address)
                for pin in range(PINS_PER_BOARD):
                    self.set_dac_code(pin, 0)
        else:
            self.set_dac_code(self.pin, 0)

    def apply(self) -> None:
        """Set the sweep value at the selected pin, or the colon-separated sweep values at all pins."""
        if self.multi_pins:
            values = self._parse_values(self.value)
            codes = [self._voltage_to_12bit(value, relative_voltage=self.relative_output) for value in values]
            self.applied_values = values

            for n, code in enumerate(codes):
                pin = n % PINS_PER_BOARD
                # Select the next board before its first pin
                if pin == 0:
                    self.set_address(self.addresses[n // PINS_PER_BOARD])
                self.set_dac_code(pin, code)

        else:
            try:
                self.applied_value = float(self.value)
            except (TypeError, ValueError) as e:
                msg = f"With a single channel, the sweep value must be one number, not '{self.value}'."
                raise ValueError(msg) from e

            code = self._voltage_to_12bit(self.applied_value, relative_voltage=self.relative_output)
            self.set_dac_code(self.pin, code)

    def call(self) -> list[float]:
        """Return the applied sweep values."""
        return self.applied_values if self.multi_pins else [self.applied_value]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def set_address(self, address: I2cAddress) -> None:
        """Select the MCP4728 board with the I2C address 0 to 7 (0x60 to 0x67) for the following commands."""
        self.port.write(f"AD={address}")

        answer = self.port.read()
        if answer[:3] == "ACK" and answer[-1] == str(address):
            return
        if answer[3:] != str(address):
            msg = f"The Arduino selected the I2C address '{answer[3:]}' instead of {address}. Answer: '{answer}'."
            raise CommandError(msg)
        if answer[:3] == "NAK":
            msg = f"No MCP4728 board answers at the I2C address {address} (0x{0x60 + address:X})."
            raise CommandError(msg)
        msg = f"Failed to select the I2C address {address}. Answer of the Arduino: '{answer}'."
        raise CommandError(msg)

    @command
    def set_dac_code(self, pin: Pin, dac_code: DacCode) -> None:
        """Set the 12-bit DAC code of a pin of the selected board; 4095 is the maximum output voltage."""
        self.port.write(f"CH{pin}={dac_code}")

        answer = self.port.read()
        if answer == f"ACK{pin}={dac_code}":
            return
        if answer[:3] == "NAK":
            msg = f"The Arduino refused the DAC code {dac_code} at pin {pin}."
            raise CommandError(msg)
        msg = f"Failed to set the DAC code {dac_code} at pin {pin}. Answer of the Arduino: '{answer}'."
        raise CommandError(msg)

    @command
    def set_voltage_reference(self, voltage_reference: VoltageReference) -> None:
        """Use the internal 2.048 V reference or the supply voltage VDD of the boards as voltage reference."""
        code = VOLTAGE_REFERENCE_CODES[voltage_reference]
        self.port.write(f"VR={code}")

        answer = self.port.read()
        if answer != f"ACK{code}":
            msg = f"Failed to set the voltage reference to {voltage_reference}. Answer of the Arduino: '{answer}'."
            raise CommandError(msg)

    @command
    def set_gain(self, gain: Gain) -> None:
        """Set the gain 1 or 2 of the internal voltage reference, for a full scale of 2.048 V or 4.096 V."""
        self.port.write(f"GN={gain}")

        answer = self.port.read()
        if answer != f"ACK{gain}":
            msg = f"Failed to set the gain to {gain}. Answer of the Arduino: '{answer}'."
            raise CommandError(msg)

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _convert_gui_parameters(self) -> None:
        """Convert the GUI values into typed attributes and check them."""
        channel = str(self.gui_parameters.get("Channel", "0"))
        if channel not in CHANNELS:
            msg = f"Channel must be one of {', '.join(CHANNELS)}, not '{channel}'."
            raise ValueError(msg)
        self.multi_pins = channel == "all"
        if not self.multi_pins:
            self.pin = int(channel)

        self.addresses = self._parse_addresses(str(self.gui_parameters.get("I2C Address", "0")))
        self.multi_mcp = len(self.addresses) > 1

        sweep_mode = str(self.gui_parameters.get("SweepMode", "Voltage in V"))
        if sweep_mode not in SWEEP_MODE_UNITS:
            msg = f"SweepMode must be one of {', '.join(SWEEP_MODE_UNITS)}, not '{sweep_mode}'."
            raise ValueError(msg)
        self.relative_output = sweep_mode == "Output in %"

        reference = str(self.gui_parameters.get("Voltage reference", "Internal 4.096 V"))
        if reference not in VOLTAGE_REFERENCES:
            msg = f"Voltage reference must be one of {', '.join(VOLTAGE_REFERENCES)}, not '{reference}'."
            raise ValueError(msg)

        if VOLTAGE_REFERENCES[reference] is None:
            external_voltage = self.gui_parameters.get("External voltage in V", 5.0)
            try:
                self.max_voltage = float(external_voltage)
            except (TypeError, ValueError) as e:
                msg = f"External voltage in V must be a number, not '{external_voltage}'."
                raise ValueError(msg) from e
            if not self.relative_output and not self.max_voltage > 0:
                msg = f"External voltage in V must be above 0 V, not {self.max_voltage} V."
                raise ValueError(msg)

    @staticmethod
    def _parse_addresses(address_text: str) -> list[int]:
        """Split the comma-separated I2C addresses and check each."""
        try:
            addresses = [int(address) for address in address_text.split(",")]
        except ValueError as e:
            msg = f"I2C Address must be an integer 0 to 7 or a comma-separated list of them, not '{address_text}'."
            raise ValueError(msg) from e

        for address in addresses:
            if not 0 <= address <= MAX_ADDRESS:
                msg = f"Each I2C Address must be an integer 0 to {MAX_ADDRESS}, not {address}."
                raise ValueError(msg)
        return addresses

    def _parse_values(self, value: object) -> list[float]:
        """Split the colon-separated sweep value into one number per pin of all boards."""
        # A comma is taken as decimal separator
        texts = str(value).replace(",", ".").split(":")
        try:
            values = [float(text) for text in texts]
        except ValueError as e:
            msg = f"The sweep value must be colon-separated numbers like 1.0:2.5:0:4.2, not '{value}'."
            raise ValueError(msg) from e

        number_of_channels = PINS_PER_BOARD * len(self.addresses) if self.multi_mcp else PINS_PER_BOARD
        if len(values) != number_of_channels:
            msg = f"The sweep value must hold {number_of_channels} colon-separated values, not {len(values)}."
            raise ValueError(msg)
        return values

    def _voltage_to_12bit(self, voltage: float, relative_voltage: bool = False) -> int:
        """Convert a voltage, or an output in % with relative_voltage, into a DAC code 0 to 4094."""
        if relative_voltage:
            voltage_bit = int(voltage / 100 * MAX_DAC_CODE)
        else:
            voltage_bit = int(MAX_DAC_CODE / self.max_voltage * voltage)

        # The maximum code 4095 is refused too, see Known limitations in doc/description.md
        if not 0 <= voltage_bit < MAX_DAC_CODE:
            msg = f"The value {voltage} is out of range: it is negative or reaches the maximum output voltage."
            raise ValueError(msg)

        return voltage_bit
