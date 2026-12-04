# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2023-2026 SweepMe! GmbH (sweep-me.net)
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
#
# Contribution: We like to thank TU Dresden/Jakob Wolanski for providing the initial version of this driver.


# SweepMe! driver
# * Module: Switch
# * Instrument: Bentham 610

"""SweepMe! driver for the Bentham 610 lamp power supply."""

from __future__ import annotations

from typing import Annotated, Any

# vendored in libraries/libs_314_64
import bendev
import hid
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Amperes = Annotated[float, Unit("A")]
Volts = Annotated[float, Unit("V")]
Watts = Annotated[float, Unit("W")]
Hours = Annotated[float, Unit("h")]

# USB HID identification of the PSU 610
MANUFACTURER = "Bentham Instruments"
VENDOR_ID = 1240
PRODUCT = "PSU_610"

MAX_CURRENT = 10.4
"""Highest output current of the PSU 610 in A."""

# SweepMode -> whether the sweep value sets the current
SWEEP_MODES: dict[str, bool] = {"None": False, "Output current in A": True}

# Fixed output currents offered in the GUI, in A
OUTPUT_CURRENTS: dict[str, float] = {"4": 4.0, "5.4": 5.4, "6.3": 6.3, "8.5": 8.5, "10.4": 10.4}


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the Bentham 610 lamp power supply (PSU 610), connected over USB HID."""

    def __init__(self) -> None:
        """Define the returned variables."""
        super().__init__()

        self.shortname = "Bentham 610"  # short name will be shown in the sequencer
        self.variables = ["Current", "Voltage", "Power", "Burn time"]
        self.units = ["A", "V", "W", "h"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        # GUI parameters
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.sweep_mode: str = "None"
        self.sweep_current: bool = False
        self.output_current: float = 0.0
        self.reset_burn_time_at_start: bool = False
        self.turn_lamp_off_after_run: bool = False

        # Results
        self.latest_current: float = float("nan")
        self.latest_voltage: float = float("nan")
        self.latest_power: float = float("nan")
        self.latest_burn_time: float = float("nan")

    # check_driver: ignore DC004 - a hook of the Switch module
    def find_ports(self) -> list[str]:
        """Return the serial numbers of the connected Bentham PSU 610."""
        ports = []

        for device_dict in hid.enumerate():
            is_bentham = device_dict["manufacturer_string"] == MANUFACTURER or device_dict["vendor_id"] == VENDOR_ID
            if is_bentham and device_dict["product_string"] == PRODUCT:
                ports.append(device_dict["serial_number"])
        return ports

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": list(SWEEP_MODES),
            "Output current in A": list(OUTPUT_CURRENTS),
            "Turn lamp off after run": False,
            "Reset burn time": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and checks them."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.sweep_mode = parameters.get("SweepMode", "None")

    # --- Semantic standard functions called by SweepMe! during a measurement ---

    def connect(self) -> None:
        """Open the PSU 610 with the serial number selected as port."""
        self.port = bendev.Device(serial_number=self.port_string)

    def configure(self) -> None:
        """Check the GUI values and set the output current before the output is switched on."""
        parameters = self.gui_parameters
        self.sweep_current = lookup(SWEEP_MODES, "SweepMode", self.sweep_mode)
        self.output_current = lookup(OUTPUT_CURRENTS, "Output current in A", parameters.get("Output current in A", "4"))
        self.turn_lamp_off_after_run = bool(parameters.get("Turn lamp off after run", False))
        self.reset_burn_time_at_start = bool(parameters.get("Reset burn time", False))

        if self.reset_burn_time_at_start:
            msg = "Resetting the burn time at the start of a run is not supported yet. Uncheck 'Reset burn time'."
            raise ValueError(msg)

        # Without a sweep, the fixed current is set here; with a sweep, the current starts at zero.
        if self.sweep_current:
            self.set_current(0.0)
        else:
            self.set_current(self.output_current)

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the output off if the lamp should be turned off after the run."""
        if self.turn_lamp_off_after_run:
            self.set_output(False)

    def apply(self) -> None:
        """Set the sweep value as output current."""
        try:
            current = float(self.value)
        except (ValueError, TypeError) as e:
            msg = f"Output current must be a number in A, not '{self.value}'."
            raise ValueError(msg) from e
        self.set_current(current)

    def measure(self) -> None:
        """Read voltage, current, power and burn time."""
        self.latest_voltage = self.get_voltage()
        self.latest_current = self.get_current()
        self.latest_power = self.get_power()
        self.latest_burn_time = self.get_burn_time()

    def call(self) -> list[float]:
        """Return current, voltage, power and burn time."""
        return [self.latest_current, self.latest_voltage, self.latest_power, self.latest_burn_time]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the PSU 610."""
        return self.port.query("*IDN?")

    @command
    def set_current(self, current: Annotated[Amperes, Range(0.0, MAX_CURRENT)]) -> None:
        """Set the output current."""
        self.port.write(f"SOUR:CURR {current}")

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output, and with it the lamp, on or off."""
        self.port.write(":OUTP ON" if output else ":OUTP OFF")

    @command(returns=("voltage",))
    def get_voltage(self) -> Volts:
        """Return the output voltage."""
        return float(self.port.query("VOLT?"))

    @command(returns=("current",))
    def get_current(self) -> Amperes:
        """Return the output current."""
        return float(self.port.query("CURR?"))

    @command(returns=("power",))
    def get_power(self) -> Watts:
        """Return the output power."""
        return float(self.port.query("POWER?"))

    @command(returns=("burn_time",), reads="state")
    def get_burn_time(self) -> Hours:
        """Return the burn time of the lamp."""
        return float(self.port.query("FETC:BURN?"))

    @command
    def reset_burn_time(self) -> None:
        """Reset the burn time of the lamp to zero."""
        self.port.write(":RESE:BUR")
