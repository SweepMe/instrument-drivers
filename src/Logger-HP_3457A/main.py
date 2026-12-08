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
# * Instrument: HP 3457A

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# this dictionary connects modes to commands. The modes will be displayed to the user in the field 'Mode'
MODES = {
    "Voltage DC": "DCV",
    "Voltage AC": "ACV",
    "Voltage AC+DC": "ACDCV",
    "2W-Resistance": "OHM",
    "4W-Resistance": "OHMF",
    "Current DC": "DCI",
    "Current AC": "ACI",
    "Current AC+DC": "ACDCI",
    "Frequency": "FREQ",
    "Period": "PER",
}

# this dictionary sets the unit of each mode
MODE_UNITS = {
    "Voltage DC": "V",
    "Voltage AC": "V",
    "Voltage AC+DC": "V",
    "2W-Resistance": "Ohm",
    "4W-Resistance": "Ohm",
    "Current DC": "A",
    "Current AC": "A",
    "Current AC+DC": "A",
    "Frequency": "Hz",
    "Period": "s",
}

# Setting manual ranges is currently not supported as the 3457A expects a floating point input with function
# dependent maximum values which would require several checks to be implemented to prevent violations
RANGES = {
    "Auto": "AUTO",
}

# CAUTION: fast NPLC settings enforce low digit displays and will override this setting. Use it only to artificially
# restrict the number of digits for an exchange of refresh rate at certain NPLC settings
# The values are text, as scripts read them from the attribute 'resolutions'; _DIGITS holds them as numbers.
RESOLUTIONS = {
    "7 Digits (if NPLC set to 10 or 100)": "7",
    "6 Digits (Standard)": "6",
    "5 Digits": "5",
    "4 Digits": "4",
    "3 Digits": "3",
}
_DIGITS = {key: int(value) for key, value in RESOLUTIONS.items()}

# The values are text, as scripts read them from the attribute 'nplc_types'; _NPLC_VALUES holds them as numbers.
NPLC_TYPES = {
    "Fastest (0.0005)": "0.0005",
    "Very Fast (0.01)": "0.01",
    "Fast (0.1)": "0.1",
    "Medium (1)": "1",
    "Slow (10)": "10",
    "Very Slow (100)": "100",
}
_NPLC_VALUES = {key: float(value) for key, value in NPLC_TYPES.items()}

# the 7th digit is only available with an integration time of 10 or 100 NPLC
HIGH_RESOLUTION_DIGITS = 7
HIGH_RESOLUTION_NPLC = [10.0, 100.0]

# the measurement function of the 3457A, e.g. DCV or OHMF
Function = Literal["DCV", "ACV", "ACDCV", "OHM", "OHMF", "DCI", "ACI", "ACDCI", "FREQ", "PER"]
# the input terminals: 1 = front, 2 = rear
Terminal = Literal[1, 2]
# trigger and trigger arm events
TriggerEvent = Literal["AUTO", "EXT", "SGL", "HOLD", "SYN"]
# the events that start each reading of a trigger (NRDGS)
SampleEvent = Literal["AUTO", "EXT", "SYN", "TIMER"]
# the format of readings in the reading memory: ASCII, 16/32 bit integer or 32 bit real
DataFormat = Literal["ASCII", "SINT", "DINT", "SREAL"]
# the format of readings over the bus: only ASCII, as read_value parses the reading as text
OutputFormat = Literal["ASCII"]
Digits = Annotated[int, Range(3, 6)]
Nplc = Annotated[float, Range(0.0005, 100)]


