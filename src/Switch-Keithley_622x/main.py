# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Keithley 6220, 6221

"""SweepMe! driver for the Keithley 6220 DC current source and the 6221 AC and DC current source."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme import debug
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Amperes = Annotated[float, Unit("A")]
Volts = Annotated[float, Unit("V")]

OutputResponse = Literal["FAST", "SLOW"]
InnerShield = Literal["OLOW", "GUAR"]

MAX_CURRENT = 105e-3
"""Largest output current in A: the 100 mA range with 5 % overrange."""

# Voltage compliance limits in V
COMPLIANCE_MIN = 0.1
COMPLIANCE_MAX = 105.0

# Source range as shown in the GUI -> largest output in A, including 5 % overrange
CURRENT_RANGES: dict[str, float] = {
    "Auto": 105e-3,
    "2 nA": 2.1e-9,
    "20 nA": 21e-9,
    "200 nA": 210e-9,
    "2 µA": 2.1e-6,
    "20 µA": 21e-6,
    "200 µA": 210e-6,
    "2 mA": 2.1e-3,
    "20 mA": 21e-3,
    "100 mA": 105e-3,
}

# Source range as shown in the GUI -> nominal range value that is sent to select a fixed range
CURRENT_RANGE_VALUES: dict[str, float] = {
    "2 nA": 2e-9,
    "20 nA": 20e-9,
    "200 nA": 200e-9,
    "2 µA": 2e-6,
    "20 µA": 20e-6,
    "200 µA": 200e-6,
    "2 mA": 2e-3,
    "20 mA": 20e-3,
    "100 mA": 100e-3,
}

# Output response as shown in the GUI -> SCPI keyword
OUTPUT_RESPONSES: dict[str, OutputResponse] = {
    "Fast": "FAST",
    "Slow": "SLOW",
}

# Output low as shown in the GUI -> whether output low is connected to earth ground
OUTPUT_LOW_CONNECTIONS: dict[str, bool] = {
    "Floating": False,
    "Earth": True,
}

# Inner shield as shown in the GUI -> SCPI keyword
INNER_SHIELD_CONNECTIONS: dict[str, InnerShield] = {
    "Output low": "OLOW",
    "Guard": "GUAR",
}

ERROR_QUEUE_SIZE = 10
"""The error queue of the 622x holds up to 10 messages."""


class Device(EmptyDevice):
    """Driver for the Keithley 6220/6221 to source a DC current."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Keithley 622x"

        self.variables = ["Current", "Compliance"]
        self.units = ["A", ""]
        self.plottype = [True, False]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["GPIB", "COM", "TCPIP"]

        self.port_properties = {
            "timeout": 5,
            "baudrate": 19200,  # factory default
            "EOL": "\n",  # factory default terminator is LF
            "TCPIP_EOLwrite": "\n",
            "TCPIP_EOLread": "\n",
        }

        # GUI parameters, as given; configure() checks and converts them
        self.sweep_mode: str = "Current in A"
        self.current_range: str = "Auto"
        self.compliance_input: Any = 10.0
        self.analog_filter: bool = False
        self.output_response: str = "Fast"
        self.output_low: str = "Floating"
        self.inner_shield: str = "Output low"

        # converted values
        self.compliance: float = 10.0

        # instrument state
        self.model: str = ""
        self.current: float = 0.0
        self.in_compliance: bool = False

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters and their options."""
        return {
            "SweepMode": ["Current in A"],
            "Range": list(CURRENT_RANGES),
            "Compliance in V": 10.0,
            "Analog filter": False,
            "Output response": list(OUTPUT_RESPONSES),
            "Output low": list(OUTPUT_LOW_CONNECTIONS),
            "Inner shield": list(INNER_SHIELD_CONNECTIONS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters selected by the user."""
        self.sweep_mode = parameters.get("SweepMode", "Current in A")
        self.current_range = parameters.get("Range", "Auto")
        self.compliance_input = parameters.get("Compliance in V", 10.0)
        self.analog_filter = bool(parameters.get("Analog filter", False))
        self.output_response = parameters.get("Output response", "Fast")
        self.output_low = parameters.get("Output low", "Floating")
        self.inner_shield = parameters.get("Inner shield", "Output low")

    def initialize(self) -> None:
        """Identify the model and reset the instrument."""
        # identification looks like 'KEITHLEY INSTRUMENTS INC.,MODEL 6221,<serial>,<firmware>'
        identification = self.get_identification().split(",")
        self.model = identification[1].strip() if len(identification) > 1 else ""

        self.reset()
        self.clear_status()

    def configure(self) -> None:
        """Check the GUI values, then configure the output connections, the range, and the compliance."""
        self.check_gui_values()

        self.set_output_low_earth(OUTPUT_LOW_CONNECTIONS[self.output_low])
        self.set_inner_shield(INNER_SHIELD_CONNECTIONS[self.inner_shield])

        # the output response is only available for the Model 6221 and can only be changed with output off
        if "6221" in self.model:
            self.set_output_response(OUTPUT_RESPONSES[self.output_response])

        self.set_analog_filter(self.analog_filter)

        if self.current_range == "Auto":
            self.set_current_autorange(True)
        else:
            self.set_current_range(CURRENT_RANGE_VALUES[self.current_range])

        self.set_compliance(self.compliance)

        self.print_errors()

    def poweron(self) -> None:
        """Switch the output on."""
        if not self.get_interlock_closed():
            msg = (
                "The interlock of the Keithley 622x is open, the output cannot be switched on. "
                "Close the interlock switch or short-circuit the INTERLOCK terminals on the rear panel."
            )
            raise ConnectionError(msg)

        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the new output current."""
        self.current = float(self.value)

        max_current = CURRENT_RANGES[self.current_range]
        if abs(self.current) > max_current:
            msg = (
                f"Current of {self.current} A exceeds the maximum output of ±{max_current} A "
                f"of range {self.current_range}."
            )
            raise ValueError(msg)

        self.set_current(self.current)

    def measure(self) -> None:
        """Read whether the current source is in compliance."""
        self.in_compliance = self.get_compliance_state()

    def call(self) -> list[Any]:
        """Return the set current and the compliance state."""
        return [self.current, self.in_compliance]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument."""
        return str(self.port.query("*IDN?"))

    @command
    def reset(self) -> None:
        """Reset the instrument to its default settings (*RST), which also switches the output off."""
        self.port.write("*RST")

    @command
    def clear_status(self) -> None:
        """Clear the status registers and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command(returns=("error",), reads="state")
    def read_error(self) -> str:
        """Return the oldest message of the error queue."""
        return str(self.port.query(":SYST:ERR?"))

    @command
    def set_output_low_earth(self, output_low_earth: bool) -> None:
        """Connect output low to earth ground (True) or let it float (False)."""
        self.port.write(f":OUTP:LTE {'ON' if output_low_earth else 'OFF'}")

    @command
    def set_inner_shield(self, inner_shield: InnerShield) -> None:
        """Connect the triax inner shield to output low (OLOW) or to guard (GUAR)."""
        self.port.write(f":OUTP:ISH {inner_shield}")

    @command
    def set_output_response(self, output_response: OutputResponse) -> None:
        """Set the output response to FAST or SLOW; Model 6221 only, and only possible with the output off."""
        self.port.write(f":OUTP:RESP {output_response}")

    @command
    def set_analog_filter(self, analog_filter: bool) -> None:
        """Switch the analog output filter on or off."""
        self.port.write(f":SOUR:CURR:FILT {'ON' if analog_filter else 'OFF'}")

    @command
    def set_current_autorange(self, current_autorange: bool) -> None:
        """Switch the source auto range on or off."""
        self.port.write(f":SOUR:CURR:RANG:AUTO {'ON' if current_autorange else 'OFF'}")

    @command
    def set_current_range(self, current_range: Annotated[Amperes, Range(0.0, MAX_CURRENT)]) -> None:
        """Select the lowest fixed source range that covers the given current, which switches auto range off."""
        self.port.write(f":SOUR:CURR:RANG {current_range:g}")

    @command
    def set_compliance(self, compliance: Annotated[Volts, Range(COMPLIANCE_MIN, COMPLIANCE_MAX)]) -> None:
        """Set the voltage compliance."""
        self.port.write(f":SOUR:CURR:COMP {compliance:g}")

    @command
    def set_current(self, current: Annotated[Amperes, Range(-MAX_CURRENT, MAX_CURRENT)]) -> None:
        """Set the DC output current."""
        self.port.write(f":SOUR:CURR {current}")

    @command(returns=("interlock_closed",), reads="state")
    def get_interlock_closed(self) -> bool:
        """Return True if the interlock is closed and the output can be switched on."""
        return int(self.port.query(":OUTP:INT:TRIP?")) == 1

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output on or off."""
        self.port.write(f":OUTP {'ON' if output else 'OFF'}")

    @command(returns=("compliance_state",), reads="state")
    def get_compliance_state(self) -> bool:
        """Return True if the current source is in compliance (bit B3 of the measurement condition register)."""
        return bool(int(self.port.query(":STAT:MEAS:COND?")) & 8)

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def check_gui_values(self) -> None:
        """Convert the GUI values and raise a ValueError naming the allowed values if one is not supported."""
        check_option("Range", self.current_range, CURRENT_RANGES)
        check_option("Output response", self.output_response, OUTPUT_RESPONSES)
        check_option("Output low", self.output_low, OUTPUT_LOW_CONNECTIONS)
        check_option("Inner shield", self.inner_shield, INNER_SHIELD_CONNECTIONS)

        self.compliance = float(self.compliance_input)
        if not COMPLIANCE_MIN <= self.compliance <= COMPLIANCE_MAX:
            msg = (
                f"Compliance of {self.compliance} V is outside the range of {COMPLIANCE_MIN} V to "
                f"{COMPLIANCE_MAX} V."
            )
            raise ValueError(msg)

    def print_errors(self) -> None:
        """Read the error queue and write all errors to the debug log."""
        for _ in range(ERROR_QUEUE_SIZE):
            error = self.read_error()
            if int(error.split(",")[0]) == 0:
                break
            debug(f"Keithley 622x error: {error}")


def check_option(name: str, label: str, options: dict[str, Any]) -> None:
    """Raise a ValueError naming the allowed options if the selected option is not one of them."""
    if label not in options:
        msg = f"{name} '{label}' is not supported. Choose one of {', '.join(options)}."
        raise ValueError(msg)
