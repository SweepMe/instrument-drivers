# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2026 SweepMe! GmbH (sweep-me.net)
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
#
# SweepMe! driver
# * Module: SMU
# * Instrument: Ossila X200

"""SweepMe! driver for the source measure channels of the Ossila X200."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# What the communication commands take and answer
Channel = Annotated[Literal["smu1", "smu2"], Selector()]
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
CurrentRangeIndex = Annotated[int, Range(1, 5)]
OversampleRateIndex = Annotated[int, Range(0, 19)]


class Device(EmptyDevice):
    """Driver for the Ossila X200."""

    # Highest and lowest current range index: index 1 is the 200 mA range, index 5 the 20 µA range
    HIGHEST_RANGE_INDEX = 1
    LOWEST_RANGE_INDEX = 5

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "X200"  # short name will be shown in the sequencer

        # SweepMe! parameters
        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Communication Parameters
        self.port_string: str = ""
        self.port_manager = True
        self.port_types = ["COM"]

        self.channel = "smu1"  # or smu2

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        """Parameters as received from the graphical user interface, never converted in place."""
        self.sweep_mode: str = "None"
        self.compliance: float = 1e-3  # in A
        self.range_option: str = "Auto"

        self.speed_dict = {
            "64": 0,
            "128": 1,
            "256": 2,
            "512": 3,
            "1024": 4,
            "2048": 5,
            "4096": 6,
            "8192": 7,
            "16384": 8,
            "32768": 9,
        }
        self.speed: int = 0  # index of the speed in the speed_dict
        self.average: int = 1

        self.current_ranges = {
            "Auto": 0,
            "200 mA": 1,
            "20 mA": 2,
            "2 mA": 3,
            "200 µA": 4,
            "20 µA": 5,
        }
        self.current_range_limits = {
            1: 0.2,  # 200 mA
            2: 0.02,  # 20 mA
            3: 0.002,  # 2 mA
            4: 0.0002,  # 200 µA
            5: 0.00002,  # 20 µA
        }
        """The current range limits are used for auto-ranging. If the measured current is above 90% of the current range
         limit, the driver will switch to the next higher range."""

        self.current_range_index: int = 1
        self.auto_range: bool = False

        self.voltage_ranges = {
            "333 µV precision (Sourcing mode)": 0,
            "100 µV (Measure mode)": 1,
            "50 µV (Measure mode)": 2,
        }
        self.voltage_range_index: int = 0

        self.high_impedance_mode: bool = False

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        del parameters
        return {
            "SweepMode": ["None", "Voltage in V"],
            "Channel": ["SMU1", "SMU2"],
            "Compliance": 1e-3,  # always in A
            "Average": 1,
            "Speed": list(self.speed_dict.keys()),
            "Range": list(self.current_ranges.keys()),
            # No 'RangeVoltage' field with self.voltage_ranges: no command was found to set the voltage range
            "ADC 2x Mode": False,
            "High impedance mode": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.sweep_mode = parameters.get("SweepMode", "None")
        self.channel = parameters.get("Channel", "SMU1").lower()

        self.speed = self.speed_dict.get(parameters.get("Speed", "64"), 0)
        if parameters.get("ADC 2x Mode", False):
            self.speed += 10  # if ADC 2x mode is enabled, add 10 to the OSR index according to the manual

        self.range_option = parameters.get("Range", "200 mA")
        # An unknown range gets an invalid index, which is refused in configure
        self.current_range_index = self.current_ranges.get(self.range_option, -1)
        if self.current_range_index == 0:  # auto range is enabled if the index is 0
            self.auto_range = True
            self.current_range_index = self.HIGHEST_RANGE_INDEX
        else:
            self.auto_range = False

        self.high_impedance_mode = parameters.get("High impedance mode", False)

    def initialize(self) -> None:
        """Initialize the device. This function is called only once at the start of the measurement."""
        # Do not call 'reset' here, because it performs a hard reset of the device which also disconnects the
        # communication.

    def configure(self) -> None:
        """Configure the device. This function is called every time the device is used in the sequencer."""
        if self.channel not in ["smu1", "smu2"]:
            msg = f"Invalid channel: {self.channel}. Must be 'SMU1' or 'SMU2'."
            raise ValueError(msg)

        average = self.gui_parameters.get("Average", 1)
        try:
            self.average = int(average)
        except ValueError as e:
            msg = f"Invalid value for Average: {average}. Must be an integer."
            raise ValueError(msg) from e
        self.set_average(self.channel, self.average)

        self.set_oversample_rate(self.channel, self.speed)

        if self.current_range_index == -1:
            msg = f"Invalid current Range: {self.range_option}. Use one of {', '.join(self.current_ranges)}."
            raise ValueError(msg)

        if self.auto_range:
            self.current_range_index = self.HIGHEST_RANGE_INDEX  # start with the highest range for auto-ranging

        self.set_current_range(self.channel, self.current_range_index)

        if self.sweep_mode.startswith("Voltage"):
            compliance = self.gui_parameters.get("Compliance", "1e-3")
            try:
                self.compliance = float(compliance)
            except ValueError as e:
                msg = f"Invalid value for Compliance: {compliance}. Must be a number."
                raise ValueError(msg) from e
            self.set_current_limit(self.channel, self.compliance)

        self.set_high_impedance(self.channel, self.high_impedance_mode)

    def poweron(self) -> None:
        """Enable the device."""
        self.set_output(self.channel, True)

    def poweroff(self) -> None:
        """Disable the device."""
        self.set_output(self.channel, False)

    def apply(self) -> None:
        """'apply' is used to set the new setvalue that is always available as 'self.value'."""
        if self.sweep_mode.startswith("Voltage"):
            if self.auto_range:
                # In auto range mode, the current range is updated in call() based on the measured current
                # We need to check if the current range should be increased for the new voltage
                while not self.is_run_stopped():
                    self.set_voltage(self.channel, float(self.value))
                    if self.has_error(self.channel):
                        # range is too low, increase it
                        if self.current_range_index > self.HIGHEST_RANGE_INDEX:
                            self.current_range_index -= 1  # go to next higher range
                            self.set_current_range(self.channel, self.current_range_index)
                            continue  # try to set the voltage again with the new range
                        # maximum range is reached. this case should be very rare, as the voltage limit is already
                        # handled by the voltage limit/compliance settings, but we handle it just in case.
                        msg = (
                            f"Voltage {self.value} V could not be set even in the highest current range. Please "
                            "check if the voltage limit is set correctly and if the device is working properly."
                        )
                        raise ValueError(msg)
                    # no error raised, the voltage was successfully set, break the loop
                    break

            else:  # not auto range, just set the voltage and check if it was successful
                self.set_voltage(self.channel, float(self.value))
                if self.has_error(self.channel):
                    msg = (
                        "Device is in error state, likely because the current range is set too low for the set "
                        "voltage. Please increase the current range."
                    )
                    raise ValueError(msg)

    def call(self) -> list:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        if self.auto_range:
            voltage, current = float("nan"), float("nan")  # initialize with NaN values
            while not self.is_run_stopped():
                try:
                    voltage, current = self.get_voltage_and_current(self.channel)
                except ValueError:  # current range is set too low
                    if self.current_range_index > self.HIGHEST_RANGE_INDEX:
                        self.current_range_index -= 1  # go to next higher range
                        self.set_current_range(self.channel, self.current_range_index)
                        continue  # try to measure again with the new range
                    # the maximum range is reached, return NaN
                    break

                # voltage and current were successfully measured, check if they are below 10% of the current range
                if abs(current) < 0.1 * self.current_range_limits[self.current_range_index]:
                    if self.current_range_index < self.LOWEST_RANGE_INDEX:
                        self.current_range_index += 1  # go to next lower range to increase accuracy
                        self.set_current_range(self.channel, self.current_range_index)
                        continue  # try to measure again with the new range
                    # the minimum range is reached, return the measured values
                    break

                # otherwise the current range is correct
                break
        else:
            voltage, current = self.get_voltage_and_current(self.channel)

        return [voltage, current]

    # Communication commands start here

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Get the device identification."""
        return self.port.query("version")

    @command(returns=("voltage", "current"))
    def get_voltage_and_current(self, channel: Channel) -> tuple[Volts, Amperes]:
        """Measure voltage and current of the channel."""
        response = self.port.query(f"{channel} measure 1")

        try:
            voltage, current = response.strip("[]").split(",")
            return float(voltage), float(current)
        except ValueError as e:
            msg = f"Invalid response from the device: {response}. Expected format: '[voltage,current]'. Error: {e}"
            raise ValueError(msg) from e

    @command
    def set_average(self, channel: Channel, average: int) -> None:
        """Set the number of readings that are averaged for the measurement."""
        self.port.write(f"{channel} set filter {average}")

    @command
    def set_current_limit(self, channel: Channel, current_limit: Amperes) -> None:
        """Set the positive and negative current limit (compliance) for the measurement. Default: 0.225 A."""
        self.port.write(f"{channel} set limiti {current_limit}")

    @command
    def set_voltage_limit(self, channel: Channel, voltage_limit: Volts) -> None:
        """Set the positive and negative voltage limit (compliance) for the measurement. Default: 200 V."""
        self.port.write(f"{channel} set limitv {voltage_limit}")

    @command
    def set_current_range(self, channel: Channel, current_range_index: CurrentRangeIndex) -> None:
        """Set the current range index: 1 (200 mA) to 5 (20 µA), see manual 5.2.4.

        The range determines the maximum measurable current, the accuracy and the resolution.
        """
        self.port.write(f"{channel} set range {current_range_index}")
        # Query the range to ensure that the device has switched to the new range before continuing
        _ = self.port.query(f"{channel} get range")

    @command
    def set_oversample_rate(self, channel: Channel, oversample_rate_index: OversampleRateIndex) -> None:
        """Set the oversample rate index of the measurement: 0-9, or 10-19 in ADC 2x mode, see manual 5.2.2."""
        self.port.write(f"{channel} set osr {oversample_rate_index}")

    @command
    def set_high_impedance(self, channel: Channel, high_impedance: bool) -> None:
        """Switch the high impedance mode of the channel on or off."""
        self.port.write(f"{channel} set hiz {int(high_impedance)}")

    @command
    def set_output(self, channel: Channel, output: bool) -> None:
        """Enable or disable the channel."""
        self.port.write(f"{channel} set enabled {int(output)}")

    @command
    def set_voltage(self, channel: Channel, voltage: Volts) -> None:
        """Set the output voltage."""
        self.port.write(f"{channel} set voltage {voltage}")

    @command(returns=("error",), reads="state")
    def has_error(self, channel: Channel) -> bool:
        """Check if the channel is in error state, e.g. because the current range is too low."""
        err = self.port.query(f"{channel} get error")
        return "true" in err.lower()
