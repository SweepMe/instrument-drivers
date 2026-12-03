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
# * Module: SMU
# * Instrument: Agilent B1500

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Channel = Annotated[int, Selector()]
Adc = Annotated[int, Selector()]
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Seconds = Annotated[float, Unit("s"), Range(0, 655.35)]
Speed = Literal["Fast", "Medium", "Slow"]
ListSource = Literal["V", "I"]
ListMode = Literal[1, 2, 3, 4]
ListSteps = Annotated[int, Range(1, 1001)]

# Sweep mode label -> sourced quantity; "Current ín A" is the misspelled label of earlier versions
SWEEP_MODES: dict[str, str] = {
    "Voltage in V": "Voltage",
    "Current in A": "Current",
    "Current ín A": "Current",
}

CHANNELS = ["CH1", "CH2", "CH3", "CH4", "CH5", "CH6"]

# Range label -> current range index of the DV and DI commands
CURRENT_RANGES: dict[str, int] = {
    "Auto": 0,
    "1 pA limited auto": 8,
    "10 pA limited auto": 9,
    "100 pA limited auto": 10,
    "1 nA limited auto": 11,
    "10 nA limited auto": 12,
    "100 nA limited auto": 13,
    "1 μA limited auto": 14,
    "10 μA limited auto": 15,
    "100 μA limited auto": 16,
    "1 mA limited auto": 17,
    "10 mA limited auto": 18,
    "100 mA limited auto": 19,
    "1 A limited auto": 20,
}

# Speed -> (A/D converter of AIT, integration mode, integration coefficient, A/D converter of the channel for AAD)
SPEEDS: dict[str, tuple[int, int, int, int]] = {
    "Fast": (0, 0, 1, 0),  # high-speed ADC, 0.1 PLC (preconfigured selection Fast)
    "Medium": (1, 0, 1, 1),  # high-resolution ADC, 1 PLC (preconfigured selection Normal)
    "Slow": (1, 2, 10, 1),  # high-resolution ADC, 10 PLC (preconfigured selection Quiet)
}

# Staircase sweep modes of the WV and WI commands
LIST_MODES: dict[str, int] = {
    "linear": 1,
    "logarithmic": 2,
    "linear dual": 3,  # start - stop - start
    "logarithmic dual": 4,  # start - stop - start
}

# Step type label of the list sweep -> list mode without and with dual sweep
LIST_STEP_TYPES: dict[str, tuple[int, int]] = {
    "Points (lin.):": (LIST_MODES["linear"], LIST_MODES["linear dual"]),
    "Points (log.):": (LIST_MODES["logarithmic"], LIST_MODES["logarithmic dual"]),
}

LINEAR_LIST_MODES = (LIST_MODES["linear"], LIST_MODES["linear dual"])
LOGARITHMIC_LIST_MODES = (LIST_MODES["logarithmic"], LIST_MODES["logarithmic dual"])
DUAL_LIST_MODES = (LIST_MODES["linear dual"], LIST_MODES["logarithmic dual"])

# The AV command takes 1 to 1023 samples, or -1 to -100 power line cycles
MAX_AVERAGE_SAMPLES = 1023
MAX_AVERAGE_PLC = 100

NO_ERRORS = "0,0,0,0"
STAIRCASE_SWEEP = 2  # measurement mode of the MM command


