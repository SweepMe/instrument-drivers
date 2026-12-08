# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022 Gennaro Tortone (Istituto Nazionale di Fisica Nucleare - Sezione di Napoli - tortone@na.infn.it)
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
# * Instrument: NF Corporation CA5351

"""SweepMe! Switch driver for the NF Corporation CA5351 current amplifier."""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Amperes = Annotated[float, Unit("A")]
Terminals = Literal["front", "rear"]

# GUI label -> spelling sent with :ROUTE:TERMINALS (the driver always sent the lowercase label)
TERMINALS: dict[str, str] = {
    "front": "front",
    "rear": "rear",
}

# Current suppression (CS) range label -> range in A; the position in the dict is the instrument's range index
CURRENT_SUPPRESSION_RANGES: dict[str, float] = {
    "auto": 0,
    "8 nA": 8e-9,
    "80 nA": 80e-9,
    "800 nA": 800e-9,
    "8 μA": 8e-6,
    "80 μA": 80e-6,
    "800 μA": 800e-6,
    "8 mA": 8e-3,
}

# Filter rise time label -> rise time in s; the position in the dict is the instrument's rise time index
FILTER_RISE_TIMES: dict[str, float] = {
    "auto": 0,
    "1 us": 1e-6,
    "3 μs": 3e-6,
    "10 μs": 10e-6,
    "30 μs": 30e-6,
    "100 μs": 100e-6,
    "300 μs": 300e-6,
    "1 ms": 1e-3,
    "3 ms": 3e-3,
    "10 ms": 10e-3,
    "30 ms": 30e-3,
    "100 ms": 100e-3,
    "300 ms": 300e-3,
}

# I/V gain label in V/A -> gain index of :INPUT:GAIN
GAINS: dict[str, int] = {
    "1E03": 1,
    "1E04": 2,
    "1E05": 3,
    "1E06": 4,
    "1E07": 5,
    "1E08": 6,
    "1E09": 7,
    "1E010": 8,
}

# Instrument indices of the fixed ranges, rise times and gains; index 0 ('auto') has its own commands
CurrentSuppressionRange = Annotated[int, Range(1, len(CURRENT_SUPPRESSION_RANGES) - 1)]
FilterRiseTime = Annotated[int, Range(1, len(FILTER_RISE_TIMES) - 1)]
Gain = Annotated[int, Range(min(GAINS.values()), max(GAINS.values()))]

AUTO_SETTING_TIMEOUT = 20.0
"""Seconds to wait for the current suppression auto setting to complete."""

AUTO_SETTING_POLL_INTERVAL = 0.5
"""Seconds between two *OPC? queries while the current suppression auto setting runs."""

