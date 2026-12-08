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
# * Instrument: Newport 1835-C

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Watts = Annotated[float, Unit("W")]


class Device(EmptyDevice):
    """Driver for the Newport 1835-C optical power meter."""

    def __init__(self) -> None:
        """Define the returned variable and the port."""
        super().__init__()

        self.port_manager = True
        self.port_types = ["COM", "GPIB"]
        self.port_properties = {
            "timeout": 1,
            "delay": 0.01,
            "baudrate": 9600,
            "bytesize": 8,
            "stopbits": 1,
            "parity": "N",
            "EOL": "\n",
        }

        self.port_identification = "NewportCorp,1835-C"

        self.shortname = "1835-C"

        self.variables = ["Intensity"]
        self.units = ["W"]
        self.plottype = [True]
        self.savetype = [True]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields; the driver has none besides the port."""
        return {}

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Nothing to store; the driver has no GUI fields besides the port."""

    def initialize(self) -> None:
        """Switch the echo off, log the instrument and detector information, and start continuous measuring."""
        self.disable_echo()

        debug(self.get_identification())
        debug(self.get_detector_model())
        debug(self.get_detector_serial_number())
        debug(self.get_attenuator_serial_number())
        debug(self.get_calibration_date())
        debug(self.get_measurement_unit())
        debug(self.get_wavelength())
        debug(self.get_attenuator())

        self.set_auto_range(True)
        self.set_dc_continuous_mode()
        self.start_acquisition()

    def measure(self) -> None:
        """Request a reading."""
        self.trigger_reading()

    def call(self) -> list[float]:
        """Return the intensity."""
        return [self.read_reading()]

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command
    def disable_echo(self) -> None:
        """Switch the echo of the COM interface off, so that COM and GPIB answer alike.

        Over COM with echo on, the instrument repeats each command before its answer; over GPIB it never echoes.
        """
        self.port.write("ECHO?")
        answer = self.port.read()

        if answer == "ECHO?":
            # the answer to the ECHO query, "> 1"
            self.port.read()
            self.port.write("ECHO 0")
            # the echo of ECHO 0, which still takes place
            self.port.read()
            # ask again: the first command after echo off is still answered with a leading ">"
            self.port.write("ECHO?")
            self.port.read()

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument."""
        self.port.write("*IDN?")
        return self.port.read()

    @command(returns=("detector_model",), reads="state")
    def get_detector_model(self) -> str:
        """Return the model of the connected detector."""
        self.port.write("DETMODEL?")
        return self.port.read()

    @command(returns=("detector_serial_number",), reads="state")
    def get_detector_serial_number(self) -> str:
        """Return the serial number of the connected detector."""
        # The extra line feed is sent as in earlier versions
        self.port.write("DETSN?\n")
        return self.port.read()

    @command(returns=("attenuator_serial_number",), reads="state")
    def get_attenuator_serial_number(self) -> str:
        """Return the serial number of the attenuator of the detector."""
        self.port.write("ATTNSN?\n")
        return self.port.read()

    @command(returns=("calibration_date",), reads="state")
    def get_calibration_date(self) -> str:
        """Return the calibration date of the detector."""
        self.port.write("CALDATE?\n")
        return self.port.read()

    @command(returns=("measurement_unit",), reads="state")
    def get_measurement_unit(self) -> str:
        """Return the measurement unit as the instrument reports it; the name avoids EmptyDevice.get_units."""
        self.port.write("UNITS?\n")
        return self.port.read()

    @command(returns=("wavelength",), reads="state")
    def get_wavelength(self) -> str:
        """Return the calibration wavelength as the instrument reports it."""
        self.port.write("LAMBDA?\n")
        return self.port.read()

    @command(returns=("attenuator",), reads="state")
    def get_attenuator(self) -> str:
        """Return whether the attenuator is in use, as the instrument reports it."""
        self.port.write("ATTN?")
        return self.port.read()

    @command
    def set_auto_range(self, auto_range: bool) -> None:
        """Switch the automatic range on or off."""
        self.port.write(f"AUTO{int(auto_range)}")

    @command
    def set_dc_continuous_mode(self) -> None:
        """Select the DC continuous measurement mode."""
        self.port.write("DCCONT")

    @command
    def start_acquisition(self) -> None:
        """Start measuring."""
        self.port.write("RUN")

    @command
    def trigger_reading(self) -> None:
        """Request the present reading; read_reading reads the answer."""
        self.port.write("R?")

    @command(returns=("intensity",), reads="last")
    def read_reading(self) -> Watts:
        """Return the reading requested by trigger_reading, in W."""
        return float(self.port.read())
