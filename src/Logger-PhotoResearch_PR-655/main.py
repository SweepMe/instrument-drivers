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


# Parts of this code are based on the file pr.py from Pyschopy package
# https://github.com/psychopy/psychopy/blob/release/psychopy/hardware/pr.py
# Permission to use this file in this driver has been granted by Jonathan Peirce
# in January 2021 if this driver is released under MIT license.

# SweepMe! driver
# * Module: Logger
# * Instrument: Photo Research PR-655

from __future__ import annotations

from typing import Any

import numpy as np
from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

# GUI option -> variables and units it returns; "Luminance" is returned only once
MEASUREMENT_OPTIONS = {
    "CIE 1931 xy": {"Luminance": "cd/m²", "CIE 1931 x": "", "CIE 1931 y": ""},
    "CIE 1931 Tristimulus": {"Tristim 1": "", "Tristim 2": "", "Tristim 3": ""},
    "CIE 1976 uv": {"Luminance": "cd/m²", "CIE 1976 u": "", "CIE 1976 v": ""},
    "Color temperature": {"Luminance": "cd/m²", "Color temperature": "K", "Color deviation CIE 1976": ""},
    "Spectrum": {
        "Peak wavelength": "nm",
        "Integrated power": "W",
        "Integrated photons": "",
        "Wavelength": "nm",
        "Intensity": "cd",
    },
    "CIE 1960 xy": {"Luminance": "cd/m²", "CIE 1960 x": "", "CIE 1960 y": ""},
}
DEFAULT_OPTIONS = {
    "CIE 1931 xy": True,
    "CIE 1931 Tristimulus": False,
    "CIE 1976 uv": False,
    "Color temperature": False,
    "Spectrum": True,
    "CIE 1960 xy": False,
}
CIE_OBSERVERS = [2, 10]
# number of lines of a spectrum after the first line
SPECTRUM_LINES = 101
MESSAGE_TIMEOUT_S = 1.0
MEASUREMENT_TIMEOUT_S = 30
REMOTE_MODE_TIMEOUT_S = 10.0
MAXIMUM_EXPOSURE_TIMES_MS = {"PR-650": 6000, "PR-670": 30000}
MINIMUM_EXPOSURE_TIME_MS = 6
MAXIMUM_AVERAGE = 99


def selected_variables(selection: dict[str, bool]) -> tuple[list[str], list[str]]:
    """Return variables and units of the selected measurement options; "Luminance" is returned only once."""
    variables: list[str] = []
    units: list[str] = []
    for option, outputs in MEASUREMENT_OPTIONS.items():
        if not selection.get(option, False):
            continue
        for variable, unit in outputs.items():
            if variable not in variables:
                variables.append(variable)
                units.append(unit)
    return variables, units