EXECUTION_ERROR_BIT = 1 << 4
"""Execution error bit of the standard event status register."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """SweepMe! Switch driver for the NF Corporation CA5351 current amplifier.

    Sets display, input terminals, zero check, current suppression, gain and filter at the start of the run and returns
    the current suppression and the filter rise time when they are chosen automatically.
    """

    def __init__(self) -> None:
        """Define the port and the default settings."""
        super().__init__()

        self.shortname = "NF-CA5351"

        self.variables = []
        self.units = []
        self.plottype = []
        self.savetype = []

        self.port_manager = True
        self.port_types = ["TCPIP", "GPIB"]
        self.port_properties = {
            "GPIB_EOLwrite": "\n",
            "GPIB_EOLread": "\n",
            "TCPIP_EOLwrite": "\n",
            "TCPIP_EOLread": "\n",
        }

        self.gui_parameters: dict[str, Any] = {}
        self.read_current_suppression: bool = False
        self.read_filter_rise_time: bool = False

        # GUI values converted by configure()
        self.backlight: bool = True
        self.terminals: str = "front"
        self.zero_check: bool = False
        self.cs_enable: bool = False
        self.auto_settings: bool = False
        self.cs_value: float = 0.0
        self.cs_range_index: int = 0
        self.gain: int = 1
        self.filter_enable: bool = False
        self.filter_rise_time_index: int = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": ["None"],
            "Display:": None,
            "Backlight": True,
            "Input:": None,
            "Terminals": list(TERMINALS),
            "Zero check": False,
            "Amplification": None,
            "I/V Gain": list(GAINS),
            "Current suppression:": None,
            "Use current suppression": False,
            "Auto settings": False,
            "Current in A": 0.0,
            "Range": list(CURRENT_SUPPRESSION_RANGES),
            "Filter:": None,
            "Use filter": False,
            "Rise time": list(FILTER_RISE_TIMES),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters

        self.read_current_suppression = bool(parameters.get("Use current suppression", False)) and (
            parameters.get("Range", "auto") == "auto"
        )
        self.read_filter_rise_time = bool(parameters.get("Use filter", False)) and (
            parameters.get("Rise time", "auto") == "auto"
        )

        self.variables = []
        self.units = []
        if self.read_current_suppression:
            self.variables += ["Current suppression", "Range"]
            self.units += ["A", "A"]
        if self.read_filter_rise_time:
            self.variables.append("Filter rise time")
            self.units.append("s")
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def initialize(self) -> None:
        """Reset the instrument to its default settings."""
        self.reset()

    def configure(self) -> None:
        """Convert and check the GUI values, then write display, input, current suppression, gain and filter."""
        self.convert_gui_parameters()

        self.set_backlight(self.backlight)
        self.set_terminals(self.terminals)
        self.set_zero_check(self.zero_check)

        if self.cs_enable and not self.setup_current_suppression():
            return  # the run was stopped during the current suppression auto setting

        self.set_gain(self.gain)

        if self.filter_enable:
            if self.filter_rise_time_index == 0:
                self.set_filter_auto_rise_time(True)
            else:
                self.set_filter_rise_time(self.filter_rise_time_index)
            self.set_filter(True)

    def call(self) -> list[float]:
        """Return the current suppression and its range, and the filter rise time, where they are set automatically."""
        results: list[float] = []
        if self.read_current_suppression:
            results.append(self.get_current_suppression())
            results.append(list(CURRENT_SUPPRESSION_RANGES.values())[self.get_current_suppression_range()])
        if self.read_filter_rise_time:
            results.append(list(FILTER_RISE_TIMES.values())[self.get_filter_rise_time()])
        return results

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument to its default settings (*RST)."""
        self.port.write("*RST")

    @command
    def clear_status(self) -> None:
        """Clear the status registers, including the standard event status register (*CLS)."""
        self.port.write("*CLS")

    @command(returns=("event_status_register",), reads="state")
    def read_esr(self) -> int:
        """Return the standard event status register (*ESR?); reading it clears the register."""
        return int(self.port.query("*ESR?"))

    @command(returns=("operation_complete",), reads="state")
    def is_operation_complete(self) -> bool:
        """Return True when all pending operations are complete (*OPC?)."""
        return int(self.port.query("*OPC?")) == 1

    @command
    def set_backlight(self, backlight: bool) -> None:
        """Switch the display backlight on (brightness 3) or off (brightness 0)."""
        self.port.write(f":DISPLAY:BRIGHTNESS {3 if backlight else 0}")

    @command
    def set_terminals(self, terminals: Terminals) -> None:
        """Select the front or the rear input terminals."""
        self.port.write(f":ROUTE:TERMINALS {terminals}")

    @command
    def set_zero_check(self, zero_check: bool) -> None:
        """Switch the zero check of the input on or off."""
        self.port.write(f":INPUT:STATE {'ON' if zero_check else 'OFF'}")

    @command
    def set_current_suppression_auto_range(self, current_suppression_auto_range: bool) -> None:
        """Switch the automatic range of the current suppression on or off."""
        self.port.write(f":INPUT:BIAS:CURRENT:RANGE:AUTO {'ON' if current_suppression_auto_range else 'OFF'}")

    @command
    def set_current_suppression_range(self, current_suppression_range: CurrentSuppressionRange) -> None:
        """Set the current suppression range by index: 1 = 8 nA, 2 = 80 nA, ... 7 = 8 mA."""
        self.port.write(f":INPUT:BIAS:CURRENT:RANGE {current_suppression_range}")

    @command(returns=("current_suppression_range",), reads="setpoint")
    def get_current_suppression_range(self) -> int:
        """Return the index of the current suppression range: 1 = 8 nA, 2 = 80 nA, ... 7 = 8 mA."""
        return int(self.port.query(":INPUT:BIAS:CURRENT:RANGE?"))

    @command
    def set_current_suppression(self, current_suppression: Amperes) -> None:
        """Set the current suppression in A; it must lie within the selected range."""
        self.port.write(f":INPUT:BIAS:CURRENT {current_suppression}")

    @command(returns=("current_suppression",), reads="setpoint")
    def get_current_suppression(self) -> Amperes:
        """Return the current suppression in A."""
        return float(self.port.query(":INPUT:BIAS:CURRENT?"))

    @command
    def start_current_suppression_auto_setting(self) -> None:
        """Start the automatic setting of the current suppression; is_operation_complete tells when it is done."""
        self.port.write(":INPUT:BIAS:CURRENT:AUTO EXEC; *OPC")

    @command
    def set_current_suppression_active(self, current_suppression_active: bool) -> None:
        """Switch the current suppression on or off."""
        self.port.write(f":INPUT:BIAS:CURRENT:STATE {'ON' if current_suppression_active else 'OFF'}")

    @command
    def set_gain(self, gain: Gain) -> None:
        """Set the I/V gain by index: 1 = 1E3 V/A, 2 = 1E4 V/A, ... 8 = 1E10 V/A."""
        self.port.write(f":INPUT:GAIN {gain}")

    @command
    def set_filter(self, filter_on: bool) -> None:
        """Switch the filter on or off; off gives the fastest response without noise rejection."""
        self.port.write(f":INPUT:FILTER:STATE {'ON' if filter_on else 'OFF'}")

    @command
    def set_filter_auto_rise_time(self, filter_auto_rise_time: bool) -> None:
        """Switch the automatic filter rise time on or off."""
        self.port.write(f":INPUT:FILTER:TIME:AUTO {'ON' if filter_auto_rise_time else 'OFF'}")

    @command
    def set_filter_rise_time(self, filter_rise_time: FilterRiseTime) -> None:
        """Set the filter rise time by index: 1 = 1 us, 2 = 3 us, ... 12 = 300 ms."""
        self.port.write(f":INPUT:FILTER:TIME {filter_rise_time}")

    @command(returns=("filter_rise_time",), reads="setpoint")
    def get_filter_rise_time(self) -> int:
        """Return the index of the filter rise time: 1 = 1 us, 2 = 3 us, ... 12 = 300 ms."""
        return int(self.port.query(":INPUT:FILTER:TIME?"))

    # --- Helpers ---

    def convert_gui_parameters(self) -> None:
        """Convert and check the GUI values; an unknown option or a non-numeric current raises a ValueError."""
        parameters = self.gui_parameters

        self.backlight = bool(parameters.get("Backlight", True))
        self.terminals = lookup(TERMINALS, "Terminals", parameters.get("Terminals", "front"))
        self.zero_check = bool(parameters.get("Zero check", False))
        self.gain = lookup(GAINS, "I/V Gain", parameters.get("I/V Gain", "1E03"))

        self.cs_enable = bool(parameters.get("Use current suppression", False))
        self.auto_settings = bool(parameters.get("Auto settings", False))
        if self.cs_enable and not self.auto_settings:
            cs_range = parameters.get("Range", "auto")
            lookup(CURRENT_SUPPRESSION_RANGES, "Range", cs_range)
            self.cs_range_index = list(CURRENT_SUPPRESSION_RANGES).index(cs_range)
            cs_value = parameters.get("Current in A", 0.0)
            try:
                self.cs_value = float(cs_value)
            except (ValueError, TypeError) as e:
                msg = f"Current in A must be a number, not '{cs_value}'."
                raise ValueError(msg) from e

        self.filter_enable = bool(parameters.get("Use filter", False))
        if self.filter_enable:
            rise_time = parameters.get("Rise time", "auto")
            lookup(FILTER_RISE_TIMES, "Rise time", rise_time)
            self.filter_rise_time_index = list(FILTER_RISE_TIMES).index(rise_time)

    def setup_current_suppression(self) -> bool:
        """Set range and value or run the auto setting, check for an execution error, then switch the suppression on.

        Returns False if the run was stopped during the auto setting.
        """
        self.clear_status()  # resets the standard event status register
        if self.auto_settings:
            self.start_current_suppression_auto_setting()
            for _ in range(round(AUTO_SETTING_TIMEOUT / AUTO_SETTING_POLL_INTERVAL)):
                if self.is_operation_complete():
                    break
                if self.is_run_stopped():
                    return False
                time.sleep(AUTO_SETTING_POLL_INTERVAL)
            else:
                msg = f"The current suppression auto setting did not complete within {AUTO_SETTING_TIMEOUT} s."
                raise TimeoutError(msg)
        else:
            if self.cs_range_index == 0:
                self.set_current_suppression_auto_range(True)
            else:
                self.set_current_suppression_range(self.cs_range_index)
            self.set_current_suppression(self.cs_value)

        # setting the current suppression or the auto setting can cause an execution error
        if self.read_esr() & EXECUTION_ERROR_BIT:
            msg = (
                "Execution error during the current suppression setup. Check that 'Current in A' lies within "
                "the selected range."
            )
            raise RuntimeError(msg)

        self.set_current_suppression_active(True)
        return True
