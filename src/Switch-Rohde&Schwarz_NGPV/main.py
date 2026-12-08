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
# * Module: Switch
# * Instrument: Rohde & Schwarz NGPV

# The NGPV takes plain-text commands and answers none: <voltage>V, <current>A, <n>R (current range and output
# capacitor), C (output on) and S (standby).

from __future__ import annotations

from typing import Annotated, Any, Literal, NamedTuple

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
CurrentRange = Literal["Low", "High"]


class CurrentRangeSpec(NamedTuple):
    """A current range of an NGPV model."""

    label: str  # option of the GUI field "Current Mode"
    maximum: float  # largest current limit in A
    limit_format: str  # format of the current limit; the instrument takes 3 digits and ignores the decimal point


# NGPV model -> current range -> GUI label, largest current limit and format of the current limit
CURRENT_RANGES: dict[str, dict[CurrentRange, CurrentRangeSpec]] = {
    "NGPV 8/10": {
        "Low": CurrentRangeSpec("Low, 0-999mA", 999 / 1000, "0.3f"),
        "High": CurrentRangeSpec("High, 0-9.99A", 9.99, "1.2f"),
    },
    "NGPV 20/5": {
        "Low": CurrentRangeSpec("Low, 0-999mA", 999 / 1000, "0.3f"),
        "High": CurrentRangeSpec("High, 0-4.99A", 4.99, "1.2f"),
    },
    "NGPV 20/10": {
        "Low": CurrentRangeSpec("Low, 0-999mA", 999 / 1000, "0.3f"),
        "High": CurrentRangeSpec("High, 0-9.99A", 9.99, "1.2f"),
    },
    "NGPV 40/3": {
        "Low": CurrentRangeSpec("Low, 0-999mA", 999 / 1000, "0.3f"),
        "High": CurrentRangeSpec("High, 0-2.99A", 2.99, "1.2f"),
    },
    "NGPV 40/5": {
        "Low": CurrentRangeSpec("Low, 0-999mA", 999 / 1000, "0.3f"),
        "High": CurrentRangeSpec("High, 0-4.99A", 4.99, "1.2f"),
    },
    "NGPV 100/1": {
        "Low": CurrentRangeSpec("Low, 0-99.9mA", 99.9 / 1000, "0.4f"),
        "High": CurrentRangeSpec("High, 0-999mA", 999 / 1000, "0.3f"),
    },
    "NGPV 100/2": {
        "Low": CurrentRangeSpec("Low, 0-99.9mA", 99.9 / 1000, "0.4f"),
        "High": CurrentRangeSpec("High, 0-1.99A", 1.99, "1.2f"),
    },
    "NGPV 300/0.3": {
        "Low": CurrentRangeSpec("Low, 0-99.9mA", 99.9 / 1000, "0.4f"),
        "High": CurrentRangeSpec("High, 0-299mA", 299 / 1000, "0.3f"),
    },
    "NGPV 300/0.6": {
        "Low": CurrentRangeSpec("Low, 0-99.9mA", 99.9 / 1000, "0.4f"),
        "High": CurrentRangeSpec("High, 0-599mA", 599 / 1000, "0.3f"),
    },
}

# NGPV model -> format of the voltage; the instrument takes 4 digits and ignores the decimal point
VOLTAGE_FORMATS: dict[str, str] = {
    "NGPV 8/10": "2.2f",
    "NGPV 20/5": "2.2f",
    "NGPV 20/10": "2.2f",
    "NGPV 40/3": "2.2f",
    "NGPV 40/5": "2.2f",
    "NGPV 100/1": "2.1f",
    "NGPV 100/2": "2.1f",
    "NGPV 300/0.3": "3.1f",
    "NGPV 300/0.6": "3.1f",
}

DEFAULT_MODEL = "NGPV 8/10"

# GUI option of "Output Capacitor" -> smoothing capacitor at the output enabled
OUTPUT_CAPACITOR: dict[str, bool] = {"Disabled": False, "Enabled": True}

# (output capacitor enabled, current range) -> instrument command
RANGE_COMMANDS: dict[tuple[bool, CurrentRange], str] = {
    (False, "Low"): "0R",
    (False, "High"): "1R",
    (True, "Low"): "3R",
    (True, "High"): "4R",
}


