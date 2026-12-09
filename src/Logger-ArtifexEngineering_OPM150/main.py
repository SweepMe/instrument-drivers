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

# Contribution: The initial version of this driver was created by Christian Neumann / Artifex Engineering


# SweepMe! driver
# * Module: Logger
# * Instrument: Artifex Engineering OPM150

from __future__ import annotations

import math
import sys
from time import sleep
from typing import Annotated, Literal

import ftd2xx
from pysweepme import EmptyDevice
from pysweepme.commands import Unit, command

Gain = Literal["x1", "x10", "x100", "x1000", "x10000"]
Nanoamperes = Annotated[float, Unit("nA")]
Nanometers = Annotated[int, Unit("nm")]

# Units whose value is an optical power density and that need the aperture
POWER_DENSITY_UNITS = ("nW/cm²", "µW/cm²", "mW/cm²", "W/cm²")
CURRENT_UNITS = ("nA", "µA", "mA", "A")

MAX_WAVELENGTH = 9999  # the wavelength is sent as four digits
MAX_GAIN_STEP = 5
# Maximum output value in percent per gain step; steps 4 and 5 repeat 1 and 2 (this is not a typo)
AUTOGAIN_FULL_SCALE = {1: 122.85, 2: 12.285, 3: 1.2285, 4: 122.85, 5: 12.285}
AUTOGAIN_UPPER_LEVEL = 90.0  # percent of full scale above which the gain is lowered
AUTOGAIN_LOWER_LEVEL = 8.0  # percent of full scale below which the gain is raised


