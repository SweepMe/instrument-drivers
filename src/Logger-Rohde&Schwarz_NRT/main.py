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
# * Module: Logger
# * Instrument: Rohde & Schwarz NRT

"""SweepMe! Logger driver for the Rohde & Schwarz NRT power reflection meter."""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Sensor = Annotated[int, Selector(), Range(0, 3)]
Hertz = Annotated[float, Unit("Hz")]
PowerUnit = Literal["DBM", "W"]
Resolution = Literal["1", "0.1", "0.01", "0.001"]
StatusRegisterFormat = Literal["ASC", "BIN", "HEX", "OCT"]

# Forward measurement modes -> measurement function of the NRT
FORWARD_FUNCTIONS: dict[str, str] = {
    "Average power": "POWer:FORWard:AVERage",  # default
    "Peak power of an amplitude-modulated signal": "POW:FORW:PEP",
    "Absorbed average power": "POWer:ABSorption:AVERage",
    "Absorbed peak envelope power (PEP)": "POWer:ABSorption:PEP",
    "Average power within a burst": "POWer:FORWard:AVERage:BURSt",
    "Absorbed burst average": "POWer:ABSorption:AVERage:BURSt",
    "Complementary cumulative distribution function": "POWer:FORWard:CCDFunction",  # relative
    "Crest factor": "POWer:CFACtor",  # relative
}

# Reverse measurement modes -> measurement function of the NRT, sent as the driver always did
REVERSE_FUNCTIONS: dict[str, str] = {
    "Reflected power": "POWer:REVerse",
    "Reflected power disabled": "POWer:OFF",
    "Standing wave ratio": "POWer: SWRatio",
    "Return loss": "POWer: RLOSs",
    "Reflection coefficient": "POWer: RCOefficient",
    "Reflection ratio": "POWer: RFRatio",
}

# The NRT supports up to 4 sensors
SENSORS: list[int] = [0, 1, 2, 3]

POWER_UNITS: list[str] = ["dBm", "W"]

# Resolution in dB -> resolution code of the NRT
RESOLUTION_CODES: dict[str, str] = {
    "1": "I",
    "0.1": "OI",
    "0.01": "OOI",
    "0.001": "OOOI",
}

# Video bandwidth in Hz -> filter number of the NRT; any other value selects the full bandwidth of the sensor
VIDEO_BANDWIDTH_FILTERS: dict[float, int] = {
    4e3: 0,
    200e3: 1,
}
FULL_VIDEO_BANDWIDTH_FILTER = 2

