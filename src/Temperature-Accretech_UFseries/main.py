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
# * Module: Temperature
# * Instrument: Accretech UF series

from __future__ import annotations

from pathlib import Path
from typing import Any

from pysweepme import load_source
from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# direct import by path via pysweepme's load_source helper, shared with the driver WaferProber-Accretech_UFseries
ACCRETECH_UF_PATH = Path(__file__).resolve().parent / "libs" / "accretech_uf.py"
accretech_uf = load_source("accretech_uf_temperature", str(ACCRETECH_UF_PATH))


class Device(EmptyDevice):
    """Driver for the chuck temperature of Accretech UF series wafer probers."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.prober: Any = None
        self.temperature: float = 0.0

        self.shortname = "Accretech"
        self.variables = ["Temperature"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "timeout": 5,  # only for write&read messages, SRQ&STB commands have own timeout
            "GPIB_EOLwrite": "\r\n",
            "GPIB_EOLread": "\r\n",
        }

        self.port_str: str = "undefined_port"
        self.unique_identifier: str = ""

        self.verbosemode = True
        self.idle_temperature: str = ""  # temperature when unconfiguring, empty string means no action

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["None", "Temperature"],
            "TemperatureUnit": ["°C"],
            "IdleTemperature": "",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store port, temperature unit and idle temperature."""
        self.port_str = str(parameters.get("Port", "undefined_port"))
        self.units[0] = str(parameters.get("TemperatureUnit", "°C"))
        self.idle_temperature = str(parameters.get("IdleTemperature", ""))

    def connect(self) -> None:
        """Create the prober object that handles all communication and register this instance."""
        self.prober = accretech_uf.AccretechProber(self.port)
        self.prober.set_verbose(self.verbosemode)

        # This identifier must be equal with the identifier used by the WaferProber_Accretech_UFseries driver
        self.unique_identifier = "Driver_Accretech_UFseries_" + self.port_str
        if self.unique_identifier not in self.device_communication:
            self.device_communication[self.unique_identifier] = None

    def disconnect(self) -> None:
        """Disable the event mechanism, unless another instance did it already."""
        if self.unique_identifier in self.device_communication:
            self.prober.unregister_srq_event()  # this makes sure the event mechanism is disabled
            del self.device_communication[self.unique_identifier]
        self.prober = None

    def initialize(self) -> None:
        """Check the idle temperature and reset the alarm."""
        if self.idle_temperature:
            try:
                float(self.idle_temperature)
            except ValueError:
                msg = f"IdleTemperature '{self.idle_temperature}' must be a number or empty."
                raise ValueError(msg) from None

        self.prober.reset_alarm()

    def unconfigure(self) -> None:
        """Set the idle temperature, if given."""
        if self.idle_temperature:
            _, target_temperature = self.prober.request_chuck_temperature()
            if target_temperature != float(self.idle_temperature):
                self.prober.set_chuck_temperature(float(self.idle_temperature))
            else:
                debug("Idle temperature already set.")

    def apply(self) -> None:
        """Set the temperature, unless it is the target temperature already."""
        _, target_temperature = self.prober.request_chuck_temperature()
        if target_temperature != float(self.value):
            self.prober.set_chuck_temperature(float(self.value))
        else:
            debug("Target temperature already set.")

    def measure(self) -> None:
        """Read the chuck temperature."""
        # open question: chuck_temperature or hot_chuck_temperature?
        self.temperature, _target_temperature = self.prober.request_chuck_temperature()

    def call(self) -> list[float]:
        """Return the temperature."""
        return [self.temperature]

    # --- Commands ---

    @command(returns=("temperature",), reads="measurement")
    def measure_temperature(self) -> float:
        """Return the measured chuck temperature."""
        temperature, _target_temperature = self.prober.request_chuck_temperature()
        return temperature
