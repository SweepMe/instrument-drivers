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

# Contribution: We like to thank Heliatek GmbH/Dr. Ivan Ramirez for providing the initial version of this driver.

# SweepMe! driver
# * Module: LockIn
# * Instrument: Zurich Instruments MFLI

from __future__ import annotations

import time
from typing import Annotated, Any

import numpy as np
import zhinst.core as zhinst_core
from pysweepme import debug
from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Hertz = Annotated[float, Unit("Hz")]
Seconds = Annotated[float, Unit("s")]

API_LEVEL = 6  # LabOne API level the driver was developed on

# filter slopes, the filter order is the index + 1
FILTERS = ["6dB", "12dB", "18dB", "24dB", "30dB", "36dB", "42dB", "48dB"]

# reference source -> ADC that the demodulator 1 uses as external reference
REFERENCE_ADCS = {"Aux In 1": 8, "Aux In 2": 9}

DEMODULATOR = 0  # demodulator index (0-3 with the MD option, 0 for the standard instrument)

OPTIMISE_THRESHOLD = 0.22  # signal as fraction of the current range below which a lower range is tried


class Device(EmptyDevice):
    """Driver for the Zurich Instruments MFLI lock-in amplifier, using the LabOne API."""

    def __init__(self) -> None:
        """Set the return values and the default parameters."""
        super().__init__()

        self.shortname = "MFLI"

        self.daq: zhinst_core.ziDAQServer | None = None
        self.devID = "no dev selected"

        self.variables = ["R", "Theta", "TC"]
        self.units = ["A|V", "deg.", "s"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        # GUI parameters
        self.input = "I"
        self.slope = "6dB"
        self.time_constant_string = "0.200"
        self.wait_time_constants_string = "auto : 0.99"
        self.coupling = "AC"
        self.ground = "Float"
        self.reference = "Internal"
        self.sensitivity = "Auto"
        self.oscillator_frequency_string = ""

        # converted in configure
        self.filter_order = 1
        self.wait_time_constants = 0.0  # waiting time in time constants
        self.auto_range = True
        self.use_optimise_range = False
        self.use_dynamic_time_constant = False
        self.time_constants: np.ndarray = np.array([0.2])
        self.resistance_thresholds: np.ndarray = np.array([0.0])

        self._range = 0.0
        self.R = float("nan")
        self.Phi = float("nan")
        self.time_const = 0.1

    def find_ports(self) -> list[str]:
        """Return the IDs of all devices the LabOne Data Server can reach. USB needs the LabOne driver."""
        dev_explorer = zhinst_core.ziDiscovery()
        return dev_explorer.findAll()

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002 - fields are fixed
        """Return the GUI fields with their defaults."""
        return {
            "Input": ["I", "V", "diff V"],
            "Slope": FILTERS,
            "TimeConstant": [
                "0.200",
                "0.1 < 1e-8 > 0.15 < 1e-9 > 0.25 < 1e-10 > 0.5 < 1e-11 > 2 < 1e-12 > 5",
                "0.1 < 1e-3 > 0.15 < 1e-4 > 0.25 < 1e-5 > 0.25 < 1e-6 > 0.5 < 1e-8 > 2 < 1e-10 > 5",
            ],
            "WaitTimeConstants": "auto : 0.99",
            "Coupling": ["AC", "DC"],
            "Ground": ["Float", "Ground"],
            "Source": ["Internal", "Aux In 1", "Aux In 2"],
            "Sensitivity": ["Auto", "Auto optimise"],
            "Gain": ["Determined by inst meas range"],
            "OscillatorFrequency": "",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters. They are converted and checked in configure."""
        self.devID = str(parameters.get("Port", "")).lower()
        self.input = parameters.get("Input", "I")
        self.slope = parameters.get("Slope", "6dB")
        self.time_constant_string = str(parameters.get("TimeConstant", "0.200"))
        self.wait_time_constants_string = str(parameters.get("WaitTimeConstants", "auto : 0.99"))
        self.coupling = parameters.get("Coupling", "AC")
        self.ground = parameters.get("Ground", "Float")
        self.reference = parameters.get("Source", "Internal")
        self.sensitivity = parameters.get("Sensitivity", "Auto")
        self.oscillator_frequency_string = str(parameters.get("OscillatorFrequency", ""))

    def connect(self) -> None:
        """Open a LabOne API session and connect the device."""
        dev_explorer = zhinst_core.ziDiscovery()
        dev_explorer.find(self.devID)
        cpars = dev_explorer.get(self.devID)  # devID came from findAll
        if cpars["apilevel"] != API_LEVEL:
            debug(f"Zurich Instruments MFLI: API level {cpars['apilevel']} differs from {API_LEVEL} of the driver.")

        self.daq = zhinst_core.ziDAQServer(cpars["serveraddress"], cpars["serverport"], cpars["apilevel"])
        self.daq.connectDevice(self.devID, cpars["interfaces"][0])  # blocking

    def disconnect(self) -> None:
        """Disconnect the device from the LabOne API session."""
        if self.daq:
            self.daq.disconnectDevice(self.devID)

    def initialize(self) -> None:
        """Nothing to initialize."""

    def deinitialize(self) -> None:
        """Set the time constant of the demodulator back to 0.1 s."""
        self.set_time_constant(0.1)

    def configure(self) -> None:
        """Convert and check the GUI parameters, then set up demodulator, reference and input."""
        self._convert_gui_parameters()

        debug(f"Zurich Instruments MFLI: settle time = {self.wait_time_constants:.2f} time constants")
        in_ch = 1 if self.input == "I" else 0  # input channel: current (1) or voltage (0)

        # a dynamic time constant starts at 0.1 s as the resistance is not known yet
        self.time_const = 0.1 if self.use_dynamic_time_constant else float(self.time_constants[0])

        settings = [
            [f"/{self.devID}/demods/{DEMODULATOR}/enable", 1],
            [f"/{self.devID}/demods/{DEMODULATOR}/adcselect", in_ch],
            [f"/{self.devID}/demods/{DEMODULATOR}/order", self.filter_order],
            [f"/{self.devID}/demods/{DEMODULATOR}/timeconstant", self.time_const],
            [f"/{self.devID}/demods/{DEMODULATOR}/harmonic", 1],  # scales the lock-in frequency down by an int
            [f"/{self.devID}/sigins/{in_ch}/float", int(self.ground == "Float")],
        ]

        if self.reference != "Internal":
            settings += [
                [f"/{self.devID}/extrefs/0/enable", 1],
                [f"/{self.devID}/demods/1/adcselect", REFERENCE_ADCS[self.reference]],
            ]
        else:
            oscillator_frequency = self._to_float(
                self.oscillator_frequency_string,
                "The oscillator frequency must be a number in Hz when the source is 'Internal'.",
            )
            settings += [
                [f"/{self.devID}/extrefs/0/enable", 0],
                [f"/{self.devID}/oscs/0/freq", oscillator_frequency],
            ]

        if in_ch == 0:  # voltage input
            settings += [
                [f"/{self.devID}/sigins/0/ac", int(self.coupling == "AC")],
                [f"/{self.devID}/sigins/0/diff", int(self.input == "diff V")],
                [f"/{self.devID}/SIGINS/0/ON", 1],
                [f"/{self.devID}/SIGINS/0/AUTORANGE", int(self.auto_range)],
            ]
            self._range = self.daq.getDouble(f"/{self.devID}/sigins/0/RANGE")
        else:  # current input
            settings += [
                [f"/{self.devID}/currins/0/ON", 1],
                [f"/{self.devID}/currins/0/AUTORANGE", int(self.auto_range)],
            ]
            self._range = self.daq.getDouble(f"/{self.devID}/currins/0/RANGE")

        debug(f"Zurich Instruments MFLI: range {self._range:.2e} A|V")
        self.daq.set(settings)
        self.daq.sync()

    def reconfigure(
        self,
        parameters: dict[str, Any] | None = None,
        keys: list[str] | None = None,
    ) -> None:
        """Do not configure again when GUI parameters change during the run, as in previous versions."""

    def adapt(self) -> None:
        """Update a dynamic time constant and wait the settling time."""
        if self.use_dynamic_time_constant:
            self._update_time_constant()
        time.sleep(self.wait_time_constants * self.time_const)

    def measure(self) -> None:
        """Optimise the current range if selected, then read one sample of the demodulator."""
        if self.use_optimise_range:
            self._optimise_range()

        if self.input == "I":
            range_ = self.daq.getDouble(f"/{self.devID}/currins/0/RANGE")
        else:
            range_ = self.daq.getDouble(f"/{self.devID}/SIGINS/0/RANGE")

        if range_ != self._range:
            self._range = range_
            debug(f"Zurich Instruments MFLI: range set to {self._range:.2e} A|V")

        self.R, self.Phi = self.get_r_and_theta()

    def call(self) -> list[float]:
        """Return magnitude, phase and time constant."""
        return [self.R, self.Phi, self.time_const]

    # Communication commands, e.g. for the SweepMe! Instrument Control. They need 'connect' and work on
    # demodulator 0.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the device type and the device ID, e.g. 'MFLI dev1234'."""
        device_type = self.daq.getString(f"/{self.devID}/features/devtype")
        return f"{device_type} {self.devID}"

    @command
    def set_time_constant(self, time_constant: Seconds) -> None:
        """Set the time constant of the demodulator in s."""
        self._set_time_constant(time_constant)

    @command
    def set_oscillator_frequency(self, frequency: Hertz) -> None:
        """Set the frequency of oscillator 0 in Hz, used with the internal reference."""
        self.daq.set([[f"/{self.devID}/oscs/0/freq", float(frequency)]])
        self.daq.sync()

    @command(returns=("r", "theta"))
    def get_r_and_theta(self) -> tuple[float, float]:
        """Read one sample of the demodulator and return its magnitude R in A or V and its phase."""
        sample = self.daq.getSample(f"/{self.devID}/demods/{DEMODULATOR}/sample")
        magnitude = float(np.sqrt(sample["x"] ** 2 + sample["y"] ** 2))
        return magnitude, float(sample["phase"])

    # Helpers

    def _convert_gui_parameters(self) -> None:
        """Convert the stored GUI parameters and check them."""
        if self.slope not in FILTERS:
            msg = f"Slope '{self.slope}' is unknown. Choose one of {FILTERS}."
            raise ValueError(msg)
        self.filter_order = FILTERS.index(self.slope) + 1

        if self.reference not in ("Internal", *REFERENCE_ADCS):
            msg = f"Source '{self.reference}' is unknown. Choose one of {['Internal', *REFERENCE_ADCS]}."
            raise ValueError(msg)

        # waiting time: a number of time constants, or "auto : x" with the settle value 0 <= x < 1
        wait_input = self.wait_time_constants_string.replace(" ", "").split("auto:")  # ["", "0.99"] or ["5"]
        settle_value = self._to_float(
            wait_input[-1],
            "WaitTimeConstants must be a number of time constants or 'auto : x' with a settle value 0 <= x < 1.",
        )
        is_auto = len(wait_input) > 1
        if is_auto and 0 <= settle_value < 1:
            settle_value = self._calc_settle_time(self.filter_order, settle_value)
        self.wait_time_constants = settle_value

        # 'Auto optimise' also lowers the current range where the autorange keeps it too high
        self.auto_range = self.sensitivity.startswith("Auto")
        self.use_optimise_range = self.sensitivity == "Auto optimise" and self.input == "I"

        # time constant: a number in s, or a list "tc1 < R1 > tc2 < R2 > tc3 ..." with descending R values
        try:
            self.time_constants = np.array([float(self.time_constant_string)])
            self.use_dynamic_time_constant = False
        except ValueError:
            self._parse_dynamic_time_constants()
            self.use_dynamic_time_constant = True

    def _parse_dynamic_time_constants(self) -> None:
        """Parse a TimeConstant field like '0.1 < 1e-8 > 0.15 < 1e-9 > 0.25' into time constants and thresholds."""
        input_parts = self.time_constant_string.replace("<", "|").replace(">", "|").split("|")
        try:
            time_constants = np.array(input_parts[::2], dtype=float)
            thresholds = np.array(input_parts[1::2], dtype=float)
        except ValueError as e:
            msg = (
                f"TimeConstant '{self.time_constant_string}' is invalid. Enter a number in s or a list like "
                "'0.1 < 1e-8 > 0.15 < 1e-9 > 0.25' with time constants and descending R values."
            )
            raise ValueError(msg) from e

        # a value of R below the last threshold uses the last time constant
        self.resistance_thresholds = np.append(thresholds, [0])
        self.time_constants = np.append(time_constants, time_constants[-1])

        if not np.all(self.resistance_thresholds[:-1] >= self.resistance_thresholds[1:]):
            msg = f"The R values in TimeConstant '{self.time_constant_string}' must be descending."
            raise ValueError(msg)

    def _to_float(self, text: str, message: str) -> float:
        """Return the text as float, or raise a ValueError with the message."""
        try:
            return float(text)
        except ValueError as e:
            msg = f"Zurich Instruments MFLI {self.devID}: {message}"
            raise ValueError(msg) from e

    def _set_time_constant(self, time_constant: float) -> None:
        """Set the time constant of the demodulator in s."""
        self.daq.set([[f"/{self.devID}/demods/{DEMODULATOR}/timeconstant", float(time_constant)]])
        self.daq.sync()

    @staticmethod
    def _calc_bandwidth(time_constant: float, filter_order: int) -> float:
        """Convert the time constant to the bandwidth following section 6.2 of the MFLI manual."""
        filter_correction = [1, 0.6436, 0.5098, 0.4350, 0.3856, 0.3499, 0.3226, 0.3008]
        return filter_correction[filter_order - 1] / (2 * np.pi * time_constant)

    @staticmethod
    def _calc_settle_time(filter_order: int, settle_value: float = 0.99) -> float:
        """Return the settling time in time constants to reach the fraction settle_value of the final value."""
        times = np.linspace(0, 20, 101)  # in time constants

        response = [1 - np.exp(-times)]
        response_term, last_term = 1, 1

        for k in range(1, filter_order):
            last_term = last_term * times / k
            response_term += last_term
            response.append(1 - np.exp(-times) * response_term)

        index = np.abs(response[-1] - settle_value).argmin()
        return float(times[index])

    def _optimise_range(self) -> None:
        """Check whether the current range is really the lowest one available.

        The autorange of the instrument may keep the range too high, probably due to the variable input impedance
        of the transimpedance amplifier. The signal also changes with the range, so use this carefully.
        """
        # max and min return the signal as a fraction of the range
        max_sig = self.daq.getDouble(f"/{self.devID}/CURRINS/0/max")
        min_sig = self.daq.getDouble(f"/{self.devID}/CURRINS/0/min")
        # in principle the range can only go down below 0.1; in practice it depends on the gain
        if not abs(min_sig) < OPTIMISE_THRESHOLD and max_sig < OPTIMISE_THRESHOLD:
            return

        self.daq.setDouble(f"/{self.devID}/currins/0/range", self._range / 10)
        max_sig = self.daq.getDouble(f"/{self.devID}/CURRINS/0/max")
        min_sig = self.daq.getDouble(f"/{self.devID}/CURRINS/0/min")
        if max_sig > 1 or abs(min_sig) > 1:
            debug("Zurich Instruments MFLI: overload while optimising the range, range set back.")
            self.daq.setDouble(f"/{self.devID}/currins/0/range", self._range)
        else:
            self._range /= 10
            debug(f"Zurich Instruments MFLI: range {self._range:.2e} A")

    def _update_time_constant(self) -> None:
        """Choose the time constant from the last measured R. Misses one point, not suited for big jumps."""
        if np.isnan(self.R) or self.R == 0:
            return  # no measurement yet

        previous = self.time_const
        index = np.where(self.resistance_thresholds < self.R)[0][0]
        self.time_const = float(self.time_constants[index])

        if previous != self.time_const:
            self._set_time_constant(self.time_const)
