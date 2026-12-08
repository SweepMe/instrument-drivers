# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2025-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Solartron 70x1

from __future__ import annotations

import time
from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

# GUI mode -> command; the True Ohms mode measures low resistances with compensation of thermal voltages.
# The reference voltage modes "0vdc" and "10vdc" are for maintenance only and therefore not offered.
MODES = {
    "Voltage DC": "MODE VDc",
    "Voltage AC": "MODE VAc",
    "Current DC": "MODE IDc",
    "Current AC": "MODE IAc",
    "Resistance": "MODE Kohm",
    "True Ohm Resistance": "MODE Trueohm",
}
MODE_UNITS = {
    "Voltage DC": "V",
    "Voltage AC": "V",
    "Current DC": "A",
    "Current AC": "A",
    "Resistance": "Ohm",
    "True Ohm Resistance": "Ohm",
}
# "Fixed" keeps the range that is selected when the run starts
RANGES = {
    "Auto": "RANge Auto",
    "Fixed": "RANge Fixed",
    "0.1": "RANge 0.1",
    "1": "RANge 1",
    "10": "RANge 10",
    "100": "RANge 100",
    "1000": "RANge 1000",
    "10000": "RANge 10000",
}
# 8 digits are only available on the Solartron 7081, 7 digits only on the 7071 and 7061
RESOLUTIONS = {
    "8 Digits (7081)": "DIGits 8",
    "7 Digits (7071/7061)": "DIGits 7",
    "6 Digits": "DIGits 6",
    "5 Digits": "DIGits 5",
    "4 Digits": "DIGits 4",
}
# 0.1 s yields 5 digits and is the fastest setting without burst mode, 0.2 s is the fastest for 6 digits (10 PLC at
# 50 Hz), 2.0 s the fastest for 7 digits (100 PLC at 50 Hz), 20 s resembles 1000 PLC at 50 Hz
INTEGRATION_TIMES = {
    "Default (set by # of Digits)": "ITime Normal",
    "Fast (0.1s)": "ITime User=0000.1",
    "Normal (0.2s)": "ITime User=0000.2",
    "Slow (2.0s)": "ITime User=0002.0",
    "Very Slow (20.0s)": "ITime User=0020.0",
}
TRIGGER_EDGES = ["Pos", "Neg"]
INITIALIZATION_TIME_S = 3.0


def lookup(options: dict[str, str], key: str, name: str) -> str:
    """Return the command of an option, or raise naming the supported options."""
    if key not in options:
        msg = f"{name} '{key}' is not supported. Use one of {list(options)}."
        raise ValueError(msg)
    return options[key]


def on_off(state: bool) -> str:
    """Return 'ON' or 'OFF'."""
    return "ON" if state else "OFF"


