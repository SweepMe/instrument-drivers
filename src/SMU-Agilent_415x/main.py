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

# SweepMe! driver
# * Module: SMU
# * Instrument: Agilent 415x

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug, error

Channel = Annotated[int, Selector()]
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Seconds = Annotated[float, Unit("s")]
SourceType = Literal["V", "I"]
IntegrationType = Literal[1, 3]

# Channel letter of the measurement data -> channel number
CHANNEL_NUMBERS: dict[str, int] = {
    "A": 1,  # SMU1
    "B": 2,  # SMU2
    "C": 3,  # SMU3
    "D": 4,  # SMU4
    "E": 5,  # SMU5 in 41501A/B
    "F": 6,  # SMU6 in 41501A/B
    "Q": 21,  # VSU1
    "R": 22,  # VSU2
    "S": 23,  # VMU1
    "T": 24,  # VMU2
    "V": 26,  # GNDU in 41501A/B
    "W": 27,  # PGU1 in 41501A/B
    "X": 28,  # PGU2 in 41501A/B
}
CHANNEL_LETTERS: dict[int, str] = {number: letter for letter, number in CHANNEL_NUMBERS.items()}

# GUI channel -> channel number
CHANNELS: dict[str, int] = {"CH1": 1, "CH2": 2, "CH3": 3, "CH4": 4, "CH5": 5, "CH6": 6, "VSU1": 21, "VSU2": 22}
VSU_CHANNELS = (21, 22)

# GUI sweep mode -> sourced and measured quantity
SOURCES: dict[str, tuple[str, str]] = {"Voltage in V": ("V", "I"), "Current in A": ("I", "V")}

# GUI speed -> integration time of SLI: 1 short (0.1 PLC), 2 medium (1.0 PLC), 3 long (10 PLC)
SPEEDS: dict[str, int] = {"Fast": 1, "Medium": 2, "Slow": 3}

# GUI step or points type of the list sweep -> sweep mode of WV/WI: 1 linear, 2 logarithmic
STEP_POINTS_TYPES: dict[str, int] = {"Step width:": 1, "Points (lin.):": 1, "Points (log.):": 2}

# GUI current range -> range index
CURRENT_RANGES: dict[str, int] = {
    "Auto": 0,
    # limited auto
    "10 pA limited auto": 9,  # only for 4156B
    "100 pA limited auto": 10,  # only for 4156B
    "1 nA limited auto": 11,
    "10 nA limited auto": 12,
    "100 nA limited auto": 13,
    "1 µA limited auto": 14,
    "10 µA limited auto": 15,
    "100 µA limited auto": 16,
    "1 mA limited auto": 17,
    "10 mA limited auto": 18,
    "100 mA limited auto": 19,
    "1 A limited auto": 20,  # only for HPSMU
    # fixed
    "10 pA fixed": -9,  # only for 4156B
    "100 pA fixed": -10,  # only for 4156B
    "1 nA fixed": -11,
    "10 nA fixed": -12,
    "100 nA fixed": -13,
    "1 µA fixed": -14,
    "10 µA fixed": -15,
    "100 µA fixed": -16,
    "1 mA fixed": -17,
    "10 mA fixed": -18,
    "100 mA fixed": -19,
    "1 A fixed": -20,  # only for HPSMU
}

# Current range indices that only the 4156B offers
CURRENT_RANGES_4156B = (9, 10)

# GUI voltage range -> range index
VOLTAGE_RANGES: dict[str, int] = {
    "Auto": 0,
    "0.2 V limited auto": 10,  # only for VMU in differential mode
    "2 V limited auto": 11,
    "20 V limited auto": 12,  # for SMU and VMU in grounded mode
    "40 V limited auto": 13,  # for SMU
    "100 V limited auto": 14,  # for SMU
    "200 V limited auto": 15,  # only for HPSMU
    "0.2 V fixed": -10,  # only for VMU in differential mode
    "2 V fixed": -11,
    "20 V fixed": -12,  # for SMU and VMU in grounded mode
    "40 V fixed": -13,  # for SMU
    "100 V fixed": -14,  # for SMU
    "200 V fixed": -15,  # only for HPSMU
}

# Status bits of a measurement data point
DATA_STATUS_CODES: dict[int, str] = {
    1: "A / D converter overflowed.",
    2: "One or more units are oscillating.",
    4: "Another unit reached its compliance setting.",
    8: "This unit reached its compliance setting.",
    16: "PGU reached its compliance setting.",
    32: "Not defined.",
    64: "Invalid data is returned. D is not used.",
    128: "EOD(End of Data).",
}
STATUS_OK = 0
STATUS_END_OF_DATA = 128

