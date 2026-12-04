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
# * Module: Spectrometer
# * Instrument: Ocean Optics USB spectrometers

"""SweepMe! driver for Ocean Optics USB spectrometers via the OceanDirect SDK."""

from __future__ import annotations

import os
from typing import Annotated, Any

import numpy as np
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug, error
from pysweepme.FolderManager import addFolderToPATH

Seconds = Annotated[float, Unit("s")]
Microseconds = Annotated[float, Unit("µs")]

# The OceanDirect SDK brings its Python API in the folder 'Python' of its installation
od_api_imported = False
od_path_variable = "OCEANDIRECT_HOME"
api_path_defined = od_path_variable in os.environ
if api_path_defined:
    addFolderToPATH(os.environ[od_path_variable] + os.sep + "Python")
    try:
        from oceandirect import OceanDirectAPI

        od_api_imported = True
    except ImportError:
        error()

SWEEP_MODES: list[str] = ["None", "Integration time in s"]

TRIGGER_MODES: dict[str, int] = {
    "Normal": 0,
    "External Software Trigger": 1,
    "External Synchronization Trigger": 2,
    "Hardware Trigger": 3,
    "Single-Shot Trigger": 4,
}

# Key of the OceanDirectAPI instance shared by all driver instances, and prefix of the shared spectrometer objects
OCEAN_DIRECT_API_KEY = "OceanOptics_OceanDirectAPI"
SPECTROMETER_KEY_PREFIX = "OceanDirectAPI_spectrometer_"


def check_oceandirect_api() -> None:
    """Raise a RuntimeError if the OceanDirect SDK is not installed or its Python API cannot be imported."""
    if not api_path_defined:
        msg = "Path to OceanDirect SDK not found. Please install OceanDirect before using the driver."
        raise RuntimeError(msg)
    if not od_api_imported:
        msg = "Unable to import OceanDirect API. Please install the OceanDirect SDK before using the driver."
        raise RuntimeError(msg)


