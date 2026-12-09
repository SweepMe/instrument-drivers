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
# * Instrument: Artifex Engineering TZA500

from __future__ import annotations

import sys
from time import sleep
from typing import Annotated, Literal

import ftd2xx
from pysweepme import EmptyDevice
from pysweepme.commands import Unit, command

Gain = Literal["x1", "x10", "x100", "x1000", "x10000", "x100000"]
Bandwidth = Literal["10 kHz", "1 kHz", "100 Hz", "10 Hz"]
Nanoamperes = Annotated[float, Unit("nA")]

CURRENT_UNITS = ("nA", "µA", "mA", "A")
INITIAL_ACTIONS = ("None", "Auto zero", "Auto zero reset")

MAX_GAIN_STEP = 6
MAX_AUTOGAIN_STEPS = 6  # the auto-gain stops after this many gain changes
# Maximum output value in percent per gain step; steps 4 to 6 repeat 1 to 3 (this is not a typo)
AUTOGAIN_FULL_SCALE = {1: 122.85, 2: 12.285, 3: 1.2285, 4: 122.85, 5: 12.285, 6: 1.2285}
AUTOGAIN_UPPER_LEVEL = 90.0  # percent of full scale above which the gain is lowered
AUTOGAIN_LOWER_LEVEL = 8.0  # percent of full scale below which the gain is raised
AUTOGAIN_LOWERED = 1
AUTOGAIN_RAISED = 2