class Device(EmptyDevice):
    """Driver for the HP 3457A 6.5 digit multimeter, with a 7th digit read from the HIRES register."""

    def __init__(self) -> None:
        """Define the port and the default parameters."""
        super().__init__()

        self.shortname = "HP3457A"

        self.variables = ["Voltage DC"]
        self.units = ["V"]
        self.plottype = [True]  # True to plot data
        self.savetype = [True]  # True to save data

        self.port_manager = True
        self.port_types = ["GPIB"]

        self.port_properties = {
            "timeout": 10,  # needed for 100 NPLC with Auto-Zero, takes some time
        }

        # kept as attributes for scripts that read them
        self.modes = MODES
        self.mode_units = MODE_UNITS
        self.ranges = RANGES
        self.resolutions = RESOLUTIONS
        self.nplc_types = NPLC_TYPES

        self.route_out: str = "Front"
        self.mode: str = "Voltage DC"
        self.resolution: str = "7 Digits (if NPLC set to 10 or 100)"
        self.range: str = "Auto"
        self.nplc: str = "Fastest (0.0005)"
        self.autozero: str = "On"
        self.display: str = "On"
        self.data: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "RouteOut": ["Front", "Rear"],
            "Mode": list(MODES),
            "Resolution": list(RESOLUTIONS),
            "Range": list(RANGES),
            "NPLC": list(NPLC_TYPES),
            "Auto-Zero": ["On", "Off"],
            "Display": ["On", "Off"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the variable of the selected mode."""
        self.route_out = parameters.get("RouteOut", "Front")
        self.mode = parameters.get("Mode", "Voltage DC")
        self.resolution = parameters.get("Resolution", "7 Digits (if NPLC set to 10 or 100)")
        self.range = parameters.get("Range", "Auto")
        self.nplc = parameters.get("NPLC", "Fastest (0.0005)")
        self.autozero = parameters.get("Auto-Zero", "On")
        self.display = parameters.get("Display", "On")

        self.variables = [self.mode]
        self.units = [MODE_UNITS.get(self.mode, "")]
        self.plottype = [True]
        self.savetype = [True]

    def initialize(self) -> None:
        """Make the 3457A behave like a SCPI GPIB instrument with ASCII output."""
        # IMPORTANT: set to use End-Or-Identify command behaviour so that it acts like a usual SCPI based GPIB device
        self.set_end_mode(2)
        self.get_identification()
        self.clear_status_register()
        self.set_output_format("ASCII")

    def configure(self) -> None:
        """Check the parameters and set terminals, trigger, function, digits, NPLC, auto-zero and display."""
        for name, value, options in [
            ("RouteOut", self.route_out, ["Front", "Rear"]),
            ("Mode", self.mode, MODES),
            ("Resolution", self.resolution, RESOLUTIONS),
            ("Range", self.range, RANGES),
            ("NPLC", self.nplc, NPLC_TYPES),
        ]:
            if value not in options:
                msg = f"{name} '{value}' is not supported. Use one of {list(options)}."
                raise ValueError(msg)
        digits = _DIGITS[self.resolution]
        if digits == HIGH_RESOLUTION_DIGITS and _NPLC_VALUES[self.nplc] not in HIGH_RESOLUTION_NPLC:
            msg = "7 digit resolution can only be used in combination with a NPLC setting of 10 or 100."
            raise ValueError(msg)

        # route-out is checked for both cases so if needed, the additional special cases "open terminal" and
        # "scanner card" can be added if required
        self.set_terminal(1 if self.route_out == "Front" else 2)
        self.set_memory_format("ASCII")
        self.set_trigger_arm("AUTO")
        self.set_readings_per_trigger(1, "AUTO")
        self.set_trigger("SGL")

        self.set_function(MODES[self.mode], RANGES[self.range])

        # For a 7th digit, the 6 digit resolution is set and the additional digit is read from the HIRES register
        self.set_digits(min(digits, 6))
        self.set_nplc(_NPLC_VALUES[self.nplc])
        self.set_autozero(self.autozero == "On")

        if self.display == "Off":
            self.set_display(False)

    def unconfigure(self) -> None:
        """Switch the display on again if it was switched off."""
        if self.display == "Off":
            self.set_display(True)

    def measure(self) -> None:
        """Trigger a reading and read it; add the 7th digit if requested."""
        self.trigger_reading()
        self.data = self.read_value()

        if _DIGITS[self.resolution] == HIGH_RESOLUTION_DIGITS:
            # the value of the 7th digit is already scaled so that it can just be added to the 6-digit result
            self.data += self.get_high_resolution_remainder()

    def call(self) -> list[float]:
        """Return the reading."""
        return [self.data]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (ID?)."""
        return self.port.query("ID?")

    @command
    def set_end_mode(self, end_mode: Literal[0, 1, 2]) -> None:
        """Set the GPIB EOI behaviour: 2 asserts EOI with the last byte of every reading."""
        self.port.write(f"END {end_mode}")

    @command(kind="run")
    def clear_status_register(self) -> None:
        """Clear the status register."""
        self.port.write("CSB")

    @command
    def set_output_format(self, output_format: OutputFormat) -> None:
        """Set the format in which readings are returned over the bus."""
        self.port.write(f"OFORMAT {output_format}")

    @command
    def set_memory_format(self, memory_format: DataFormat) -> None:
        """Set the format in which readings are stored in the reading memory."""
        self.port.write(f"MFORMAT {memory_format}")

    @command
    def set_terminal(self, terminal: Terminal) -> None:
        """Select the input terminals: 1 = front, 2 = rear."""
        self.port.write(f"TERM {terminal}")

    @command
    def set_trigger_arm(self, arm_event: TriggerEvent) -> None:
        """Set the trigger arm event."""
        self.port.write(f"TARM {arm_event}")

    @command
    def set_readings_per_trigger(self, readings: int, sample_event: SampleEvent) -> None:
        """Set the number of readings per trigger and the event that starts each of them."""
        self.port.write(f"NRDGS {readings},{sample_event}")

    @command
    def set_trigger(self, event: TriggerEvent) -> None:
        """Set the trigger event; SGL triggers a single reading and then holds."""
        self.port.write(f"TRIG {event}")

    @command
    def set_function(self, function: Function, measurement_range: str) -> None:
        """Set the measurement function and its range, e.g. AUTO."""
        self.port.write(f"{function} {measurement_range}")

    @command
    def set_digits(self, digits: Digits) -> None:
        """Set the number of digits of a reading; a short NPLC can reduce it."""
        self.port.write(f"NDIG {digits}")

    @command
    def set_nplc(self, nplc: Nplc) -> None:
        """Set the integration time in number of power line cycles; it has priority over the number of digits."""
        self.port.write(f"NPLC {nplc:g}")

    @command
    def set_autozero(self, autozero: bool) -> None:
        """Switch auto-zero on or off."""
        self.port.write(f"AZERO {int(autozero)}")

    @command
    def set_display(self, display: bool) -> None:
        """Switch the display on or off."""
        self.port.write(f"DISP {int(display)}")

    @command(kind="run")
    def trigger_reading(self) -> None:
        """Trigger a single reading; read_value returns it."""
        self.port.write("?")

    @command(returns=("value",), reads="last")
    def read_value(self) -> float:
        """Read the value of the last triggered reading."""
        return float(self.port.read())

    @command(returns=("high_resolution_remainder",), reads="last")
    def get_high_resolution_remainder(self) -> float:
        """Return the value of the 7th digit of the last reading, scaled to be added to it (HIRES register)."""
        return float(self.port.query("RMATH HIRES"))
