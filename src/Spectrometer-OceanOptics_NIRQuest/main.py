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

# SweepMe! driver
# * Module: Spectrometer
# * Instrument: Ocean Optics NIRQuest

"""SweepMe! driver for Ocean Optics NIRQuest spectrometers, using the seabreeze library."""

from __future__ import annotations

import os
from typing import Annotated, Any

import numpy as np
from pysweepme.commands import Elements, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.FolderManager import addFolderToPATH

addFolderToPATH()

import seabreeze.spectrometers as sb  # noqa: E402

Seconds = Annotated[float, Unit("s")]
Celsius = Annotated[float, Unit("°C")]
Nanometers = Annotated[float, Unit("nm")]
NanometerArray = Annotated[np.ndarray, Elements(Nanometers)]

# GUI label -> internal sweep mode; the labels are stored in saved sequences and must not change
SWEEP_MODES: dict[str, str] = {
    "None": "None",
    "Integration time [s]": "Integration time",
}

TRIGGER_MODES: list[str] = ["Internal", "External Rising", "External Falling"]

# model -> maximum integration time in s; other models use DEFAULT_INTEGRATION_TIME_MAX
INTEGRATION_TIME_MAX: dict[str, float] = {
    "USB4000": 10.0,
    "USB2000PLUS": 5.0,
    "USB2000": 30.0,
}
DEFAULT_INTEGRATION_TIME_MAX = 10.0

CALIBRATION_FILE_EXTENSION = ".IrradCal"


