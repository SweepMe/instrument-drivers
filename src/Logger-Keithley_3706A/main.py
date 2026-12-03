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

# Contribution: We like to thank GRIP Molecular Technologies, Inc/John Myers-Bangsund, Ph.D. for providing the
# initial version of this driver.

# SweepMe! driver
# * Module: Logger
# * Instrument: Keithley 3706A

from __future__ import annotations

import time
from typing import Any, Literal

import numpy as np
from pysweepme import debug
from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

# GUI mode -> TSP function constant. The modes are displayed to the user in the field 'Mode'.
MODES = {
    "Voltage DC": "dmm.DC_VOLTS",
    "Voltage AC": "dmm.AC_VOLTS",
    "Current DC": "dmm.DC_CURRENT",
    "Current AC": "dmm.AC_CURRENT",
    "Common side ohms": "dmm.COMMON_SIDE_OHMS",
    "Four wire ohms": "dmm.FOUR_WIRE_OHMS",
    "Two wire ohms": "dmm.TWO_WIRE_OHMS",
    "Frequency": "dmm.FREQUENCY",
    "Period": "dmm.PERIOD",
    "Temperature": "dmm.TEMPERATURE",
    "Continuity": "dmm.CONTINUITY",
    "No function": "dmm.NO_FUNCTION",
}

# GUI mode -> variable name
MODE_VARIABLES = {
    "Voltage DC": "Voltage",
    "Voltage AC": "Voltage",
    "Current DC": "Current",
    "Current AC": "Current",
    "Common side ohms": "Resistance (common side)",
    "Four wire ohms": "Resistance (four wire)",
    "Two wire ohms": "Resistance (two wire)",
    "Frequency": "Frequency",
    "Period": "Period",
    "Temperature": "Temperature",
    "Continuity": "Continuity",
    "No function": "None",
}

# GUI mode -> unit
MODE_UNITS = {
    "Voltage DC": "V",
    "Voltage AC": "V",
    "Current DC": "A",
    "Current AC": "A",
    "Common side ohms": "Ohm",
    "Four wire ohms": "Ohm",
    "Two wire ohms": "Ohm",
    "Frequency": "Hz",
    "Period": "s",
    "Temperature": "K",
    "Continuity": "",
    "No function": "",
}

# GUI label -> NPLC
NPLC_TYPES = {
    "Fast (0.1)": 0.1,
    "Medium (1.0)": 1.0,
    "Slow (10.0)": 10.0,
}

RANGES = ["Auto", "1e-3", "1", "10", "100", "1e3", "10e4", "1e5", "1e6"]

# the name under which the DMM configuration is saved for the scan
SCAN_CONFIGURATION = "test"

Function = Literal[
    "dmm.DC_VOLTS",
    "dmm.AC_VOLTS",
    "dmm.DC_CURRENT",
    "dmm.AC_CURRENT",
    "dmm.COMMON_SIDE_OHMS",
    "dmm.FOUR_WIRE_OHMS",
    "dmm.TWO_WIRE_OHMS",
    "dmm.FREQUENCY",
    "dmm.PERIOD",
    "dmm.TEMPERATURE",
    "dmm.CONTINUITY",
    "dmm.NO_FUNCTION",
]

TemperatureUnit = Literal["Celsius", "Kelvin", "Fahrenheit"]