# A value above it marks an invalid reading
OVERFLOW_VALUE = 1e37

# Time in s a list sweep may take until the driver stops waiting for it
LIST_SWEEP_TIMEOUT = 120


class Device(EmptyDevice):
    """Driver for the Agilent 4155 and 4156 parameter analyzers, using the FLEX command set."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]  # True to plot data
        self.savetype = [True, True]  # True to save data

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            "timeout": 10,
            "GPIB_EOLwrite": "\n",
            "GPIB_EOLread": "\n",
        }

        # The lookup tables, also as attributes for scripts that use them
        self.channel_numbers = CHANNEL_NUMBERS
        self.channel_numbers_inv = CHANNEL_LETTERS
        self.current_ranges = CURRENT_RANGES
        self.voltages_ranges = VOLTAGE_RANGES
        self.data_status_codes = DATA_STATUS_CODES

        # GUI parameters, as given
        self.gui_parameters: dict[str, Any] = {}
        self.sweepvalue: str = ""
        self.device: str = ""
        self.port_string: str = ""

        # Values that configure() converts from the GUI parameters
        self.channel: int = 1
        self.use_vsu: bool = False
        self.route_out: str = "Rear"
        self.source: str = "V"
        self.sense: str = "I"
        self.current_range: int = 0
        self.voltage_range: int = 0
        self.compliance: float = 100e-6
        self.nplc: int = 1
        self.average: int = 1
        self.listsweep_start: float = 0.0
        self.listsweep_end: float = 1.0
        self.listsweep_steppoints_type: str = "Step width:"
        self.listsweep_steppoints_value: float = 0.1
        self.listsweep_dual: bool = False
        self.listsweep_hold: float = 0.1
        self.listsweep_delay: float = 0.1

        # Run state
        self.instrument_id: str = ""
        self.is_list_sweep_activated: bool = False
        self.v: Any = float("nan")
        self.i: Any = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["Voltage in V", "Current in A"],
            "Channel": list(CHANNELS),
            "RouteOut": ["Rear"],
            "Speed": list(SPEEDS),
            "Compliance": 100e-6,
            "Average": 1,
            "Range": list(CURRENT_RANGES),
            "RangeVoltage": list(VOLTAGE_RANGES),
            "ListSweepCheck": True,
            "ListSweepStart": 0.0,
            "ListSweepEnd": 1.0,
            "ListSweepStepPointsType": list(STEP_POINTS_TYPES),
            "ListSweepStepPointsValue": 0.1,
            "ListSweepDual": False,
            "ListSweepHoldtime": 0.1,
            "ListSweepDelaytime": 0.1,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI; they are converted and checked in configure()."""
        self.gui_parameters = parameters

        # "SweepValue" is missing when the driver is used with pysweepme
        self.sweepvalue = parameters.get("SweepValue", "")
        self.device = parameters.get("Device", "")
        self.port_string = parameters.get("Port", "")

        channel = parameters.get("Channel", "CH1")
        self.shortname = f"Agilent 415x CH{CHANNELS.get(channel, channel)}"

    def initialize(self) -> None:
        """Reset the instrument once for all channels, and check the selected current range against the model."""
        self._convert_gui_parameters()

        self.instrument_id = f"{self.device}_{self.port_string}"

        # The instrument is initialized only once for all channels
        if self.instrument_id not in self.device_communication:
            identification = self.get_identification()

            self.reset()
            self.set_user_mode()
            self.clear_buffer()
            self.set_autozero(False)  # Auto-zero off for faster measurements

            # For the sweep measurements, primary sweep source data is output with measurement data.
            self.set_data_format(1, 1)

            self.device_communication[self.instrument_id] = {"Channels": [], "Identification": identification}

        # A current range the model does not offer makes the program freeze
        if (
            "4156B" not in self.device_communication[self.instrument_id]["Identification"]
            and self.current_range in CURRENT_RANGES_4156B
        ):
            msg = (
                f"Range '{self.gui_parameters.get('Range', 'Auto')}' is only available with the 4156B. "
                "Choose a current range of 1 nA or higher."
            )
            raise ValueError(msg)

        if (
            self.sweepvalue == "List sweep"
            and self.listsweep_steppoints_type == "Step width:"
            and self.listsweep_steppoints_value == 0.0
            and self.listsweep_end != self.listsweep_start
        ):
            msg = (
                f"Start and end value of the list sweep must be equal if the step width is zero, not "
                f"{self.listsweep_start} and {self.listsweep_end}."
            )
            raise ValueError(msg)

    def deinitialize(self) -> None:
        """Nothing to do; the channels are switched off in poweroff()."""

    def configure(self) -> None:
        """Set integration and averaging, and the staircase sweep of a list sweep."""
        self._convert_gui_parameters()

        if self.use_vsu and self.source == "I":
            msg = "Current source is not supported for VSU channels. Choose SweepMode 'Voltage in V'."
            raise ValueError(msg)

        self.set_nplc(self.nplc)

        # The integration times are fixed, only the selection is set by the user;
        # the instrument does not allow to set the time of the Medium (2) selection
        self.set_integration_time(1, 640e-6)
        self.set_integration_time(3, 320e-3)

        self.set_average(self.average)

        if self.sweepvalue == "List sweep":
            self._configure_list_sweep()

        self.device_communication[self.instrument_id]["Channels"].append(self.channel)

    def unconfigure(self) -> None:
        """Switch all channels back to spot measurement after a list sweep."""
        if self.sweepvalue == "List sweep":
            if "Data" in self.device_communication[self.instrument_id]:
                del self.device_communication[self.instrument_id]["Data"]

            channels = self.device_communication[self.instrument_id]["Channels"]
            self.set_measurement_mode(1, channels)  # all channels back to spot measurement
            self.device_communication[self.instrument_id]["Channels"] = []

    def poweron(self) -> None:
        """Set the measurement ranges of a list sweep and switch the channel on."""
        # Checked in poweron to make sure all driver instances have finished configure()
        self.is_list_sweep_activated = "Data" in self.device_communication[self.instrument_id]

        if self.is_list_sweep_activated and not self.use_vsu:  # VSU channels do not measure
            self.set_range_voltage(self.channel, self.voltage_range)
            self.set_range_current(self.channel, self.current_range)

        if self.sweepvalue == "List sweep":
            channels = self.device_communication[self.instrument_id]["Channels"]
            self.set_measurement_mode(2, channels)  # all channels take part in the staircase sweep

        self.enable_channel(self.channel)

    def poweroff(self) -> None:
        """Switch the channel off."""
        self.disable_channel(self.channel)

    def apply(self) -> None:
        """Source the sweep value; a list sweep is set in configure()."""
        if self.sweepvalue != "List sweep":
            source_range = self.voltage_range if self.source == "V" else self.current_range
            self.set_source_value(self.source, self.channel, source_range, self.value, self.compliance)

    def measure(self) -> None:
        """Start a spot measurement, or the staircase sweep from the channel running the list sweep."""
        if self.use_vsu:
            return  # no measurement possible with VSU channels

        if not self.is_list_sweep_activated:
            self.measure_current(self.channel, self.current_range)
            self.measure_voltage(self.channel, self.voltage_range)
        elif self.sweepvalue == "List sweep":
            # only the channel in List sweep mode executes the measurement
            self.execute_measurement()

    def request_result(self) -> None:
        """Wait until the staircase sweep has finished, at most LIST_SWEEP_TIMEOUT seconds."""
        if self.use_vsu:
            return  # no measurement possible with VSU channels

        # only the channel in List sweep mode checks whether the measurement has finished
        if self.sweepvalue == "List sweep":
            starttime = time.perf_counter()
            while time.perf_counter() - starttime < LIST_SWEEP_TIMEOUT:
                # bit 1 (value 2) of the status byte is set while the measurement runs
                if (self.get_status_byte() & 2) != 2:  # noqa: PLR2004
                    break
                time.sleep(0.1)

    def read_result(self) -> None:
        """Read the spot measurement, or all data of the staircase sweep, and the error queue."""
        if self.use_vsu:
            return  # no measurement possible with VSU channels

        if not self.is_list_sweep_activated:
            self.i = float(self.read_measurement_data()[5:])
            self.v = float(self.read_measurement_data()[5:])

        elif self.sweepvalue == "List sweep":
            # Errors until now are written to the debug log
            errors = self.read_errors()
            if "No error" not in errors:
                debug(f"Error message Agilent 415x: {errors}")

            self.device_communication[self.instrument_id]["Data"] = {}
            error_messages = self._read_sweep_data()

            if len(error_messages) > 0:
                debug("The following error messages are found after staircase sweep:")
                for message in error_messages:
                    debug(message)

        # Errors until now are written to the debug log
        errors = self.read_errors()
        if "No error" not in errors:
            debug(f"Error message Agilent 415x: {errors}")

    def process_data(self) -> None:
        """Replace invalid readings by NaN, or take the values of this channel from the staircase sweep data."""
        if self.use_vsu:
            return  # no measurement possible with VSU channels

        if not self.is_list_sweep_activated:
            # check whether values indicate an improper value
            if self.v > OVERFLOW_VALUE:
                self.v = float("nan")
            if self.i > OVERFLOW_VALUE:
                self.i = float("nan")

        else:
            self._take_sweep_data()

    def call(self) -> list[Any]:
        """Return voltage and current; a VSU channel returns its set voltage and NaN."""
        if self.use_vsu:
            self.v = float(self.value)
            self.i = float("nan")

        return [self.v, self.i]

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _take_sweep_data(self) -> None:
        """Take the values of this channel from the staircase sweep data.

        The channel running the list sweep takes its set values from the source data, all other channels repeat their
        constant sweep value for each point.
        """
        data = self.device_communication[self.instrument_id]["Data"]
        letter = CHANNEL_LETTERS[self.channel]

        if self.source == "V":
            self.i = data[letter + self.sense]

            if self.sweepvalue == "List sweep":
                try:
                    self.v = data[letter + self.source.lower()]
                except KeyError:
                    error()
            else:
                self.v = float(self.value) * np.ones(len(self.i))  # sweep values of the synchronous sources

        elif self.source == "I":
            self.v = data[letter + self.sense]

            if self.sweepvalue == "List sweep":
                try:
                    self.i = data[letter + self.source.lower()]
                except KeyError:
                    error()
            else:
                self.i = float(self.value) * np.ones(len(self.v))  # sweep values of the synchronous sources

    def _convert_gui_parameters(self) -> None:
        """Convert the GUI parameters and check the selections."""
        parameters = self.gui_parameters

        channel = parameters.get("Channel", "CH1")
        if channel not in CHANNELS:
            msg = f"Channel '{channel}' is not supported. Choose one of {', '.join(CHANNELS)}."
            raise ValueError(msg)
        self.channel = CHANNELS[channel]
        self.use_vsu = self.channel in VSU_CHANNELS

        self.route_out = parameters.get("RouteOut", "Rear")

        sweep_mode = parameters.get("SweepMode", "Voltage in V")
        if sweep_mode not in SOURCES:
            msg = f"SweepMode '{sweep_mode}' is not supported. Choose one of {', '.join(SOURCES)}."
            raise ValueError(msg)
        self.source, self.sense = SOURCES[sweep_mode]

        current_range = parameters.get("Range", "Auto")
        if current_range not in CURRENT_RANGES:
            msg = f"Range '{current_range}' is not supported. Choose one of {', '.join(CURRENT_RANGES)}."
            raise ValueError(msg)
        self.current_range = CURRENT_RANGES[current_range]

        voltage_range = parameters.get("RangeVoltage", "Auto")
        if voltage_range not in VOLTAGE_RANGES:
            msg = f"RangeVoltage '{voltage_range}' is not supported. Choose one of {', '.join(VOLTAGE_RANGES)}."
            raise ValueError(msg)
        self.voltage_range = VOLTAGE_RANGES[voltage_range]

        speed = parameters.get("Speed", "Fast")
        if speed not in SPEEDS:
            msg = f"Speed '{speed}' is not supported. Choose one of {', '.join(SPEEDS)}."
            raise ValueError(msg)
        self.nplc = SPEEDS[speed]

        self.compliance = self._to_number("Compliance", parameters.get("Compliance", 100e-6))
        self.average = int(self._to_number("Average", parameters.get("Average", 1)))

        self.listsweep_start = self._to_number("ListSweepStart", parameters.get("ListSweepStart", 0.0))
        self.listsweep_end = self._to_number("ListSweepEnd", parameters.get("ListSweepEnd", 1.0))
        self.listsweep_steppoints_value = self._to_number(
            "ListSweepStepPointsValue",
            parameters.get("ListSweepStepPointsValue", 0.1),
        )
        self.listsweep_dual = bool(self._to_number("ListSweepDual", parameters.get("ListSweepDual", False)))
        self.listsweep_hold = self._to_number("ListSweepHoldtime", parameters.get("ListSweepHoldtime", 0.1))
        self.listsweep_delay = self._to_number("ListSweepDelaytime", parameters.get("ListSweepDelaytime", 0.1))

        self.listsweep_steppoints_type = parameters.get("ListSweepStepPointsType", "Step width:")
        if self.sweepvalue == "List sweep" and self.listsweep_steppoints_type not in STEP_POINTS_TYPES:
            msg = (
                f"ListSweepStepPointsType '{self.listsweep_steppoints_type}' is not supported. "
                f"Choose one of {', '.join(STEP_POINTS_TYPES)}."
            )
            raise ValueError(msg)

    @staticmethod
    def _to_number(key: str, value: Any) -> float:  # noqa: ANN401
        """Convert a GUI value to float, raising a message naming the field if it is not a number."""
        try:
            return float(value)
        except (TypeError, ValueError) as e:
            msg = f"{key} must be a number, not '{value}'."
            raise ValueError(msg) from e

    def _configure_list_sweep(self) -> None:
        """Set the staircase sweep of the list sweep and the list of its set values."""
        sweep_mode = STEP_POINTS_TYPES[self.listsweep_steppoints_type]

        if self.listsweep_steppoints_type == "Step width:":
            if self.listsweep_steppoints_value == 0.0:
                if self.listsweep_end != self.listsweep_start:
                    msg = (
                        f"Start and end value of the list sweep must be equal if the step width is zero, not "
                        f"{self.listsweep_start} and {self.listsweep_end}."
                    )
                    raise ValueError(msg)
                listsweep_points: float = 1
            else:
                listsweep_points = (
                    abs(self.listsweep_end - self.listsweep_start) / abs(self.listsweep_steppoints_value) + 1
                )
        else:
            listsweep_points = self.listsweep_steppoints_value

        if self.listsweep_dual:
            # forward and backward sweep is mode 3 for linear and 4 for logarithmic
            sweep_mode += 2

        # The number of points is truncated to a whole number, as the sweep command always did
        points = int(listsweep_points)

        source_range = self.voltage_range if self.source == "V" else self.current_range
        self.set_sweep(
            self.source,
            self.channel,
            sweep_mode,
            source_range,
            self.listsweep_start,
            self.listsweep_end,
            points,
            self.compliance,
        )

        # The set values, as they are not measured again in a list sweep
        if self.source == "V":
            self.v = np.linspace(self.listsweep_start, self.listsweep_end, points)
        else:
            self.i = np.linspace(self.listsweep_start, self.listsweep_end, points)

        self.device_communication[self.instrument_id]["Data"] = {}  # empty dictionary to store data

    def _read_sweep_data(self) -> set[str]:
        """Read the data of the staircase sweep from the buffer, sorted by channel and data type.

        Returns:
            The messages of the status codes of the data points that are neither OK nor end of data.
        """
        data = self.device_communication[self.instrument_id]["Data"]
        error_messages: set[str] = set()

        while True:
            data_number = self.get_number_data()
            debug(f"Number of points in buffer: {data_number}")

            if data_number <= 0:
                break

            reply = self.read_measurement_data()

            for data_point in reply.split(","):
                status = data_point[:3]
                data_id = data_point[3:5]  # e.g. "BI" with B for channel 2, and I for currents
                value = float(data_point[5:])

                if status.isdigit():
                    status_code = int(status)

                    if status_code not in (STATUS_OK, STATUS_END_OF_DATA):
                        for bit, message in DATA_STATUS_CODES.items():
                            if bit & status_code == bit:
                                error_messages.add(message)

                if value > OVERFLOW_VALUE:
                    value = float("nan")  # a number larger than 1e37 indicates an invalid value

                # all values in a separate list per identifier
                data.setdefault(data_id, []).append(value)

        return error_messages

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands (FLEX)

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification (*IDN?)."""
        return self.port.query("*IDN?")

    @command(returns=("options",), reads="state")
    def get_options(self) -> str:
        """Return the installed options (*OPT?)."""
        return self.port.query("*OPT?")

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST)."""
        self.port.write("*RST")

    @command
    def set_user_mode(self) -> None:
        """Switch to the user mode of the FLEX command set (US)."""
        self.port.write("US")

    @command
    def clear_buffer(self) -> None:
        """Clear the output data buffer (BC)."""
        self.port.write("BC")

    @command
    def set_autozero(self, autozero: bool) -> None:
        """Switch the auto-zero function on or off (AZ)."""
        self.port.write(f"AZ {int(autozero)}")

    @command
    def set_nplc(self, nplc: int) -> None:
        """Select the integration time (SLI): 1 short, 2 medium or 3 long."""
        self.port.write(f"SLI {int(nplc)}")

    @command
    def set_integration_time(self, integration_type: IntegrationType, integration_time: Seconds) -> None:
        """Set the integration time of the short (1) or long (3) selection (SIT).

        The time of the medium selection (2) cannot be set.

        Args:
            integration_type: 1 for SHORT, 3 for LONG.
            integration_time: 80E-6 to 10.16E-3 s for SHORT, 16.7E-3 to 2 s for LONG.
        """
        self.port.write(f"SIT {int(integration_type)},{float(integration_time):1.3e}")

    @command
    def set_average(self, average_count: int) -> None:
        """Set the number of samples averaged per measurement (AV)."""
        self.port.write(f"AV {int(average_count)}")

    @command
    def enable_channel(self, channel: Channel) -> None:
        """Switch the channel on by closing its output switch (CN).

        Channel numbers: 1 to 6 for SMU, 21 and 22 for VSU.
        """
        self.port.write(f"CN {int(channel)}")

    @command
    def disable_channel(self, channel: Channel) -> None:
        """Switch the channel off by opening its output switch (CL).

        Channel numbers: 1 to 6 for SMU, 21 and 22 for VSU.
        """
        self.port.write(f"CL {int(channel)}")

    @command(returns=("current",))
    def get_current(self, channel: Channel, current_range: int) -> Amperes:
        """Measure the current with the given range index and return it (TI?)."""
        answer = self.port.query(f"TI? {int(channel)},{int(current_range)}")
        return float(answer[5:])

    @command(returns=("voltage",))
    def get_voltage(self, channel: Channel, voltage_range: int) -> Volts:
        """Measure the voltage with the given range index and return it (TV?)."""
        answer = self.port.query(f"TV? {int(channel)},{int(voltage_range)}")
        return float(answer[5:])

    @command(kind="run")
    def measure_current(self, channel: Channel, current_range: int) -> None:
        """Start a spot measurement of the current (TI); read_measurement_data returns the result."""
        self.port.write(f"TI {int(channel)},{int(current_range)}")

    @command(kind="run")
    def measure_voltage(self, channel: Channel, voltage_range: int) -> None:
        """Start a spot measurement of the voltage (TV); read_measurement_data returns the result."""
        self.port.write(f"TV {int(channel)},{int(voltage_range)}")

    @command(composite=True)
    def set_current(
        self,
        channel: Channel,
        current_source_range: int,
        current: Amperes,
        voltage_compliance: Volts,
    ) -> None:
        """Source a current with the given source range index and voltage compliance (DI)."""
        self.set_source_value("I", channel, current_source_range, current, voltage_compliance)

    @command(composite=True)
    def set_voltage(
        self,
        channel: Channel,
        voltage_source_range: int,
        voltage: Volts,
        current_compliance: Amperes,
    ) -> None:
        """Source a voltage with the given source range index and current compliance (DV)."""
        self.set_source_value("V", channel, voltage_source_range, voltage, current_compliance)

    # check_driver: ignore DC012 - a current source is refused only on a VSU channel, a combination of two values
    @command
    def set_source_value(
        self,
        source: SourceType,
        channel: Channel,
        source_range: int,
        source_value: float,
        compliance: float,
    ) -> None:
        """Source a voltage (V) or current (I) with the given source range index and compliance (DV, DI).

        Channel numbers: 1 to 6 for SMU, 21 and 22 for VSU. VSU channels only source a voltage, without compliance;
        whether the channel is a VSU is taken from the channel selected in the GUI.

        Args:
            source: V for voltage, I for current.
            channel: The channel number.
            source_range: The source range index.
            source_value: The voltage in V or the current in A.
            compliance: The current compliance in A or the voltage compliance in V.
        """
        if self.use_vsu:
            if source == "I":
                msg = "Current source is not supported for VSU channels."
                raise ValueError(msg)
            self.port.write(f"D{source} {int(channel)},{int(source_range)},{float(source_value):1.4f}")
        else:
            self.port.write(
                f"D{source} {int(channel)},{int(source_range)},{float(source_value):1.4f},{float(compliance):1.4f}",
            )

    @command(returns=("measurement_data",), reads="last")
    def read_measurement_data(self, count: Annotated[int, Range(0, None)] = 0) -> str:
        """Return data from the output buffer (RMD?), all data if count is 0.

        Each data point has the format AAABCDDDDDDDDDDDDD:

        - A: status code. 1 A/D converter overflowed, 2 one or more units are oscillating, 4 another unit reached its
          compliance setting, 8 this unit reached its compliance setting, 16 PGU reached its compliance setting,
          32 not defined, 64 invalid data is returned (D is not used), 128 EOD (end of data).
        - B: channel. A to F for SMU1 to SMU6 (SMU5 and SMU6 in 41501A/B), Q and R for VSU1 and VSU2, S and T for
          VMU1 and VMU2, V for GNDU, W and X for PGU1 and PGU2 (in 41501A/B), Z if D is not measurement data.
        - C: data type. V voltage measurement data, v voltage source setup data, I current measurement data,
          i current source setup data, P sampling point index, S stress status information, Z and z invalid data.
        - D: data.

        Args:
            count: The number of data points to read, 0 for all.
        """
        return self.port.query("RMD?" if count == 0 else f"RMD? {int(count)}")

    @command
    def execute_measurement(self) -> None:
        """Start the measurement set by the measurement mode (XE)."""
        self.port.write("XE")

    @command(returns=("learned_settings",), reads="state")
    def learn_parameter(self, learn_type: int) -> str:
        """Return the settings of the given type (*LRN?)."""
        return self.port.query(f"*LRN? {int(learn_type)}")

    @command
    def set_sweep_abort_condition(self, abort_condition: int) -> None:
        """Set the conditions that abort a sweep automatically (WM).

        Args:
            abort_condition: 1 disables the automatic abort. 2 aborts on compliance of the measurement unit or of the
                non-measurement unit, overflow of the A/D converter or oscillation of any unit. 4 compliance of the
                non-measurement unit, 8 compliance of the measurement unit, 16 overflow of the A/D converter,
                32 oscillation of any unit.
        """
        self.port.write(f"WM {int(abort_condition)}")

    @command
    def set_sweep_timing(self, hold_time: Seconds, delay_time: Seconds) -> None:
        """Set hold time and delay time of a sweep (WT)."""
        self.port.write(f"WT {float(hold_time):1.3f}, {float(delay_time):1.3f}")

    @command(composite=True)
    def set_sweep_voltage(  # noqa: PLR0913 - the arguments of the WV command
        self,
        channel: Channel,
        sweep_mode: int,
        voltage_source_range: int,
        start_voltage: Volts,
        stop_voltage: Volts,
        sweep_points: int,
        current_compliance: Amperes,
    ) -> None:
        """Set a staircase sweep of the voltage (WV); see set_sweep for the arguments."""
        self.set_sweep(
            "V",
            channel,
            sweep_mode,
            voltage_source_range,
            start_voltage,
            stop_voltage,
            sweep_points,
            current_compliance,
        )

    @command(composite=True)
    def set_sweep_current(  # noqa: PLR0913 - the arguments of the WI command
        self,
        channel: Channel,
        sweep_mode: int,
        current_source_range: int,
        start_current: Amperes,
        stop_current: Amperes,
        sweep_points: int,
        voltage_compliance: Volts,
    ) -> None:
        """Set a staircase sweep of the current (WI); see set_sweep for the arguments."""
        self.set_sweep(
            "I",
            channel,
            sweep_mode,
            current_source_range,
            start_current,
            stop_current,
            sweep_points,
            voltage_compliance,
        )

    @command
    def set_sweep(  # noqa: PLR0913 - the arguments of the WV and WI commands
        self,
        sweep_source: SourceType,
        channel: Channel,
        sweep_mode: int,
        sweep_range: int,
        sweep_start: float,
        sweep_stop: float,
        sweep_points: Annotated[int, Range(1, 1001)],
        sweep_compliance: float,
    ) -> None:
        """Set a staircase sweep of the voltage (V) or current (I) (WV, WI).

        The power compliance and the ranging mode are not set and use their default values. The values are sent with
        three decimals. It is unclear whether the manual means the number of points or the number of steps.

        Args:
            sweep_source: V for voltage, I for current.
            channel: The channel number.
            sweep_mode: 1 linear single stair, 2 logarithmic single stair, 3 linear double stair, 4 logarithmic
                double stair.
            sweep_range: The source range index.
            sweep_start: Start value in V or A.
            sweep_stop: End value in V or A.
            sweep_points: The number of points.
            sweep_compliance: The current compliance in A or the voltage compliance in V.
        """
        # [WV] ch,mode,range,start,stop,step [,Icomp[,Pcomp[,Rmode]]]
        self.port.write(
            f"W{sweep_source} {int(channel)},{int(sweep_mode)},{int(sweep_range)}, "
            f"{float(sweep_start):1.3f},{float(sweep_stop):1.3f},{int(sweep_points)}, {float(sweep_compliance):1.3f}",
        )

    @command(composite=True)
    def set_sweep_synchronous_voltage(
        self,
        channel: Channel,
        voltage_source_range: int,
        start_voltage: Volts,
        stop_voltage: Volts,
        current_compliance: Amperes,
    ) -> None:
        """Set a synchronous voltage sweep source (WSV); see set_sweep_synchronous for the arguments."""
        self.set_sweep_synchronous("V", channel, voltage_source_range, start_voltage, stop_voltage, current_compliance)

    @command(composite=True)
    def set_sweep_synchronous_current(
        self,
        channel: Channel,
        current_source_range: int,
        start_current: Amperes,
        stop_current: Amperes,
        voltage_compliance: Volts,
    ) -> None:
        """Set a synchronous current sweep source (WSI); see set_sweep_synchronous for the arguments."""
        self.set_sweep_synchronous("I", channel, current_source_range, start_current, stop_current, voltage_compliance)

    @command
    def set_sweep_synchronous(  # noqa: PLR0913 - the arguments of the WSV and WSI commands
        self,
        synchronous_source: SourceType,
        channel: Channel,
        synchronous_range: int,
        synchronous_start: float,
        synchronous_stop: float,
        synchronous_compliance: float,
    ) -> None:
        """Set a synchronous sweep source of voltage (V) or current (I) (WSV, WSI).

        Args:
            synchronous_source: V for voltage, I for current.
            channel: The channel number.
            synchronous_range: The source range index.
            synchronous_start: Start value in V or A.
            synchronous_stop: End value in V or A.
            synchronous_compliance: The current compliance in A or the voltage compliance in V.
        """
        # [WSV] ch,range,start,stop[,Icomp[,Pcomp[,Rmode]]]
        self.port.write(
            f"WS{synchronous_source} {int(channel)},{int(synchronous_range)}, "
            f"{float(synchronous_start):1.3f},{float(synchronous_stop):1.3f}, {float(synchronous_compliance):1.3f}",
        )

    @command
    def set_measurement_mode(self, measurement_mode: int, channels: list[int]) -> None:
        """Set the measurement mode and the channels taking part in it (MM).

        Args:
            measurement_mode: 1 spot measurement, 2 staircase sweep, 3 1ch pulsed spot measurement, 4 pulsed sweep,
                5 staircase sweep with pulsed bias, 10 sampling measurement, 11 stress force.
            channels: The channel numbers.
        """
        self.port.write(f"MM {int(measurement_mode)}," + ",".join(f"{int(channel)}" for channel in channels))

    @command
    def set_smu_measurement_mode(self, channel: Channel, smu_measurement_mode: int) -> None:
        """Set what the SMU measures (CMM).

        Args:
            channel: The channel number.
            smu_measurement_mode: 0 compliance side (the initial setting), 1 current, 2 voltage, 3 force side.
        """
        self.port.write(f"CMM {int(channel)},{int(smu_measurement_mode)}")

    @command(composite=True)
    def set_range_voltage(self, channel: Channel, voltage_range: int) -> None:
        """Set the voltage measurement range index (RV); see set_range."""
        self.set_range("V", channel, voltage_range)

    @command(composite=True)
    def set_range_current(self, channel: Channel, current_range: int) -> None:
        """Set the current measurement range index (RI); see set_range."""
        self.set_range("I", channel, current_range)

    @command
    def set_range(self, measured_quantity: SourceType, channel: Channel, measurement_range: int) -> None:
        """Set the measurement range index of the voltage (V) or current (I) (RV, RI).

        VSU channels do not measure and have no range; nothing is sent if the channel selected in the GUI is a VSU.
        """
        if self.channel in VSU_CHANNELS:
            return
        self.port.write(f"R{measured_quantity} {int(channel)},{int(measurement_range)}")

    @command(returns=("errors",), reads="state")
    def read_errors(self) -> str:
        """Return the next entry of the error queue (:SYST:ERR?)."""
        return self.port.query(":SYST:ERR?")

    @command(returns=("number_of_data",), reads="state")
    def get_number_data(self) -> int:
        """Return the number of data points in the output buffer (NUB?)."""
        return int(self.port.query("NUB?"))

    @command(returns=("status_byte",), reads="state")
    def get_status_byte(self) -> int:
        """Return the status byte (*STB?); bit 1 (value 2) is set while a measurement runs."""
        return int(self.port.query("*STB?"))

    @command
    def set_data_format(self, data_format: int, data_output_mode: int) -> None:
        """Set the format of the output data (FMT).

        Args:
            data_format: 1 ASCII with header, 2 ASCII without header, 3 binary, 4 binary with EOI, 5 ASCII with header.
            data_output_mode: 0 no source data or sampling point index, 1 the primary sweep source data or the sampling
                point index with the measurement data, 2 the secondary sweep source data (invalid if WSV or WSI was not
                sent) or the sampling point index with the measurement data.
        """
        self.port.write(f"FMT {int(data_format)},{int(data_output_mode)}")
