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
# * Instrument: CreaPhys RCU001

"""SweepMe! Logger driver for the CreaPhys RCU001 rate control unit (film thickness, rate and crystal life)."""

from __future__ import annotations

from typing import Annotated, Any, ClassVar

from pysweepme.commands import CommandError, Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Celsius = Annotated[float, Unit("°C")]
Percent = Annotated[float, Unit("%")]
Angstroms = Annotated[float, Unit("Å")]
AngstromsPerSecond = Annotated[float, Unit("Å/s")]

STX = chr(0x02)
"""Start of transmission character of a message."""

EOT = chr(0x03)
"""End of transmission character of a message, followed by the two checksum characters."""

ADDRESS = chr(0x41)
"""Address of the instrument; seems to be always 0x41 ('A')."""

ERROR = chr(0x21)
"""Command character '!' of an answer that reports an error."""

ERROR_CODES: dict[str, str] = {
    "A": "Check-sum Error",
    "B": "CMD Code unknown",
    "C": "MEM Address unknown",
    "D": "MEM Address not Writable",
    "E": "Value out of bounds",
}
"""Error codes of an error answer; in case of 'A', the expected checksum is returned."""

# Memory fields (MEM) of the RCU001 with their range:
#
# tf  0 1             Temperature Sensor Status (read-only): 0 Sensor Good, 1 Sensor Fail
# of  0 1             Rate Monitor Status (read-only): 0 Sensor Good, 1 Sensor Fail
# ct  0.0 999.9       Current Temperature (read-only); reads 999.9 when the sensor fails
# sl  0.0 999.9       Internal Temperature Setpoint (read-only)
# co  0.0 100.0       Output Power (read-only); for the power setpoint see "os"
# ru                  Current Rate (read-only), unfiltered by the RCU001
# ft                  Current Film Thickness (read-only)
# ol  0.00 100.00     Oscillator Life (read-only)
# pt  0 356400        Process Time in seconds (read-only)
# zt  0 1             Zero Process Time: writing a '1' resets the Process Time
# zf  0 1             Zero Film Thickness: writing a '1' resets the Film Thickness
# rf  0.000 999.999   Current Rate (read-only), filtered by the RCU001
# rs  0.00 999.99     Rate Setpoint, the target when the Control Mode is "Rate Control"
# ts  0.0 999.9       Temperature Setpoint, the target when the Control Mode is "Temperature Control"
# os  0.0 100.0       Power Setpoint, the target when the Control Mode is "Power Control"
# cc  0 4             The currently active Control Mode: 0 Idle, 1 Power Control, 2 Temperature Control,
#                     3 Rate Control, 4 Autotune (read-only), 5 Startup (read-only)