class Device(EmptyDevice):
    """Driver for the multimeter of the Keithley 3706A system switch, with optional scanning of a channel list."""

    def __init__(self) -> None:
        """Define the port and the default parameters."""
        super().__init__()

        self.shortname = "Keithley3706A"

        self.port_manager = True
        self.port_types = ["USB", "GPIB"]

        self.port_properties = {
            "timeout": 20,
            "EOL": "\n",
            "baudrate": 9600,  # factory default
        }

        # defaults of the mode Voltage DC; apply_gui_parameters sets them after the selection of the user
        self.variables = ["Voltage"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        self.gui_parameters: dict[str, Any] = {}
        self.mode: str = "Voltage DC"
        self.scanning: bool = False
        self.measure_function: str = "dmm.DC_VOLTS"
        self.measure_count: int = 1
        self.channel_list: list[str] = [""]
        self.channel_names: list[str] = [""]
        self.range: str = "Auto"
        self.nplc: float = 0.1
        self.autodelay: bool = True
        self.linesync: bool = True
        self.buffer_size: int = 1

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Mode": list(MODES),
            "Average": 1,
            "NPLC": list(NPLC_TYPES),
            "Range": RANGES,
            "Autodelay": True,
            "Line sync": True,
            "Scanning": False,  # Scanning is no faster than separately switching
            "Channel list": "",
            "Channel names": "",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and validates them."""
        self.gui_parameters = parameters
        self.mode = parameters.get("Mode", "Voltage DC")
        self.scanning = parameters.get("Scanning", False)
        self.channel_list = str(parameters.get("Channel list", "")).split(";")
        self.channel_names = str(parameters.get("Channel names", "")).split(";")
        self.range = parameters.get("Range", "Auto")

        # here, the variables and units are defined, based on the selection of the user
        # we have as many variables as channels are selected
        variable = MODE_VARIABLES.get(self.mode, self.mode)
        if self.scanning:
            self.variables = []
            for i, channel in enumerate(self.channel_list):
                # a channel without a name is named by its channel number
                name = self.channel_names[i] if i < len(self.channel_names) else channel
                self.variables.append(variable + " " + str(name))
        else:
            self.variables = [variable]

        self.units = [MODE_UNITS.get(self.mode, "")] * len(self.variables)
        self.plottype = [True] * len(self.variables)  # True to plot data
        self.savetype = [True] * len(self.variables)  # True to save data

    def configure(self) -> None:
        """Validate the GUI parameters, configure the DMM, the scan and the reading buffer."""
        if self.mode not in MODES:
            msg = f"Mode '{self.mode}' is not supported. Use one of {list(MODES)}."
            raise ValueError(msg)
        nplc_label = self.gui_parameters.get("NPLC", "Fast (0.1)")
        if nplc_label not in NPLC_TYPES:
            msg = f"NPLC '{nplc_label}' is not supported. Use one of {list(NPLC_TYPES)}."
            raise ValueError(msg)
        self.measure_function = MODES[self.mode]
        self.nplc = NPLC_TYPES[nplc_label]
        self.measure_count = int(self.gui_parameters.get("Average", 1))
        if self.measure_count < 1:
            msg = f"Average must be at least 1, not {self.measure_count}."
            raise ValueError(msg)
        self.autodelay = bool(self.gui_parameters.get("Autodelay", True))
        self.linesync = bool(self.gui_parameters.get("Line sync", True))

        # Configure DMM measurement parameters
        self.set_function(self.measure_function)
        if self.mode == "Temperature":
            # the variable is returned in K, so the instrument must measure in K
            self.set_temperature_unit("Kelvin")
        self.autozero_once()
        self.set_autodelay(self.autodelay)
        self.set_autorange(self.range == "Auto")
        self.set_linesync(self.linesync)
        self.set_nplc(self.nplc)
        self.set_measure_count(self.measure_count)
        if self.range != "Auto":
            try:
                self.set_range(float(self.range))
            except ValueError:
                msg = f"Range '{self.range}' is not valid. Use 'Auto' or a number."
                raise ValueError(msg) from None

        # Set up channel scanning, if this option is selected
        if self.scanning:
            self.save_configuration(SCAN_CONFIGURATION)
            self.create_scan()
            self.set_scan_measure_count(self.measure_count)
            for channel in self.channel_list:
                self.add_scan_image_step(str(channel), SCAN_CONFIGURATION)

        # Configure buffer
        if self.scanning:
            self.buffer_size = len(self.channel_list) * self.measure_count
        else:
            self.buffer_size = self.measure_count
        self.make_buffer(self.buffer_size)
        self.set_buffer_timestamps(True)

    def measure(self) -> None:
        """Start the scan in the background, or a measurement into the buffer."""
        if self.scanning:
            self.start_scan_background()
        else:
            self.measure_to_buffer()

    def call(self) -> list[float]:
        """Wait for the scan to finish and return the mean of the readings per channel."""
        # If scanning, check the scan state until complete (returns state='6')
        if self.scanning:
            estimated_measure_time = float(self.nplc) / 60 * float(self.measure_count) * len(self.channel_list)
            sleep_time = 0.005
            for _ in range(int((estimated_measure_time * 2 + 1) / sleep_time)):
                if self.get_scan_state() == "6":
                    break
                time.sleep(sleep_time)

        # Read buffer
        readings_list = np.array(self.fetch_buffer_readings())

        # Make sure the length of the reading_list is right
        # If the buffer was read before the scan finished, it could be too small
        if len(readings_list) < (int(self.measure_count) * len(self.channel_list)):
            debug("Keithley 3706A: buffer not full yet, wait another 0.5 s and try again")
            time.sleep(0.5)
            readings_list = np.array(self.fetch_buffer_readings())

        if self.scanning:
            return [float(np.mean(x)) for x in np.split(readings_list, len(self.channel_list))]
        return [float(np.mean(readings_list))]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def set_function(self, function: Function) -> None:
        """Select the measurement function of the DMM."""
        self.port.write("dmm.func = " + function)

    @command
    def set_temperature_unit(self, temperature_unit: TemperatureUnit) -> None:
        """Set the unit of the temperature readings."""
        self.port.write("dmm.units = dmm.UNITS_" + temperature_unit.upper())

    @command
    def autozero_once(self) -> None:
        """Run the autozero once."""
        self.port.write("dmm.autozero = dmm.AUTOZERO_ONCE")

    @command
    def set_autodelay(self, autodelay: bool) -> None:
        """Switch the automatic delay before each measurement on or off."""
        self.port.write("dmm.autodelay = " + ("dmm.ON" if autodelay else "dmm.OFF"))

    @command
    def set_autorange(self, autorange: bool) -> None:
        """Switch the auto range on or off."""
        self.port.write("dmm.autorange = " + ("dmm.ON" if autorange else "dmm.OFF"))

    @command
    def set_linesync(self, linesync: bool) -> None:
        """Switch the synchronisation of the measurements to the power line on or off."""
        self.port.write("dmm.linesync = " + ("dmm.ON" if linesync else "dmm.OFF"))

    @command
    def set_nplc(self, nplc: float) -> None:
        """Set the integration time in power line cycles."""
        self.port.write("dmm.nplc = " + str(nplc))

    @command
    def set_measure_count(self, measure_count: int) -> None:
        """Set the number of readings per measurement."""
        self.port.write("dmm.measurecount = " + str(measure_count))

    @command
    def set_range(self, measurement_range: float) -> None:
        """Set the range in the unit of the measurement function; this switches the auto range off."""
        self.port.write("dmm.range = " + str(measurement_range))

    @command(kind="run")
    def save_configuration(self, configuration_name: str) -> None:
        """Save the present DMM configuration under a name, as used by the scan steps."""
        self.port.write(f'dmm.configure.set("{configuration_name}")')

    @command
    def create_scan(self) -> None:
        """Create a new, empty scan list."""
        self.port.write("scan.create()")

    @command
    def set_scan_measure_count(self, scan_measure_count: int) -> None:
        """Set the number of readings per channel of the scan."""
        self.port.write("scan.measurecount = " + str(scan_measure_count))

    @command(kind="run")
    def add_scan_image_step(self, channel_list: str, configuration_name: str) -> None:
        """Add a step to the scan that closes the channels and measures with the named DMM configuration."""
        self.port.write(f'scan.addimagestep("{channel_list}","{configuration_name}")')

    @command(kind="run")
    def make_buffer(self, buffer_size: int) -> None:
        """Create the reading buffer 'buffer1' for the given number of readings."""
        self.port.write(f"buffer1 = dmm.makebuffer({buffer_size})")

    @command
    def set_buffer_timestamps(self, collect_timestamps: bool) -> None:
        """Switch the collection of time stamps of buffer1 on or off."""
        self.port.write("buffer1.collecttimestamps = " + ("1" if collect_timestamps else "0"))

    @command
    def start_scan_background(self) -> None:
        """Start the scan in the background; the readings go to buffer1."""
        self.port.write("scan.background(buffer1)")

    @command
    def measure_to_buffer(self) -> None:
        """Measure; the readings go to buffer1."""
        self.port.write("dmm.measure(buffer1)")

    @command(returns=("scan_state",), reads="state")
    def get_scan_state(self) -> str:
        """Return the state of the scan as its first digit, '6' when the scan is complete."""
        return self.port.query("print(scan.state())")[0]

    @command(returns=("readings",), reads="last")
    def fetch_buffer_readings(self) -> list[float]:
        """Return the readings of buffer1, in the unit of the measurement function."""
        readings = self.port.query("printbuffer(1, buffer1.n, buffer1.readings)")
        return [float(x) for x in readings.split(",")]
