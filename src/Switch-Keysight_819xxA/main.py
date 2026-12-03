# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Keysight 819xxA

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme import debug
from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# GUI power unit -> power unit of the programming commands; there are only DBM and W, so mW sets W as well
POWER_UNITS = {
    "dBm": "DBM",  # default
    "W": "W",
    "mW": "W",
}

# GUI wavelength unit -> unit of the programming commands
WAVELENGTH_UNITS = {
    "nm": "NM",
    "µm": "UM",
    "mm": "MM",
    "m": "M",
    "pm": "PM",
}

# GUI wavelength unit -> conversion factor to m
WAVELENGTH_CONVERSION = {
    "nm": 1e-9,
    "µm": 1e-6,
    "mm": 1e-3,
    "m": 1e0,
    "pm": 1e-12,
}

# the slot of the laser module in the mainframe, starting from 1
Slot = Annotated[int, Selector()]
PowerUnit = Literal["DBM", "W"]
WavelengthUnit = Literal["NM", "UM", "MM", "M", "PM"]
Meters = Annotated[float, Unit("m")]


class Device(EmptyDevice):
    """Driver for the Keysight 819xxA compact tunable laser sources of the 816xB mainframes."""

    def __init__(self) -> None:
        """Define the port and the default parameters."""
        super().__init__()

        self.shortname = "Keysight 819xxA"

        # defaults of the GUI defaults; apply_gui_parameters sets the units after the selection of the user
        self.variables = ["Wavelength", "Power"]
        self.units = ["nm", "dBm"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP"]
        self.port_properties = {
            "timeout": 5,
        }

        self.power_units = POWER_UNITS
        self.wavelength_units = WAVELENGTH_UNITS
        self.wavelength_conversion = WAVELENGTH_CONVERSION

        self.gui_parameters: dict[str, Any] = {}
        self.sweepmode: str = "Wavelength"
        self.source_slot: int = 1
        self.wavelength_unit: str = "nm"
        self.power_unit: str = "dBm"
        self.wavelength_value: float = 1550.0
        self.power_value: float = 0.0
        self.wl_min: float = float("nan")
        self.wl_max: float = float("nan")
        self.power_min: float = float("nan")
        self.power_max: float = float("nan")
        self.wl_meas: float = float("nan")
        self.power_meas: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["Wavelength", "Power", "None"],
            "Slot": "1",
            "Wavelength unit": list(WAVELENGTH_UNITS),
            "Wavelength": "1550",  # default unit nm
            "Power unit": list(POWER_UNITS),
            "Power": "0.0",  # 0.0 dBm (default unit) = 1 mW
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the units; configure() converts and validates them."""
        self.gui_parameters = parameters
        self.sweepmode = parameters.get("SweepMode", "Wavelength")
        self.wavelength_unit = parameters.get("Wavelength unit", "nm")
        self.power_unit = parameters.get("Power unit", "dBm")

        self.variables = ["Wavelength", "Power"]
        self.units = [self.wavelength_unit, self.power_unit]
        self.plottype = [True, True]
        self.savetype = [True, True]

    def initialize(self) -> None:
        """Reset the instrument and clear its status."""
        self.source_slot = int(self.gui_parameters.get("Slot", 1))

        # reset and clear status would only be needed once for the main frame
        self.reset()
        self.clear_status()

    def configure(self) -> None:
        """Set the power unit, read the ranges and set power and wavelength if they are not swept."""
        self.source_slot = int(self.gui_parameters.get("Slot", 1))
        if self.power_unit not in POWER_UNITS:
            msg = f"Power unit '{self.power_unit}' is not supported. Use one of {list(POWER_UNITS)}."
            raise ValueError(msg)
        if self.wavelength_unit not in WAVELENGTH_UNITS:
            msg = f"Wavelength unit '{self.wavelength_unit}' is not supported. Use one of {list(WAVELENGTH_UNITS)}."
            raise ValueError(msg)

        self.set_power_unit(self.source_slot, POWER_UNITS[self.power_unit])
        self.get_power_unit(self.source_slot)

        self.wl_min = self.get_wavelength_min(self.source_slot)
        self.wl_max = self.get_wavelength_max(self.source_slot)

        self.power_min = self.get_power_min(self.source_slot)
        self.power_max = self.get_power_max(self.source_slot)

        self.wavelength_value = float(self.gui_parameters.get("Wavelength", 1550))
        self.power_value = float(self.gui_parameters.get("Power", 0.0))

        if not self.sweepmode.startswith("Power"):
            self.apply_power(self.power_value)

        if not self.sweepmode.startswith("Wavelength"):
            self.set_wavelength(self.source_slot, self.wavelength_value, WAVELENGTH_UNITS[self.wavelength_unit])

        self.debug_error_message()

    def unconfigure(self) -> None:
        """Write a remaining error of the instrument to the debug log."""
        self.debug_error_message()

    def poweron(self) -> None:
        """Switch the laser on."""
        self.switch_laser(self.source_slot, True)

    def poweroff(self) -> None:
        """Switch the laser off."""
        self.switch_laser(self.source_slot, False)

    def apply(self) -> None:
        """Set the sweep value as wavelength or power."""
        if self.sweepmode.startswith("Wavelength"):
            self.set_wavelength(self.source_slot, float(self.value), WAVELENGTH_UNITS[self.wavelength_unit])

        elif self.sweepmode.startswith("Power"):
            self.apply_power(float(self.value))

        self.debug_error_message()

    def reach(self) -> None:
        """Make sure the wavelength is set before we continue."""
        self.wait_for_operation_complete()

    def measure(self) -> None:
        """Read the wavelength in the wavelength unit and the power in the power unit."""
        self.wl_meas = self.get_wavelength(self.source_slot) / WAVELENGTH_CONVERSION[self.wavelength_unit]
        self.power_meas = self.get_power(self.source_slot)

        # In case of "mW", the power is measured in W and we have to convert it here
        if self.power_unit == "mW":
            self.power_meas = self.power_meas * 1000.0  # changing from W to mW

    def call(self) -> list[float]:
        """Return wavelength and power."""
        return [self.wl_meas, self.power_meas]

    # --- Helper functions ---

    def apply_power(self, power: float) -> None:
        """Set a power given in the power unit; raise if it is outside the range of the instrument."""
        if self.power_unit == "mW":
            power = power / 1000.0  # conversion from mW to W

        if not self.power_min <= power <= self.power_max:
            msg = (
                f"Keysight 819xxA: power {power:1.3f} is outside the range of the instrument "
                f"[{self.power_min:1.3f}, {self.power_max:1.3f}] in {POWER_UNITS[self.power_unit]}."
            )
            raise ValueError(msg)

        self.set_power(self.source_slot, power)

    def debug_error_message(self) -> None:
        """Write the next error of the instrument to the debug log, if there is one."""
        error_message = self.get_error_message()
        if "No error" not in error_message:
            debug(error_message)

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST)."""
        self.port.write("*RST")

    @command
    def clear_status(self) -> None:
        """Clear the status registers and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command(returns=("error",), reads="state")
    def get_error_message(self) -> str:
        """Return the next entry of the error queue."""
        return self.port.query("SYST:ERR?")

    @command(kind="run")
    def wait_for_operation_complete(self) -> None:
        """Wait until all pending operations are complete (*OPC?)."""
        self.port.query("*OPC?")

    @command(returns=("wavelength_min",), reads="state")
    def get_wavelength_min(self, slot: Slot) -> Meters:
        """Return the smallest wavelength of the laser in m."""
        return float(self.port.query(f"SOUR{int(slot)}:CHAN1:WAV? MIN"))

    @command(returns=("wavelength_max",), reads="state")
    def get_wavelength_max(self, slot: Slot) -> Meters:
        """Return the largest wavelength of the laser in m."""
        return float(self.port.query(f"SOUR{int(slot)}:CHAN1:WAV? MAX"))

    @command(returns=("wavelength",), reads="setpoint")
    def get_wavelength(self, slot: Slot) -> Meters:
        """Return the wavelength in m."""
        return float(self.port.query(f"SOUR{int(slot)}:CHAN1:WAV?"))

    @command
    def set_wavelength(self, slot: Slot, wavelength: float, wavelength_unit: WavelengthUnit) -> None:
        """Set the wavelength in the given unit."""
        self.port.write(f"SOUR{int(slot)}:CHAN1:WAV {float(wavelength):1.3f}{str(wavelength_unit).upper()}")

    @command(returns=("power_unit",), reads="setpoint")
    def get_power_unit(self, slot: Slot) -> str:
        """Return the power unit, as the instrument answers it."""
        return self.port.query(f"SOUR{int(slot)}:CHAN1:POW:UNIT?")

    @command
    def set_power_unit(self, slot: Slot, power_unit: PowerUnit) -> None:
        """Set the power unit, DBM or W."""
        self.port.write(f"SOUR{int(slot)}:CHAN1:POW:UNIT {str(power_unit).upper()}")

    @command(returns=("power",))
    def get_power(self, slot: Slot) -> float:
        """Return the output power in the power unit."""
        return float(self.port.query(f"SOUR{int(slot)}:CHAN1:POW?"))

    @command
    def set_power(self, slot: Slot, power: float) -> None:
        """Set the output power in the power unit."""
        self.port.write(f"SOUR{int(slot)}:CHAN1:POW {float(power):1.3f}")

    @command(returns=("power_default",), reads="state")
    def get_power_default(self, slot: Slot) -> float:
        """Return the default output power in the power unit."""
        return float(self.port.query(f"SOUR{int(slot)}:CHAN1:POW? DEF"))

    @command(returns=("power_min",), reads="state")
    def get_power_min(self, slot: Slot) -> float:
        """Return the smallest output power in the power unit."""
        return float(self.port.query(f"SOUR{int(slot)}:CHAN1:POW? MIN"))

    @command(returns=("power_max",), reads="state")
    def get_power_max(self, slot: Slot) -> float:
        """Return the largest output power in the power unit."""
        return float(self.port.query(f"SOUR{int(slot)}:CHAN1:POW? MAX"))

    @command
    def switch_laser(self, slot: Slot, laser: bool) -> None:
        """Switch the laser on or off."""
        self.port.write(f"SOUR{int(slot)}:CHAN1:POW:STATE {int(laser)}")
