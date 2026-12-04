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
# * Instrument: Labsphere CDS6x0

"""SweepMe! driver for the Labsphere CDS600/CDS610 spectrometers via the Labsphere .NET library."""

from __future__ import annotations

import time
from typing import Annotated, Any

import clr
import numpy as np
from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Milliseconds = Annotated[float, Unit("ms")]

SWEEP_MODES: list[str] = ["None", "Integration time [s]"]

WAVELENGTH_START = 200
WAVELENGTH_END = 850
WAVELENGTH_STEP = 1

POLL_INTERVAL_S = 0.01


class Device(EmptyDevice):
    """Driver for the Labsphere CDS600/CDS610 spectrometers via the Labsphere .NET library."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "CDS6x0"

        self.variables = ["Wavelength", "Intensity", "Integration time", "Saturation ratio"]
        self.units = ["nm", "a.u.", "s", "%"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.wavelength_number = int((WAVELENGTH_END - WAVELENGTH_START) / WAVELENGTH_STEP + 1)
        self.wavelengths = np.arange(WAVELENGTH_START, WAVELENGTH_END + WAVELENGTH_STEP, WAVELENGTH_STEP)
        self.spectrum = np.empty(self.wavelength_number)

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.device_type: str = "CDS6x0"
        self.sweep_mode: str = "None"
        self.integration_time: float = 100.0  # ms
        self.integration_time_automatic_max: float = 10000.0  # ms
        self.automatic: bool = False
        self.average: int = 1
        self.integration_time_min: float = 0.0  # ms
        self.integration_time_max: float = float("inf")  # ms

        self.spectrometer: Any = None

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": SWEEP_MODES,
            "IntegrationTime": 0.1,
            "Average": 1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.device_type = parameters.get("Port", "CDS6x0")

    def find_ports(self) -> list[str]:
        """Return the supported spectrometer types."""
        return ["CDS6x0"]

    # check_driver: ignore DC004 - a hook of the Spectrometer module
    def get_CalibrationFile_properties(self, port: str) -> list[str]:  # noqa: N802, ARG002 - module hook
        """Return the file ending and a part of the file name of the calibration files."""
        return [".mycalib", ""]

    def connect(self) -> None:
        """Load LabsphereLibrary.dll and connect to the spectrometer."""
        try:
            clr.AddReference("LabsphereLibrary")
        except Exception as e:
            msg = (
                "LabsphereLibrary.dll cannot be loaded. Please check whether the file is available in the folder "
                "'External libraries' of the public SweepMe! folder. You can get a copy of this library by "
                "contacting Labsphere. If the file is already there, please change access rights under file "
                "properties."
            )
            raise RuntimeError(msg) from e

        from Labsphere import SharedLibrary  # noqa: PLC0415 - available only after AddReference

        spectrometers = SharedLibrary.HardwareDevices.Spectrometers.OceanOpticsSpectrometers
        if self.device_type != "CDS6x0":
            msg = f"Port '{self.device_type}' is not supported. Choose 'CDS6x0'."
            raise ValueError(msg)
        self.spectrometer = spectrometers.CDS6x0("CDS6x0", WAVELENGTH_START, WAVELENGTH_END, self.folder)

        if not self.spectrometer.IsConnected:
            self.spectrometer.Connect()
            if not self.spectrometer.IsConnected:
                msg = "Cannot connect to the spectrometer."
                raise ConnectionError(msg)

    def disconnect(self) -> None:
        """Disconnect the spectrometer."""
        if self.spectrometer is not None and self.spectrometer.IsConnected:
            self.spectrometer.Disconnect()

    def initialize(self) -> None:
        """Read the limits of the integration time."""
        self.integration_time_min, self.integration_time_max = self.get_integration_time_limits()

    def configure(self) -> None:
        """Convert and check the GUI parameters, then set the integration time and the averaging."""
        parameters = self.gui_parameters
        self.sweep_mode = parameters.get("SweepMode", "None")
        if self.sweep_mode not in SWEEP_MODES:
            msg = f"SweepMode '{self.sweep_mode}' is not supported. Choose one of {SWEEP_MODES}."
            raise ValueError(msg)
        self.integration_time = 1000.0 * self.convert_number("IntegrationTime", 0.1)
        self.integration_time_automatic_max = 1000.0 * self.convert_number("IntegrationTimeMax", 10.0)
        self.automatic = bool(parameters.get("IntegrationTimeAutomatic", False))
        try:
            self.average = int(parameters.get("Average", 1))
        except (TypeError, ValueError):
            msg = f"Average must be a whole number, not '{parameters.get('Average')}'."
            raise ValueError(msg) from None

        if self.automatic:
            self.integration_time_automatic_max = min(self.integration_time_automatic_max, self.integration_time_max)
        self.set_integration_time(self.integration_time)
        self.set_scans_to_average(self.average)

    def apply(self) -> None:
        """Set the integration time of the sweep value in s."""
        if self.sweep_mode == "Integration time [s]":
            self.integration_time = 1000.0 * float(self.value)
            self.set_integration_time(self.integration_time)

    def measure(self) -> None:
        """Start an averaged scan."""
        self.request_averaged_scan()

    def request_result(self) -> None:
        """Wait until the averaged scan is done."""
        while self.is_scan_in_progress():
            if self.is_run_stopped():
                break
            time.sleep(POLL_INTERVAL_S)

    def call(self) -> list[Any]:
        """Return wavelengths, spectrum, integration time in s and saturation ratio in %."""
        spectrum, saturation_ratio = self.get_last_scan()
        self.spectrum = spectrum
        return [self.wavelengths, self.spectrum, self.integration_time / 1000.0, saturation_ratio]

    # --- Helpers ---

    def convert_number(self, key: str, default: float) -> float:
        """Return the GUI value of key as a float, or raise a ValueError naming the value."""
        value = self.gui_parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number, not '{value}'."
            raise ValueError(msg) from None

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("integration_time_min", "integration_time_max"), reads="state")
    def get_integration_time_limits(self) -> tuple[Milliseconds, Milliseconds]:
        """Return the minimum and the maximum integration time."""
        return self.spectrometer.MinimumIntegrationTime_mS, self.spectrometer.MaximumIntegrationTime_mS

    @command
    def set_integration_time(self, integration_time: Milliseconds) -> None:
        """Set the integration time; a value outside the limits of the spectrometer is set to the nearest limit."""
        integration_time = max(self.integration_time_min, min(self.integration_time_max, integration_time))
        self.integration_time = integration_time
        self.spectrometer.SetIntegrationTime_mS(integration_time)

    @command
    def set_scans_to_average(self, average: int) -> None:
        """Set the number of scans that are averaged."""
        self.spectrometer.ScansToAverage = average

    @command
    def request_averaged_scan(self) -> None:
        """Start an averaged scan."""
        self.spectrometer.RequestAveragedScan()

    @command(returns=("scan_in_progress",), reads="state")
    def is_scan_in_progress(self) -> bool:
        """Return whether the averaged scan is still running."""
        return bool(self.spectrometer.TakeAveragedScanInProgress)

    @command(returns=("spectrum", "saturation_ratio"), reads="last")
    def get_last_scan(self) -> tuple[np.ndarray, float]:
        """Return the intensities from 200 nm to 850 nm in 1 nm steps and the saturation ratio in %."""
        scan = self.spectrometer.LastScanData
        saturation_ratio = float(scan.SaturationRatio) * 100.0
        data = scan.Spectrum.CopyOutDataArray(WAVELENGTH_START, WAVELENGTH_END)
        spectrum = np.array([float(data[0][index]) for index in range(self.wavelength_number)])
        return spectrum, saturation_ratio
