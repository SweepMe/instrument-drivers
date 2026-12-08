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
# * Module: Logger
# * Instrument: Arduino AllPins

from __future__ import annotations

from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

# GUI analog unit -> unit of the returned values
UNITS = {
    "Volt": "V",
    "Numerical": "",
}


class Device(EmptyDevice):
    """Driver to read out digital and analog pins of an Arduino running the AllPins sketch."""

    def __init__(self) -> None:
        """Initialize the device class."""
        super().__init__()

        self.instance_key: str = ""
        self.shortname = "Arduino AllPins"

        # the variables of the default pins; apply_gui_parameters() sets those of the selected pins
        self.variables = [f"Digital {pin}" for pin in range(2, 14)] + [f"Analog {pin}" for pin in range(8)]
        self.units = [""] * 12 + ["V"] * 8
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

        # Communication Parameter
        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 3,
            "EOL": "\n",
            "baudrate": 115200,
        }
        self.port_str: str = ""
        self.driver_name: str = ""

        # Device Parameter
        self.gui_parameters: dict[str, Any] = {}
        self.max_voltage = 5.0
        self.resolution: int = 1023  # 10 bit resolution: 0-1023
        self.unit_dict = UNITS
        self.pin_request: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Digital channels": "2,3,4,5,6,7,8,9,10,11,12,13",
            "Analog channels": "0,1,2,3,4,5,6,7",
            "Analog unit": list(UNITS),
            "Resolution in Bit": 10,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Set one variable per pin; configure() validates the pins."""
        self.gui_parameters = parameters
        self.port_str = parameters.get("Port", "")
        self.driver_name = parameters.get("Device", "")

        digital_pins, analog_pins = parse_pins(parameters, strict=False)
        analog_unit = UNITS.get(parameters.get("Analog unit", "Volt"), "")

        self.variables = [f"Digital {pin}" for pin in digital_pins] + [f"Analog {pin}" for pin in analog_pins]
        self.units = [""] * len(digital_pins) + [analog_unit] * len(analog_pins)
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def initialize(self) -> None:
        """Register device in the communication manager."""
        # Set Name/Number of COM Port as key
        self.instance_key = f"{self.driver_name}_{self.port_str}"

        if self.instance_key not in self.device_communication:
            # Wait for Arduino initialization
            self.read_startup_message()
            self.device_communication[self.instance_key] = "Connected"

    def deinitialize(self) -> None:
        """Unregister device from the communication manager."""
        if self.instance_key in self.device_communication:
            self.device_communication.pop(self.instance_key)

    def configure(self) -> None:
        """Validate the pins and the resolution and build the read request."""
        if self.gui_parameters.get("Analog unit", "Volt") not in UNITS:
            msg = f"Analog unit '{self.gui_parameters.get('Analog unit')}' is not supported. Use one of {list(UNITS)}."
            raise ValueError(msg)
        self.resolution = 2 ** int(self.gui_parameters.get("Resolution in Bit", 10)) - 1

        digital_pins, analog_pins = parse_pins(self.gui_parameters, strict=True)
        self.pin_request = "".join(f"{pin}D," for pin in digital_pins) + "".join(f"{pin}A," for pin in analog_pins)

    def measure(self) -> None:
        """Send the command to read out the Arduino pins."""
        self.request_pins(self.pin_request)

    def call(self) -> list[float]:
        """Read out Arduino response and calculate voltages."""
        ret = []
        for n, value in enumerate(self.read_pins()):
            if self.units[n] == "V":
                ret.append(value * self.max_voltage / self.resolution)
            else:
                ret.append(value)
        return ret

    # --- Communication commands ---

    @command(returns=("startup_message",), reads="state")
    def read_startup_message(self) -> str:
        """Read the message the Arduino sends when its setup has finished."""
        return self.port.read()

    @command
    def request_pins(self, pin_request: str) -> None:
        """Request the values of pins, e.g. '2D,3D,0A,' for the digital pins 2 and 3 and the analog pin 0."""
        self.port.write("R" + pin_request)

    @command(returns=("pin_values",), reads="last")
    def read_pins(self) -> list[float]:
        """Read the values of the requested pins: 0 or 1 for digital pins, the raw reading for analog pins."""
        answer = self.port.read()[:-1]  # without the trailing comma
        return [float(value) for value in answer.split(",")]


def parse_pins(parameters: dict[str, Any], *, strict: bool) -> tuple[list[int], list[int]]:
    """Return the digital and analog pins of the GUI, entered e.g. as '2,3' or 'D2, D3' and '0,1' or 'A0, A1'.

    With strict=False, entries that are no number are skipped, so that the variables can be shown while typing.
    """
    pins: list[list[int]] = []
    for key, letter in (("Digital channels", "D"), ("Analog channels", "A")):
        # Remove whitespace and enable input as D1,D2 or 1D, 2D,...
        text = str(parameters.get(key, "")).replace(" ", "").replace(letter, "")
        numbers = []
        for pin in text.split(","):
            if pin == "":
                continue
            try:
                numbers.append(int(pin))
            except ValueError:
                if strict:
                    msg = f"'{pin}' in '{key}' is not a pin number. Enter the pins separated by commas, e.g. '2,3,4'."
                    raise ValueError(msg) from None
        pins.append(numbers)
    return pins[0], pins[1]
