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

# SweepMe! driver
# * Module: Logger
# * Instrument: Keysight 816xx Lightwave Multimeter/Measurement System/Multichannel System

from __future__ import annotations

import struct
import time
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

POWER_UNITS = ["W", "dBm"]

# +30 to -110 dBm
POWER_RANGES = ["Auto"] + [f"{power:+} dBm" if power != 0 else "0 dBm" for power in range(30, -120, -10)]

# the value the instrument returns instead of a power it cannot measure
ERROR_VALUE = 3.402823e38

# the slot of the power meter module, e.g. "1"
Slot = Annotated[str, Selector()]
# the channel of a power meter module with two heads, "1" or "2"
Channel = Annotated[str, Selector()]
PowerUnit = Literal["W", "dBm"]
ReferenceState = Literal["absolute", "relative"]
# IGNore: ignore incoming triggers. SMEasure: start a single measurement. CMEasure: start a complete measurement.
# NEXTstep: perform the next step of a stepped sweep. SWStart: start a sweep cycle.
TriggerResponse = Literal["ign", "sme", "cme", "next", "sws"]
Seconds = Annotated[float, Unit("s")]
Nanometers = Annotated[float, Unit("nm")]
Meters = Annotated[float, Unit("m")]


class Device(EmptyDevice):
    """Driver for the Keysight 816xx Lightwave system."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "816xx"  # short name will be shown in the sequencer

        # SweepMe! parameters
        self.variables = ["Power"]
        self.units = ["W"]
        self.plottype = [True]
        self.savetype = [True]

        # Communication Parameters
        self.port_string: str = ""
        self.port_manager = True
        self.port_types = ["GPIB"]

        # If multiple channels of the same device are used in the same branch, only one channel is the primary channel
        # that configures shared settings and handles parameter logging
        self.is_primary_channel: bool = True
        self.identifier: str = ""  # Unique identifier for the device instance, based on port and slot

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.slot: str = "1"  # Slot number of the power meter
        self.channel: str = "1"  # In case the connected power meter has multiple channels
        self.averaging_time: float = 0.1  # in seconds
        self.power_units = POWER_UNITS
        self.power_unit: str = "W"  # can be "W" or "dBm"
        self.wavelength: float = 1550.0
        self.measured_power: float | list[float] = float("nan")  # Measured power value, initialized to NaN

        self.power_ranges = POWER_RANGES
        self.power_range: str = "Auto"

        # List mode
        self.list_mode: bool = False  # If True, the device will operate in list mode
        self.list_length: int = 0  # Length of the list in list mode, default is 0 (no list mode)

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Returns a dictionary with keys and values to generate GUI elements in the SweepMe! GUI."""
        new_parameters = {
            "Channel": ["1", "2"],
            "Slot": "1",
            "Power unit": POWER_UNITS,
            "Power range": POWER_RANGES,
            "Averaging in s": "0.1",
            "Wavelength in nm": "1550",  # Default wavelength, can be changed later
            "Mode": ["Single", "Parameter Logging"],
        }

        if parameters.get("Mode") == "Parameter Logging":
            new_parameters.update(
                {
                    "Data points": "10",
                    "Trigger": ["External"],
                },
            )

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.channel = str(parameters.get("Channel", "1"))
        self.slot = str(parameters.get("Slot", "1"))
        self.identifier = f"{self.port_string}_{self.slot}"

        self.power_unit = parameters.get("Power unit", "W")
        self.units = [self.power_unit]

        self.power_range = parameters.get("Power range", "Auto")
        self.list_mode = parameters.get("Mode", "Single") == "Parameter Logging"

    def configure(self) -> None:
        """Configure the device. This function is called every time the device is used in the sequencer."""
        self._convert_gui_parameters()

        # handle multiple instances in the configure step to only compare with other instances in the same branch
        self.handle_multiple_instances()
        self.is_primary_channel = self.device_communication[self.identifier]["channels"][0] == self.channel

        # list mode only supports W, the power is converted to dBm in read_result()
        self.set_power_unit(self.slot, self.channel, "W" if self.list_mode else self.power_unit)
        self.set_power_range(self.slot, self.channel, self.power_range)

        # a wavelength of 0 means that the wavelength is not set
        if self.wavelength != 0:
            self.set_wavelength(self.slot, self.channel, self.wavelength)

        if self.list_mode and self.is_primary_channel:
            self.set_trigger_configuration(1)  # activate trigger input connector page 214
            # list mode uses external trigger
            self.configure_input_trigger_response(self.slot, "sme")
            self.set_parameter_logging(self.slot, self.list_length, self.averaging_time)

        if not self.list_mode:
            self.set_averaging_time(self.slot, self.averaging_time)
            # Set the software trigger system to non-continuous mode
            self.set_continuous_initiation(self.slot, False)

    def unconfigure(self) -> None:
        """When leaving the branch, reset the information in device_communication."""
        if self.identifier in self.device_communication:
            saved_parameters = self.device_communication[self.identifier]
            if len(saved_parameters["channels"]) == 1:
                del self.device_communication[self.identifier]
            elif self.channel in saved_parameters["channels"]:
                saved_parameters["channels"].remove(self.channel)

        if self.is_primary_channel:
            # ignore input triggers to display standard measurements on the device GUI
            self.configure_input_trigger_response(self.slot, "ign")

    def start(self) -> None:
        """Start the parameter logging, which then awaits the input triggers."""
        if self.list_mode and self.is_primary_channel:
            # Start sensor lambda logging, will await input trigger. Can only be sent to primary channel,
            # secondary channel will be also affected
            # Generally, a continuous sweep can only be started if (page 210):
            # - the trigger frequency, derived from the sweep speed and sweep step, is <= 40kHz, or <=1MHz for 81602A,
            #   81606A, 81607A, 81608A, and 81960A.
            # - the number of triggers, calculated from the sweep span and sweep span, is <=100001
            # - the start wavelength is less than the stop wavelength.
            # In addition, a continuous sweep with lambda logging requires:
            # - the trigger output to be set to step finished
            # - modulation set to coherence control or off.
            self.start_parameter_logging(self.slot)

    def measure(self) -> None:
        """Trigger the acquisition of new data."""
        # As the trigger is run for all channels, only the primary channel sends the trigger command to avoid doubling
        if self.is_primary_channel and not self.list_mode:
            self.initiate_software_trigger(self.slot)

    def request_result(self) -> None:
        """Wait until the measurement is complete and the results are ready to be read."""
        if self.list_mode and self.is_primary_channel:
            # If the averaging time is much smaller than the sweep time of the laser, the timeout needs to be increased
            expected_time = self.list_length * self.averaging_time
            timeout_s = max(expected_time * 2, 15)

            while True:
                if self.is_run_stopped():
                    break

                # Status can either be PROGRESS, COMPLETE, or NONE.
                # Can only be sent to primary channel, secondary channel will always return COMPLETE
                status = self.get_function_state(self.slot)

                if "COMPLETE" in status:
                    break

                if timeout_s <= 0:
                    # Lambda logging does not work if the averaging time is larger than the time between triggers
                    # It might be needed to keep the averaging time <50% of the time between triggers
                    msg = (
                        f"Sweep did not finish within the timeout period of {max(expected_time * 2, 15)}s. Please "
                        f"make sure that the list length matches the number of triggers and that the averaging time "
                        f"is smaller than the time between triggers. If needed, the minimum timeout can be increased"
                        f" in the driver code."
                    )
                    raise TimeoutError(msg)

                time.sleep(0.1)
                timeout_s -= 0.1

    def read_result(self) -> None:
        """Read the measured data.

        Do not split between request and read results to prevent communication problems when reading multiple channels.
        """
        if self.list_mode:
            measured_powers = self.get_list_mode_data(self.slot, self.channel)
            if self.units[0].lower() == "dbm":
                measured_powers = [self.convert_watt_to_dbm(p) for p in measured_powers]
            self.measured_power = measured_powers
        else:
            self.measured_power = self.fetch_power(self.slot, self.channel)

    def call(self) -> list[float] | list[list[float]]:
        """Return the power as a list to prevent SweepMe! from interpreting the list mode data as individual values."""
        # stop logging - can only be sent to primary channel
        if self.list_mode and self.is_primary_channel:
            self.stop_parameter_logging(self.slot)
        return [self.measured_power]

    # Helper Functions

    def _convert_gui_parameters(self) -> None:
        """Convert and validate the GUI parameters that configure() needs."""
        if self.power_unit not in POWER_UNITS:
            msg = f"Power unit '{self.power_unit}' is not supported. Use one of {POWER_UNITS}."
            raise ValueError(msg)
        if self.power_range not in POWER_RANGES:
            msg = f"Invalid power range: {self.power_range}. Must be one of {POWER_RANGES}."
            raise ValueError(msg)

        try:
            self.averaging_time = float(self.gui_parameters.get("Averaging in s", "0.1"))
        except ValueError:
            self.averaging_time = 0.1

        wavelength = self.gui_parameters.get("Wavelength in nm", "1550")
        try:
            self.wavelength = float(wavelength)
        except ValueError:
            msg = f"Invalid wavelength: {wavelength}"
            raise ValueError(msg) from None
        if self.wavelength < 0:
            msg = f"Invalid wavelength: {self.wavelength}"
            raise ValueError(msg)

        if self.list_mode:
            try:
                self.list_length = int(self.gui_parameters.get("Data points", "10"))
            except ValueError:
                self.list_length = 1
            if self.list_length <= 0:
                msg = "List length must be a positive integer."
                raise ValueError(msg)
        else:
            # reset list length to avoid conflicts in device_communication when switching back to single mode
            self.list_length = 1

    def handle_multiple_instances(self) -> None:
        """Handle multiple instances of the device in the sequencer.

        If multiple channels of the same device are used, ensure that shared parameters are consistent. Choose one
        channel as the primary channel to configure shared settings and handle parameter logging, if applicable.
        """
        if self.identifier not in self.device_communication:
            self.device_communication[self.identifier] = {
                "auto_range": self.power_range == "Auto",
                "list_length": self.list_length,
                "averaging": self.averaging_time,
                "channels": [self.channel],
            }

        else:
            saved_parameters = self.device_communication[self.identifier]
            if saved_parameters["auto_range"] != (self.power_range == "Auto"):
                msg = "All channels in a device must either use all auto range or all fixed range."
                raise ValueError(msg)

            if saved_parameters["list_length"] != self.list_length:
                msg = (
                    "All channels in a device must use the same Parameter Logging configuration (data points and "
                    "averaging)."
                )
                raise ValueError(msg)

            if saved_parameters["averaging"] != self.averaging_time:
                msg = "All channels in a device must use the same averaging time."
                raise ValueError(msg)

            # add channel to list of channels if not already present
            if self.channel in saved_parameters["channels"]:
                msg = f"Channel {self.channel} is already in use for device {self.identifier}."
                raise ValueError(msg)

            self.device_communication[self.identifier]["channels"].append(self.channel)

    @staticmethod
    def handle_error_value(value: float) -> float:
        """Convert the error value returned by the device to NaN."""
        if value >= ERROR_VALUE:
            return float("nan")
        return value

    @staticmethod
    def convert_watt_to_dbm(power_w: float) -> float:
        """Convert power in Watts to dBm."""
        if power_w <= 0 or np.isnan(power_w):
            return float("nan")
        return float(10 * (np.log10(power_w) + 3))

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the device."""
        return self.port.query("*IDN?").strip()

    # check_driver: ignore DC004 - a helper the setters call after each write, no command of its own
    def wait_for_opc(self, timeout: float = 10.0) -> None:
        """Wait for the operation complete (OPC) bit to be set; the setters call it after each write."""
        start_time = time.time()
        while time.time() - start_time < timeout:
            status = self.port.query("*OPC?")
            if status.strip() == "1":
                break
        else:
            msg = f"Operation did not complete within the timeout period of {timeout}s."
            raise TimeoutError(msg)

    @command
    def set_averaging_time(self, slot: Slot, averaging_time: Seconds) -> None:
        """Set the averaging time for the power measurement."""
        self.port.write(f"sens{slot}:pow:atim {averaging_time}")
        self.wait_for_opc()

    @command(returns=("averaging_time",), reads="setpoint")
    def get_averaging_time(self, slot: Slot, channel: Channel) -> Seconds:
        """Get the current averaging time for the power measurement."""
        response = self.port.query(f"sens{slot}:chan{channel}:pow:atim?")
        return float(response.strip())

    @command(composite=True)  # check_driver: ignore DC008 - auto range off, then the range
    def set_power_range(self, slot: Slot, channel: Channel, power_range: str) -> None:
        """Set a fixed power range, e.g. '-10 dBm', or 'Auto' to switch on the automatic power ranging.

        The automatic power ranging can only be set for both channels at the same time.
        """
        if power_range not in POWER_RANGES:
            msg = f"Invalid power range: {power_range}. Must be one of {POWER_RANGES}."
            raise ValueError(msg)

        if power_range.lower() == "auto":
            self.set_automatic_power_range(slot, True)
            return

        self.set_automatic_power_range(slot, False)
        self.port.write(f"sens{slot}:chan{channel}:pow:rang {power_range}")
        self.wait_for_opc()

    @command
    def set_automatic_power_range(self, slot: Slot, automatic_power_range: bool) -> None:
        """Enable or disable automatic power ranging.

        Can only be set for both channels at the same time.
        """
        if automatic_power_range:
            self.port.write(f"sens{slot}:pow:rang:auto on")
        else:
            self.port.write(f"sens{slot}:pow:rang:auto off")
        self.wait_for_opc()

    @command
    def set_power_unit(self, slot: Slot, channel: Channel, power_unit: PowerUnit) -> None:
        """Set the power unit to either W or dBm."""
        if power_unit.lower() not in ["w", "dbm"]:
            msg = "Unit must be 'W' or 'dBm'."
            raise ValueError(msg)

        unit = "DBM" if power_unit.lower() == "dbm" else "Watt"
        self.port.write(f"sens{slot}:chan{channel}:pow:unit {unit}")
        self.wait_for_opc()

    @command
    def set_wavelength(self, slot: Slot, channel: Channel, wavelength: Nanometers) -> None:
        """Sets the sensor wavelength.

        Frequent use of this command can conflict with the timing of autoranging in some configurations.
        Auto range can be disabled before and enabled after the command if needed.
        """
        if wavelength <= 0:
            msg = f"Invalid wavelength: {wavelength}"
            raise ValueError(msg)
        self.port.write(f"sens{slot}:chan{channel}:pow:wav {wavelength}nm")
        self.wait_for_opc()

    @command(returns=("wavelength",), reads="setpoint")
    def get_wavelength(self, slot: Slot, channel: Channel) -> Meters:
        """Get the current wavelength setting of the power meter."""
        response = self.port.query(f"sens{slot}:chan{channel}:pow:wav?")
        return float(response.strip())

    @command
    def set_reference_state(self, slot: Slot, reference_state: ReferenceState) -> None:
        """Set the reference state of the power measurement to either absolute or relative."""
        reference = reference_state.strip().lower()
        if reference not in ("absolute", "relative"):
            msg = f"Invalid reference state: {reference}. Must be 'absolute' or 'relative'."
            raise ValueError(msg)

        if reference == "absolute":
            self.port.write(f"sens{slot}:pow:ref:stat 0")
        else:
            self.port.write(f"sens{slot}:pow:ref:stat 1")

        self.wait_for_opc()

    @command
    def set_trigger_configuration(self, trigger_configuration: int) -> None:
        """Set the trigger configuration of the mainframe; 1 activates the trigger input connector."""
        self.port.write(f"trigger:configuration {trigger_configuration}")

    @command
    def configure_input_trigger_response(self, slot: Slot, trigger_response: TriggerResponse) -> None:
        """Configure the input trigger response for the device.

        IGNore: ignore incoming triggers.
        SMEasure: Start a single measurement. If a measurement function is active (func:stat), one sample is performed
        and stored in an array
        CMEasure: Start a complete measurement. If a measurement function is active, a complete measurement function is
        performed
        NEXTstep: Perform next step of a stepped sweep
        SWSart: Start a sweep cycle.

        Affects all tunable laser modules, power meter, and return loss modules.
        """
        response = trigger_response.strip().lower()
        if response not in ["ign", "sme", "cme", "next", "sws"]:
            msg = f"Invalid trigger response: {response}. Must be 'ign', 'sme', 'cme', 'next', or 'sws'."
            raise ValueError(msg)

        # Rearm on sensor trigger input (trig:inp:rearm) is ON by default
        self.port.write(f"trig{slot}:inp {response}")

    @command
    def set_parameter_logging(self, slot: Slot, data_points: int, logging_averaging_time: Seconds) -> None:
        """Set the number of data points and the averaging time of the parameter logging."""
        self.port.write(f"sense{slot}:function:parameter:logging {data_points},{logging_averaging_time}")

    @command
    def start_parameter_logging(self, slot: Slot) -> None:
        """Start the parameter logging; it then awaits the input triggers."""
        self.port.write(f"sense{slot}:function:state LOGG,start")
        self.wait_for_opc()

    @command
    def stop_parameter_logging(self, slot: Slot) -> None:
        """Stop the parameter logging."""
        self.port.write(f"sens{slot}:func:state logg,stop")

    @command(returns=("function_state",), reads="state")
    def get_function_state(self, slot: Slot) -> str:
        """Return the state of the measurement function, e.g. 'LOGGING_STABILITY,PROGRESS' or '...,COMPLETE'."""
        return self.port.query(f"sens{slot}:func:stat?")

    @command
    def set_continuous_initiation(self, slot: Slot, continuous_initiation: bool) -> None:
        """Switch the continuous initiation of the software trigger system on or off."""
        self.port.write(f":init{slot}:cont {'ON' if continuous_initiation else 'OFF'}")

    @command
    def initiate_software_trigger(self, slot: Slot) -> None:
        """Initiates the software trigger system and completes one full trigger cycle.

        Can only be sent to primary channel, the secondary channel will be also be affected.
        """
        self.port.write(f":init{slot}:imm")

    @command(returns=("power",), reads="last")
    def fetch_power(self, slot: Slot, channel: Channel) -> float:
        """Return the last measured power in the power unit, NaN if the instrument could not measure it."""
        result = self.port.query(f":fetc{slot}:chan{channel}:scal:pow:dc?")
        try:
            measured_power = float(result.strip())
        except ValueError:
            measured_power = float("nan")
        return self.handle_error_value(measured_power)

    @command(returns=("power",), reads="last")
    def get_list_mode_data(self, slot: Slot, channel: Channel) -> list[float]:
        """Get the data from the list mode measurement in W, NaN where the instrument could not measure."""
        self.port.write(f"sens{slot}:chan{channel}:func:res?")

        # SCPI binary block: #<number of digits><length><payload>, then the terminator
        header = self.port.read_bytes(2)
        if not header.startswith(b"#"):
            msg = "Data does not start with SCPI binary block header"
            raise ValueError(msg)
        data_len = int(self.port.read_bytes(int(header[1:2])))
        power_data_binary = self.port.read_bytes(data_len)
        self.port.read_bytes(1)  # the terminator

        # Each value is a 4-byte float (little-endian)
        num_values = len(power_data_binary) // 4
        power_values = list(struct.unpack("<" + "f" * num_values, power_data_binary))
        return [self.handle_error_value(p) for p in power_values]