class Device(EmptyDevice):
    """Driver for the Photo Research PR-655 and PR-670 SpectraScan spectroradiometers."""

    def __init__(self) -> None:
        """Define the port and the variables of the default measurement options."""
        super().__init__()

        self.shortname = "PR-655"

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 5,
            "baudrate": 115200,
            "parity": "N",
            "stopbits": 1,
            "EOLwrite": "",  # no terminator: _send_message sends the characters and the carriage return
            "EOLread": "\r\n",
            "delay": 0.1,  # a delay might be needed for the PR-650
        }

        self.model: str | None = None  # read from the device in connect

        self.exposure_time_ms_string: str = "100"
        self.average_string: str = "1"
        self.cie_observer_string: str = "2"
        self.exposure_time_ms: int = 100
        self.average: int = 1
        self.CIE_observer: int = 2

        self.take_CIE1931xy: bool = True
        self.take_tristim: bool = False
        self.take_CIE1976uv: bool = False
        self.take_color_temperature: bool = False
        self.take_spectrum: bool = True
        self.take_CIE1960xy: bool = False

        self._last_results: dict[str, Any] = {
            variable: None for outputs in MEASUREMENT_OPTIONS.values() for variable in outputs
        }

        self.variables, self.units = selected_variables(DEFAULT_OPTIONS)
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Exposure time in ms": "100",
            "Average": "1",
            "CIE observer in °": [str(observer) for observer in CIE_OBSERVERS],
            "": None,  # empty line
            "Measurement": None,
            **DEFAULT_OPTIONS,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the variables of the selected measurement options."""
        self.exposure_time_ms_string = str(parameters.get("Exposure time in ms", "100"))
        self.average_string = str(parameters.get("Average", "1"))
        self.cie_observer_string = str(parameters.get("CIE observer in °", "2"))

        selection = {option: bool(parameters.get(option, default)) for option, default in DEFAULT_OPTIONS.items()}
        self.take_CIE1931xy = selection["CIE 1931 xy"]
        self.take_tristim = selection["CIE 1931 Tristimulus"]
        self.take_CIE1976uv = selection["CIE 1976 uv"]
        self.take_color_temperature = selection["Color temperature"]
        self.take_spectrum = selection["Spectrum"]
        self.take_CIE1960xy = selection["CIE 1960 xy"]

        self.variables, self.units = selected_variables(selection)
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def connect(self) -> None:
        """Start the remote mode, read the model and select SI units."""
        self.start_remote_mode()

        self.model = self.get_model()
        if not self.model:
            msg = "Unable to retrieve the model name"
            raise ConnectionError(msg)

        self.set_photometric_units(1)  # Metric (SI) units

    def deinitialize(self) -> None:
        """End the remote mode."""
        self.end_remote_mode()

    def configure(self) -> None:
        """Set exposure time, averages and CIE observer."""
        try:
            self.exposure_time_ms = int(float(self.exposure_time_ms_string))
            self.average = int(float(self.average_string))
            self.CIE_observer = int(self.cie_observer_string)
        except ValueError as e:
            msg = f"Exposure time, Average and CIE observer must be numbers ({e})."
            raise ValueError(msg) from e

        self.set_exposure_time(self.exposure_time_ms)
        self.set_average(self.average)
        self.set_cie_observer(self.CIE_observer)

    def measure(self) -> None:
        """Trigger a measurement."""
        self.take_measurement()

    def read_result(self) -> None:
        """Fetch the results of the selected measurement options of the last measurement."""
        if self.take_CIE1931xy:
            self.get_last_cie1931xy()
        if self.take_tristim:
            self.get_last_tristim()
        if self.take_CIE1976uv:
            self.get_last_cie1976uv()
        if self.take_color_temperature:
            self.get_last_color_temperature()
        if self.take_spectrum:
            self.get_last_spectrum()
        if self.take_CIE1960xy:
            self.get_last_cie1960xy()

    def call(self) -> list[Any]:
        """Return the results of the selected measurement options."""
        return [self._last_results[variable] for variable in self.variables if variable in self._last_results]

    # --- Communication ---

    def _send_message(self, message: str, timeout: float = MESSAGE_TIMEOUT_S) -> Any:  # noqa: ANN401
        """Send a command character by character and return the answer; a spectrum is returned as list.

        The timeout should be long for low light measurements. The port wrapper has no flush and no timeout setter,
        so the pyserial port behind it is used for these two.
        """
        for character in message:
            self.port.write(character)
            self.port.port.flush()
        self.port.write("\r")

        self.port.port.timeout = timeout

        if message not in ("D5", "M5"):
            return self.port.read()

        # the first line has the error code and some parameters, then a line per wavelength follows
        reply: list[Any] = self.port.read().split(",")
        wavelengths = []
        powers = []
        for _ in range(SPECTRUM_LINES):
            values = self.port.read().split(",")
            wavelengths.append(float(values[0]))
            powers.append(float(values[1]))
        reply.append(np.asarray(wavelengths))
        reply.append(np.asarray(powers))
        return reply

    def _read_values(self, message: str, keys: list[str]) -> list[float]:
        """Send a measure (Mx) or fetch (Dx) command and store the values after status and units."""
        answer = self._send_message(message, timeout=MEASUREMENT_TIMEOUT_S)
        values = [float(value) for value in answer.split(",")[2:]]
        if len(values) < len(keys):
            msg = f"PR-655: The answer to {message} has fewer values than {keys}: {answer!r}"
            raise ValueError(msg)
        for key, value in zip(keys, values, strict=False):
            self._last_results[key] = value
        return values

    def _read_spectrum(self, message: str) -> list[Any]:
        """Send M5 or D5 and store peak wavelength, integrated power and photons, wavelengths and intensities."""
        result = self._send_message(message, timeout=MEASUREMENT_TIMEOUT_S)[2:]
        self._last_results["Peak wavelength"] = float(result[0])
        self._last_results["Integrated power"] = float(result[1])
        self._last_results["Integrated photons"] = float(result[2])
        self._last_results["Wavelength"] = result[3]
        self._last_results["Intensity"] = result[4]
        return [self._last_results[key] for key in MEASUREMENT_OPTIONS["Spectrum"]]

    # --- Commands ---

    @command(kind="run")
    def start_remote_mode(self) -> None:
        """Set the instrument into remote mode."""
        self._send_message("PHOTO", timeout=REMOTE_MODE_TIMEOUT_S)

    @command(kind="run")
    def end_remote_mode(self) -> None:
        """Put the instrument back into normal mode."""
        self.port.write("Q")

    @command(returns=("serial_number",), reads="state")
    def get_serial_number(self) -> str:
        """Return the serial number."""
        return self._send_message("D110").split(",")[-1]

    @command(returns=("model",), reads="state")
    def get_model(self) -> str:
        """Return the model, e.g. 'PR-655' or 'PR-670'."""
        return self._send_message("D111").split(",")[-1]

    @command(returns=("software_version",), reads="state")
    def get_software_version(self) -> str:
        """Return the software/firmware version."""
        return self._send_message("D114").split(",")[-1]

    @command
    def set_exposure_time(self, exposure_time: int) -> None:
        """Set the exposure time in ms; it is limited to 6 ms to 6000 ms (PR-650) or 30000 ms (PR-670)."""
        value = int(exposure_time)
        if self.model in MAXIMUM_EXPOSURE_TIMES_MS and value > MAXIMUM_EXPOSURE_TIMES_MS[self.model]:
            value = MAXIMUM_EXPOSURE_TIMES_MS[self.model]
        elif value < MINIMUM_EXPOSURE_TIME_MS:
            value = MINIMUM_EXPOSURE_TIME_MS
        self._send_message(f"SE{value}")

    @command
    def set_sensitivity_mode(self, sensitivity_mode: int) -> None:
        """Set the sensitivity mode (PR-670 only)."""
        self._send_message(f"SH{int(sensitivity_mode)}")

    @command
    def set_average(self, average: int) -> None:
        """Set the number of cycles for averaging; it is limited to 1 to 99."""
        value = min(max(int(average), 1), MAXIMUM_AVERAGE)
        self._send_message(f"SN{value}")

    @command
    def set_cie_observer(self, cie_observer: int) -> None:
        """Set the CIE observer: 2 for 2° or 10 for 10°."""
        value = int(cie_observer)
        if value not in CIE_OBSERVERS:
            msg = "CIE observer value must be 2 for 2° or 10 for 10°"
            raise ValueError(msg)
        self._send_message(f"SO{value}")

    @command
    def set_photometric_units(self, photometric_units: int) -> None:
        """Set the photometric units: 0 English, 1 metric (SI)."""
        self._send_message(f"SU{int(photometric_units)}")

    @command
    def set_backlight_level(self, backlight_level: int) -> None:
        """Set the LCD backlight level in %, limited to 0 to 100."""
        value = min(max(int(backlight_level), 0), 100)
        self._send_message(f"B{value}")

    @command(kind="run")
    def take_measurement(self) -> None:
        """Trigger a measurement; its results are fetched with the get_last_... commands."""
        self._send_message("M0", timeout=MEASUREMENT_TIMEOUT_S)

    @command(returns=("luminance", "cie1931_x", "cie1931_y"), reads="measurement")
    def get_cie1931xy(self) -> list[float]:
        """Trigger a measurement and return luminance in cd/m², CIE 1931 x and y."""
        return self._read_values("M1", ["Luminance", "CIE 1931 x", "CIE 1931 y"])

    @command(returns=("luminance", "cie1931_x", "cie1931_y"), reads="last")
    def get_last_cie1931xy(self) -> list[float]:
        """Return luminance in cd/m², CIE 1931 x and y of the last measurement."""
        return self._read_values("D1", ["Luminance", "CIE 1931 x", "CIE 1931 y"])

    @command(returns=("tristimulus_1", "tristimulus_2", "tristimulus_3"), reads="measurement")
    def get_tristim(self) -> list[float]:
        """Trigger a measurement and return the CIE 1931 tristimulus values."""
        return self._read_values("M2", ["Tristim 1", "Tristim 2", "Tristim 3"])

    @command(returns=("tristimulus_1", "tristimulus_2", "tristimulus_3"), reads="last")
    def get_last_tristim(self) -> list[float]:
        """Return the CIE 1931 tristimulus values of the last measurement."""
        return self._read_values("D2", ["Tristim 1", "Tristim 2", "Tristim 3"])

    @command(returns=("luminance", "cie1976_u", "cie1976_v"), reads="measurement")
    def get_cie1976uv(self) -> list[float]:
        """Trigger a measurement and return luminance in cd/m², CIE 1976 u' and v'."""
        return self._read_values("M3", ["Luminance", "CIE 1976 u", "CIE 1976 v"])

    @command(returns=("luminance", "cie1976_u", "cie1976_v"), reads="last")
    def get_last_cie1976uv(self) -> list[float]:
        """Return luminance in cd/m², CIE 1976 u' and v' of the last measurement."""
        return self._read_values("D3", ["Luminance", "CIE 1976 u", "CIE 1976 v"])

    @command(returns=("luminance", "color_temperature", "color_deviation"), reads="measurement")
    def get_color_temperature(self) -> list[float]:
        """Trigger a measurement and return luminance, correlated color temperature in K and the deviation."""
        return self._read_values("M4", ["Luminance", "Color temperature", "Color deviation CIE 1976"])

    @command(returns=("luminance", "color_temperature", "color_deviation"), reads="last")
    def get_last_color_temperature(self) -> list[float]:
        """Return luminance, correlated color temperature in K and the deviation of the last measurement."""
        return self._read_values("D4", ["Luminance", "Color temperature", "Color deviation CIE 1976"])

    @command(
        returns=("peak_wavelength", "integrated_power", "integrated_photons", "wavelength", "intensity"),
        reads="measurement",
    )
    def get_spectrum(self) -> list[Any]:
        """Trigger a measurement and return peak wavelength, integrated power and photons, and the spectrum."""
        return self._read_spectrum("M5")

    @command(
        returns=("peak_wavelength", "integrated_power", "integrated_photons", "wavelength", "intensity"),
        reads="last",
    )
    def get_last_spectrum(self) -> list[Any]:
        """Return peak wavelength, integrated power and photons, and the spectrum of the last measurement."""
        return self._read_spectrum("D5")

    @command(returns=("luminance", "cie1960_x", "cie1960_y"), reads="measurement")
    def get_cie1960xy(self) -> list[float]:
        """Trigger a measurement and return luminance in cd/m², CIE 1960 x and y."""
        return self._read_values("M7", ["Luminance", "CIE 1960 x", "CIE 1960 y"])

    @command(returns=("luminance", "cie1960_x", "cie1960_y"), reads="last")
    def get_last_cie1960xy(self) -> list[float]:
        """Return luminance in cd/m², CIE 1960 x and y of the last measurement."""
        return self._read_values("D7", ["Luminance", "CIE 1960 x", "CIE 1960 y"])


# Data codes of the D and M commands:
# 0 status (write the most recent, unsaved measurement to disk)
# 1 status, units, photometric brightness, CIE 1931 x, y
# 2 status, units, CIE 1931 tristimulus values
# 3 status, units, photometric brightness, CIE 1976 u', v'
# 4 status, units, photometric brightness, correlated color temperature, deviation from Planck's locus in 1960 u,v
# 5 status, units, peak wavelength, integrated power, integrated photons, WL, spectral data at each WL
# 6 status, units, photometric brightness, CIE 1931 x, y, CIE 1976 u', v'
# 7 status, units, photometric brightness, CIE 1960 x, y
# 8 status, raw (uncorrected) light per pixel
# 9 status, raw (uncorrected) dark current per pixel
# 11 status, units, scotopic brightness
# 12 status, units, photometric brightness, CIE 1931 x, y, CIE 1960 u, v
# 13 status, gain description, exposure time in milliseconds
# 14 status, sync mode description, sync period in milliseconds
# 110 status, instrument serial number
# 111 status, instrument name
# 112 status, number of accessories, number of apertures
# 114 status, software version
# 116 status, accessory list
# 117 status, aperture list
# 120 status, hardware configuration
# 401 status, number of stored measurements in RAM
# 402 status, directory of stored measurements in RAM
# 411 status, list of files in SD card and number of stored measurements per file
# 412 filename, status, directory of stored measurements in file "filename" in SD card
# 502 status, current system timing & environment info
# 503 status, stored system timing & environment info
# 601 status, current setup report, comma delimited
# 602 status, current setup report, verbose