ZEROING_POLL_INTERVAL_S = 0.5


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the Rohde & Schwarz NRT power reflection meter."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "NRT"

        # SweepMe return parameters
        self.variables = ["Forward", "Reverse"]
        self.units = ["W", "W"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Communication Parameters
        self.port_types = ["GPIB", "USB", "Ethernet"]
        self.port_manager = True
        self.port_string: str = ""
        self.port_properties = {
            "baudrate": 38400,  # default
            "EOL": "\n",
            "timeout": 50,
        }

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.sensor: int = 1
        self.forward_function: str = FORWARD_FUNCTIONS["Average power"]
        self.reverse_function: str = REVERSE_FUNCTIONS["Reflected power"]
        self.zeroing: bool = True
        self.power_unit: str = "DBM"

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Forward mode": list(FORWARD_FUNCTIONS),
            "Reverse mode": list(REVERSE_FUNCTIONS),
            "Channel": SENSORS,
            "Zero offset correction": True,
            "Power unit": POWER_UNITS,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")

        power_unit = parameters.get("Power unit", "dBm")
        self.units = [power_unit, power_unit]

    def initialize(self) -> None:
        """Reset the instrument and clear its status."""
        self.reset()
        self.clear_status()
        self.wait_to_continue()

    def configure(self) -> None:
        """Check the GUI parameters, zero the sensor and set the measurement mode and the power unit."""
        parameters = self.gui_parameters

        channel = parameters.get("Channel", 0)
        try:
            self.sensor = int(channel)
        except (TypeError, ValueError):
            msg = f"Channel must be one of {SENSORS}, not '{channel}'."
            raise ValueError(msg) from None
        if self.sensor not in SENSORS:
            msg = f"Channel must be one of {SENSORS}, not {self.sensor}."
            raise ValueError(msg)

        self.forward_function = lookup(
            FORWARD_FUNCTIONS,
            "Forward mode",
            parameters.get("Forward mode", "Average power"),
        )
        reverse_mode = parameters.get("Reverse mode", "Reflected power")
        self.reverse_function = lookup(REVERSE_FUNCTIONS, "Reverse mode", reverse_mode)

        power_unit = parameters.get("Power unit", "dBm")
        if power_unit not in POWER_UNITS:
            msg = f"Power unit '{power_unit}' is not supported. Choose one of {POWER_UNITS}."
            raise ValueError(msg)
        self.power_unit = power_unit.upper()

        self.zeroing = bool(parameters.get("Zero offset correction", True))

        if self.zeroing:
            self.perform_zeroing(self.sensor)

        self.set_measurement_mode(self.sensor, self.forward_function, self.reverse_function)
        self.set_power_unit(self.sensor, self.power_unit)

    def call(self) -> list[float]:
        """Trigger a measurement and return the forward and reverse result."""
        self.trigger()
        forward_result, reverse_result = self.get_measurement(self.sensor)
        return [forward_result, reverse_result]

    # --- Helpers ---

    @staticmethod
    def parse_result(result: str) -> float:
        """Convert one result of the NRT to a float; NAN results become nan."""
        return float("nan") if "NAN" in result else float(result)

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the device."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument to its default settings."""
        self.port.write("*RST")

    @command
    def clear_status(self) -> None:
        """Clear the status registers and the error queue."""
        self.port.write("*CLS")

    @command
    def wait_to_continue(self) -> None:
        """Let the instrument finish all pending commands before it executes the next one (*WAI)."""
        self.port.write("*WAI")

    @command
    def start_zeroing(self, sensor: Sensor) -> None:
        """Start the zeroing of the sensor (manual page 161) and wait for it on the instrument side."""
        self.port.write(f":CAL{sensor}:ZERO")
        self.port.write("*WAI")

    @command(returns=("error",), reads="state")
    def get_error(self) -> str:
        """Return the next entry of the error queue; it starts with 0 when the queue is empty."""
        return self.port.query("SYST:ERR?")

    @command(composite=True)
    def perform_zeroing(self, sensor: Sensor) -> None:
        """Zero the sensor and wait until the error queue answers again, which ends the zeroing."""
        self.start_zeroing(sensor)

        while not self.is_run_stopped():
            try:
                error = self.get_error()
            except Exception:  # the NRT does not answer while zeroing; ask again
                time.sleep(ZEROING_POLL_INTERVAL_S)
            else:
                if error.startswith("0"):
                    break

    @command
    def set_measurement_mode(self, sensor: Sensor, forward_function: str, reverse_function: str) -> None:
        """Switch the measurement functions of forward and reverse channel off, then set both."""
        # The reverse function must be off before POW:REV is set, as it excludes the standard SWR function.
        # Switching off with SENS:OFF "POW:S11" does not work, maybe because the function cannot be empty.
        self.port.write(f":SENS{sensor}:FUNC:OFF:ALL1")
        self.port.write(f":SENS{sensor}:FUNC:OFF:ALL2")
        self.port.write(f':SENS{sensor}:FUNC "{forward_function}"')
        self.port.write(f':SENS{sensor}:FUNC "{reverse_function}"')

    @command
    def set_power_unit(self, sensor: Sensor, power_unit: PowerUnit) -> None:
        """Set the unit of the power results: DBM or W."""
        self.port.write(f"UNIT{sensor}:POWER {power_unit}")

    @command
    def trigger(self) -> None:
        """Start a measurement (manual page 132)."""
        self.port.write("TRIG:IMM")

    @command(returns=("forward_power", "reverse_power"), reads="last")
    def get_measurement(self, sensor: Sensor) -> tuple[float, float]:
        """Return the forward and reverse result of the last measurement."""
        result = self.port.query(f"SENS{sensor}:DATA?")
        forward_result, reverse_result = result.split(",")[:2]
        return self.parse_result(forward_result), self.parse_result(reverse_result)

    @command(returns=("sensors",), reads="state")
    def get_sensors(self) -> str:
        """Return the connected sensors; the manual lists this command, but the NRT did not answer it in tests."""
        return self.port.query("CAT?")

    @command(returns=("active_modes",), reads="setpoint")
    def get_active_modes(self, sensor: Sensor) -> str:
        """Return the active measurement functions of the sensor."""
        return self.port.query(f":SENS{sensor}:FUNC?")

    @command
    def set_resolution(self, resolution: Resolution) -> None:
        """Set the display resolution in dB: 1, 0.1, 0.01 or 0.001."""
        self.port.write(f"CALC1:RES {RESOLUTION_CODES[resolution]}")

    @command
    def set_video_bandwidth(self, sensor: Sensor, video_bandwidth: Hertz) -> None:
        """Set the video bandwidth: 4 kHz, 200 kHz, or any other value for the full bandwidth of the sensor."""
        filter_number = VIDEO_BANDWIDTH_FILTERS.get(float(video_bandwidth), FULL_VIDEO_BANDWIDTH_FILTER)
        self.port.write(f"SENS{sensor}:BWID:VID:FNUM {filter_number}")

    @command
    def set_status_register_format(self, status_register_format: StatusRegisterFormat) -> None:
        """Set the format of the status registers (manual page 130)."""
        self.port.write(f"FORM:SREG {status_register_format}")

    @command(returns=("help_headers",), reads="state")
    def get_help_headers(self) -> str:
        """Return the list of all SCPI headers the instrument knows."""
        return self.port.query("SYST:HELP:HEAD?")