class Device(EmptyDevice):
    """Logger driver for the CreaPhys RCU001 rate control unit."""

    actions: ClassVar[list[str]] = ["reset_thickness", "reset_time"]

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "RCU001"

        self.variables = ["Thickness", "Rate", "XTAL life"]
        self.units = ["nm", "A/s", "%"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 0.5,
            "baudrate": 9600,
            "bytesize": 8,
            "stopbits": 1,
            "EOL": "\r",
        }

        self.gui_parameters: dict[str, Any] = {}
        self.reset_thickness_at_start: bool = False

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Reset thickness": False,  # False avoids an accidental reset while recording
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts them."""
        self.gui_parameters = parameters

    def configure(self) -> None:
        """Reset the film thickness if selected."""
        self.reset_thickness_at_start = bool(self.gui_parameters.get("Reset thickness", False))
        if self.reset_thickness_at_start:
            self.reset_thickness()

    def call(self) -> list[float]:
        """Return thickness in nm, rate in A/s and crystal life in %."""
        thickness = self.get_thickness() / 10.0  # conversion from A to nm
        rate = self.get_rate()
        crystal_life = self.get_crystal_life()
        return [thickness, rate, crystal_life]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("temperature_sensor_ok",), reads="state")
    def is_temperature_sensor_ok(self) -> bool:
        """Return whether the temperature sensor is good."""
        self.write_message("tf")
        return str(self.read_message()) == "0"

    @command(returns=("rate_sensor_ok",), reads="state")
    def is_rate_sensor_ok(self) -> bool:
        """Return whether the rate monitor sensor is good."""
        self.write_message("of")
        return str(self.read_message()) == "0"

    @command(returns=("temperature",))
    def get_temperature(self) -> Celsius:
        """Return the current temperature; it reads 999.9 when the sensor fails."""
        self.write_message("ct")
        return float(self.read_message())

    @command
    def set_temperature(self, temperature: Annotated[Celsius, Range(0.0, 999.9)]) -> None:
        """Set the temperature setpoint, used when the control mode is temperature control."""
        self.write_message("ts", round(temperature, 1))
        self.read_message()

    @command(returns=("output_power",))
    def get_output(self) -> Percent:
        """Return the current output power."""
        self.write_message("co")
        return float(self.read_message())

    @command
    def set_output(self, output_power: Annotated[Percent, Range(0.0, 100.0)]) -> None:
        """Set the power setpoint, used when the control mode is power control."""
        self.write_message("os", round(output_power, 1))
        self.read_message()

    @command(returns=("thickness",))
    def get_thickness(self) -> Angstroms:
        """Return the current film thickness."""
        self.write_message("ft")
        return float(self.read_message())

    @command(returns=("rate",))
    def get_rate(self) -> AngstromsPerSecond:
        """Return the current rate, unfiltered by the RCU001."""
        self.write_message("ru")
        return float(self.read_message())

    @command(returns=("crystal_life",))
    def get_crystal_life(self) -> Percent:
        """Return the oscillator (crystal) life."""
        self.write_message("ol")
        return float(self.read_message())

    @command
    def reset_time(self) -> None:
        """Reset the process time to zero."""
        self.write_message("zt", 1)
        self.read_message()

    @command
    def reset_thickness(self) -> None:
        """Reset the film thickness to zero."""
        self.write_message("zf", 1)
        self.read_message()

    @command
    def set_idle(self) -> None:
        """Set the control mode to idle."""
        self.write_message("cc", 0)
        self.read_message()

    @command
    def set_temperature_control(self) -> None:
        """Set the control mode to temperature control."""
        self.write_message("cc", 1)
        self.read_message()

    @command
    def set_power_control(self) -> None:
        """Set the control mode to power control."""
        self.write_message("cc", 2)
        self.read_message()

    @command(composite=True)
    def set_output_control(self) -> None:
        """Set the control mode to power control, same as set_power_control."""
        self.set_power_control()

    # --- Helpers ---

    # check_driver: ignore DC004 - a protocol helper that frames one message; the commands above wrap the fields
    def write_message(self, mem: str = "", data: str | float = "") -> None:
        """Send a message <STX><ADDR><CMD>[MEM][DATA]<EOT><CHK1><CHK2>; the port manager appends the CR.

        CMD is "0" to request the communications version (no MEM), "1" to read a data field and "2" to write one
        (DATA given). MEM is always two characters.
        """
        if mem == "":
            cmd = "0"
        elif len(str(data)) > 0:
            cmd = "2"
        else:
            cmd = "1"

        msg = STX + ADDRESS + cmd + mem + str(data) + EOT
        msg += self.create_checksums(msg)
        self.port.write(msg)

    # check_driver: ignore DC004 - a protocol helper that parses one answer; the commands above wrap the fields
    def read_message(self) -> int | float | str:
        """Read an answer and return its data field as int or float where possible, else as text."""
        answer = self.port.read()

        if not answer or answer[0] != STX:
            msg = f"RCU001 sent an answer that does not start with STX: {answer!r}."
            raise CommandError(msg)

        # <STX><ADDR><CMD>[MEM][DATA]<EOT><CHK1><CHK2>
        if answer[2:3] == ERROR:
            error_code = answer[3:4]
            msg = f"RCU001 responded with error '{error_code}': {ERROR_CODES.get(error_code, 'unknown error code')}."
            raise CommandError(msg, code=error_code)

        eot_index = answer.find(EOT)
        data = answer[5:eot_index]

        checksums = answer[eot_index + 1 :]
        if self.create_checksums(answer[: eot_index + 1]) != checksums:
            debug("RCU001: Returned checksum of RCU001 does not match to retrieved message")

        if data.isdigit():
            return int(data)
        try:
            return float(data)
        except ValueError:
            return data

    def create_checksums(self, msg: str) -> str:
        """Return the two checksum characters of a message: the high and low nibble of its byte sum, plus 0x30."""
        checksum = sum(ord(char) for char in msg) % 256
        return chr(checksum // 16 + 0x30) + chr(checksum % 16 + 0x30)