class Device(EmptyDevice):
    """Driver for Ocean Optics USB spectrometers via the OceanDirect SDK."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "OceanDirect"

        self.variables = ["Wavelength", "Intensity", "Integration time"]
        self.units = ["nm", "", "s"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.port_serial_number: str = ""
        self.sweep_mode: str = "None"
        self.integration_time: float = 0.1  # s, as set on the spectrometer
        self.average: int = 1
        self.trigger_mode: str = "Normal"
        self.trigger_delay: float = 0.0  # s

        self.od: Any = None
        self.spectrometer: Any = None
        self.dark_pixel_indices: Any = []
        self.integration_time_min: float = 0.0  # µs
        self.integration_time_max: float = float("inf")  # µs
        self.acquisition_delay_min: float = 0.0  # µs
        self.acquisition_delay_max: float = float("inf")  # µs
        self.wavelengths: Any = np.array([])
        self.intensities: Any = np.array([])

    def find_ports(self) -> list[str]:
        """Return the connected spectrometers as '<model> - <serial number>' and keep them for connect."""
        check_oceandirect_api()
        od = self.get_oceandirect_api()

        od.find_usb_devices()
        ports = []
        for device_id in od.get_device_ids():
            spectrometer = od.open_device(device_id)
            port = spectrometer.get_model() + " - " + spectrometer.get_serial_number()
            ports.append(port)
            self.store_parameter(SPECTROMETER_KEY_PREFIX + port, spectrometer)

        if not ports:
            self.message_box("No spectrometer found! Please make sure a device is connected and Ocean View is closed.")

        return ports

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": SWEEP_MODES,
            "IntegrationTime": 0.1,
            "Average": 1,
            "Trigger": list(TRIGGER_MODES),
            "TriggerDelay": 0.0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.port_serial_number = parameters.get("Port", "")
        self.units = ["nm", "", "s"]

    def connect(self) -> None:
        """Get the OceanDirect API and the spectrometer of the port, both shared with other driver instances."""
        check_oceandirect_api()

        if self.port_serial_number == "":
            msg = "Please use 'Find ports' and select a found spectrometer!"
            raise ValueError(msg)

        self.od = self.get_oceandirect_api()

        key = SPECTROMETER_KEY_PREFIX + self.port_serial_number
        self.spectrometer = self.restore_parameter(key)
        if self.spectrometer is None:
            serial_number = self.port_serial_number.split(" - ")[1]
            self.spectrometer = self.od.from_serial_number(serial_number)
            self.store_parameter(key, self.spectrometer)

    def initialize(self) -> None:
        """Read the dark pixels and the limits of integration time and acquisition delay."""
        self.dark_pixel_indices = self.get_electric_dark_pixel_indices()
        self.integration_time_min, self.integration_time_max = self.get_integration_time_limits()
        self.acquisition_delay_min, self.acquisition_delay_max = self.get_acquisition_delay_limits()

    def configure(self) -> None:
        """Check the GUI parameters; set integration time, averaging, trigger and delay, and read the wavelengths."""
        parameters = self.gui_parameters
        self.sweep_mode = parameters.get("SweepMode", "None")
        if self.sweep_mode not in SWEEP_MODES:
            msg = f"SweepMode '{self.sweep_mode}' is not supported. Choose one of {SWEEP_MODES}."
            raise ValueError(msg)
        integration_time = self.convert_number("IntegrationTime", 0.1)
        try:
            self.average = int(parameters.get("Average", 1))
        except (TypeError, ValueError):
            msg = f"Average must be a whole number, not '{parameters.get('Average')}'."
            raise ValueError(msg) from None
        self.trigger_mode = parameters.get("Trigger", "Normal")
        if self.trigger_mode not in TRIGGER_MODES:
            msg = f"Trigger '{self.trigger_mode}' is not supported. Choose one of {list(TRIGGER_MODES)}."
            raise ValueError(msg)
        self.trigger_delay = self.convert_number("TriggerDelay", 0.0)

        self.set_integration_time(integration_time)
        self.set_scans_to_average(self.average)
        self.set_trigger_mode(TRIGGER_MODES[self.trigger_mode])
        self.set_acquisition_delay(self.trigger_delay)
        self.wavelengths = self.get_wavelengths()

    def apply(self) -> None:
        """Set the integration time of the sweep value in s."""
        if self.sweep_mode == "Integration time in s":
            self.set_integration_time(float(self.value))

    def measure(self) -> None:
        """Acquire a spectrum."""
        self.intensities = self.get_intensities()

    def call(self) -> list[Any]:
        """Return wavelengths, intensities and the integration time in s."""
        return [self.wavelengths, self.intensities, self.integration_time]

    # --- Helpers ---

    # check_driver: ignore DC004 - creates the shared API object of the SDK, no instrument call
    def get_oceandirect_api(self) -> Any:  # noqa: ANN401 - object of the OceanDirect SDK
        """Return the OceanDirectAPI instance shared by all driver instances, created on first use."""
        od = self.restore_parameter(OCEAN_DIRECT_API_KEY)
        if od is None:
            od = OceanDirectAPI.OceanDirectAPI()
            self.store_parameter(OCEAN_DIRECT_API_KEY, od)
        return od

    def convert_number(self, key: str, default: float) -> float:
        """Return the GUI value of key as a float, or raise a ValueError naming the value."""
        value = self.gui_parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number in s, not '{value}'."
            raise ValueError(msg) from None

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return model and serial number of the spectrometer."""
        return self.spectrometer.get_model() + " - " + self.spectrometer.get_serial_number()

    @command(returns=("dark_pixel_indices",), reads="state")
    def get_electric_dark_pixel_indices(self) -> Any:  # noqa: ANN401 - list of the SDK
        """Return the indices of the electrically dark pixels."""
        return self.spectrometer.get_electric_dark_pixel_indices()

    @command(returns=("integration_time_min", "integration_time_max"), reads="state")
    def get_integration_time_limits(self) -> tuple[Microseconds, Microseconds]:
        """Return the minimum and the maximum integration time."""
        return self.spectrometer.get_minimum_integration_time(), self.spectrometer.get_maximum_integration_time()

    @command(returns=("acquisition_delay_min", "acquisition_delay_max"), reads="state")
    def get_acquisition_delay_limits(self) -> tuple[Microseconds, Microseconds]:
        """Return the minimum and the maximum acquisition delay."""
        return self.spectrometer.get_acquisition_delay_minimum(), self.spectrometer.get_acquisition_delay_maximum()

    @command(returns=("wavelengths",), reads="state")
    def get_wavelengths(self) -> np.ndarray:
        """Return the wavelengths in nm without the dark pixels."""
        return np.delete(self.spectrometer.get_wavelengths(), self.dark_pixel_indices)

    @command(returns=("intensities",))
    def get_intensities(self) -> np.ndarray:
        """Acquire a spectrum and return the intensities without the dark pixels."""
        return np.delete(self.spectrometer.get_formatted_spectrum(), self.dark_pixel_indices)

    @command(returns=("integration_time",), reads="setpoint")
    def get_integration_time(self) -> Seconds:
        """Return the integration time."""
        return self.spectrometer.get_integration_time() / 1e6  # from µs to s

    @command
    def set_integration_time(self, integration_time: Seconds) -> None:
        """Set the integration time; a value outside the limits of the spectrometer is set to the nearest limit."""
        integration_time_us = float(integration_time) * 1e6
        if integration_time_us < self.integration_time_min:
            integration_time_us = self.integration_time_min
            debug("Integration time below minimum integration time.")
        elif integration_time_us > self.integration_time_max:
            integration_time_us = self.integration_time_max
            debug("Integration time above maximum integration time.")
        self.spectrometer.set_integration_time(int(integration_time_us))
        self.integration_time = int(integration_time_us) / 1e6

    @command
    def set_scans_to_average(self, average: Annotated[int, Range(1, None)]) -> None:
        """Set the number of scans that are averaged."""
        self.spectrometer.set_scans_to_average(average)

    @command
    def set_trigger_mode(self, trigger_mode: Annotated[int, Range(0, 4)]) -> None:
        """Set the trigger mode: 0 normal, 1 external software, 2 external sync, 3 hardware, 4 single shot."""
        self.spectrometer.set_trigger_mode(trigger_mode)

    @command
    def set_acquisition_delay(self, acquisition_delay: Seconds) -> None:
        """Set the acquisition delay; a value outside the limits of the spectrometer is set to the nearest limit."""
        acquisition_delay_us = float(acquisition_delay) * 1e6
        if acquisition_delay_us < self.acquisition_delay_min:
            acquisition_delay_us = self.acquisition_delay_min
            debug("Acquisition delay below minimum acquisition delay.")
        elif acquisition_delay_us > self.acquisition_delay_max:
            acquisition_delay_us = self.acquisition_delay_max
            debug("Acquisition delay above maximum acquisition delay.")
        self.spectrometer.set_acquisition_delay(int(acquisition_delay_us))
