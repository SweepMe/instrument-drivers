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
# * Instrument: New Era NE-50x OEM syringe pump

"""SweepMe! driver for New Era NE-50x OEM syringe pumps (RS-232, basic mode)."""

from __future__ import annotations

import contextlib
from typing import Annotated, Any, ClassVar, Literal

from pysweepme.commands import CommandError, Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

STX = "\x02"
ETX = "\x03"

MAX_SYRINGE_DIAMETER_MM = 50.0

# Numeric arguments have max 4 digits plus 1 decimal point and max 3 decimals
NE500_MAX_DIGITS = 4
NE500_MAX_DECIMALS = 3
NE500_VALUE_LIMIT = 1000

# Rate unit -> NE-50x RAT command suffix
PUMP_RATE_UNITS: dict[str, str] = {
    "ul/h": "UH",
    "ul/min": "UM",
    "ml/h": "MH",
    "ml/min": "MM",
}

# GUI direction -> NE-50x DIR command argument
PUMP_DIRECTIONS: dict[str, str] = {
    "Infuse": "INF",
    "Withdraw": "WDR",
}

# Status prompt character -> human-readable meaning
PUMP_STATUS_PROMPTS: dict[str, str] = {
    "I": "Infusing",
    "W": "Withdrawing",
    "S": "Stopped",
    "P": "Paused",
    "T": "Pause phase",
    "U": "Operational trigger wait",
    "X": "Purging",
}

# Error token returned in the response data field -> human-readable meaning
PUMP_ERROR_LIST: dict[str, str] = {
    "?": "command not recognized",
    "?NA": "command currently not applicable",
    "?OOR": "command data out of range",
    "?COM": "invalid communication packet received",
    "?IGN": "command ignored because of simultaneous new phase start",
}

RateUnit = Literal["ul/h", "ul/min", "ml/h", "ml/min"]
PumpDirection = Literal["Infuse", "Withdraw"]
Millimeters = Annotated[float, Unit("mm")]


