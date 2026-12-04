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
# * Instrument: Optem LampLink2ps

from __future__ import annotations

from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

CONTROL_MODES = ["Brightness", "Preset"]


class Device(EmptyDevice):
    """Driver for the Optem LampLink2ps lamp controller; the lamp is on while the module is in the active branch."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "LampLink"

        self.variables = ["Brightness"]
        self.units = ["%"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 9600,
            "timeout": 1,
            "EOL": "\r\n",
        }

        self.control_mode: str = "Brightness"
        self.brightness_string: str = "0.0"
        self.preset_string: str = "1"
        self.brightness_val: float = 0.0
        self.preset_val: int = 1

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["None"],
            "Mode": CONTROL_MODES,
            "Brightness in %": "0.0",
            "Preset": 1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store control mode, brightness and preset."""
        self.control_mode = str(parameters.get("Mode", "Brightness"))
        self.brightness_string = str(parameters.get("Brightness in %", "0.0"))
        self.preset_string = str(parameters.get("Preset", 1))

    def initialize(self) -> None:
        """Check control mode, brightness and preset."""
        if self.control_mode not in CONTROL_MODES:
            msg = f"Mode '{self.control_mode}' is not supported. Use one of {CONTROL_MODES}."
            raise ValueError(msg)
        try:
            self.brightness_val = float(self.brightness_string)
        except ValueError:
            msg = f"Brightness in % '{self.brightness_string}' must be a number."
            raise ValueError(msg) from None
        try:
            self.preset_val = int(float(self.preset_string))
        except ValueError:
            msg = f"Preset '{self.preset_string}' must be an index."
            raise ValueError(msg) from None

    def configure(self) -> None:
        """Switch the lamp on."""
        self.switch_on()

    def unconfigure(self) -> None:
        """Switch the lamp off."""
        self.switch_off()

    def call(self) -> list[Any]:
        """Return the sweep value."""
        return [self.value]

    # --- Internal helpers ---

    def _write_and_confirm(self, cmd: str) -> None:
        """Send a command and read the confirmation."""
        self.port.write(cmd)
        self.port.read()

    def _query_number(self, cmd: str) -> float:
        """Send a query and return the number after the first space of the answer."""
        self.port.write(cmd)
        return float(self.port.read().split(" ")[1])

    # --- Commands ---

    @command(returns=("zoom",), reads="state")
    def query_zoom(self) -> float:
        """Return the zoom."""
        return self._query_number("QZ")

    @command
    def set_brightness(self, brightness: float) -> None:
        """Set the brightness in %."""
        self._write_and_confirm(f"MB A{int(brightness)}")

    @command(returns=("brightness",), reads="setpoint")
    def get_brightness(self) -> float:
        """Return the brightness in %."""
        return self._query_number("QB")

    @command
    def set_preset(self, preset: int) -> None:
        """Select a preset by its index."""
        self._write_and_confirm(f"MB {int(preset)}")

    @command(kind="run")
    def switch_off(self) -> None:
        """Switch the lamp off by setting the brightness to 0 %."""
        self._write_and_confirm("MB A0")

    @command(kind="run")
    def switch_on(self) -> None:
        """Switch the lamp on with the brightness or the preset of the GUI."""
        if self.control_mode == "Brightness":
            self._write_and_confirm(f"MB A{int(self.brightness_val)}")
        elif self.control_mode == "Preset":
            self._write_and_confirm(f"MB {int(self.preset_val)}")
        else:
            msg = "Undefined control mode"
            raise ValueError(msg)
