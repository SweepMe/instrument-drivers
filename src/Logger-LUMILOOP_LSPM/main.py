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
# * Instrument: LUMILOOP LSPM


"""SweepMe! driver for the LUMILOOP LSPM power meter, via the LUMILOOP TCP server."""

# Open question: how to distinguish LSPM 1.x and LSPM 2.x devices that have the same serial number

from __future__ import annotations

import time
from typing import Annotated, Any

import numpy as np
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# What the communication commands take and answer
MeterIndex = Annotated[int, Selector()]
Hertz = Annotated[float, Unit("Hz")]
DecibelMilliwatts = Annotated[float, Unit("dBm")]
DegreesCelsius = Annotated[float, Unit("°C")]
# The operation modes the driver offers, described in the LSPM user manual
SystemMode = Annotated[int, Range(0, 3)]

# Mode option -> operation mode of the power meter
MODES: dict[str, int] = {"0": 0, "1": 1, "2": 2, "3": 3}

# Number of channel check boxes the GUI offers
CHANNEL_COUNT = 3

# Highest relative difference between a frequency set and the one read back
FREQUENCY_TOLERANCE = 1e-6

# Highest number of entries read from the error queue at once
MAX_ERRORS = 100


class Device(EmptyDevice):
    """Driver for the LUMILOOP LSPM power meter, using the TCP server of the LUMILOOP software.

    The user documentation is in doc/description.md.
    """

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "LSPM"

        self.variables = ["Power 1"]
        self.units = ["dBm"]
        self.plottype = [True]
        self.savetype = [True]

        self.port_manager = True
        self.port_types = ["TCPIP"]  # could be extended to SOCKET to circumvent use of VISA runtime

        self.port_properties = {
            "TCPIP_EOLwrite": "\n",
            "TCPIP_EOLread": "\n",
            "timeout": 2,
        }

        self._verbose_mode = False

        # GUI parameters
        self.gui_parameters: dict[str, Any] = {}
        self.sn: str = ""
        self.channels: dict[int, bool] = {1: True, 2: False, 3: False}
        self.all_channel_indices: list[int] = [0]

        # Converted GUI parameters
        self.serial_number: int = -1
        self.mode: int = 0
        self.frequency: float = 1e9
        self.lhfrequency: float = 1e9

        # Instrument state
        self.pm_index: int = -1
        self.max_frequency: float = float("nan")
        self.min_frequency: float = float("nan")
        self.results: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Serial number": "",  # could be also changed to serial number for correct identification
            "Channel 1": True,
            "Channel 2": False,
            "Channel 3": False,
            "Compensation frequency in Hz": "1e9",
            "Mode": list(MODES),
            "Crossover frequency in Hz (Mode 1)": "1e9",
            # "Automatic video bandwidth": True,
            # "Video bandwidth in Hz": "3e6",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections and set the returned variables of the selected channels."""
        self.gui_parameters = parameters

        self.sn = str(parameters.get("Serial number", "")).strip()
        self.channels = {i: bool(parameters.get(f"Channel {i}", i == 1)) for i in range(1, CHANNEL_COUNT + 1)}
        self.all_channel_indices = [i - 1 for i in self.channels if self.channels[i]]

        self.variables = [f"Power {i}" for i in self.channels if self.channels[i]]
        self.units = ["dBm" for i in self.channels if self.channels[i]]
        self.plottype = [True for i in self.channels if self.channels[i]]
        self.savetype = [True for i in self.channels if self.channels[i]]

    def initialize(self) -> None:
        """Select the power meter by its serial number and wait until it is ready."""
        # The serial number is needed here already, as it selects the power meter before configure() runs
        self.serial_number = self._get_serial_number()

        self.get_identification()
        self.clear()
        self.get_status_byte()
        self.is_operation_complete()
        self.get_meter_count()  # works, but maybe needs latest TCP server

        self.set_meter_serial_number(index=self.serial_number, serial_number=self.serial_number)
        self.pm_index = self.serial_number

        if self._verbose_mode:
            self._debug_meter_infos(self.pm_index)

        if not self._wait_until_system_ready():
            return

        if not self.get_meter_ready(self.pm_index):
            msg = (
                "Meter is not ready. This can happen if parameters are not set correctly in a previous run. "
                "Please check with LUMILOOP GUI application whether parameters like crossover frequency or "
                "compensation frequency are in the correct range."
            )
            raise RuntimeError(msg)

        number_channels = self.get_meter_channels(self.pm_index)
        for i in self.channels:
            if self.channels[i] and i > number_channels:
                msg = f"The LSPM has only {number_channels} channels. Please uncheck channel {i}."
                raise ValueError(msg)

        self.check_for_error()

    def deinitialize(self) -> None:
        """Read the error queue of the TCP server."""
        self.check_for_error()

    def configure(self) -> None:
        """Convert the GUI parameters and set mode, compensation and crossover frequency."""
        self.mode = self._get_mode()
        self.frequency = self._get_frequency("Compensation frequency in Hz")
        self.lhfrequency = self._get_frequency("Crossover frequency in Hz (Mode 1)")

        # Mode
        self.set_system_mode(self.pm_index, self.mode)
        mode = self.get_system_mode(self.pm_index)
        if mode != self.mode:
            msg = f"Unable to set the mode to {self.mode}, the power meter reports mode {mode}."
            raise RuntimeError(msg)

        self.max_frequency = self.get_maximum_frequency(self.pm_index)
        self.min_frequency = self.get_minimum_frequency(self.pm_index)

        if not self.min_frequency <= self.frequency <= self.max_frequency:
            msg = (
                f"The compensation frequency {self.frequency} Hz is outside the calibration range of "
                f"{self.min_frequency} Hz to {self.max_frequency} Hz."
            )
            raise ValueError(msg)

        # Compensation frequency
        self._set_and_check_frequency(self.frequency)

        if mode == 1:
            # Low-high crossover frequency
            old_frequency = self.get_LHfrequency(self.pm_index)
            self.set_LHfrequency(self.pm_index, self.lhfrequency)
            frequency = self.get_LHfrequency(self.pm_index)
            if abs(frequency - self.lhfrequency) / self.lhfrequency > FREQUENCY_TOLERANCE:
                msg = (
                    f"Unable to set the crossover frequency to {self.lhfrequency} Hz, the power meter reports "
                    f"{frequency} Hz."
                )
                raise RuntimeError(msg)

            # if the meter is not ready after changing the crossover frequency, an exception is raised
            # and the old crossover frequency is restored.
            if not self.get_meter_ready(self.pm_index):
                self.set_LHfrequency(self.pm_index, old_frequency)
                msg = (
                    f"Unable to set the crossover frequency to {self.lhfrequency} Hz: the meter is not ready with "
                    f"it. The previous crossover frequency {old_frequency} Hz was restored."
                )
                raise RuntimeError(msg)

        self.set_automatic_video_bandwidth(self.pm_index, True)

        # Triggering
        # can be implemented here

        # Sweep times
        # can be implemented here

        self.check_for_error()

    def reconfigure(self, parameters: dict[str, Any], keys: list[str]) -> None:
        """Set a compensation frequency that changed during the run."""
        if "Compensation frequency in Hz" in keys:
            new_frequency = self._to_frequency(
                parameters.get("Compensation frequency in Hz", ""),
                "Compensation frequency in Hz",
            )
            self._set_and_check_frequency(new_frequency)

    def measure(self) -> None:
        """Read the power of all channels."""
        self.results = self.get_meter_power(self.pm_index)  # retrieves all power values from 1st device

    def call(self) -> list[float]:
        """Return the power of the selected channels."""
        return list(np.array(self.results)[self.all_channel_indices])

    # --- Helpers of the semantic functions ---

    def _get_serial_number(self) -> int:
        """Return the serial number entered in the GUI."""
        if self.sn in ["", "-1"]:
            msg = "Please enter the serial number of the LSPM in the field 'Serial number'."
            raise ValueError(msg)
        try:
            return int(self.sn)
        except ValueError:
            msg = f"The serial number must be a whole number, not '{self.sn}'."
            raise ValueError(msg) from None

    def _wait_until_system_ready(self) -> bool:
        """Wait until the system is ready, e.g. the temperature has settled; return False if the run was stopped."""
        if self.is_system_ready(self.pm_index):
            return True

        msg = (
            "LUMILOOP LSPM: System not ready. Waiting until the temperature is reached. "
            "The measurement starts once the temperature is ok.\n"
            "You can close this message box now."
        )
        debug(msg)
        self.message_box(msg, blocking=False)

        while True:
            time.sleep(0.5)
            if self.is_run_stopped():
                return False
            if self.is_system_ready(self.pm_index):
                return True

    def _get_mode(self) -> int:
        """Return the operation mode selected in the GUI."""
        label = str(self.gui_parameters.get("Mode", "0"))
        if label not in MODES:
            msg = f"Mode '{label}' is not supported. Choose one of {', '.join(MODES)}."
            raise ValueError(msg)
        return MODES[label]

    def _get_frequency(self, key: str) -> float:
        """Return the frequency in Hz entered in the GUI field key."""
        return self._to_frequency(self.gui_parameters.get(key, "1e9"), key)

    @staticmethod
    def _to_frequency(text: object, key: str) -> float:
        """Convert the text of the GUI field key into a frequency in Hz."""
        try:
            return float(text)
        except (TypeError, ValueError):
            msg = f"'{key}' must be a number, not '{text}'."
            raise ValueError(msg) from None

    def _set_and_check_frequency(self, frequency: float) -> None:
        """Set the compensation frequency, check the read-back and the error queue."""
        self.set_frequency(self.pm_index, frequency)
        read_back = self.get_frequency(self.pm_index)
        if abs(read_back - frequency) / frequency > FREQUENCY_TOLERANCE:
            msg = f"Unable to set the compensation frequency to {frequency} Hz, the power meter reports {read_back} Hz."
            raise RuntimeError(msg)

        self.check_for_error()

    def _debug_meter_infos(self, pm_index: int) -> None:
        """Write the properties of the power meter to the debug log."""
        debug(f"Properties of Power meter {pm_index}:")
        debug(f"  Version: {self.get_meter_version(pm_index)}")
        debug(f"  Model: {self.get_meter_model(pm_index)}")
        debug(f"  Firmware: {self.get_meter_firmware(pm_index)}")
        debug(f"  SN: {self.get_meter_serial_number(pm_index)}")
        debug(f"  Maker: {self.get_meter_maker(pm_index)}")
        debug(f"  Meter ready: {self.get_meter_ready(pm_index)}")
        debug(f"  Cold temperature in °C: {self.get_cold_temperature(pm_index)}")
        debug(f"  Hot temperature in °C: {self.get_hot_temperature(pm_index)}")
        # get_meter_channels cannot be used if the meter is not ready

    # check_driver: ignore DC004 - a helper of the semantic functions that raises, not a command
    def check_for_error(self) -> None:
        """Check for errors and raise an exception if any are found."""
        errors = self.get_all_errors()
        for msg in errors:
            debug(msg)
        if len(errors) > 0:
            msg = f"LUMILOOP LSPM reports an error: {errors[0]}"
            raise RuntimeError(msg)

    # --- Communication commands ---

    @command(returns=("errors",), reads="state", composite=True)
    def get_all_errors(self) -> list[str]:
        """Read all entries of the error queue."""
        errors = []
        for _ in range(MAX_ERRORS):
            msg = self.get_error()
            if "No error" in msg:
                break
            errors.append(msg)
        return errors

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the TCP server (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST); not supported by the TCP server yet."""
        self.port.write("*RST")

    @command
    def clear(self) -> None:
        """Clear the error queue (*CLS)."""
        self.port.write("*CLS")

    @command(returns=("status_byte",), reads="state")
    def get_status_byte(self) -> int:
        """Return the status byte (*STB?)."""
        return int(self.port.query("*STB?"))

    @command(returns=("operation_complete",), reads="state")
    def is_operation_complete(self) -> int:
        """Return 1 if all pending operations are complete (*OPC?)."""
        return int(self.port.query("*OPC?"))

    @command(returns=("system_ready",), reads="state")
    def is_system_ready(self, index: MeterIndex) -> bool:
        """Return whether the system is ready, e.g. whether the temperature has settled."""
        return bool(int(self.port.query(f":SYST:RDY? {index}")))

    @command(returns=("error",), reads="state")
    def get_error(self) -> str:
        """Return the oldest entry of the error queue."""
        return self.port.query(":SYST:ERR?")

    @command(returns=("error_count",), reads="state")
    def get_error_count(self) -> int:
        """Return the number of entries in the error queue."""
        return int(self.port.query(":SYST:ERR:COUN?"))

    @command(returns=("meter_count",), reads="state")
    def get_meter_count(self) -> int:
        """Return the number of power meters the TCP server knows."""
        return int(self.port.query(":SYST:COU?"))

    @command
    def set_meter_serial_number(self, index: MeterIndex, serial_number: int) -> None:
        """Address the power meter with this serial number by the index in the following commands."""
        self.port.write(f":MPM:SER {serial_number}, {index}")

    @command(returns=("serial_number",), reads="setpoint")
    def get_meter_serial_number(self, index: MeterIndex) -> int:
        """Return the serial number of the power meter."""
        return int(self.port.query(f":MEAS:SER? {index}"))

    @command(returns=("maker",), reads="state")
    def get_meter_maker(self, index: MeterIndex) -> str:
        """Return the maker of the power meter."""
        return self.port.query(f":SYST:MAK? {index}")

    @command(returns=("model",), reads="state")
    def get_meter_model(self, index: MeterIndex) -> str:
        """Return the model of the power meter."""
        return self.port.query(f":SYST:DEV? {index}")

    @command(returns=("version",), reads="state")
    def get_meter_version(self, index: MeterIndex) -> str:
        """Return the hardware version of the power meter."""
        return self.port.query(f":SYST:VERS? {index}")

    @command(returns=("firmware",), reads="state")
    def get_meter_firmware(self, index: MeterIndex) -> str:
        """Return the firmware version of the power meter."""
        return self.port.query(f":SYST:FVERS? {index}")

    @command(returns=("meter_mode",), reads="state")
    def get_meter_mode(self, index: MeterIndex) -> int:
        """Return the measurement mode of the power meter (:MEAS:MOD?)."""
        return int(self.port.query(f":MEAS:MOD? {index}"))

    @command(returns=("meter_ready",), reads="state")
    def get_meter_ready(self, index: MeterIndex) -> bool:
        """Return whether the power meter is ready to measure."""
        return bool(int(self.port.query(f":MEAS:RDY? {index}")))

    @command(returns=("power",))
    def get_meter_power(self, index: MeterIndex) -> list[DecibelMilliwatts]:
        """Measure the power of all channels of the power meter."""
        answer = self.port.query(f":MEAS:ALL? {index}")
        return list(map(float, answer.split(",")))

    @command(returns=("channel_count",), reads="state")
    def get_meter_channels(self, index: MeterIndex) -> int:
        """Return the number of channels of the power meter."""
        return int(self.port.query(f"SYST:CHAN? {index}"))

    @command
    def set_system_mode(self, index: MeterIndex, system_mode: SystemMode) -> None:
        """Set the operation mode of the power meter; mode 1 switches the detectors at the crossover frequency."""
        self.port.write(f":SYST:MOD {system_mode}, {index}")

    @command(returns=("system_mode",), reads="setpoint")
    def get_system_mode(self, index: MeterIndex) -> int:
        """Return the operation mode of the power meter."""
        return int(self.port.query(f":SYST:MOD? {index}"))

    @command
    def set_frequency(self, index: MeterIndex, compensation_frequency: Hertz) -> None:
        """Set the compensation frequency at which the frequency dependent calibration is applied."""
        self.port.write(f":SYST:FREQ {compensation_frequency}, {index}")

    @command(returns=("compensation_frequency",), reads="setpoint")
    def get_frequency(self, index: MeterIndex) -> Hertz:
        """Return the compensation frequency of the power meter."""
        return float(self.port.query(f":SYST:FREQ? {index}"))

    @command(returns=("minimum_frequency",), reads="state")
    def get_minimum_frequency(self, index: MeterIndex) -> Hertz:
        """Return the lowest compensation frequency of the calibration."""
        return float(self.port.query(f":SYST:FREQ:MIN? {index}"))

    @command(returns=("maximum_frequency",), reads="state")
    def get_maximum_frequency(self, index: MeterIndex) -> Hertz:
        """Return the highest compensation frequency of the calibration."""
        return float(self.port.query(f":SYST:FREQ:MAX? {index}"))

    @command
    def set_LHfrequency(self, index: MeterIndex, crossover_frequency: Hertz) -> None:  # noqa: N802
        """Set the low-high crossover frequency at which mode 1 switches the detectors."""
        self.port.write(f":SYST:LHF {crossover_frequency}, {index}")

    @command(returns=("crossover_frequency",), reads="setpoint")
    def get_LHfrequency(self, index: MeterIndex) -> Hertz:  # noqa: N802
        """Return the low-high crossover frequency of the power meter."""
        return float(self.port.query(f":SYST:LHF? {index}"))

    @command(returns=("cold_temperature",))
    def get_cold_temperature(self, index: MeterIndex) -> DegreesCelsius:
        """Measure the cold temperature of the power meter."""
        return float(self.port.query(f":MEAS:TC? {index}"))

    @command(returns=("hot_temperature",))
    def get_hot_temperature(self, index: MeterIndex) -> DegreesCelsius:
        """Measure the hot temperature of the power meter."""
        return float(self.port.query(f":MEAS:TH? {index}"))

    @command
    def set_automatic_video_bandwidth(self, index: MeterIndex, automatic_video_bandwidth: bool) -> None:
        """Switch the automatic video bandwidth on or off."""
        self.port.write(f":MEAS:AUTOVBW {int(automatic_video_bandwidth)}, {index}")

    @command(returns=("automatic_video_bandwidth",), reads="setpoint")
    def is_automatic_video_bandwidth(self, index: MeterIndex) -> int:
        """Return 1 if the automatic video bandwidth is on, else 0."""
        return int(self.port.query(f":MEAS:AUTOVBW? {index}"))

    @command
    def set_video_bandwidth(self, index: MeterIndex, video_bandwidth: Hertz) -> None:
        """Set the video bandwidth of the power meter."""
        self.port.write(f":MEAS:VBW {video_bandwidth}, {index}")

    @command(returns=("video_bandwidth",), reads="setpoint")
    def get_video_bandwidth(self, index: MeterIndex) -> Hertz:
        """Return the video bandwidth of the power meter."""
        return float(self.port.query(f":MEAS:VBW? {index}"))