class Device(EmptyDevice):
    """Driver for the New Era NE-50x OEM syringe pump using the basic RS-232 protocol."""

    # Error tokens checked longest-first so '?OOR' is not shadowed by '?'.
    _ERROR_TOKENS: ClassVar[list[str]] = ["?OOR", "?COM", "?IGN", "?NA", "?"]

    def __init__(self) -> None:
        """Initialize the device class and the communication parameters."""
        super().__init__()

        self.shortname = "NE-50x"

        self.variables = ["Flow rate"]
        self.units = ["ul/min"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 19200,
            "timeout": 0.5,
            "EOLwrite": "\r",
            "EOLread": ETX,
        }

        self.sweepmode: str = "None"
        self.address: str = "0"
        self.rate_unit: str = "ul/min"
        self.syringe_diameter_text: str = "8.585"
        self.syringe_diameter: float = 8.585
        self.direction: str = "Infuse"
        self.low_noise_mode: bool = True

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameter options of the driver."""
        return {
            "SweepMode": ["None", "Flow rate"],
            "Pump address": "0",
            "Rate unit": list(PUMP_RATE_UNITS),
            "Direction": list(PUMP_DIRECTIONS),
            "Syringe diameter in mm": "8.585",
            "Low motor noise": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameter selections and define the return variables."""
        self.sweepmode = parameters.get("SweepMode", "None")
        self.address = str(parameters.get("Pump address", "0"))
        self.rate_unit = parameters.get("Rate unit", "ul/min")
        self.direction = parameters.get("Direction", "Infuse")
        self.syringe_diameter_text = str(parameters.get("Syringe diameter in mm", "8.585"))
        self.low_noise_mode = bool(parameters.get("Low motor noise", True))

        self.variables = ["Flow rate"]
        self.units = [self.rate_unit]
        self.plottype = [True]
        self.savetype = [True]

    def connect(self) -> None:
        """Verify a pump answers on the selected port."""
        status = self.get_status()
        if status == "":
            msg = "No status returned. Check pump address, baud rate and cabling."
            raise ConnectionError(msg)

    def configure(self) -> None:
        """Stop the pump and apply the static syringe settings."""
        try:
            self.syringe_diameter = float(self.syringe_diameter_text)
        except ValueError:
            msg = f"Invalid syringe diameter '{self.syringe_diameter_text}'. Enter the inner diameter in mm."
            raise ValueError(msg) from None

        if self.rate_unit not in PUMP_RATE_UNITS:
            msg = f"Unknown rate unit '{self.rate_unit}'. Use one of {list(PUMP_RATE_UNITS)}."
            raise ValueError(msg)

        if self.direction not in PUMP_DIRECTIONS:
            msg = f"Unknown direction '{self.direction}'. Use one of {list(PUMP_DIRECTIONS)}."
            raise ValueError(msg)

        self.start_basic_mode()
        self.stop_pump()
        self.set_low_noise_mode(self.low_noise_mode)
        self.set_syringe_diameter(self.syringe_diameter)
        self.set_pump_direction(self.direction)

        # set zero flow rate to only define the unit
        self.set_flowrate(0.0, self.rate_unit)

    def unconfigure(self) -> None:
        """Stop the pump at the end of the branch."""
        # the pump may not be reachable anymore if the run was stopped because of a communication error
        with contextlib.suppress(Exception):
            self.stop_pump()

    def apply(self) -> None:
        """Set the new flow rate from the sweep value and (re)start pumping."""
        if self.sweepmode == "None":
            return

        try:
            value = float(self.value)
        except ValueError:
            msg = f"Invalid sweep value '{self.value}'. Check the sweep configuration."
            raise ValueError(msg) from None

        self.set_flowrate(value)
        self.run()

    def call(self) -> list[float]:
        """Return the flow rate the pump reports."""
        return [self.get_flowrate()]

    # --- Communication commands (ported from the contributed, tested SyringePump) ---------------------------------

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the model and firmware version the pump reports, e.g. 'NE500V3.934'."""
        _, _, data = self._query(f"{self.address}VER")
        return data

    @command(returns=("status",), reads="state")
    def get_status(self) -> str:
        """Query the pump and return the single-character status prompt, e.g. 'S' for stopped."""
        _, status, _ = self._query(f"{self.address}ADR")
        return status

    @command
    def run(self) -> None:
        """Start pumping."""
        self._write_command(f"{self.address}RUN")

    @command
    def stop_pump(self) -> None:
        """Stop pumping."""
        self._write_command(f"{self.address}STP")

    @command(returns=("flow_rate",), reads="setpoint")
    def get_flowrate(self) -> float:
        """Return the flow rate setpoint in the set rate unit."""
        _, _, data = self._query(f"{self.address}RAT")
        try:
            return float(data[:-2])  # drop the unit suffix
        except ValueError:
            msg = f"Invalid flow rate response '{data}'. Check pump address, baud rate and cabling."
            raise ValueError(msg) from None

    @command
    def set_flowrate(self, flow_rate: float, rate_unit: RateUnit | None = None) -> None:
        """Set the pumping rate, in the given rate unit or else in the unit set before.

        The rate unit can only be changed while the pump is stopped.
        """
        unit = PUMP_RATE_UNITS[rate_unit] if rate_unit else ""
        self._write_command(f"{self.address}RAT{self._format_float(flow_rate)}{unit}")

    # check_driver: ignore DC012 - the Range is inclusive, a diameter of 0 mm is refused here
    @command
    def set_syringe_diameter(
        self,
        syringe_diameter: Annotated[Millimeters, Range(0.0, MAX_SYRINGE_DIAMETER_MM)],
    ) -> None:
        """Set the inner syringe diameter in mm (more than 0 mm, at most 50 mm)."""
        if syringe_diameter <= 0:
            msg = f"Syringe diameter {syringe_diameter} mm out of range (0 < d <= 50)."
            raise ValueError(msg)
        self._write_command(f"{self.address}DIA{self._format_float(syringe_diameter)}")

    @command
    def set_low_noise_mode(self, low_noise_mode: bool) -> None:
        """Switch the low motor noise mode on or off."""
        self._write_command(f"{self.address}LN{low_noise_mode:d}")

    @command
    def set_pump_direction(self, pump_direction: PumpDirection) -> None:
        """Set the pumping direction."""
        self._write_command(f"{self.address}DIR{PUMP_DIRECTIONS[pump_direction]}")

    @command
    def start_basic_mode(self) -> None:
        """Disable safe mode so the pump uses the basic protocol.

        Sends the safe-mode framed 'SAF0' command, so that a pump that was switched to safe mode before returns to
        basic mode. A pump already in basic mode answers it with a regular basic-mode response.
        """
        self._write_command(f"{STX}\x08SAF0\x55\x43{ETX}")

    # --- Low level framing ----------------------------------------------------------------------------------------

    @staticmethod
    def _format_float(value: float) -> str:
        """Format a float for the NE-50x (max 4 digits plus 1 decimal point, max 3 decimals)."""
        if not -NE500_VALUE_LIMIT < value < NE500_VALUE_LIMIT:
            msg = f"Value {value} is outside the NE-50x number format (max 4 digits)."
            raise ValueError(msg)

        decimals = min(NE500_MAX_DECIMALS, NE500_MAX_DIGITS - len(str(int(abs(value)))))
        text = f"{value:.{decimals}f}"

        # rounding may add an integer digit (e.g. 999.95 -> '1000.0'); shrink the decimals
        while decimals > 0 and sum(c.isdigit() for c in text) > NE500_MAX_DIGITS:
            decimals -= 1
            text = f"{value:.{decimals}f}"

        if sum(c.isdigit() for c in text) > NE500_MAX_DIGITS:
            msg = f"Value {value} cannot be represented in the NE-50x number format (max 4 digits)."
            raise ValueError(msg)

        return text

    def _write_command(self, command: str) -> tuple[str, str, str]:
        """Send an addressed command and validate the framed response."""
        return self._query(command)

    def _query(self, command: str) -> tuple[str, str, str]:
        """Send '<address><command>' and parse the STX/ETX framed response.

        Returns the (pump address, status character, data) triple. Raises on a missing frame or on a pump error token
        in the data field.
        """
        self.port.write(f"{command}")
        response = self.port.read()

        if not response or response[0] != STX:
            msg = "Invalid response (missing STX). Check address, baud rate and cabling."
            raise ConnectionError(msg)

        core = response[1:]  # drop STX; ETX was consumed as the read terminator

        question_pos = core.find("?")
        if question_pos != -1:
            token = core[question_pos:]
            for key in self._ERROR_TOKENS:
                if token.startswith(key):
                    msg = f"NE-50x pump error {key}: {PUMP_ERROR_LIST[key]}"
                    raise CommandError(msg, code=key)

        pump_address = core[0:2]
        status = core[2:3]
        data = core[3:]
        return pump_address, status, data