class Device(EmptyDevice):
    """Driver for the Artifex Engineering TZA500 transimpedance amplifier."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "TZA500"
        self.variables = ["Current"]
        self.units = ["nA"]
        self.plottype = [True]
        self.savetype = [True]
        self.port_manager = False

        self.port: str = ""
        self.port_serial: str = ""
        self.driver_name: str = "TZA500"
        self.instance_key: str = ""
        self.device = None

        self.gain_steps: dict = {
            "x1": "V1",
            "x10": "V2",
            "x100": "V3",
            "x1000": "V4",
            "x10000": "V5",
            "x100000": "V6",
            "Auto": "auto-gain",
        }
        self.gain_step_commands = {v: k for k, v in self.gain_steps.items() if v != "auto-gain"}

        self.bandwidth_steps: dict = {
            "10 kHz": "B1",
            "1 kHz": "B2",
            "100 Hz": "B3",
            "10 Hz": "B4",
        }
        self.bandwidth_step_commands = {v: k for k, v in self.bandwidth_steps.items()}

        self._units: list = [
            "Nanoampere (nA)",
            "Microampere (µA)",
            "Milliampere (mA)",
            "Ampere (A)",
            "Nanowatts (nW)",
            "Microwatts (µW)",
            "Milliwatts (mW)",
            "Watts (W)",
        ]
        self._initial_auto_zero = list(INITIAL_ACTIONS)

        # GUI values as entered, converted in configure()
        self.gui_unit: str = self._units[0]
        self.gui_gain: str = "x1"
        self.gui_bandwidth: str = "10 kHz"
        self.gui_sensitivity = 1.0

        # Converted values
        self.unit: str = "nA"
        self.sensitivity: float = 1.0
        self.autogain_gain: int | None = None
        self.gain: str = self.gain_steps["x1"]
        self.max_gain: int = MAX_GAIN_STEP

        self.bandwidth: str = ""
        self.initial_auto_zero: str = ""
        self.invert_input_polarity: bool = False

        self.result: float = float("nan")

        self.tza_comm_max_retries: int = 800

        self.tza_fw: str = ""
        self.tza_serial: str = ""
        self.tza_date_of_manufacturing: str = ""

        self.tza_detector_serial: str = ""

    @staticmethod
    def find_ports() -> list[str]:
        """Return the connected TZA500 as '<description> - <serial number>'."""
        tza500_found = []

        if sys.platform != "win32":
            ftd2xx.setVIDPID(0x0403, 0x9A69)  # for Linux and macOS

        number_of_devices = ftd2xx.createDeviceInfoList()

        for i in range(number_of_devices):
            dev = ftd2xx.getDeviceInfoDetail(i)
            description = dev["description"].decode(errors="ignore")
            if "TZA500" in description:
                tza500_found.append(f"{description} - {dev['serial'].decode(errors='ignore')}")

        return tza500_found

    def update_gui_parameters(self, parameters: dict) -> dict:
        """Return the GUI parameters; the sensitivity is shown only for power units."""
        unit = parameters.get("Unit", self._units[0])
        gui_parameters = {
            "Unit": self._units,
            "Gain": list(self.gain_steps.keys()),
            "Bandwidth": list(self.bandwidth_steps.keys()),
            "Initial action": self._initial_auto_zero,
            "Invert input polarity": False,
        }
        if unit in ["Nanowatts (nW)", "Microwatts (µW)", "Milliwatts (mW)", "Watts (W)"]:
            gui_parameters["Sensitivity"] = 1.0

        return gui_parameters

    def apply_gui_parameters(self, parameters: dict) -> None:
        """Store the GUI parameters and set the returned variable and unit."""
        self.port = parameters.get("Port", "")

        self.gui_unit = parameters.get("Unit", self._units[0])
        self.gui_gain = parameters.get("Gain", "x1")
        self.gui_bandwidth = parameters.get("Bandwidth", "10 kHz")
        self.initial_auto_zero = parameters.get("Initial action", "None")
        self.invert_input_polarity = bool(parameters.get("Invert input polarity", False))
        self.gui_sensitivity = parameters.get("Sensitivity", 1.0)

        self.unit = self.gui_unit[self.gui_unit.find("(") + 1 : self.gui_unit.find(")")]  # unit between brackets
        self.units = [self.unit]
        # Kept as released: the check is case-sensitive, so 'Ampere (A)' returns the variable 'Power'
        if self.gui_unit.count("ampere") > 0:
            self.variables = ["Current"]
        else:
            self.variables = ["Power"]

    def connect(self) -> None:
        """Open the TZA500, or reuse the connection another driver instance has opened."""
        if " - " not in self.port:
            msg = f"Select a TZA500 in the Port field ('<description> - <serial number>'), not '{self.port}'."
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

            answer = self._query("$U")
            if answer != "U OK":
                self.disconnect()
                msg = f"The TZA500 did not answer the connection request with 'U OK' but '{answer}'."
                raise ConnectionError(msg)

    def disconnect(self) -> None:
        """Close the TZA500 unless another driver instance has closed it already."""
        if self.instance_key not in self.device_communication:
            self.device = None
            return

        if self.device is not None:
            self.device.close()
            self.device = None

        if self.instance_key in self.device_communication:
            self.device_communication.pop(self.instance_key)

    def initialize(self) -> None:
        """Read the identification of the TZA500."""
        info = self._query("$I").splitlines()

        # get TZA500 Firmware version
        self.tza_fw = "" if info[0].find("FW") == -1 else info[0][info[0].find("FW") + 2 :]

        self.tza_serial = info[1][8:]  # get TZA500 serial number
        self.tza_date_of_manufacturing = info[2][23:]  # get TZA500 date of Manufacturing

    def configure(self) -> None:
        """Convert and check the GUI parameters, then set polarity, gain, bandwidth and the initial action."""
        self._convert_gui_parameters()

        self._reset_auto_zero()
        self.autogain_gain = int(self.gain_steps[self._get_gain()][1:])  # set current gain value for autogain

        self._set_polarity_inverted(self.invert_input_polarity)

        if self.gain != "auto-gain":  # set gain if auto-gain is not chosen
            self._set_gain_step(self.gain)

        self._set_bandwidth_step(self.bandwidth)

        if self.initial_auto_zero == "Auto zero":
            if not self._auto_zero():
                msg = "The TZA500 did not accept the auto zero command."
                raise RuntimeError(msg)
        elif self.initial_auto_zero == "Auto zero reset" and not self._reset_auto_zero():
            msg = "The TZA500 did not accept the auto zero reset command."
            raise RuntimeError(msg)

    def measure(self) -> None:
        """Measure the input current and convert it to the selected unit."""
        self.result = self._convert_current(self._measure_current())

    def call(self) -> list:
        """Return the measured value in the selected unit."""
        return [self.result]

    # Helpers

    def _convert_gui_parameters(self) -> None:
        """Convert and check the GUI parameters."""
        if self.gui_unit not in self._units:
            msg = f"Unit '{self.gui_unit}' is not supported. Choose one of {self._units}."
            raise ValueError(msg)
        if self.gui_gain not in self.gain_steps:
            msg = f"Gain '{self.gui_gain}' is not supported. Choose one of {list(self.gain_steps)}."
            raise ValueError(msg)
        self.gain = self.gain_steps[self.gui_gain]
        if self.gui_bandwidth not in self.bandwidth_steps:
            msg = f"Bandwidth '{self.gui_bandwidth}' is not supported. Choose one of {list(self.bandwidth_steps)}."
            raise ValueError(msg)
        self.bandwidth = self.bandwidth_steps[self.gui_bandwidth]
        if self.initial_auto_zero not in INITIAL_ACTIONS:
            msg = f"Initial action '{self.initial_auto_zero}' is not supported. Choose one of {list(INITIAL_ACTIONS)}."
            raise ValueError(msg)
        try:
            self.sensitivity = float(self.gui_sensitivity)
        except ValueError:
            msg = f"Sensitivity must be a number, not '{self.gui_sensitivity}'."
            raise ValueError(msg) from None
        if self.unit not in CURRENT_UNITS and self.sensitivity <= 0:
            msg = f"Sensitivity must be greater than 0, not {self.sensitivity}."
            raise ValueError(msg)

    def _send(self, msg: str) -> None:
        if self.device is None:
            error = "The TZA500 is not connected."
            raise ConnectionError(error)

        self.device.write(msg.encode())

    def _receive(self) -> str:
        if self.device is None:
            error = "The TZA500 is not connected."
            raise ConnectionError(error)
        msg = b""
        i = 0
        while i < self.tza_comm_max_retries:
            if self.device.getQueueStatus() > 0:  # check if bytes in buffer
                msg = self.device.read(self.device.getQueueStatus())  # read entire buffer
                while not msg.endswith(b"\r"):  # append buffer until '\r' is found
                    msg = msg + self.device.read(self.device.getQueueStatus())

                return msg.decode(errors="ignore").replace("\r", "").strip()
            sleep(0.01)
            i += 1
        error = "No valid answer received from the TZA500."
        raise TimeoutError(error)

    def _query(self, msg: str) -> str:
        self._send(msg)
        return self._receive()

    def _get_gain(self) -> str:
        """Return the gain label, e.g. 'x1', or '' if the answer is not understood."""
        return self.gain_step_commands.get(self._query("V?"), "")

    def _set_gain_step(self, gain_command: str) -> None:
        """Send a gain command 'V1' to 'V6'."""
        if gain_command not in self.gain_step_commands:
            msg = f"Gain command '{gain_command}' is not supported. Choose one of {list(self.gain_step_commands)}."
            raise ValueError(msg)
        answer = self._query(gain_command)
        if self.initial_auto_zero == "Auto zero":
            sleep(0.2)
        if answer != gain_command + " OK":
            msg = f"The TZA500 did not accept gain {self.gain_step_commands[gain_command]}: '{answer}'."
            raise RuntimeError(msg)

    def _get_bandwidth(self) -> str:
        """Return the bandwidth label, e.g. '10 kHz', or '' if the answer is not understood."""
        return self.bandwidth_step_commands.get(self._query("B?"), "")

    def _set_bandwidth_step(self, bandwidth_command: str) -> None:
        """Send a bandwidth command 'B1' to 'B4'."""
        if bandwidth_command not in self.bandwidth_step_commands:
            msg = f"Bandwidth command '{bandwidth_command}' is not supported. "
            msg += f"Choose one of {list(self.bandwidth_step_commands)}."
            raise ValueError(msg)
        answer = self._query(bandwidth_command)
        if answer != bandwidth_command + " OK":
            msg = f"The TZA500 did not accept bandwidth {self.bandwidth_step_commands[bandwidth_command]}: '{answer}'."
            raise RuntimeError(msg)

    def _set_polarity_inverted(self, polarity_inverted: bool) -> None:
        polarity_command = "C" if polarity_inverted else "N"
        answer = self._query(f"${polarity_command}")
        if answer != polarity_command + " OK":
            msg = f"The TZA500 did not accept the input polarity: '{answer}'."
            raise RuntimeError(msg)

    def _auto_zero(self) -> bool:
        """Start the auto zero and return whether the TZA500 accepted it."""
        answer = self._query("$A")
        if answer.count("Gain: ") > 0:
            self.max_gain = int(answer[-1])
            sleep(0.2)
            return True
        if answer.count("A OK") > 0:
            self.max_gain = MAX_GAIN_STEP
            sleep(0.5)
            return True
        return False

    def _reset_auto_zero(self) -> bool:
        """Cancel the auto zero and return whether the TZA500 accepted it."""
        if self._query("$R") != "R OK":
            return False
        self.max_gain = MAX_GAIN_STEP
        sleep(0.05)
        return True

    def _get_single_measure(self) -> str:
        """Return a measurement result in the format: 1,0nA or 1,0uA."""
        return self._query("$E")[1:].strip()  # remove 'I' prefix from response

    def _autogain(self, tmp_amplitude: str, recursion: int, last_operation: int | None = None) -> str:
        """Adjust the gain until the measured value is within a valid range and return the measured value.

        The gain is moved up or down depending on whether the measured value is too high or too low.
        """
        if recursion >= MAX_AUTOGAIN_STEPS:
            return tmp_amplitude

        if self.autogain_gain is None:
            self.autogain_gain = int(self.gain_steps[self._get_gain()][1:])  # get gain as int if not already set

        amplitude = float(tmp_amplitude[:-2].replace(",", "."))

        # The maximum output value of each gain level is AUTOGAIN_FULL_SCALE[gain]:
        # 1. Convert the measured amplitude into percent of it.
        # 2. If the value in percent is above 90 and the set gain level is greater than 1, set the new gain to gain - 1.
        #    If the value in percent is below 8 and the set gain level is lower than the maximum, set it to gain + 1.
        full_scale = AUTOGAIN_FULL_SCALE.get(self.autogain_gain)
        level = amplitude / full_scale if full_scale else 0.0

        if level > AUTOGAIN_UPPER_LEVEL and self.autogain_gain > 1:
            self.autogain_gain -= 1
            self._set_gain_step(f"V{self.autogain_gain}")  # set new gain
            # return new measurement or re-adjust gain
            return self._autogain(self._get_single_measure(), recursion + 1, AUTOGAIN_LOWERED)
        if level < AUTOGAIN_LOWER_LEVEL and self.autogain_gain < self.max_gain:
            if last_operation == AUTOGAIN_LOWERED:
                recursion = MAX_AUTOGAIN_STEPS
            self.autogain_gain += 1
            self._set_gain_step(f"V{self.autogain_gain}")  # set new gain
            # return new measurement or re-adjust gain
            return self._autogain(self._get_single_measure(), recursion + 1, AUTOGAIN_RAISED)
        return tmp_amplitude

    def _measure_current(self) -> float:
        """Measure the input current in nA, adjusting the gain first if auto-gain is chosen."""
        amplitude = self._get_single_measure()
        if self.gain == "auto-gain":  # adjust gain if auto-gain is chosen
            amplitude = self._autogain(amplitude, 0)
        unit = amplitude[amplitude.find("A") - 1 :]  # get unit from last two bytes of the response

        current = float(amplitude[:-2].replace(",", "."))

        if unit == "uA":
            current *= 1000  # convert µA to nA

        return current

    def _convert_current(self, current: float) -> float:
        """Convert an input current in nA to the unit selected in the GUI."""
        sensitivity = 1.0
        if self.unit not in CURRENT_UNITS:
            sensitivity = self.sensitivity

        amplitude = current / sensitivity

        if self.unit.startswith("n"):
            amplitude = round(amplitude, 3)
        elif self.unit.startswith("µ"):
            amplitude /= 1000  # nano to micro
            amplitude = round(amplitude, 6)
        elif self.unit.startswith("m"):
            amplitude /= 1000000  # nano to milli
            amplitude = round(amplitude, 9)
        else:
            amplitude /= 1000000000  # for A and W
            amplitude = round(amplitude, 12)

        return amplitude

    # Commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the TZA500 ($I)."""
        return self._query("$I")

    @command(returns=("gain",), reads="setpoint")
    def get_gain(self) -> Gain:
        """Return the gain of the TZA500."""
        gain = self._get_gain()
        if not gain:
            msg = "The TZA500 answered the gain query with an unknown gain."
            raise RuntimeError(msg)
        return gain

    @command
    def set_gain(self, gain: Gain) -> None:
        """Set the gain of the TZA500."""
        self._set_gain_step(self.gain_steps[gain])
        self.autogain_gain = int(self.gain_steps[gain][1:])

    @command(returns=("bandwidth",), reads="setpoint")
    def get_bandwidth(self) -> Bandwidth:
        """Return the analog bandwidth of the TZA500."""
        bandwidth = self._get_bandwidth()
        if not bandwidth:
            msg = "The TZA500 answered the bandwidth query with an unknown bandwidth."
            raise RuntimeError(msg)
        return bandwidth

    @command
    def set_bandwidth(self, bandwidth: Bandwidth) -> None:
        """Set the analog bandwidth of the TZA500."""
        self._set_bandwidth_step(self.bandwidth_steps[bandwidth])

    @command(returns=("polarity_inverted",), reads="setpoint")
    def is_polarity_inverted(self) -> bool:
        """Return whether the input polarity is inverted."""
        answer = self._query("$F")
        if answer == "F0":
            return False
        if answer == "F1":
            return True
        msg = f"The TZA500 answered the polarity query with '{answer}' instead of 'F0' or 'F1'."
        raise RuntimeError(msg)

    @command
    def set_polarity_inverted(self, polarity_inverted: bool) -> None:
        """Invert the input polarity or set it back to normal."""
        self._set_polarity_inverted(polarity_inverted)

    @command
    def auto_zero(self) -> None:
        """Set the current level of each gain stage to zero."""
        if not self._auto_zero():
            msg = "The TZA500 did not accept the auto zero command."
            raise RuntimeError(msg)

    @command
    def reset_auto_zero(self) -> None:
        """Cancel the auto zero, so that the signal returns to its original level."""
        if not self._reset_auto_zero():
            msg = "The TZA500 did not accept the auto zero reset command."
            raise RuntimeError(msg)

    @command(returns=("current",))
    def get_current(self) -> Nanoamperes:
        """Measure the input current, adjusting the gain first if the GUI selects auto-gain."""
        return self._measure_current()