class Device(EmptyDevice):
    """Driver for the Artifex Engineering OPM150 optical power meter."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "OPM150"
        self.variables = ["Power"]
        self.units = ["nA"]
        self.plottype = [True]
        self.savetype = [True]
        self.port_manager = False

        self.port: str = ""
        self.port_serial: str = ""
        self.driver_name: str = "OPM150"
        self.instance_key: str = ""
        self.device = None

        self.gain_steps: dict = {
            "x1": "V1",
            "x10": "V2",
            "x100": "V3",
            "x1000": "V4",
            "x10000": "V5",
            "Auto": "auto-gain",
        }
        self.gain_step_commands = {v: k for k, v in self.gain_steps.items() if v != "auto-gain"}
        self._units: list = [
            "Nanoampere (nA)",
            "Microampere (µA)",
            "Milliampere (mA)",
            "Ampere (A)",
            "Nanowatts (nW)",
            "Microwatts (µW)",
            "Milliwatts (mW)",
            "Watts (W)",
            "Watts per square centimeter (nW/cm²)",
            "Watts per square centimeter (µW/cm²)",
            "Watts per square centimeter (mW/cm²)",
            "Watts per square centimeter (W/cm²)",
            "Decibel-milliwatt (dBm)",
        ]

        # GUI values as entered, converted in configure()
        self.gui_unit: str = self._units[0]
        self.gui_wavelength = "660"
        self.gui_gain: str = "x1"
        self.gui_filter = 1.0
        self.gui_aperture = 7.0

        # Converted values
        self.unit: str = "nA"
        self.sensitivity: float = 1.0
        self.wavelength: int = 660
        self.autogain_gain: int | None = None
        self.gain: str = self.gain_steps["x1"]
        self.filter: float = 1.0
        self.aperture: float = 7.0

        self.result: float = float("nan")

        self.opm_comm_max_retries: int = 800

        self.opm_fw: str | None = None
        self.opm_serial: str | None = None
        self.opm_date_of_manufacturing: str | None = None
        self.opm_is_100khz: bool = False

        self.opm_detector_serial: str | None = None
        self.opm_detector_min_wavelength: str | None = None
        self.opm_detector_max_wavelength: str | None = None
        self.opm_detector_integrating_sphere: bool = False

    @staticmethod
    def find_ports() -> list[str]:
        """Return the connected OPM150 as '<description> - <serial number>'."""
        opm150_found = []

        if sys.platform != "win32":
            ftd2xx.setVIDPID(0x0403, 0x9A69)  # for Linux and macOS

        number_of_devices = ftd2xx.createDeviceInfoList()

        for i in range(number_of_devices):
            dev = ftd2xx.getDeviceInfoDetail(i)
            description = dev["description"].decode(errors="ignore")
            if "OPM150" in description:
                opm150_found.append(f"{description} - {dev['serial'].decode(errors='ignore')}")

        return opm150_found

    def update_gui_parameters(self, parameters: dict) -> dict:
        """Return the GUI parameters; the aperture is shown only for power density units."""
        unit = parameters.get("Unit", self._units[0])
        gui_parameters = {
            "Unit": self._units,
            "Wavelength in nm": "660",
            "Gain": list(self.gain_steps.keys()),
            "Filter factor": 1.0,
        }
        if self._unit_symbol(unit) in POWER_DENSITY_UNITS:
            gui_parameters["Aperture in mm"] = 7.0

        return gui_parameters

    def apply_gui_parameters(self, parameters: dict) -> None:
        """Store the GUI parameters and set the returned variable and unit."""
        self.port = parameters.get("Port", "")

        self.gui_unit = parameters.get("Unit", self._units[0])
        self.gui_wavelength = parameters.get("Wavelength in nm", "660")
        self.gui_gain = parameters.get("Gain", "x1")
        self.gui_filter = parameters.get("Filter factor", 1.0)
        self.gui_aperture = parameters.get("Aperture in mm", 7.0)

        self.unit = self._unit_symbol(self.gui_unit)
        self.variables = ["Power"]
        self.units = [self.unit]

    def connect(self) -> None:
        """Open the OPM150, or reuse the connection another driver instance has opened."""
        if " - " not in self.port:
            msg = f"Select an OPM150 in the Port field ('<description> - <serial number>'), not '{self.port}'."
            raise ValueError(msg)
        # Set serial number of port as key
        self.port_serial = self.port.split("- ")[1]
        self.instance_key = f"{self.driver_name}_{self.port_serial}"

        # If the device is already instantiated by another driver, use the existing instance
        if self.instance_key in self.device_communication:
            self.device = self.device_communication[self.instance_key]
        else:
            # Open device
            port_byte = self.port_serial.encode()
            try:
                self.device = ftd2xx.openEx(port_byte)
                self.device.setBaudRate(115200)
                self.device.setDataCharacteristics(8, 0, 0)  # 8 data bits, 1 stop bit, no parity
                self.device.setFlowControl(0, 0, 0)  # no flow control
                self.device.setTimeouts(1000, 0)
                self.device.setChars(126, 1, 0, 0)
                self.device.resetDevice()
                self.device.purge()
            except ftd2xx.DeviceError as e:
                msg = f"Cannot open the FTDI device with serial number {port_byte}. "
                msg += f"Available devices: {ftd2xx.listDevices()}"
                raise ConnectionError(msg) from e

            self.device_communication[self.instance_key] = self.device

    def disconnect(self) -> None:
        """Close the OPM150 unless another driver instance has closed it already."""
        if self.instance_key not in self.device_communication:
            self.device = None
            return

        if self.device is not None:
            self.device.close()
            self.device = None

        if self.instance_key in self.device_communication:
            self.device_communication.pop(self.instance_key)

    def initialize(self) -> None:
        """Read the identification of the OPM150 and its detector head."""
        info = self._query("$I").splitlines()

        info_detector_min_wavelength_offset = info[3].find("nm")  # detector min wavelength end position
        info_detector_max_wavelength_offset_1 = info[3].find("-") + 2  # detector max wavelength start position
        # detector max wavelength end position
        info_detector_max_wavelength_offset_2 = info[3].find("nm", info_detector_min_wavelength_offset + 2)

        self.opm_fw = info[0][info[0].find("FW") + 2 :]  # get OPM150 Firmware version
        if info[0].count("100kHz") > 0:  # check if "100kHz" in Identifier String
            self.opm_is_100khz = True
        self.opm_serial = info[1][8:]  # get OPM150 serial number
        self.opm_date_of_manufacturing = info[2][23:]  # get OPM150 date of Manufacturing

        self.opm_detector_serial = info[3][10:16]  # get detector serial number
        self.opm_detector_min_wavelength = info[3][17:info_detector_min_wavelength_offset]
        self.opm_detector_max_wavelength = info[3][
            info_detector_max_wavelength_offset_1:info_detector_max_wavelength_offset_2
        ]

        # check if detector is integrating sphere and adjust parameters
        if self.opm_detector_serial[:1] in ["U", "V", "W", "X"]:
            self.opm_detector_integrating_sphere = True
            opm_detector_power_multiplier = 10 ** -int(self.opm_detector_serial[1:2])
            self.sensitivity = self.sensitivity * opm_detector_power_multiplier

    def configure(self) -> None:
        """Convert and check the GUI parameters, then set wavelength and gain."""
        if self.gui_unit not in self._units:
            msg = f"Unit '{self.gui_unit}' is not supported. Choose one of {self._units}."
            raise ValueError(msg)
        if self.gui_gain not in self.gain_steps:
            msg = f"Gain '{self.gui_gain}' is not supported. Choose one of {list(self.gain_steps)}."
            raise ValueError(msg)
        self.gain = self.gain_steps[self.gui_gain]

        try:
            wavelength = int(str(self.gui_wavelength).strip())
        except ValueError:
            msg = f"Wavelength in nm must be a whole number, not '{self.gui_wavelength}'."
            raise ValueError(msg) from None
        try:
            self.filter = float(self.gui_filter)
        except ValueError:
            msg = f"Filter factor must be a number, not '{self.gui_filter}'."
            raise ValueError(msg) from None
        if self.filter <= 0:
            msg = f"Filter factor must be greater than 0, not {self.filter}."
            raise ValueError(msg)
        try:
            self.aperture = float(self.gui_aperture)
        except ValueError:
            msg = f"Aperture in mm must be a number, not '{self.gui_aperture}'."
            raise ValueError(msg) from None
        if self.aperture <= 0:
            msg = f"Aperture in mm must be greater than 0, not {self.aperture}."
            raise ValueError(msg)

        self._set_wavelength(wavelength)  # set chosen wavelength
        self.autogain_gain = int(self.gain_steps[self._get_gain()][1:])  # set current gain value for autogain

        if self.gain != "auto-gain":  # set gain if auto-gain is not chosen
            self._set_gain_step(self.gain)

    def measure(self) -> None:
        """Measure the detector current and convert it to the selected unit."""
        self.result = self._convert_current(self._measure_current())

    def call(self) -> list:
        """Return the measured value in the selected unit."""
        return [self.result]

    # Helpers

    @staticmethod
    def _unit_symbol(unit_label: str) -> str:
        """Return the unit between the brackets of a Unit option, e.g. 'nA' for 'Nanoampere (nA)'."""
        return unit_label[unit_label.find("(") + 1 : unit_label.find(")")]

    def _send(self, msg: str) -> None:
        if self.device is None:
            error = "The OPM150 is not connected."
            raise ConnectionError(error)

        self.device.write(msg.encode())

    def _receive(self) -> str:
        if self.device is None:
            error = "The OPM150 is not connected."
            raise ConnectionError(error)
        msg = b""
        i = 0
        while i < self.opm_comm_max_retries:
            if self.device.getQueueStatus() > 0:  # check if bytes in buffer
                msg = self.device.read(self.device.getQueueStatus())  # read entire buffer
                while not msg.endswith(b"\r"):  # append buffer until '\r' is found
                    msg = msg + self.device.read(self.device.getQueueStatus())

                if "DET ERR" in msg.decode(errors="ignore"):
                    error = "No detector head is connected to the OPM150."
                    raise RuntimeError(error)
                if "PWR ERR" in msg.decode(errors="ignore"):
                    error = "The OPM150 does not get enough power."
                    raise RuntimeError(error)

                return msg.decode(errors="ignore").replace("\r", "").strip()
            sleep(0.01)
            i += 1
        error = "No valid answer received from the OPM150."
        raise TimeoutError(error)

    def _query(self, msg: str) -> str:
        self._send(msg)
        return self._receive()

    def _get_gain(self) -> str:
        """Return the gain label, e.g. 'x1', or '' if the answer is not understood."""
        gain = self._query("V?").splitlines()
        if len(gain) > 1 and gain[0] == "V? OK" and gain[1] in self.gain_step_commands:
            return self.gain_step_commands[gain[1]]
        return ""

    def _set_gain_step(self, gain_command: str) -> None:
        """Send a gain command 'V1' to 'V5'."""
        if gain_command not in self.gain_step_commands:
            msg = f"Gain command '{gain_command}' is not supported. Choose one of {list(self.gain_step_commands)}."
            raise ValueError(msg)
        answer = self._query(gain_command)
        if answer != gain_command + " OK":
            msg = f"The OPM150 did not accept gain {self.gain_step_commands[gain_command]}: '{answer}'."
            raise RuntimeError(msg)

    def _set_wavelength(self, wavelength: int) -> None:
        """Send the wavelength and store the correction factor the OPM150 answers."""
        if not 0 < wavelength <= MAX_WAVELENGTH:
            msg = f"Wavelength in nm must be between 1 and 9999, not {wavelength}."
            raise ValueError(msg)
        self.wavelength = wavelength

        self._send("L")
        for digit in f"{wavelength:04d}":  # the wavelength is sent as four digits
            self._send(digit)
        self.sensitivity = float(self._receive().replace(",", ".")[4:])  # retrieve correction factor from OPM150

    def _get_single_measure(self) -> str:
        """Return a measurement result in the format: 1,0nA or 1,0uA."""
        return self._query("$E")[1:]  # remove 'I' prefix from response

    def _autogain(self, tmp_amplitude: str) -> str:
        """Adjust the gain until the measured value is within a valid range and return the measured value.

        The gain is moved up or down depending on whether the measured value is too high or too low.
        """
        if self.autogain_gain is None:
            self.autogain_gain = int(self.gain_steps[self._get_gain()][1:])  # get gain as int if not already set

        amplitude = float(tmp_amplitude[:-2].replace(",", "."))

        # The maximum output value of each gain level is AUTOGAIN_FULL_SCALE[gain]:
        # 1. Convert the measured amplitude into percent of it.
        # 2. If the value in percent is above 90 and the set gain level is greater than 1, set the new gain to gain - 1.
        #    If the value in percent is below 8 and the set gain level is lower than 5, set new gain to gain + 1
        # 3. If the OPM150 is a 100 kHz unit, multiply the value in percent by 3
        full_scale = AUTOGAIN_FULL_SCALE.get(self.autogain_gain)
        level = amplitude / full_scale if full_scale else 0.0

        if self.opm_is_100khz:
            level *= 3

        if level > AUTOGAIN_UPPER_LEVEL and self.autogain_gain > 1:
            self.autogain_gain -= 1
            self._set_gain_step(f"V{self.autogain_gain}")  # set new gain
            return self._autogain(self._get_single_measure())  # return new measurement or re-adjust gain
        if level < AUTOGAIN_LOWER_LEVEL and self.autogain_gain < MAX_GAIN_STEP:
            self.autogain_gain += 1
            self._set_gain_step(f"V{self.autogain_gain}")  # set new gain
            return self._autogain(self._get_single_measure())  # return new measurement or re-adjust gain
        return tmp_amplitude

    def _measure_current(self) -> float:
        """Measure the detector current in nA, adjusting the gain first if auto-gain is chosen."""
        amplitude = self._get_single_measure()
        if self.gain == "auto-gain":  # adjust gain if auto-gain is chosen
            amplitude = self._autogain(amplitude)
        unit = amplitude[amplitude.find("A") - 1 :]  # get unit from last two bytes of the response

        current = float(amplitude[:-2].replace(",", "."))

        if unit == "uA":
            current *= 1000  # convert µA to nA

        return current

    def _convert_current(self, current: float) -> float:
        """Convert a detector current in nA to the unit selected in the GUI."""
        sensitivity = 1.0
        if self.unit not in CURRENT_UNITS:
            sensitivity = self.sensitivity

        amplitude = current / (sensitivity * self.filter)

        if self.unit.startswith("n"):
            pass  # amplitude already nano, no need to convert
        elif self.unit.startswith("µ"):
            amplitude /= 1000  # nano to micro
        elif self.unit.startswith("m"):
            amplitude /= 1000000  # nano to milli
        elif self.unit == "dBm":
            amplitude = 10 * math.log10(amplitude / 1000000)
        else:
            amplitude /= 1000000000  # for A and W

        if self.unit in POWER_DENSITY_UNITS:
            amplitude = amplitude / (((self.aperture**2) / 400) * math.pi)

        # six significant digits: rounding to decimal places would turn small values in A or W into 0
        return float(f"{amplitude:.6g}")

    # Commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the OPM150 and its detector head ($I)."""
        return self._query("$I")

    @command(returns=("gain",), reads="setpoint")
    def get_gain(self) -> Gain:
        """Return the gain of the OPM150."""
        gain = self._get_gain()
        if not gain:
            msg = "The OPM150 answered the gain query with an unknown gain."
            raise RuntimeError(msg)
        return gain

    @command
    def set_gain(self, gain: Gain) -> None:
        """Set the gain of the OPM150."""
        self._set_gain_step(self.gain_steps[gain])
        self.autogain_gain = int(self.gain_steps[gain][1:])

    @command
    def set_wavelength(self, wavelength: Nanometers) -> None:
        """Set the wavelength the OPM150 uses for its power calibration."""
        self._set_wavelength(wavelength)

    @command(returns=("current",))
    def get_current(self) -> Nanoamperes:
        """Measure the detector current, adjusting the gain first if the GUI selects auto-gain."""
        return self._measure_current()
