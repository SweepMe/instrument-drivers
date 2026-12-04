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
# * Module: Spectrometer
# * Instrument: Ocean Optics USB4000

"""SweepMe! driver for Ocean Optics USB4000 and similar spectrometers, using the vendored python-seabreeze library."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

import numpy as np
import seabreeze.spectrometers as sb
from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Seconds = Annotated[float, Unit("s")]

# GUI label -> sweep mode; the GUI offers the keys
SWEEP_MODES: dict[str, str] = {
    "None": "None",
    "Integration time in s": "Integration time",
}

# labels of earlier versions, still accepted from saved sequences
LEGACY_SWEEP_MODES: dict[str, str] = {
    "Integration time [s]": "Integration time",
}

# The trigger options are offered and checked, but not sent to the spectrometer.
TRIGGERS: dict[str, str] = {
    "Internal": "Internal",
    "External Rising": "External Rising",
    "External Falling": "External Falling",
}

# Longest integration time in s the driver uses, per model; other models use DEFAULT_INTEGRATION_TIME_MAX.
INTEGRATION_TIME_MAXIMA: dict[str, float] = {
    "USB4000": 10.0,
    "USB2000PLUS": 5.0,
}
DEFAULT_INTEGRATION_TIME_MAX = 10.0

CALIBRATION_FILE_EXTENSION = ".IrradCal"
"""Ocean Optics irradiance calibration files, e.g. USB4F05021_040309.IrradCal."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for Ocean Optics spectrometers of the USB4000 family, using python-seabreeze."""

    def __init__(self) -> None:
        """Define the returned variables and the default values of the parameters."""
        super().__init__()

        self.shortname = "USBxxxx"

        self.variables = ["Wavelength", "Intensity", "Integration time"]
        self.units = ["nm", "µJ", "s"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        self.calibrationfolder = self.get_folder("CALIBRATIONS")

        # GUI parameters, converted in configure()
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.sweep_mode: str = "None"  # the GUI label
        self.sweep_quantity: str = "None"  # what apply() sets, from configure()
        self.calibration: str = ""
        self.trigger: str = "Internal"

        self.integration_time: float = 0.1  # in s
        self.integration_time_automatic: bool = False
        self.integration_time_automatic_max: float = DEFAULT_INTEGRATION_TIME_MAX  # in s
        self.average: int = 1
        self.trigger_delay: float = 0.0  # in s

        # the seabreeze Spectrometer object and what connect() reads from it
        self.spectrometer: Any = None
        self.integration_time_min: float = 0.0  # in s
        self.integration_time_max: float = DEFAULT_INTEGRATION_TIME_MAX  # in s
        self.correct_dark_counts: bool = False
        self.correct_nonlinearity: bool = False

        self.wavelengths: np.ndarray = np.array([])
        self.calibration_array: np.ndarray = np.array([])
        self.spectrum: np.ndarray = np.array([])

    # check_driver: ignore DC004 - a hook of the Spectrometer module, which fills the Port field with it
    def find_ports(self) -> list[str]:
        """Return the spectrometers python-seabreeze finds."""
        ports = [str(spec) for spec in sb.list_devices()]

        if len(ports) == 0:
            self.message_box(
                "No spectrometer found. Please make sure it is connected and the hardware driver is installed.",
            )

        return ports

    # check_driver: ignore DC004 - a hook of the Spectrometer module, which fills the Calibration field with it
    def get_calibrationfile_properties(self, port: str = "") -> tuple[list[str], list[str]]:
        """Return the file extensions and the serial number a calibration file of the spectrometer must have."""
        # The port looks like '<SeaBreezeDevice USB4000:USB4F05021>'; the serial number follows the colon.
        serial_number = str(port[str(port).find(":") + 1 : -1])

        if serial_number == "":
            serial_number = "noserialnumber"

        return [CALIBRATION_FILE_EXTENSION], [serial_number]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Trigger": list(TRIGGERS),
            "SweepMode": list(SWEEP_MODES),
            "IntegrationTime": 0.1,
            "Average": 1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and checks them."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.calibration = parameters.get("Calibration", "")
        self.trigger = parameters.get("Trigger", "Internal")

        # without a calibration file, the intensities are counts
        if self.calibration in ("", "None"):
            self.units = ["nm", "", "s"]
        else:
            self.units = ["nm", "µJ", "s"]

    def connect(self) -> None:
        """Open the spectrometer selected as port, or reuse it if another driver instance has opened it."""
        for device in sb.list_devices():
            if str(device) == self.port_string:
                if self.port_string in self.device_communication:
                    self.spectrometer = self.device_communication[self.port_string]
                else:
                    self.spectrometer = sb.Spectrometer(device)
                    self.device_communication[self.port_string] = self.spectrometer

        if self.spectrometer is None:
            msg = f"Cannot connect to spectrometer '{self.port_string}'. Use 'Find ports' to list the connected ones."
            raise ConnectionError(msg)

        self.integration_time_max = INTEGRATION_TIME_MAXIMA.get(self.spectrometer.model, DEFAULT_INTEGRATION_TIME_MAX)
        self.integration_time_min = self.get_integration_time_limits()[0]

        # python-seabreeze refuses a correction the spectrometer has no data for
        self.correct_dark_counts = bool(self.spectrometer._dp)  # noqa: SLF001 - seabreeze has no public flag
        self.correct_nonlinearity = bool(self.spectrometer._nc)  # noqa: SLF001 - seabreeze has no public flag

    def disconnect(self) -> None:
        """Close the spectrometer if this driver instance or another one opened it."""
        if self.port_string in self.device_communication:
            try:
                self.spectrometer.close()
            except Exception as e:
                debug(f"Closing the spectrometer failed: {e}")
            finally:
                del self.device_communication[self.port_string]

    def configure(self) -> None:
        """Convert and check the GUI values, set the integration time and load the calibration file."""
        self.sweep_quantity = lookup({**SWEEP_MODES, **LEGACY_SWEEP_MODES}, "Sweep mode", self.sweep_mode)
        lookup(TRIGGERS, "Trigger", self.trigger)

        self.integration_time = float(self.gui_parameters.get("IntegrationTime", 0.1))
        self.integration_time_automatic = bool(self.gui_parameters.get("IntegrationTimeAutomatic", False))
        self.integration_time_automatic_max = float(
            self.gui_parameters.get("IntegrationTimeMax", DEFAULT_INTEGRATION_TIME_MAX),
        )
        self.trigger_delay = float(self.gui_parameters.get("TriggerDelay", 0.0))

        self.average = int(self.gui_parameters.get("Average", 1))
        if self.average < 1:
            msg = f"Average must be at least 1, not {self.average}."
            raise ValueError(msg)

        if self.integration_time_automatic:
            self.integration_time_automatic_max = min(self.integration_time_automatic_max, self.integration_time_max)

        self.integration_time = self.limit_integration_time(self.integration_time)
        self.set_integration_time(self.integration_time)

        self.wavelengths = self.get_wavelengths()

        if self.calibration not in ("", "None"):
            calibration_file = str(Path(self.calibrationfolder) / self.calibration)
            if not calibration_file.endswith(CALIBRATION_FILE_EXTENSION):
                calibration_file += CALIBRATION_FILE_EXTENSION

            irradiance_calibration = np.loadtxt(calibration_file, skiprows=9)  # Ocean Optics file
            self.calibration_array = irradiance_calibration[:, 1]
        else:
            self.calibration_array = np.ones(self.spectrometer.pixels)

        if self.spectrometer.pixels != len(self.calibration_array):
            msg = (
                f"The calibration file has {len(self.calibration_array)} pixels, but the spectrometer has "
                f"{self.spectrometer.pixels}. Check your calibration file."
            )
            raise ValueError(msg)

    def apply(self) -> None:
        """Set the integration time if it is swept."""
        if self.sweep_quantity == "Integration time":
            try:
                integration_time = float(self.value)
            except ValueError:
                msg = f"The integration time must be a number in s, not '{self.value}'."
                raise ValueError(msg) from None

            self.integration_time = self.limit_integration_time(integration_time)
            self.set_integration_time(self.integration_time)

    def call(self) -> list[Any]:
        """Acquire and average the spectra, and return wavelengths, intensities and integration time."""
        self.spectrum = np.zeros(len(self.wavelengths))

        for _ in range(self.average):
            self.spectrum += np.array(self.get_intensities(self.correct_dark_counts, self.correct_nonlinearity))

            if float("inf") in self.spectrum:
                # Some spectrometers send an array of inf -inf inf -inf ... although they have nonlinearity
                # coefficients. Switching the nonlinearity correction off solves it, at the price of not applying it.
                self.correct_nonlinearity = False
                self.spectrum = np.array(self.get_intensities(self.correct_dark_counts, self.correct_nonlinearity))

        self.spectrum = self.spectrum / self.average * self.calibration_array

        return [self.wavelengths, self.spectrum, self.integration_time]

    # check_driver: ignore DC004 - a hook of the Spectrometer module, which needs an ndarray back
    def get_wavelengths(self) -> np.ndarray:
        """Return the wavelengths in nm at which the spectrum is measured."""
        self.wavelengths = self.spectrometer.wavelengths()
        return self.wavelengths

    # check_driver: ignore DC004 - the hook of older Spectrometer module versions
    def read_Wavelengths(self) -> np.ndarray:  # noqa: N802
        """Return the wavelengths in nm; for older versions of the Spectrometer module."""
        return self.get_wavelengths()

    # check_driver: ignore DC004 - a helper of the semantic functions, not a command
    def limit_integration_time(self, integration_time: float) -> float:
        """Return the integration time in s, limited to what the driver allows for the connected model."""
        limited = min(max(integration_time, self.integration_time_min), self.integration_time_max)
        if limited != integration_time:
            debug(f"Integration time {integration_time} s is limited to {limited} s.")
        return limited

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return model and serial number of the spectrometer."""
        return f"{self.spectrometer.model} {self.spectrometer.serial_number}"

    @command
    def set_integration_time(self, integration_time: Seconds) -> None:
        """Set the integration time; it must lie within the limits the driver allows for the connected model."""
        if not self.integration_time_min <= integration_time <= self.integration_time_max:
            msg = (
                f"Integration time {integration_time} s is out of range. Choose a value from "
                f"{self.integration_time_min} s to {self.integration_time_max} s."
            )
            raise ValueError(msg)
        self.spectrometer.integration_time_micros(integration_time * 1e6)

    @command(returns=("minimum_integration_time", "maximum_integration_time"), reads="state")
    def get_integration_time_limits(self) -> tuple[Seconds, Seconds]:
        """Return the shortest and longest integration time the spectrometer supports."""
        minimum, maximum = self.spectrometer.integration_time_micros_limits
        return minimum / 1e6, maximum / 1e6

    @command(returns=("intensity",))
    def get_intensities(self, correct_dark_counts: bool = False, correct_nonlinearity: bool = False) -> list[float]:
        """Acquire one spectrum and return its intensities, optionally corrected for dark counts and nonlinearity."""
        intensities = self.spectrometer.intensities(
            correct_dark_counts=correct_dark_counts,
            correct_nonlinearity=correct_nonlinearity,
        )
        return np.asarray(intensities, dtype=float).tolist()
