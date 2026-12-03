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
# * Module: Logger
# * Instrument: Keysight B2981A Femto/Picoammeter

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

RANGES: dict[str, str | float] = {
    "Auto": "Auto",
    "2 pA": 2e-12,
    "20 pA": 2e-11,
    "200 pA": 2e-10,
    "2 nA": 2e-9,
    "20 nA": 2e-8,
    "200 nA": 2e-7,
    "2 µA": 2e-6,
    "20 µA": 2e-5,
    "200 µA": 2e-4,
    "2 mA": 2e-3,
    "20 mA": 2e-2,
}

NPLC_TYPES = {
    "Very Fast (0.01)": 0.01,
    "Fast (0.1)": 0.1,  # Device default is 0.1
    "Medium (1.0)": 1.0,
    "Slow (10.0)": 10.0,
    "Very Slow (100.0)": 100.0,
}

Amperes = Annotated[float, Unit("A")]
# the quantity measured by the instrument
SenseFunction = Literal["CURR", "CHAR", "RES", "VOLT"]


class Device(EmptyDevice):
    """Driver for the Keysight B2981A femto/picoammeter: measures a DC current per point."""

    def __init__(self) -> None:
        """Define the port and the default parameters."""
        super().__init__()

        self.shortname = "KeysightB2981A"

        self.port_manager = True
        self.port_types = ["GPIB", "COM", "USB", "TCPIP"]

        self.variables = ["Current DC"]
        self.units = ["A"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_properties = {
            "timeout": 30,
            "EOL": "\r\n",
            "baudrate": 57600,  # must match instrument setting for RS-232
            "TCPIP_EOLwrite": "\r\n",
            "TCPIP_EOLread": "\r\n",
        }

        # kept as attributes for scripts that read them
        self.ranges = RANGES
        self.nplc_types = NPLC_TYPES

        self.port_string: str = ""
        self.range: str = "Auto"
        self.nplc: str = "Very Fast (0.01)"
        self.zero_correct: bool = False
        self.current_value: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "NPLC": list(NPLC_TYPES),
            "Range": list(RANGES),
            "Zero Correction": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters."""
        self.port_string = parameters.get("Port", "")
        self.range = parameters.get("Range", "Auto")
        self.nplc = parameters.get("NPLC", "Very Fast (0.01)")
        self.zero_correct = bool(parameters.get("Zero Correction", False))

    def initialize(self) -> None:
        """Reset the instrument and switch the beeper off."""
        self.reset()
        self.clear_status()
        self.set_beeper(False)

    def deinitialize(self) -> None:
        """Switch the beeper on again."""
        self.set_beeper(True)

    def configure(self) -> None:
        """Set current measurement, NPLC, range and zero correction, then connect the input."""
        if self.nplc not in NPLC_TYPES:
            msg = f"NPLC '{self.nplc}' is not supported. Use one of {list(NPLC_TYPES)}."
            raise ValueError(msg)
        if self.range not in RANGES:
            msg = f"Range '{self.range}' is not supported. Use one of {list(RANGES)}."
            raise ValueError(msg)

        # Explicitly set device to current measurement mode
        self.set_sense_function("CURR")
        self.set_nplc(NPLC_TYPES[self.nplc])

        range_value = RANGES[self.range]
        if isinstance(range_value, float):
            self.set_autorange(False)
            self.set_current_range(range_value)
        else:
            self.set_autorange(True)

        if self.zero_correct:
            self.set_zero_correction(True)
            # Acquire zero-current:
            # - Input must be open or in a known zero-current condition
            # - This is true in the configure-phase of the sequencer
            self.set_input(False)  # Open input (guaranteed zero current)
            self.acquire_zero_correction()
            self.set_input(True)  # Reconnect DUT
        else:
            self.set_zero_correction(False)

        self.set_output_elements("CURR")
        self.set_input(True)  # Connect DUT

    def measure(self) -> None:
        """Start a reading."""
        self.request_reading()

    def read_result(self) -> None:
        """Read the current; an answer that is not a number gives NaN."""
        try:
            self.current_value = self.read_current()
        except (ValueError, TypeError):
            self.current_value = float("nan")

    def call(self) -> list[float]:
        """Return the current."""
        return [self.current_value]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command(kind="run")
    def reset(self) -> None:
        """Reset the instrument to its default settings."""
        self.port.write("*RST")

    @command(kind="run")
    def clear_status(self) -> None:
        """Clear the status byte register."""
        self.port.write("*CLS")

    @command
    def set_beeper(self, beeper: bool) -> None:
        """Switch the beeper on or off."""
        self.port.write(f":SYST:BEEP:STAT {'ON' if beeper else 'OFF'}")

    @command
    def set_sense_function(self, sense_function: SenseFunction) -> None:
        """Set the measured quantity."""
        self.port.write(f':SENS:FUNC "{sense_function}"')

    @command
    def set_nplc(self, nplc: float) -> None:
        """Set the integration time of the current measurement in number of power line cycles."""
        self.port.write(f":SENS:CURR:DC:NPLC {nplc}")

    @command
    def set_autorange(self, autorange: bool) -> None:
        """Switch the automatic current range on or off."""
        self.port.write(f":SENS:CURR:DC:RANG:AUTO {'ON' if autorange else 'OFF'}")

    @command
    def set_current_range(self, current_range: Amperes) -> None:
        """Set a fixed current range; switch the autorange off first."""
        self.port.write(f":SENS:CURR:DC:RANG {current_range}")

    @command
    def set_zero_correction(self, zero_correction: bool) -> None:
        """Switch the input zero correction on or off."""
        self.port.write(f"INP:ZCOR {'ON' if zero_correction else 'OFF'}")

    @command(kind="run")
    def acquire_zero_correction(self) -> None:
        """Acquire the zero reference; the input must be open or in a known zero-current condition."""
        self.port.write("INP:ZCOR:ACQ")

    @command
    def set_input(self, input_on: bool) -> None:
        """Connect (on) or disconnect (off) the input."""
        self.port.write(f"INP {'ON' if input_on else 'OFF'}")

    @command
    def set_output_elements(self, elements: str) -> None:
        """Set the elements of a reading, e.g. CURR or CURR,TIME."""
        self.port.write(f":FORM:ELEM:SENS {elements}")

    @command(kind="run")
    def request_reading(self) -> None:
        """Trigger a reading; read_current returns it."""
        self.port.write(":READ?")

    @command(returns=("current",), reads="last")
    def read_current(self) -> float:
        """Read the current of the last requested reading."""
        return float(self.port.read().strip())