class Device(EmptyDevice):
    """Ocean Optics NIRQuest spectrometer."""

    def __init__(self) -> None:
        """Initialize the driver."""
        super().__init__()

        self.shortname = "NIRQuest"

        self.variables = ["Wavelength", "Intensity", "Integration time", "Temperature"]
        self.units = ["nm", "uJ", "s", "K"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.calibrationfolder = self.get_folder("CALIBRATIONS")

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.sweep_mode: str = "None"
        self.automatic: bool = False
        self.calibration: str = ""
        self.trigger_type: str = "Internal"

        self.integration_time: float = 0.1
        self.integration_time_automatic_max: float = 10.0
        self.average: int = 1
        self.trigger_delay: float = 0.0

        self.spectrometer: Any = None
        self.model: str = ""
        self.integration_time_min: float = 0.0
        self.integration_time_max: float = DEFAULT_INTEGRATION_TIME_MAX
        self.wavelengths: np.ndarray = np.array([])
        self.calibration_array: np.ndarray = np.array([])

    def find_ports(self) -> list[str]:
        """Return the spectrometers found by seabreeze."""
        return [str(spec) for spec in sb.list_devices()]

    # check_driver: ignore DC004 - a hook of the Spectrometer module
    def get_calibrationfile_properties(self, port: str = "") -> tuple[list[str], list[str]]:
        """Return the calibration file extensions and the serial number the file name must contain.

        Exemplary calibration file: USB4F05021_040309.IrradCal
        """
        serial_number = str(port[str(port).find(":") + 1 : -1])
        if serial_number == "":
            serial_number = "noserialnumber"
        return [CALIBRATION_FILE_EXTENSION], [serial_number]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Trigger": TRIGGER_MODES,
            "SweepMode": ["None", "Integration time [s]"],
            "IntegrationTime": 0.1,
            "Average": 1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and checks them."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.automatic = parameters.get("IntegrationTimeAutomatic", False)
        self.calibration = parameters.get("Calibration", "")
        self.trigger_type = parameters.get("Trigger", "Internal")

    def connect(self) -> None:
        """Open the spectrometer selected as port."""
        self.spectrometer = None
        for spec in sb.list_devices():
            if str(spec) == self.port_string:
                self.spectrometer = sb.Spectrometer(spec)

        if self.spectrometer is None:
            msg = f"Cannot connect to spectrometer '{self.port_string}'."
            raise ConnectionError(msg)

    def disconnect(self) -> None:
        """Close the spectrometer."""
        if self.spectrometer is not None:
            self.spectrometer.close()

    def initialize(self) -> None:
        """Read the model and the integration time limits."""
        self.model = self.get_model()
        self.integration_time_max = INTEGRATION_TIME_MAX.get(self.model, DEFAULT_INTEGRATION_TIME_MAX)
        self.integration_time_min = self.get_minimum_integration_time()

    def configure(self) -> None:
        """Convert and check the GUI values, set the integration time and load the calibration."""
        if self.sweep_mode not in SWEEP_MODES:
            msg = f"Sweep mode '{self.sweep_mode}' is not supported. Choose one of {list(SWEEP_MODES)}."
            raise ValueError(msg)

        self.integration_time = float(self.gui_parameters.get("IntegrationTime", 0.1))
        self.integration_time_automatic_max = float(self.gui_parameters.get("IntegrationTimeMax", 10.0))
        self.trigger_delay = float(self.gui_parameters.get("TriggerDelay", 0.0))

        self.average = int(self.gui_parameters.get("Average", 1))
        if self.average < 1:
            msg = f"Average must be at least 1, not {self.average}."
            raise ValueError(msg)

        if self.automatic and self.integration_time_automatic_max > self.integration_time_max:
            self.integration_time_automatic_max = self.integration_time_max

        self.apply_integration_time()

        self.get_wavelengths()

        if self.calibration != "":
            calibration_file = self.calibrationfolder + os.sep + self.calibration
            if not calibration_file.endswith(CALIBRATION_FILE_EXTENSION):
                calibration_file += CALIBRATION_FILE_EXTENSION
            irradiance_calibration = np.loadtxt(calibration_file, skiprows=9)  # Ocean Optics file
            self.calibration_array = irradiance_calibration[:, 1]
        else:
            self.calibration_array = np.ones(self.get_pixel_count())

        pixel_count = self.get_pixel_count()
        if pixel_count != len(self.calibration_array):
            msg = (
                f"The calibration file has {len(self.calibration_array)} values, but the spectrometer has "
                f"{pixel_count} pixels. Check your calibration file."
            )
            raise ValueError(msg)

    def apply(self) -> None:
        """Set the integration time if it is swept."""
        if SWEEP_MODES[self.sweep_mode] == "Integration time":
            try:
                self.integration_time = float(self.value)
            except (TypeError, ValueError) as e:
                msg = f"Integration time '{self.value}' is not a number. Changing the integration time is required."
                raise ValueError(msg) from e
            self.apply_integration_time()

    def call(self) -> list[Any]:
        """Return wavelengths, the averaged and calibrated spectrum, the integration time and the temperature."""
        spectrum = np.zeros(len(self.wavelengths))
        for _ in range(self.average):
            spectrum += np.array(self.get_intensities())
        spectrum = spectrum / self.average * self.calibration_array

        temperature = self.get_temperature() + 273.15

        return [self.wavelengths, spectrum, self.integration_time, temperature]

    # check_driver: ignore DC004 - a hook of the Spectrometer module, which needs an ndarray back
    def get_wavelengths(self) -> np.ndarray:
        """Read and return the wavelengths at which the spectrum is measured."""
        self.wavelengths = self.get_wavelength_axis()
        return self.wavelengths

    # check_driver: ignore DC004 - the hook of older Spectrometer module versions
    def read_Wavelengths(self) -> np.ndarray:  # noqa: N802
        """For compatibility with older versions of the Spectrometer module."""
        return self.get_wavelengths()

    def apply_integration_time(self) -> None:
        """Clip the integration time to the limits and set it."""
        self.integration_time = max(self.integration_time, self.integration_time_min)
        self.integration_time = min(self.integration_time, self.integration_time_max)
        self.set_integration_time(self.integration_time)

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return model and serial number of the spectrometer."""
        return f"{self.spectrometer.model},{self.spectrometer.serial_number}"

    @command(returns=("model",), reads="state")
    def get_model(self) -> str:
        """Return the model name of the spectrometer."""
        return str(self.spectrometer.model)

    @command(returns=("pixel_count",), reads="state")
    def get_pixel_count(self) -> int:
        """Return the number of pixels of the spectrometer."""
        return int(self.spectrometer.pixels)

    @command(returns=("minimum_integration_time",), reads="state")
    def get_minimum_integration_time(self) -> Seconds:
        """Return the minimum integration time of the spectrometer in s."""
        return self.spectrometer.integration_time_micros_limits[0] / 1e6

    @command
    def set_integration_time(self, integration_time: Seconds) -> None:
        """Set the integration time in s; seabreeze takes whole microseconds."""
        self.spectrometer.integration_time_micros(round(integration_time * 1e6))

    @command(returns=("wavelength",), reads="state")
    def get_wavelength_axis(self) -> NanometerArray:
        """Return the wavelengths of the pixels in nm."""
        return np.array(self.spectrometer.wavelengths())

    @command(returns=("intensity",))
    def get_intensities(self) -> np.ndarray:
        """Acquire one spectrum, corrected for nonlinearity but not for dark counts."""
        return np.array(self.spectrometer.intensities(correct_dark_counts=False, correct_nonlinearity=True))

    @command(returns=("temperature",))
    def get_temperature(self) -> Celsius:
        """Return the temperature of the thermoelectric cooler in °C."""
        return float(self.spectrometer.f.thermo_electric.read_temperature_degrees_celsius())