class Device(EmptyDevice):
    """Driver for the Rohde & Schwarz NGPV series of GPIB power supplies."""

    def __init__(self) -> None:
        """Define the returned variable and the port."""
        super().__init__()

        self.shortname = "NGPV"

        self.variables = ["requested Voltage"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "delay": 0.1,
            "timeout": 3,
        }

        # GUI selections, as received
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.sweep_mode: str = "Voltage in V"
        self.route_out: str = "Front and Rear"
        self.model: str = DEFAULT_MODEL
        self.current_mode: str = ""
        self.output_capacitor_option: str = "Disabled"
        self.compliance: Any = 0.01

        # values converted from the GUI selections by configure
        self.output_capacitor: bool = False
        self.current_limit: float = 0.01

        # current range last set, used to format the current limit
        self.current_range: CurrentRange = "Low"

        # the voltage as sent to the instrument, returned by call()
        self.requested_voltage: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields; the current modes depend on the selected model."""
        model = parameters.get("NGPV Model", DEFAULT_MODEL)
        current_ranges = CURRENT_RANGES.get(model, CURRENT_RANGES[DEFAULT_MODEL])

        return {
            "NGPV Model": list(CURRENT_RANGES),
            "Current Mode": [spec.label for spec in current_ranges.values()],
            "SweepMode": ["Voltage in V"],
            "RouteOut": ["Front and Rear"],
            "Compliance": 0.01,
            "Output Capacitor": list(OUTPUT_CAPACITOR),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI selections; they are converted and checked in configure()."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.sweep_mode = parameters.get("SweepMode", "Voltage in V")
        self.route_out = parameters.get("RouteOut", "Front and Rear")
        self.model = parameters.get("NGPV Model", DEFAULT_MODEL)
        self.current_mode = parameters.get("Current Mode", "")  # empty: the low range of the model
        self.output_capacitor_option = parameters.get("Output Capacitor", "Disabled")
        self.compliance = parameters.get("Compliance", 0.01)

    def deinitialize(self) -> None:
        """Return the instrument to local operation."""
        self.go_to_local()

    def configure(self) -> None:
        """Check the GUI values, then set the current range, the output capacitor and the current limit."""
        self._check_model()
        current_ranges = CURRENT_RANGES[self.model]

        # GUI option of "Current Mode" -> current range
        current_modes = {spec.label: current_range for current_range, spec in current_ranges.items()}
        current_mode = self.current_mode or current_ranges["Low"].label
        if current_mode not in current_modes:
            msg = (
                f"Current Mode '{current_mode}' does not exist for the {self.model}, "
                f"choose one of {list(current_modes)}."
            )
            raise ValueError(msg)
        current_range = current_modes[current_mode]

        if self.output_capacitor_option not in OUTPUT_CAPACITOR:
            msg = (
                f"Output Capacitor '{self.output_capacitor_option}' is unknown, "
                f"choose one of {list(OUTPUT_CAPACITOR)}."
            )
            raise ValueError(msg)
        self.output_capacitor = OUTPUT_CAPACITOR[self.output_capacitor_option]

        try:
            self.current_limit = float(self.compliance)
        except (TypeError, ValueError):
            msg = f"Compliance must be a current in A, not '{self.compliance}'."
            raise ValueError(msg) from None
        if self.current_limit < 0:
            msg = f"Compliance must not be negative, not {self.current_limit} A."
            raise ValueError(msg)
        self._check_current_limit(current_range, self.current_limit)

        self.set_current_range_and_capacitor(current_range, self.output_capacitor)
        self.set_current_limit(self.current_limit)

    def poweron(self) -> None:
        """Close the output relay."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Put the instrument into standby."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the new sweep value as output voltage."""
        voltage = float(self.value)
        self.set_voltage(voltage)
        self.requested_voltage = float(self._format_voltage(voltage))

    def call(self) -> float:
        """Return the voltage as it was sent to the instrument."""
        return self.requested_voltage

    # --- Communication commands ---

    @command
    def set_current_range_and_capacitor(self, current_range: CurrentRange, output_capacitor: bool) -> None:
        """Set the current range and enable or disable the smoothing capacitor at the output."""
        self.port.write(RANGE_COMMANDS[(output_capacitor, current_range)])
        self.current_range = current_range

    @command
    def set_current_limit(self, current_limit: Annotated[Amperes, Range(0.0, None)]) -> None:
        """Set the current limit, formatted for the selected model and the current range last set."""
        self._check_current_limit(self.current_range, current_limit)
        limit_format = CURRENT_RANGES[self.model][self.current_range].limit_format
        self.port.write(f"{current_limit:{limit_format}}A")

    @command
    def set_voltage(self, voltage: Volts) -> None:
        """Set the output voltage, rounded to the resolution of the selected model."""
        self.port.write(f"{self._format_voltage(voltage)}V")

    @command
    def set_output(self, output: bool) -> None:
        """Close the output relay (on) or put the instrument into standby (off)."""
        self.port.write("C" if output else "S")

    @command
    def go_to_local(self) -> None:
        """Send GTL to return the instrument to local operation."""
        self.port.write("GTL")

    # --- Helpers ---

    def _check_model(self) -> None:
        """Raise a ValueError if the selected NGPV model is unknown."""
        if self.model not in CURRENT_RANGES:
            msg = f"NGPV Model '{self.model}' is unknown, choose one of {list(CURRENT_RANGES)}."
            raise ValueError(msg)

    def _check_current_limit(self, current_range: CurrentRange, current_limit: float) -> None:
        """Raise a ValueError if the current limit is above the current range of the selected model."""
        self._check_model()
        spec = CURRENT_RANGES[self.model][current_range]
        if not current_limit <= spec.maximum:
            msg = (
                f"Compliance {current_limit} A is above the current range '{spec.label}' of the {self.model}, "
                f"which goes up to {spec.maximum} A."
            )
            raise ValueError(msg)

    def _format_voltage(self, voltage: float) -> str:
        """Return the voltage formatted for the selected model, as the instrument takes it."""
        self._check_model()
        return f"{voltage:{VOLTAGE_FORMATS[self.model]}}"