class Device(EmptyDevice):
    """Driver for the Agilent B1500 semiconductor parameter analyzer, single measurements and list sweeps."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]  # True to plot data
        self.savetype = [True, True]  # True to save data

        # Communication Parameters
        self.port_manager = True
        self.port_types = ["GPIB", "USB"]
        self.port_properties = {
            "timeout": 30,
        }
        self.port_string: str = ""
        self.channel: int = 1
        self.shortname = f"B1500 Ch{self.channel}"

        self.driver_port_string: str = ""
        """A unique identifier for this driver instance and port combination. Used as key in device_communication."""

        # GUI parameters, as given
        self.gui_parameters: dict[str, Any] = {}
        self.channel_name: str = "CH1"
        self.route_out: str = "Rear"
        self.source: str = "Voltage in V"
        self.current_range_name: str = "Auto"
        self.compliance: Any = "100e-6"
        self.speed: str = "Fast"
        self.averages: Any = "1"

        # Values that configure() converts from the GUI parameters
        self.source_quantity: str = "Voltage"
        self.list_source: str = "V"
        self.current_range: int = 0
        self.voltage_range: int = 0  # voltage autoranging
        self.protection: float = 100e-6
        self.average: int = 1

        self.measured_current: float | list[float] = 0.0
        self.measured_voltage: float | list[float] = 0.0

        # List sweep parameters
        self.use_list_mode: bool = False  # whether the user has selected 'list sweep' as sweep value
        self.list_master: bool = False  # The first channel that configures the list mode and starts the measurement
        self.list_follower: bool = False
        """If another channel is the list master, this channel becomes a list follower, in single or list mode."""

        self.list_parameters: dict[str, Any] = {}
        self.list_mode: int = -1
        self.list_start: float = 0.0
        self.list_stop: float = 1.0
        self.list_steps: int = 10
        self.list_hold: float = 0.0
        self.list_delay: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["Voltage in V", "Current in A"],
            "Channel": CHANNELS,
            "RouteOut": ["Rear"],
            "Speed": list(SPEEDS),
            "Range": list(CURRENT_RANGES),
            "Compliance": "100e-6",
            "Average": "1",
            # List Mode Parameters
            "ListSweepCheck": False,
            "ListSweepType": ["Sweep"],
            "ListSweepStart": 0.0,
            "ListSweepEnd": 1.0,
            "ListSweepStepPointsType": list(LIST_STEP_TYPES),
            "ListSweepStepPointsValue": 10,
            "ListSweepDual": False,
            "ListSweepHoldtime": "0.0",
            "ListSweepDelaytime": "0.0",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI; they are converted and checked in configure()."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.route_out = parameters.get("RouteOut", "Rear")
        self.source = parameters.get("SweepMode", "Voltage in V")
        self.current_range_name = parameters.get("Range", "Auto")
        self.speed = parameters.get("Speed", "Fast")
        self.compliance = parameters.get("Compliance", "100e-6")
        self.averages = parameters.get("Average", "1")

        self.channel_name = str(parameters.get("Channel", "CH1"))
        self.shortname = f"B1500 {self.channel_name.strip()}"

        # "SweepValue" is missing when the driver is used with pysweepme
        self.use_list_mode = parameters.get("SweepValue", "") == "List sweep"
        self.list_parameters = {
            "type": parameters.get("ListSweepType", "Sweep"),
            "start": parameters.get("ListSweepStart", 0.0),
            "stop": parameters.get("ListSweepEnd", 1.0),
            "steps": parameters.get("ListSweepStepPointsValue", 10),
            "hold": parameters.get("ListSweepHoldtime", "0.0"),
            "delay": parameters.get("ListSweepDelaytime", "0.0"),
            "step_type": parameters.get("ListSweepStepPointsType", "Points (lin.):"),
            "dual": parameters.get("ListSweepDual", False),
        }

        # A list sweep adds the time stamps to the returned values
        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]
        if self.use_list_mode:
            self.variables.append("Time Stamp")
            self.units.append("s")
            self.plottype.append(True)
            self.savetype.append(True)

    def connect(self) -> None:
        """Reset the device before any configurations are done in initialize."""
        self.reset()

    def initialize(self) -> None:
        """Initialize the device. This function is called only once at the start of the measurement."""
        self.channel = self._get_channel_number()

        # Device communication is shared with the Signal-Keysight_B1500-WGFMU driver and the WGFMU pulse builder
        # Custom Function
        self.driver_port_string = "Keysight_B1500_" + self.port_string

        # initialize commands only need to be sent once, so we check here whether another instance of the same driver
        # AND same port did it already. If not, this instance is the first and has to do it.
        if self.driver_port_string not in self.device_communication:
            self.device_communication[self.driver_port_string] = {}

        device_info = self.device_communication[self.driver_port_string]
        if not device_info.get("is_initialized", False):
            self.clear_buffer()
            # Auto-zero off for faster measurements, and the output format. The list master sets both up again for
            # all channels if list mode is used.
            self.set_auto_zero(False)
            self.set_data_output_format(include_header=False, source_output=None)
            device_info.update(
                {
                    "is_initialized": True,
                    "channels": [self.channel],
                    "list_master_channel": -1,
                    "list_length": 0,
                    "list_hold": 0.0,
                    "list_delay": 0.0,
                    "list_results": {},
                },
            )

    def configure(self) -> None:
        """Configure the device. This function is called every time the device is used in the sequencer."""
        self.convert_parameters()

        # When entering a branch, add the channel to the device configuration
        device_info = self.device_communication[self.driver_port_string]
        if self.channel not in device_info["channels"]:
            device_info["channels"].append(self.channel)

        if self.use_list_mode:
            self.register_list_channel(device_info)

        # the decision between list follower and single step mode should be made after all channels are signed in

        # The command CN has to be sent at the beginning as it resets certain parameters. If CN were sent later, e.g.
        # during "poweron", it would overwrite parameters that are defined during "configure".
        self.set_output(self.channel, True)

        self.set_speed(self.channel, self.speed)

        # Initialize the source with 0V / 0A
        if self.source_quantity == "Voltage":
            self.set_voltage(self.channel, self.voltage_range, 0.0, self.protection, 0, self.current_range)
        if self.source_quantity == "Current":
            self.set_current(self.channel, self.current_range, 0.0, self.protection, 0, self.voltage_range)

        # RI and RV commands could adjust the range, autorange is default
        self.set_average(self.average)
        self.check_errors()

        if self.list_master:
            self.configure_list_master()

    def unconfigure(self) -> None:
        """Remove the channel from the device configuration when the procedure leaves a branch of the sequencer.

        The 'IN' and 'DZ' commands to switch the channel off cannot be used here, because it throws an error if the
        channel is already off from a previous 'poweroff' call.
        """
        if self.list_master:
            self.enable_time_stamps(False)

        device_info = self.device_communication[self.driver_port_string]
        if self.channel in device_info["channels"]:
            device_info["channels"].remove(self.channel)
        if self.use_list_mode and self.list_master:
            device_info["list_master_channel"] = -1
            device_info["list_length"] = 0

    def poweron(self) -> None:
        """In a previous version, the CN command was sent here.

        However, this leads to a reset of all parameters previously changed during 'configure'. Therefore, the CN
        command should not be used here, but has been moved to the beginning of 'configure'.
        """

    def poweroff(self) -> None:
        """Turn off the device when leaving a sequencer branch."""
        # Save the output settings and set the channel to 0V. CL command for turning off
        self.zero_output(self.channel)
        self.set_output(self.channel, False)

    def signin(self) -> None:
        """This function is called after configure.

        After all channels are registered in device communication during 'configure', the list master can set up the
        list mode. All other channels that are not list masters become list followers here.
        """
        if self.list_master:
            channel_list = self.device_communication[self.driver_port_string]["channels"]
            self.set_measurement_mode(STAIRCASE_SWEEP, channel_list)
            self.check_errors()

        # here we check if another channel in the same branch is forcing the list mode, even if this channel was set to
        # single measurement
        elif self.device_communication[self.driver_port_string]["list_master_channel"] != -1:
            self.list_follower = True
        else:
            self.list_follower = False

    def start(self) -> None:
        """Register the list values of a list follower.

        Channels that are configured for list mode but are not the list master register their list values after the
        list master has configured the list mode in 'signin'.
        """
        if self.list_follower and self.use_list_mode:
            self.create_synchronous_list(self.channel, self.list_source, 0, self.list_start, self.list_stop)
            self.check_errors()

    def apply(self) -> None:
        """This function is called if the set value has changed. Applies the new value available as self.value."""
        if self.list_master:
            # list master channel sets up list mode in configure
            return

        if self.list_follower:
            if not self.use_list_mode:
                # When the list mode is used as sweep source, the driver receives no sweep value. If the channel was
                # set up for single measurement, but another channel is using list mode, a synchronous list with
                # start = stop = value is created.
                value = float(self.value)
                self.create_synchronous_list(self.channel, self.list_source, 0, value, value)

            self.check_errors()
            return

        # Single measurement mode
        if self.source_quantity == "Voltage":
            self.set_voltage(self.channel, self.voltage_range, self.value)

        if self.source_quantity == "Current":
            self.set_current(self.channel, self.current_range, self.value)

        self.check_errors()

    def measure(self) -> None:
        """Trigger the acquisition of new data."""
        if self.list_master:
            self.check_errors()
            # The device will be busy until the list sweep is finished
            self.execute_measurement()

    def request_result(self) -> None:
        """The master channel waits for the list mode to finish and request the measurement results."""
        if self.list_master:
            while True:
                if self.is_run_stopped():
                    break

                # poll *OPC? until the instrument answers; a timeout means the list sweep is still running
                try:
                    if self.is_operation_complete():
                        break
                except TimeoutError:
                    time.sleep(0.1)  # short sleep time, the main time is spent in waiting for OPC
                    continue

    def read_result(self) -> None:
        """Read the measured data from a buffer that was requested during 'request_result'."""
        if self.list_master:
            results = self.fetch_sweep_results()
            self.store_list_results(results)

        elif self.list_follower:
            # list followers read results from device_communication in call
            return

        else:
            self.measured_current = self.get_current(self.channel)
            self.measured_voltage = self.get_voltage(self.channel)

    def call(self) -> list[float] | list[list[float]]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        if self.list_follower or self.list_master:
            device_communication = self.device_communication[self.driver_port_string]
            measured_values = device_communication["list_results"][self.channel]["measurements"]

            # Create source values list
            source_values = self.get_source_values()

            # assign to measured voltage and current based on source type
            if self.source_quantity == "Voltage":
                self.measured_voltage = source_values
                self.measured_current = measured_values
            else:
                self.measured_current = source_values
                self.measured_voltage = measured_values

            if self.use_list_mode:
                timestamps = device_communication["list_results"][self.channel]["timestamps"]
                return [self.measured_voltage, self.measured_current, timestamps]

        return [self.measured_voltage, self.measured_current]

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _get_channel_number(self) -> int:
        """Return the channel number given by the last character of the selected channel, e.g. 1 for "CH1"."""
        try:
            return int(self.channel_name.strip()[-1])
        except (IndexError, ValueError) as e:
            msg = f"Channel '{self.channel_name}' is not supported. Choose one of {', '.join(CHANNELS)}."
            raise ValueError(msg) from e

    def convert_parameters(self) -> None:
        """Convert the GUI parameters and check them."""
        self.channel = self._get_channel_number()

        if self.source not in SWEEP_MODES:
            msg = f"Sweep mode '{self.source}' is not supported. Choose one of 'Voltage in V', 'Current in A'."
            raise ValueError(msg)
        self.source_quantity = SWEEP_MODES[self.source]
        # The source letter of the list sweep commands is the first letter of the sourced quantity. It is "C" for
        # "Current in A", which is not a source of the WI and WSI commands; kept as in earlier versions.
        self.list_source = self.source_quantity[0]

        if self.current_range_name not in CURRENT_RANGES:
            msg = f"Range '{self.current_range_name}' is not supported. Choose one of {', '.join(CURRENT_RANGES)}."
            raise ValueError(msg)
        self.current_range = CURRENT_RANGES[self.current_range_name]

        if self.speed not in SPEEDS:
            msg = f"Speed '{self.speed}' is not supported. Choose one of {', '.join(SPEEDS)}."
            raise ValueError(msg)

        try:
            self.protection = float(self.compliance)
        except ValueError as e:
            msg = f"Compliance '{self.compliance}' is not a number."
            raise ValueError(msg) from e

        try:
            self.average = int(self.averages)
        except ValueError as e:
            msg = f"Average '{self.averages}' is not a whole number."
            raise ValueError(msg) from e
        self.check_average(self.average)

        if self.use_list_mode:
            self.convert_list_sweep_parameters()

    def convert_list_sweep_parameters(self) -> None:
        """Convert the list sweep parameters and choose the list mode."""
        parameters = self.list_parameters
        if parameters["type"] != "Sweep":
            msg = f"List sweep type '{parameters['type']}' is not supported. Only 'Sweep' is supported."
            raise ValueError(msg)

        names = {"start": "start", "stop": "end", "steps": "points", "hold": "hold time", "delay": "delay time"}
        try:
            self.list_start = float(parameters["start"])
            self.list_stop = float(parameters["stop"])
            self.list_steps = int(parameters["steps"])
            self.list_hold = float(parameters["hold"])
            self.list_delay = float(parameters["delay"])
        except ValueError as e:
            given = ", ".join(f"{names[key]} '{parameters[key]}'" for key in names)
            msg = f"The list sweep parameters must be numbers, the points a whole number: {given}."
            raise ValueError(msg) from e

        step_type = parameters["step_type"]
        if step_type not in LIST_STEP_TYPES:
            msg = f"List sweep step type '{step_type}' is not supported. Choose one of {', '.join(LIST_STEP_TYPES)}."
            raise ValueError(msg)
        single_mode, dual_mode = LIST_STEP_TYPES[step_type]
        self.list_mode = dual_mode if parameters["dual"] else single_mode

    @staticmethod
    def check_average(average: int) -> None:
        """Raise if the average is neither 1 to 1023 samples nor -1 to -100 power line cycles."""
        if average < -MAX_AVERAGE_PLC or average > MAX_AVERAGE_SAMPLES or average == 0:
            msg = f"Average {average} is not supported. It must be 1 to 1023 (samples) or -1 to -100 (PLCs)."
            raise ValueError(msg)

    def register_list_channel(self, device_info: dict[str, Any]) -> None:
        """Make the channel the list master, or a list follower if another channel is the master already."""
        if device_info["list_master_channel"] == -1:
            # No list master defined yet, this channel becomes the master
            device_info["list_master_channel"] = self.channel
            device_info["list_length"] = self.list_steps
            device_info["list_hold"] = self.list_hold
            device_info["list_delay"] = self.list_delay
            self.list_master = True
            return

        # another channel is already the list master, this channel becomes a list follower
        self.list_follower = True
        master_channel = device_info["list_master_channel"]

        if self.list_steps != device_info["list_length"]:
            msg = (
                f"List sweep length mismatch: list master channel {master_channel} has {device_info['list_length']} "
                f"steps, but channel {self.channel} has {self.list_steps} steps."
            )
            raise ValueError(msg)

        if self.list_hold != device_info["list_hold"] or self.list_delay != device_info["list_delay"]:
            msg = (
                f"List sweep timing mismatch: list master channel {master_channel} has hold time "
                f"{device_info['list_hold']} s and delay time {device_info['list_delay']} s, but channel "
                f"{self.channel} has hold time {self.list_hold} s and delay time {self.list_delay} s."
            )
            raise ValueError(msg)

    def configure_list_master(self) -> None:
        """Set up the staircase sweep of the list master.

        Only the list master channel configures the list mode, all others use create_synchronous_list afterward.
        """
        # ASCII 12 digits with header, without the source output data
        self.set_data_output_format(include_header=True, source_output=False)
        self.configure_list_mode(
            self.channel,
            self.list_source,
            self.list_mode,
            0,  # autorange
            self.list_start,
            self.list_stop,
            self.list_steps,
            self.protection,
        )

        self.set_list_timing(self.list_hold, self.list_delay)
        self.enable_time_stamps(True)

        # Enable the automatic abort function. Return to the start value after an abort
        self.set_automatic_abort(True, 1)
        self.check_errors()

    def store_list_results(self, results: str) -> None:
        """Sort the answer of a list sweep into the results of each channel in device_communication."""
        device_info = self.device_communication[self.driver_port_string]
        list_results = device_info["list_results"]

        # Initialize the list results dictionary
        for channel in device_info["channels"]:
            list_results[channel] = {
                "measurements": [],
                "timestamps": [],
            }

        for raw_result in results.split(","):
            result = raw_result.strip()
            header = result[:3]
            # header[0] is the status, not used yet, can be used to check for errors
            channel_id = header[1]  # A-J, a-j for slots 1-10 and subchannel 1/2 (a/A)
            channel_num = ord(channel_id) - ord("A") + 1
            data_type = header[2]  # can be I,V,T
            value = float(result[3:])  # the actual value

            # save the value in the device communication dictionary
            if data_type == "T":
                list_results[channel_num]["timestamps"].append(value)
            else:
                list_results[channel_num]["measurements"].append(value)

        # make timestamps relative to the first timestamp of the list master
        master_timestamps = list_results[self.channel]["timestamps"]
        if master_timestamps:
            t0 = master_timestamps[0]
            for channel in device_info["channels"]:
                timestamps = list_results[channel]["timestamps"]
                list_results[channel]["timestamps"] = [t - t0 for t in timestamps]

    # check_driver: ignore DC004 - a helper of the semantic functions, not a command
    def check_errors(self) -> None:
        """Check for errors in the device error queue (4 possible errors) and write them to the debug log.

        122 - Number of channels must be corrected.
            Check the MM, FL, CN, CL, IN, DZ, or RZ command, and correct the
            number of channels.
        """
        status = self.get_errors()
        if status != NO_ERRORS:
            debug(status)

    # check_driver: ignore DC004 - a helper of the semantic functions, not a command
    def get_source_values(self) -> list[float]:
        """Calculate the source values for the list sweep from the list sweep parameters."""
        source_values = []
        if not self.use_list_mode:
            # if a single value channel is used as list follower, we create a list with start = stop = value
            try:
                single_value = float(self.value)
            except ValueError:
                single_value = float("nan")
            source_values = [single_value] * self.device_communication[self.driver_port_string]["list_length"]

        elif self.list_mode in LINEAR_LIST_MODES:
            source_values = np.linspace(self.list_start, self.list_stop, self.list_steps).tolist()

        elif self.list_mode in LOGARITHMIC_LIST_MODES:
            if self.list_start <= 0 or self.list_stop <= 0:
                msg = "Logarithmic list sweeps require positive start and stop values."
                raise ValueError(msg)

            source_values = np.logspace(np.log10(self.list_start), np.log10(self.list_stop), self.list_steps).tolist()

        if self.list_mode in DUAL_LIST_MODES:
            source_values += source_values[::-1]

        return source_values

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument to its initial settings (*RST)."""
        self.port.write("*RST")

    @command(returns=("errors",), reads="state")
    def get_errors(self) -> str:
        """Return the error queue (ERR?), four error codes; "0,0,0,0" when there is no error."""
        return self.port.query("ERR?")

    @command(returns=("operation_complete",), reads="state")
    def is_operation_complete(self) -> bool:
        """Return True once all pending operations are complete (*OPC?); the query waits until then or times out."""
        return bool(self.port.query("*OPC?"))

    @command
    def clear_buffer(self) -> None:
        """Clear the output data buffer (BC)."""
        self.port.write("BC")

    @command
    def set_auto_zero(self, auto_zero: bool) -> None:
        """Switch the auto-zero function on or off (AZ)."""
        self.port.write(f"AZ {int(auto_zero)}")

    @command
    def set_data_output_format(self, include_header: bool = False, source_output: bool | None = False) -> None:
        """Set the data output format (FMT), ASCII with 12 digits.

        include_header: If True, the output data will include a header with NAI codes.
        source_output: If True, the output data will include source values of the primary list source (for list mode).
        None leaves the output mode out of the command. This function could be extended to include all 12 format
        options and all 12 modes. See manual table 4-24.
        """
        format_code_1 = 1 if include_header else 2
        if source_output is None:
            self.port.write(f"FMT {format_code_1}")
        else:
            format_code_2 = 1 if source_output else 0
            self.port.write(f"FMT {format_code_1},{format_code_2}")

    @command
    def set_output(self, channel: Channel, output: bool) -> None:
        """Switch the channel on (CN) or off (CL)."""
        if output:
            self.port.write(f"CN {channel}")
        else:
            self.port.write(f"CL {channel}")

    @command
    def zero_output(self, channel: Channel) -> None:
        """Set the channel output to 0 V and keep its settings (DZ)."""
        self.port.write(f"DZ {channel}")

    @command
    def set_adc_integration_time(self, adc: Adc, integration_mode: int, integration_coefficient: int) -> None:
        """Set the integration time of an A/D converter (AIT).

        adc: 0 high-speed ADC, 1 high-resolution ADC. integration_mode: 0 auto, 2 power line cycles.
        """
        self.port.write(f"AIT {adc},{integration_mode},{integration_coefficient}")

    @command
    def set_channel_adc(self, channel: Channel, adc_type: int) -> None:
        """Select the A/D converter of the channel (AAD): 0 high-speed ADC, 1 high-resolution ADC."""
        self.port.write(f"AAD {channel},{adc_type}")

    @command(composite=True)
    def set_speed(self, channel: Channel, speed: Speed) -> None:
        """Set the measurement speed: Fast (0.1 PLC), Medium (1 PLC) or Slow (10 PLC)."""
        adc, integration_mode, integration_coefficient, adc_type = SPEEDS[speed]
        self.set_adc_integration_time(adc, integration_mode, integration_coefficient)
        self.set_channel_adc(channel, adc_type)

    @command
    def set_average(self, average: int) -> None:
        """Set the number of averaging samples of the A/D converter (AV).

        The average number can either be 1-1023 (samples depending on mode) or -1 - -100 (number of PLCs)
        """
        self.check_average(average)
        self.port.write(f"AV {average}")

    @command
    def set_voltage(  # noqa: PLR0913  # the arguments of the DV command
        self,
        channel: Channel,
        voltage_range: int,
        voltage: Volts,
        current_compliance: Amperes | None = None,
        current_compliance_polarity: int = 0,
        current_compliance_range: int = 0,
    ) -> None:
        """Force a voltage (DV), with the voltage range index (0 auto) and optionally the current compliance.

        The compliance polarity and the current range index are sent only together with a current compliance.
        """
        if current_compliance is None:
            self.port.write(f"DV {channel},{voltage_range},{voltage}")
        else:
            self.port.write(
                f"DV {channel},{voltage_range},{voltage},{current_compliance}, "
                f"{current_compliance_polarity},{current_compliance_range}",
            )

    @command
    def set_current(  # noqa: PLR0913  # the arguments of the DI command
        self,
        channel: Channel,
        current_range: int,
        current: Amperes,
        voltage_compliance: Volts | None = None,
        voltage_compliance_polarity: int = 0,
        voltage_compliance_range: int = 0,
    ) -> None:
        """Force a current (DI), with the current range index (0 auto) and optionally the voltage compliance.

        The compliance polarity and the voltage range index are sent only together with a voltage compliance.
        """
        if voltage_compliance is None:
            self.port.write(f"DI {channel},{current_range},{current}")
        else:
            self.port.write(
                f"DI {channel},{current_range},{current},{voltage_compliance}, "
                f"{voltage_compliance_polarity},{voltage_compliance_range}",
            )

    @command(returns=("current",))
    def get_current(self, channel: Channel) -> Amperes:
        """Measure the current of the channel with auto range (TI)."""
        answer = self.port.query(f"TI {channel},0")
        try:
            return float(answer)
        except ValueError:
            return float(answer[3:])  # sometimes NAI comes first, we have to strip it

    @command(returns=("voltage",))
    def get_voltage(self, channel: Channel) -> Volts:
        """Measure the voltage of the channel with auto range (TV)."""
        answer = self.port.query(f"TV {channel},0")
        try:
            return float(answer)
        except ValueError:
            return float(answer[3:])  # sometimes NAI comes first, we have to strip it

    @command
    def set_measurement_mode(self, measurement_mode: int, channels: list[int]) -> None:
        """Set the measurement mode (MM) of the given channels, then check the error queue (ERR?).

        1 - Spot (DI, DV)
        2 - Staircase Sweep
        See manual table 4-14 for all 18 modes.
        """
        self.port.write(f"MM {measurement_mode},{','.join(str(ch) for ch in channels)}")
        self.check_errors()

    @command
    def configure_list_mode(  # noqa: PLR0913  # the arguments of the WV and WI commands
        self,
        channel: Channel,
        list_source: ListSource,
        list_mode: ListMode,
        list_range: int,
        list_start: float,
        list_stop: float,
        list_steps: ListSteps,
        list_compliance: float,
    ) -> None:
        """Configure a staircase sweep of voltage (WV) or current (WI) as the primary list source.

        list_mode: 1 linear, 2 logarithmic, 3 linear dual, 4 logarithmic dual. list_range: 0 autorange.
        """
        self.port.write(
            f"W{list_source} {channel},{list_mode},{list_range}, {list_start},{list_stop},{list_steps},"
            f"{list_compliance}",
        )

    @command
    def create_synchronous_list(
        self,
        channel: Channel,
        synchronous_source: str,
        synchronous_range: int,
        synchronous_start: float,
        synchronous_stop: float,
    ) -> None:
        """Create a staircase sweep source that is synchronized with the primary sweep source (WSV, WSI).

        synchronous_source: "V" for voltage, "I" for current. synchronous_range: 0 autorange.

        The primary source (list master) must have configured its list mode via WI or WV before calling this function.
        Otherwise, it will be overwritten. The WNX command for synchronous list sources is not used, the WSI / WSV
        commands are more appropriate here.
        """
        self.port.write(
            f"WS{synchronous_source} {channel}, {synchronous_range},{synchronous_start},{synchronous_stop}",
        )

    @command
    def set_list_timing(self, hold_time: Seconds, delay_time: Seconds) -> None:
        """Set the timing of list sweeps (WT).

        The hold time of the instrument (between starting the sweep and forcing the first step) is set to 0. The
        hold_time is the delay time of the instrument (between forcing and starting a measurement), the delay_time
        the step delay time of the instrument (between starting a measurement and forcing the next step).
        """
        self.port.write(f"WT 0,{hold_time},{delay_time}")

    @command
    def enable_time_stamps(self, time_stamps: bool = True) -> None:
        """Enable or disable the time stamp output of list sweeps (TSC)."""
        if time_stamps:
            self.port.write("TSC 1")
        else:
            self.port.write("TSC 0")

    @command
    def set_automatic_abort(self, automatic_abort: bool, post_abort_output: int) -> None:
        """Switch the automatic abort of sweeps on or off (WM).

        post_abort_output: 1 returns to the start value after an abort, 2 to the stop value.
        """
        self.port.write(f"WM {2 if automatic_abort else 1}, {post_abort_output}")

    @command
    def execute_measurement(self) -> None:
        """Start the measurement (XE); the instrument is busy until the list sweep is finished."""
        self.port.write("XE")

    @command(returns=("sweep_results",), reads="last")
    def fetch_sweep_results(self) -> str:
        """Read the data of the finished list sweep from the output buffer, with a header per value."""
        return self.port.read()
