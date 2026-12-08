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
# * Module: Logger
# * Instrument: Keysight N774x

from __future__ import annotations

from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# GUI power unit -> power unit set at the instrument; mW is calculated by the driver from W
POWER_UNITS = {
    "dBm": "dBm",  # default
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

AUTO_GAIN = ["As is", "On", "Off"]  # only newer models have this feature

# the channel (power meter head) of the instrument, e.g. 1 to 4
Channel = Annotated[int, Selector()]
PowerUnit = Literal["dBm", "W"]
PowerReferenceUnit = Literal["Watt", "DBM"]
WavelengthUnit = Literal["NM", "UM", "MM", "M", "PM"]
Seconds = Annotated[float, Unit("s")]
Meters = Annotated[float, Unit("m")]


class Device(EmptyDevice):
    """Driver for the Keysight N774x multiport optical power meters, one module per channel."""

    def __init__(self) -> None:
        """Define the port and the default parameters."""
        super().__init__()

        self.shortname = "N774x"

        # defaults of the GUI defaults; apply_gui_parameters sets the units after the selection of the user
        self.variables = ["Power", "Operating wavelength"]
        self.units = ["dBm", "nm"]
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
        self.channel: int = 1
        self.power_unit: str = "dBm"
        self.wavelength_unit: str = "nm"
        self.wavelength_value: float = 1500.0
        self.range_value: str = "Auto"
        self.averaging_time_s: float = 0.02
        self.autogain_value: str = "As is"
        self.power_value: float = float("nan")

        self._wavelength_calibration = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Channel": [str(i) for i in range(1, 5)],
            "Power unit": list(POWER_UNITS),
            "Wavelength unit": list(WAVELENGTH_UNITS),
            "Operating wavelength": "1500",
            "Range": ["Auto"],
            "Averaging time in s": "0.02",
            "Auto gain": AUTO_GAIN,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the variables and units; configure() converts and validates them."""
        self.gui_parameters = parameters
        self.power_unit = parameters.get("Power unit", "dBm")
        self.wavelength_unit = parameters.get("Wavelength unit", "nm")
        self.range_value = parameters.get("Range", "Auto")
        self.autogain_value = parameters.get("Auto gain", "As is")

        self.variables = ["Power", "Operating wavelength"]
        self.units = [self.power_unit, self.wavelength_unit]
        self.plottype = [True, True]
        self.savetype = [True, True]

    def initialize(self) -> None:
        """Ask for the identification and reset the instrument."""
        self.get_identification()
        self.reset()

    def configure(self) -> None:
        """Validate the GUI parameters and set the reference, unit, wavelength, range, averaging and trigger."""
        self.channel = int(self.gui_parameters.get("Channel", 1))
        if self.power_unit not in POWER_UNITS:
            msg = f"Power unit '{self.power_unit}' is not supported. Use one of {list(POWER_UNITS)}."
            raise ValueError(msg)
        if self.wavelength_unit not in WAVELENGTH_UNITS:
            msg = f"Wavelength unit '{self.wavelength_unit}' is not supported. Use one of {list(WAVELENGTH_UNITS)}."
            raise ValueError(msg)
        if self.autogain_value not in AUTO_GAIN:
            msg = f"Auto gain '{self.autogain_value}' is not supported. Use one of {AUTO_GAIN}."
            raise ValueError(msg)
        self.wavelength_value = float(self.gui_parameters.get("Operating wavelength", 1500))
        self.averaging_time_s = float(self.gui_parameters.get("Averaging time in s", 0.02))

        self.set_power_reference_state(self.channel, False)  # absolute power reference state

        # all results are returned without any offset or reference relation
        self.set_power_reference(self.channel, 0.0, "Watt")

        self.set_power_unit(self.channel, POWER_UNITS[self.power_unit])

        # Operating wavelength
        self.set_wavelength_calibration(self.channel, self.wavelength_value, WAVELENGTH_UNITS[self.wavelength_unit])

        # Range
        if self.range_value == "Auto":
            self.set_autorange(self.channel, True)
        else:
            self.set_autorange(self.channel, False)
            self.set_range(self.channel, float(self.range_value))

        # Averaging time
        self.set_averaging_time(self.channel, self.averaging_time_s)

        # Auto gain
        if self.autogain_value == "On":
            self.set_autogain(self.channel, True)
        elif self.autogain_value == "Off":
            self.set_autogain(self.channel, False)

        # Trigger
        self.set_trigger_continuous(self.channel, False)

    def unconfigure(self) -> None:
        """Switch the continuous trigger on again."""
        self.set_trigger_continuous(self.channel, True)

    def reconfigure(self, parameters: dict[str, Any], keys: list[str]) -> None:
        """Set a new operating wavelength handed over by the parameter syntax; reconfigure for other changes."""
        if "Operating wavelength" in keys:
            value = float(parameters["Operating wavelength"])
            self.set_wavelength_calibration(self.channel, value, WAVELENGTH_UNITS[self.wavelength_unit])
        else:
            self.apply_gui_parameters(parameters)
            self.configure()

    def measure(self) -> None:
        """Read the power."""
        # this value is in Watt independent from the set power unit, unclear why
        self.power_value = self.read_power(self.channel)

        if self.power_unit == "mW":
            self.power_value = self.power_value * 1000.0

    def call(self) -> list[float]:
        """Return the power and the operating wavelength."""
        return [self.power_value, self._wavelength_calibration]

    # --- Convenience functions ---

    @staticmethod
    def convert_W_to_dBm(power: float) -> float:  # noqa: N802 - the name is kept for scripts
        """Convert a power in W to dBm."""
        return float(10 * np.log10(power * 1e3))

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command(returns=("options",), reads="state")
    def get_options(self) -> str:
        """Return the installed options (*OPT?)."""
        return self.port.query("*OPT?")

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST)."""
        self.port.write("*RST")

    @command(returns=("error",), reads="state")
    def get_error_message(self) -> str:
        """Return the next entry of the error queue."""
        return self.port.query("SYST:ERR?")

    @command(returns=("power",))
    def read_power(self, channel: Channel) -> float:
        """Measure and return the power; so far, it is always returned in W in the absolute reference state."""
        return float(self.port.query(f":READ{int(channel)}:POW?"))

    @command(returns=("power",), reads="last")
    def fetch_power(self, channel: Channel) -> float:
        """Return the last measured power."""
        return float(self.port.query(f":FETCH{int(channel)}:POW?"))

    @command(returns=("power_unit",), reads="setpoint")
    def get_power_unit(self, channel: Channel) -> PowerUnit:
        """Return the power unit, 'dBm' or 'W'."""
        answer = self.port.query(f":SENS{int(channel)}:POW:UNIT?")
        if answer == "+0":
            return "dBm"
        if answer == "+1":
            return "W"
        msg = f"Response ('{answer}') to 'get_power_unit' cannot be processed."
        raise ValueError(msg)

    @command
    def set_power_unit(self, channel: Channel, power_unit: PowerUnit) -> None:
        """Set the power unit to dBm or W."""
        unit = "DBM" if power_unit.upper() == "DBM" else "WATT"
        self.port.write(f":SENS{int(channel)}:POW:UNIT {unit}")

    @command(returns=("relative_reference",), reads="setpoint")
    def get_power_reference_state(self, channel: Channel) -> bool:
        """Return True if the power is measured relative to the reference, False if absolute."""
        return bool(int(self.port.query(f":SENS{int(channel)}:POW:REF:STAT?")))

    @command
    def set_power_reference_state(self, channel: Channel, relative_reference: bool) -> None:
        """Measure the power relative to the reference (True) or absolute (False)."""
        self.port.write(f":SENS{int(channel)}:POW:REF:STAT {int(relative_reference)}")

    @command(returns=("power_reference",), reads="setpoint")
    def get_power_reference(self, channel: Channel) -> float:
        """Return the power reference."""
        return float(self.port.query(f":SENS{int(channel)}:POW:REF? TOREF"))

    @command
    def set_power_reference(self, channel: Channel, power_reference: float, unit: PowerReferenceUnit) -> None:
        """Set the power reference in the given unit."""
        self.port.write(f":SENS{int(channel)}:POW:REF TOREF,{float(power_reference):1.3f}{unit}")

    @command(returns=("wavelength",), reads="setpoint")
    def get_wavelength_calibration(self, channel: Channel) -> Meters:
        """Return the wavelength the power meter is calibrated for, in m."""
        return float(self.port.query(f":SENS{int(channel)}:POW:WAV?"))

    @command
    def set_wavelength_calibration(self, channel: Channel, wavelength: float, wavelength_unit: WavelengthUnit) -> None:
        """Set the wavelength the power meter is calibrated for, in the given unit."""
        self._wavelength_calibration = float(wavelength)
        self.port.write(
            f":SENS{int(channel)}:POW:WAV {self._wavelength_calibration:1.3f}{str(wavelength_unit).upper()}",
        )

    @command(returns=("autorange",), reads="setpoint")
    def get_autorange(self, channel: Channel) -> bool:
        """Return whether the automatic power range is on."""
        return bool(int(self.port.query(f":SENS{int(channel)}:POW:RANG:AUTO?")))

    @command
    def set_autorange(self, channel: Channel, autorange: bool) -> None:
        """Switch the automatic power range on or off."""
        self.port.write(f":SENS{int(channel)}:POW:RANG:AUTO {int(autorange)}")

    @command(returns=("power_range",), reads="setpoint")
    def get_range(self, channel: Channel) -> float:
        """Return the power range."""
        return float(self.port.query(f":SENS{int(channel)}:POW:RANG?"))

    @command
    def set_range(self, channel: Channel, power_range: float) -> None:
        """Set the power range; switch the automatic power range off first."""
        self.port.write(f":SENS{int(channel)}:POW:RANG {float(power_range):1.3e}")

    @command(returns=("averaging_time",), reads="setpoint")
    def get_averaging_time(self, channel: Channel) -> Seconds:
        """Return the averaging time."""
        return float(self.port.query(f":SENS{int(channel)}:POW:ATIME?"))

    @command
    def set_averaging_time(self, channel: Channel, averaging_time: Seconds) -> None:
        """Set the averaging time."""
        self.port.write(f":SENS{int(channel)}:POW:ATIME {float(averaging_time):1.3f}")

    @command(returns=("trigger_continuous",), reads="setpoint")
    def get_trigger_continuous(self, channel: Channel) -> bool:
        """Return whether the measurements are triggered continuously."""
        answer = self.port.query(f":INIT{int(channel)}:CONT?")
        return answer.strip().upper() in ("ON", "1", "+1")

    @command
    def set_trigger_continuous(self, channel: Channel, trigger_continuous: bool) -> None:
        """Switch the continuous triggering of measurements on or off."""
        if trigger_continuous:
            self.port.write(f":INIT{int(channel)}:CONT ON")
        else:
            self.port.write(f":INIT{int(channel)}:CONT OFF")

    @command
    def trigger_immediate(self, channel: Channel) -> None:
        """Trigger one measurement."""
        self.port.write(f":INIT{int(channel)}:IMM")

    @command(returns=("autogain",), reads="setpoint")
    def get_autogain(self, channel: Channel) -> bool:
        """Return whether the automatic gain is on; only newer models have this feature."""
        answer = self.port.query(f":SENS{int(channel)}:POW:GAIN:AUTO?")
        if "0" in answer:
            return False
        if "1" in answer:
            return True
        msg = f"Response ('{answer}') to 'get_autogain' cannot be processed."
        raise ValueError(msg)

    @command
    def set_autogain(self, channel: Channel, autogain: bool) -> None:
        """Switch the automatic gain on or off; only newer models have this feature."""
        if autogain:
            self.port.write(f":SENS{int(channel)}:POW:GAIN:AUTO 1")
        else:
            self.port.write(f":SENS{int(channel)}:POW:GAIN:AUTO 0")
