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
# * Instrument: PREVAC TM13, TM14

from __future__ import annotations

import time
from typing import Annotated, Any

import numpy as np
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Hertz = Annotated[float, Unit("Hz")]
DeviceAddress = Annotated[int, Range(1, 254)]
LogicGroup = Annotated[int, Range(0, 254)]

# sample rate in Hz as shown in the GUI -> byte value of the request
SAMPLE_RATES = {
    "10.0": 1,
    "4.0": 2,
    "2.0": 3,
    "1.0": 4,
    "0.5": 5,
}
STANDARD_RATE = 4  # byte value for the standard rate of 1 Hz, used by the TM13
TM14 = 14
FREQUENCY_CONSTANT = 1.668e5  # Hz * cm
DENSITY_QUARTZ = 2.648  # g/cm^3

# function codes of the protocol
GET_FREQUENCY = 0x53
SET_DEVICE_ADDRESS = 0x58
SET_LOGIC_GROUP = 0x59
GET_PRODUCT_NUMBER = 0xFD
GET_SERIAL_NUMBER = 0xFE
BROADCAST_ADDRESS = 0xFF


class Device(EmptyDevice):
    """Driver for the PREVAC TM13 and TM14 thickness monitors: frequency, thickness, rate and crystal life."""

    def __init__(self) -> None:
        """Define the port, the communication addresses and the default variables."""
        super().__init__()

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 57600,  # default
            "stopbits": 1,
            "parity": "N",
            "timeout": 2.5,  # in case sampling rate is 0.5 Hz
        }

        self.shortname = "TM1x"
        self.variables = ["Frequency", "Thickness", "Rate", "XTAL life"]
        self.units = ["Hz", "nm", "A/s", "%"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.gui_parameters: dict[str, Any] = {}
        self.device_version: int = 13
        self.sample_rate: float = 1.0
        self.sample_rate_dict = SAMPLE_RATES

        self.frequency_max: float = 6.0
        self.frequency_min: float = 5.2
        self.tooling_factor: float = 1.0

        # Default Communication Parameters
        self.header = 0xAA
        self.device_address = 0xC8
        self.device_group = 0xA1  # 0xA1 for TM13 and TM14
        self.logic_group = 0xC8
        self.driver_address = 0x01

        # Material Properties
        self.initial_frequency: float = 0
        self.material_density: float = 0  # g/cm^3
        self.impedance_ratio: float = 1.0

        self.previous_thickness: float = 0
        self.previous_time: float = 0
        self.previous_rate: float = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "TM14 sample rate in Hz": list(SAMPLE_RATES),
            "Material density in g/cm^3": 1.0,
            "Impedance ratio": 1.0,
            "Tooling factor": 1.0,
            "Max frequency in MHz": 6.0,
            "Min frequency in MHz": 5.2,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; initialize() converts them."""
        self.gui_parameters = parameters

    def initialize(self) -> None:
        """Check the parameters, read the device version and the initial frequency."""
        self.sample_rate = self._float_parameter("TM14 sample rate in Hz", 1.0)
        if str(self.sample_rate) not in SAMPLE_RATES:
            msg = f"TM14 sample rate {self.sample_rate} Hz is not supported. Use one of {list(SAMPLE_RATES)}."
            raise ValueError(msg)
        self.material_density = self._float_parameter("Material density in g/cm^3", 1.0)
        self.impedance_ratio = self._float_parameter("Impedance ratio", 1.0)
        self.tooling_factor = self._float_parameter("Tooling factor", 1.0)
        self.frequency_max = self._float_parameter("Max frequency in MHz", 6.0)
        self.frequency_min = self._float_parameter("Min frequency in MHz", 5.2)

        self.device_version = self.get_device_version()
        self.reset_thickness()

        if self.initial_frequency == 0:
            msg = "PREVAC TM1x: Initial frequency is 0. Check the connection to crystal head."
            raise ConnectionError(msg)

    def call(self) -> list[float]:
        """Return frequency, thickness, rate and crystal life."""
        frequency = self.get_frequency()

        thickness = self.calculate_thickness(
            frequency,
            self.initial_frequency,
            self.material_density,
            self.impedance_ratio,
        )
        thickness *= self.tooling_factor

        rate = self.calculate_rate(thickness)
        crysta_life = self.calculate_crysta_life(frequency)

        return [frequency, thickness, rate, crysta_life]

    # --- Calculations ---

    def _float_parameter(self, key: str, default: float) -> float:
        """Return a GUI parameter as number."""
        value = self.gui_parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number, not '{value}'."
            raise ValueError(msg) from None

    @staticmethod
    def calculate_thickness(
        frequency: float,
        initial_frequency: float,
        density_material: float,
        impedance_ratio: float,
    ) -> float:
        """Calculate the thickness in nm from the frequency using Sauerbrey's equation."""
        normalization = (
            DENSITY_QUARTZ * FREQUENCY_CONSTANT / (np.pi * density_material * impedance_ratio * initial_frequency)
        )
        ratio = np.arctan(impedance_ratio * np.tan(np.pi * (frequency - initial_frequency) / frequency))

        # Convert from cm to nm
        return normalization * ratio * 1e7 * -1

    def calculate_rate(self, thickness: float) -> float:
        """Calculate the rate of the thickness change in A/s."""
        time_stamp = time.time()

        # First measurement or after reset_thickness
        if self.previous_thickness == 0 or self.previous_time == 0:
            rate = 0.0
            self.previous_time = time_stamp

        # Time stamp is the same as the previous time stamp, would give division by 0 error.
        elif time_stamp == self.previous_time:  # noqa: SIM114
            rate = self.previous_rate

        # If calculate_rate is called faster than the sampling rate of the device, the thickness does not change.
        # This would lead to a rate of 0. To avoid this, the rate is set to the previous rate.
        elif thickness == self.previous_thickness and time_stamp - self.previous_time < 1 / self.sample_rate:
            rate = self.previous_rate

        #  Standard case. Set previous_time to the time stamp of the current measurement.
        else:
            rate = (thickness - self.previous_thickness) / (time_stamp - self.previous_time)
            rate *= 10  # nm/s -> A/s
            self.previous_time = time_stamp

        self.previous_thickness = thickness
        self.previous_rate = rate

        return rate

    def calculate_crysta_life(self, frequency: float) -> float:
        """Calculate the crystal life in %."""
        frequency_mhz = frequency / 1e6
        life = (frequency_mhz - self.frequency_min) / (self.frequency_max - self.frequency_min) * 100.0

        return round(life, 2)

    # --- Protocol ---

    @staticmethod
    def calculate_checksum(contents: list[int]) -> int:
        """Return the checksum of a data frame: the sum of its bytes modulo 256."""
        return sum(contents) % 256

    def _send_dataframe(self, function_code: int, data: list[int]) -> None:
        """Generate the data frame and send it to the device."""
        length = len(data)

        checksum = self.calculate_checksum(
            [
                self.device_address,
                self.device_group,
                self.logic_group,
                self.driver_address,
                function_code,
                length,
                *data,
            ],
        )

        message = b""
        for char in [
            self.header,
            length,
            self.device_address,
            self.device_group,
            self.logic_group,
            self.driver_address,
            function_code,
            *data,
            checksum,
        ]:
            message += chr(char).encode("latin1")

        self.port.write(message)

    def _get_dataframe(self) -> str:
        """Read the answer frame and return its data field.

        The frame is read with port.read(), which strips trailing whitespace; data ending in such bytes can be cut.
        The checksum is not checked, as some commands do not return one.
        """
        message = self.port.read()
        header = message[0]
        if ord(header) != self.header:
            msg = f"PREVAC TM1x: Header does not match. {self.header} != {header}"
            raise ValueError(msg)

        length = ord(message[1])
        data = message[7 : 7 + length]

        if self.port.in_waiting() > 0:
            msg = f"PREVAC TM1x: There are still {self.port.in_waiting()} Bytes in waiting."
            raise ValueError(msg)

        return data

    def _check_answer(self) -> bool:
        """Return whether the device answered a command sent before; the answer is read to clear the buffer."""
        if self.port.in_waiting() > 0:
            self.port.read()
            return True
        return False

    # --- Communication commands ---

    @command(returns=("device_version",), reads="state")
    def get_device_version(self) -> int:
        """Return the device version, 13 or 14; the answer is not evaluated yet, so 13 is returned."""
        # a dummy request for the frequency, whose answer contains the device version
        self._send_dataframe(GET_FREQUENCY, [SAMPLE_RATES[str(self.sample_rate)], 0, 0, 0])
        self._get_dataframe()
        return 13

    @command(returns=("frequency",), reads="measurement")
    def get_frequency(self) -> Hertz:
        """Return the frequency of the crystal in Hz.

        Answer: bytes 0-3 frequency with 0.01 Hz resolution, 4 microbalance correction connected (1) or not (2),
        5 measurement number 0 to 255, 6-7 duration of the measurement in ms, 7 device version 13 or 14.
        """
        rate = SAMPLE_RATES[str(self.sample_rate)] if self.device_version == TM14 else STANDARD_RATE
        self._send_dataframe(GET_FREQUENCY, [rate, 0, 0, 0])
        response = self._get_dataframe()

        frequency = int.from_bytes(response[:4].encode("latin-1"), "big")
        return frequency / 100

    @command(kind="run", composite=True)
    def reset_thickness(self) -> None:
        """Reset the thickness by taking the current frequency as initial frequency."""
        self.initial_frequency = self.get_frequency()

    @command(returns=("product_number",), reads="state")
    def get_product_number(self) -> str:
        """Return the product number. Works without connected crystal head."""
        self._send_dataframe(GET_PRODUCT_NUMBER, [0, 0, 0, 0])
        return self._get_dataframe()

    @command(returns=("serial_number",), reads="state")
    def get_serial_number(self) -> str:
        """Return the serial number. Works without connected crystal head."""
        self._send_dataframe(GET_SERIAL_NUMBER, [0, 0, 0, 0])
        return self._get_dataframe()

    # WARNING: The following functions to change device address and logic group should be used with caution. They
    # enable serial communication with multiple devices. Changing the device address or logic group can lead to
    # communication problems with the device, as future commands are not received by the device. If by accident the
    # logic group is changed, use the detect_logic_group function to find the correct logic group.

    @command
    def set_device_address(self, device_address: DeviceAddress) -> None:
        """Set the device address; raise if the device does not answer. Only use if you know what you are doing."""
        self.device_address = BROADCAST_ADDRESS
        self._send_dataframe(SET_DEVICE_ADDRESS, [0, 0, 0, device_address])

        time.sleep(1)  # Timeout might be needed

        if not self._check_answer():
            msg = f"PREVAC TM1x: no answer to setting the device address {device_address}."
            raise ConnectionError(msg)
        self.device_address = device_address

    @command
    def set_logic_group(self, logic_group: LogicGroup) -> None:
        """Set the logic group; raise if the device does not answer. Only use if you know what you are doing."""
        self._send_dataframe(SET_LOGIC_GROUP, [0, 0, 0, logic_group])

        time.sleep(1)  # Timeout might be needed

        if not self._check_answer():
            msg = f"PREVAC TM1x: no answer to setting the logic group {logic_group}."
            raise ConnectionError(msg)
        self.logic_group = logic_group

    @command(returns=("logic_group",), reads="state")
    def detect_logic_group(self) -> int:
        """Return the logic group the device answers to, or -1; the logic group used is changed while searching."""
        timeout = 0.1
        for logic_group in range(254):
            self.logic_group = logic_group
            self.port.clear()

            # a dummy request to check whether the device responds
            self._send_dataframe(GET_SERIAL_NUMBER, [0, 0, 0, 0])

            # The timeout is important, otherwise the response might be detected at a later logic group
            time.sleep(timeout)
            if self._check_answer():
                return logic_group

        return -1