class Device(EmptyDevice):
    """Driver for the Solartron 7061, 7071 and 7081 digital multimeters."""

    def __init__(self) -> None:
        """Define the port and the default variable."""
        super().__init__()

        self.shortname = "SI70x1"

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "timeout": 22,  # needed for 1000 NPLC; adjust if 1000 NPLC are not needed
            "delay": 0.05,
        }

        self.variables = ["Voltage DC"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        # kept for compatibility with scripts that use the dictionaries of the driver
        self.modes = MODES
        self.mode_units = MODE_UNITS
        self.ranges = RANGES
        self.resolutions = RESOLUTIONS
        self.nplc_types = INTEGRATION_TIMES

        self.mode: str = "Voltage DC"
        self.resolution: str = "8 Digits (7081)"
        self.range: str = "Auto"
        self.nplc: str = "Default (set by # of Digits)"
        self.drift: str = "ON"
        self.filter: str = "OFF"
        self.nullcomp: str = "OFF"
        self.initonstart: str = "OFF"
        self.exttrig: str = "OFF"
        self.exttrigedge: str = "Pos"
        self.exttrigdebo: str = "OFF"
        self.port_string: str = ""
        self.data: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Mode": list(MODES),
            "Resolution": list(RESOLUTIONS),
            "Range": list(RANGES),
            "NPLC": list(INTEGRATION_TIMES),
            "Filter": ["OFF", "ON"],
            "Drift Correction": ["ON", "OFF"],
            "Use stored NULL comp.": ["OFF", "ON"],
            "Initialize on Start": ["OFF", "ON"],
            "External Trigger": ["OFF", "ON"],
            "Ext. Trig. Edge": TRIGGER_EDGES,
            # debouncing mechanical trigger relays
            "Ext. Trig. Debounce": ["OFF", "ON"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the variable of the selected mode."""
        self.mode = str(parameters.get("Mode", "Voltage DC"))
        self.resolution = str(parameters.get("Resolution", "8 Digits (7081)"))
        self.range = str(parameters.get("Range", "Auto"))
        self.nplc = str(parameters.get("NPLC", "Default (set by # of Digits)"))
        self.drift = str(parameters.get("Drift Correction", "ON"))
        self.filter = str(parameters.get("Filter", "OFF"))
        self.nullcomp = str(parameters.get("Use stored NULL comp.", "OFF"))
        self.initonstart = str(parameters.get("Initialize on Start", "OFF"))
        self.exttrig = str(parameters.get("External Trigger", "OFF"))
        self.exttrigedge = str(parameters.get("Ext. Trig. Edge", "Pos"))
        self.exttrigdebo = str(parameters.get("Ext. Trig. Debounce", "OFF"))
        self.port_string = str(parameters.get("Port", ""))

        self.variables = [self.mode]
        self.units = [MODE_UNITS.get(self.mode, "")]
        self.plottype = [True]
        self.savetype = [True]

    def initialize(self) -> None:
        """Initialize the multimeter if selected and switch on the GPIB output with EOI as delimiter."""
        if self.initonstart == "ON":
            self.initialise_device()

        # "DCl" (device clear, keeps some values) or "History Clear" (clears the result buffer) could be used instead
        self.set_gpib_output(True)
        self.set_gpib_delimiter_eoi()

    def configure(self) -> None:
        """Set output format, mode, resolution, range, integration time, filter, drift, null and trigger."""
        # scientific notation without unit and channel descriptors, so the answer is a number
        self.set_engineering_format()
        self.set_literals(False)

        self.set_measurement_mode(self.mode)
        self.set_resolution(self.resolution)
        self.set_range(self.range)
        self.set_integration_time(self.nplc)
        self.set_filter(self.filter == "ON")
        # the drift correction runs every 15 min, the first time when the command is sent
        self.set_drift_correction(self.drift == "ON")
        # the null offset must have been stored in the instrument manually before
        self.set_null_compensation(self.nullcomp == "ON")
        # scanning channels is not supported yet
        self.set_scan(False)

        if self.exttrig == "OFF":
            # disable the internal auto trigger ("Track") and take a single sample per trigger
            self.set_track(False)
            self.set_samples_per_trigger(1)

    def unconfigure(self) -> None:
        """Enable the auto trigger again, so that the display shows updated values."""
        self.set_track(True)

    def measure(self) -> None:
        """Trigger a measurement or arm the external trigger, then read the value."""
        if self.exttrig == "OFF":
            self.trigger()
        else:
            self.arm_external_trigger(self.exttrigedge, self.exttrigdebo == "ON")

        # with the external trigger, the read waits for the result until the timeout
        self.data = self.read_value()

    def call(self) -> list[float]:
        """Return the measured value."""
        return [self.data]

    # --- Commands ---

    @command(kind="run")
    def initialise_device(self) -> None:
        """Initialize the multimeter like a cold start and wait until it is finished."""
        self.port.write("INItialise")
        time.sleep(INITIALIZATION_TIME_S)

    @command
    def set_gpib_output(self, gpib_output: bool) -> None:
        """Switch the GPIB output on or off."""
        self.port.write(f"GPib Output {on_off(gpib_output)}")

    @command(kind="run")
    def set_gpib_delimiter_eoi(self) -> None:
        """Use EOI as delimiter, for SCPI compatibility."""
        self.port.write("GPib Delimit Eoi")

    @command(kind="run")
    def set_engineering_format(self) -> None:
        """Return values in scientific notation."""
        self.port.write("FOrmat Engineering")

    @command
    def set_literals(self, literals: bool) -> None:
        """Add (True) or omit (False) unit and channel descriptors in the output."""
        self.port.write(f"LIterals {on_off(literals)}")

    @command
    def set_measurement_mode(self, measurement_mode: str) -> None:
        """Set the measurement mode, e.g. 'Voltage DC' or 'True Ohm Resistance'."""
        self.port.write(lookup(MODES, measurement_mode, "Mode"))

    @command
    def set_resolution(self, resolution: str) -> None:
        """Set the number of digits, e.g. '6 Digits'."""
        self.port.write(lookup(RESOLUTIONS, resolution, "Resolution"))

    @command
    def set_range(self, measurement_range: str) -> None:
        """Set the range: 'Auto', 'Fixed' (keep the current range) or a full scale value, e.g. '10'.

        The combination of mode and range is not checked, as it depends on the model.
        """
        self.port.write(lookup(RANGES, measurement_range, "Range"))

    @command
    def set_integration_time(self, integration_time: str) -> None:
        """Set the integration time, e.g. 'Normal (0.2s)'."""
        self.port.write(lookup(INTEGRATION_TIMES, integration_time, "NPLC"))

    @command
    def set_filter(self, filter_on: bool) -> None:
        """Switch the filter on or off."""
        self.port.write(f"FIlter {on_off(filter_on)}")

    @command
    def set_drift_correction(self, drift_correction: bool) -> None:
        """Switch the drift correction on or off."""
        self.port.write(f"DRift {on_off(drift_correction)}")

    @command
    def set_null_compensation(self, null_compensation: bool) -> None:
        """Use the null offset stored in the instrument, or not."""
        self.port.write(f"NUll {on_off(null_compensation)}")

    @command
    def set_scan(self, scan: bool) -> None:
        """Switch the channel scanning on or off."""
        self.port.write(f"SCan {on_off(scan)}")

    @command
    def set_track(self, track: bool) -> None:
        """Switch the internal auto trigger ("Track") on or off."""
        self.port.write(f"TRAck {on_off(track)}")

    @command
    def set_samples_per_trigger(self, samples: int) -> None:
        """Set the number of samples taken per trigger."""
        self.port.write(f"ONTRigger Sample={int(samples)}")

    @command(kind="run")
    def trigger(self) -> None:
        """Trigger a measurement."""
        self.port.write("TRIgger")

    @command(kind="run")
    def arm_external_trigger(self, edge: str = "Pos", debounce: bool = False) -> None:
        """Arm the external trigger on the positive ('Pos') or negative ('Neg') edge, with debouncing for relays."""
        if edge not in TRIGGER_EDGES:
            msg = f"Ext. Trig. Edge '{edge}' is not supported. Use one of {TRIGGER_EDGES}."
            raise ValueError(msg)
        self.port.write(f"EXTtrig Edge {edge} Debounce {on_off(debounce)}")

    @command(returns=("value",), reads="last")
    def read_value(self) -> float:
        """Read the measured value."""
        return float(self.port.read())
