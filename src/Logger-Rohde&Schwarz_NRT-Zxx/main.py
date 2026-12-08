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
# * Instrument: Rohde&Schwarz NRT-Zxx

"""SweepMe! Logger driver for the Rohde & Schwarz NRT-Z14 and NRT-Z44 directional power sensors."""

from __future__ import annotations

import math
import time
from typing import Annotated, Any, Literal

from pysweepme.commands import CommandError, Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Hertz = Annotated[float, Unit("Hz")]
Seconds = Annotated[float, Unit("s")]
AveragingCount = Literal[1, 2, 4, 8, 16, 32, 64, 128, 256]
Direction = Literal["AUTO", "1>2", "2>1"]
ForwardMode = Literal["AVER", "CCDF", "CF", "MBAV"]
ReverseMode = Literal["POW", "RCO", "RL", "SWR"]

# Averaging counts the sensor accepts (FILT:AVER:COUN)
AVERAGING_COUNTS: list[int] = [1, 2, 4, 8, 16, 32, 64, 128, 256]

# GUI option -> forward measurement of the sensor (FOR)
FORWARD_MODES: dict[str, str] = {
    "Average power in W": "AVER",  # needs the carrier frequency, in W
    "Average power in dBm": "AVER",  # needs the carrier frequency, measured in W and converted to dBm
    # "Calculated burst average": "CBAV",  # needs BURS:WIDT and BURS:PER
    "Complementary cumulative distribution function": "CCDF",  # in W, needs the correct video bandwidth
    "Crest factor": "CF",  # in dB, needs the correct video bandwidth
    "Measured burst average": "MBAV",  # in W, needs the video bandwidth instead of the duty cycle
    # "Peak envelope power": "PEP",  # needs PEP:HOLD and PEP:TIME
}

# Forward measurements that need the video bandwidth
VIDEO_BANDWIDTH_MODES: list[str] = ["CCDF", "CF", "MBAV"]

# GUI option -> reverse measurement of the sensor (REV)
REVERSE_MODES: dict[str, str] = {
    "Reverse power in W": "POW",  # in W
    "Reverse power in dBm": "POW",  # measured in W and converted to dBm
    "Reflection coefficient": "RCO",  # no unit
    "Return loss": "RL",  # no unit
    "Standing wave ratio": "SWR",  # no unit
}

# GUI option -> video bandwidth in Hz (FILT:VID)
VIDEO_BANDWIDTHS: dict[str, float] = {
    "4 kHz": 4e3,
    "200 kHz": 2e5,
    "600 kHz": 6e5,  # only NRT-Z14
    "4 MHz": 4e6,  # only NRT-Z44
}

MIN_INTEGRATION_TIME = 5e-3
"""Shortest integration time of the A/D converters in s (FILT:INT:TIME)."""

MAX_INTEGRATION_TIME = 0.1111
"""Longest integration time of the A/D converters in s (FILT:INT:TIME)."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def convert_number(parameters: dict[str, Any], key: str, default: float, kind: type[float] | type[int]) -> float:
    """Return the GUI value of key converted with kind (float or int), or raise a ValueError naming the value."""
    value = parameters.get(key, default)
    try:
        return kind(value)
    except (ValueError, TypeError) as e:
        msg = f"{key} must be a number, not '{value}'."
        raise ValueError(msg) from e


class Device(EmptyDevice):
    """Driver for the Rohde & Schwarz NRT-Z14 and NRT-Z44 directional power sensors, connected directly via COM."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "NRT-Zxx"

        # SweepMe return parameters
        self.variables = ["Forward", "Reverse"]
        self.units = ["", ""]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Communication Parameters
        self.port_types = ["COM"]
        self.port_manager = True
        self.port_string: str = ""
        self.port_properties = {
            "baudrate": 38400,  # default
            "EOL": "\n",
        }

        # Measurement parameters set via the GUI, converted in configure()
        self.gui_parameters: dict[str, Any] = {}
        self.forward_mode: str = "AVER"
        self.reverse_mode: str = "POW"
        self.carrier_frequency: float = 0.0
        self.video_bandwidth: float = 4e3
        self.averaging: int = 1
        self.integration_time: float = 0.0
        self.zeroing: bool = True

        # Measurement results
        self.forward_result: float = 0.0
        self.reverse_result: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Forward mode": list(FORWARD_MODES),
            "Reverse mode": list(REVERSE_MODES),
            "Carrier frequency in Hz": 0.0,
            "Video bandwidth": list(VIDEO_BANDWIDTHS),
            "Averaging": AVERAGING_COUNTS,
            "Integration time in s": 0.0,
            "Zero offset correction": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the units of the returned values; configure() converts and checks."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")

        forward_label = parameters.get("Forward mode", "Average power in W")
        if forward_label == "Average power in dBm":
            forward_unit = "dBm"
        elif forward_label == "Crest factor":
            forward_unit = "dB"
        else:
            forward_unit = "W"

        reverse_label = parameters.get("Reverse mode", "Reverse power in W")
        if reverse_label == "Reverse power in dBm":
            reverse_unit = "dBm"
        elif reverse_label == "Reverse power in W":
            reverse_unit = "W"
        else:
            reverse_unit = ""

        self.variables = ["Forward", "Reverse"]
        self.units = [forward_unit, reverse_unit]
        self.plottype = [True, True]
        self.savetype = [True, True]

    def connect(self) -> None:
        """Wait until the sensor is ready for measuring."""
        # The sensor boots for up to 10 s, followed by a self test of 7 s. Afterward it answers '@8E oper'.
        for _ in range(30):
            if self.enable_measurement_mode().startswith("@8E oper"):
                return
            if self.is_run_stopped():
                return
            time.sleep(1)

        msg = "The NRT-Z sensor did not report that it is ready ('@8E oper') within 30 s."
        raise TimeoutError(msg)

    def initialize(self) -> None:
        """Reset the sensor to its default settings."""
        self.reset()

    def configure(self) -> None:
        """Convert and check the GUI values, then set up the sensor."""
        parameters = self.gui_parameters
        self.forward_mode = lookup(
            FORWARD_MODES,
            "Forward mode",
            parameters.get("Forward mode", "Average power in W"),
        )
        self.reverse_mode = lookup(
            REVERSE_MODES,
            "Reverse mode",
            parameters.get("Reverse mode", "Reverse power in W"),
        )
        self.video_bandwidth = lookup(
            VIDEO_BANDWIDTHS,
            "Video bandwidth",
            parameters.get("Video bandwidth", "4 kHz"),
        )
        self.zeroing = parameters.get("Zero offset correction", True)

        self.carrier_frequency = convert_number(parameters, "Carrier frequency in Hz", 0.0, float)
        if self.carrier_frequency < 0:
            msg = f"Carrier frequency in Hz must be 0 (not sent) or positive, not {self.carrier_frequency}."
            raise ValueError(msg)

        self.averaging = int(convert_number(parameters, "Averaging", 1, int))
        if self.averaging not in AVERAGING_COUNTS:
            msg = f"Averaging must be one of {AVERAGING_COUNTS}, not {self.averaging}."
            raise ValueError(msg)

        self.integration_time = convert_number(parameters, "Integration time in s", 0.0, float)
        if self.integration_time != 0 and not MIN_INTEGRATION_TIME <= self.integration_time <= MAX_INTEGRATION_TIME:
            msg = (
                f"Integration time in s must be 0 (default of the sensor) or between {MIN_INTEGRATION_TIME} and "
                f"{MAX_INTEGRATION_TIME}, not {self.integration_time}."
            )
            raise ValueError(msg)

        if self.zeroing:
            self.perform_zeroing()

        # The average power measurement is corrected for the carrier frequency; 0 keeps the setting of the sensor
        if self.forward_mode == "AVER" and self.carrier_frequency > 0:
            self.set_carrier_frequency(self.carrier_frequency)
        elif self.forward_mode in VIDEO_BANDWIDTH_MODES:
            self.set_video_bandwidth(self.video_bandwidth)

        # Not checked yet whether the sensor needs both the integration time and the averaging count
        if self.integration_time > 0:
            self.set_integration(self.integration_time)

        self.set_averaging(self.averaging)

        # The sensor assigns the forward direction automatically
        self.set_direction("AUTO")

        self.set_forward_mode(self.forward_mode)
        self.set_reverse_mode(self.reverse_mode)

    def measure(self) -> None:
        """Trigger a new measurement and read its result."""
        self.forward_result, self.reverse_result = self.trigger_remote_controlled_measurement()

    def call(self) -> tuple[float, float]:
        """Return the forward and reverse result, converted to dBm where selected."""
        forward = self.convert_w_to_dbm(self.forward_result) if self.units[0] == "dBm" else self.forward_result
        reverse = self.convert_w_to_dbm(self.reverse_result) if self.units[1] == "dBm" else self.reverse_result
        return forward, reverse

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # The sensor answers every setting with a line ('@5D old: ... new: ...'), which is read and discarded.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the sensor (ID)."""
        return self.port.query("ID")

    @command(returns=("operating_mode",), reads="state")
    def enable_measurement_mode(self) -> str:
        """Enable the measurement mode (APPL); returns the state before: '@8C boot', '@9B busy' or '@8E oper'."""
        return self.port.query("APPL")

    @command
    def reset(self) -> None:
        """Reset the sensor to its default settings."""
        self.port.write("RESET")
        self.port.read()

    @command
    def clear_buffer(self) -> None:
        """Delete the input buffer of the sensor, so that waiting commands are not executed (PURGE)."""
        self.port.write("PURGE")  # the sensor gives no answer to PURGE

    @command
    def perform_zeroing(self) -> None:
        """Zero the sensor; switch off the RF power before. Takes 10 s."""
        # A fixed wait; the status of the sensor might tell when the zeroing is done instead
        self.port.write("ZERO")
        time.sleep(10)
        self.port.read()

    @command
    def set_carrier_frequency(self, carrier_frequency: Hertz) -> None:
        """Set the carrier frequency, used to correct the frequency response of the sensor."""
        if carrier_frequency <= 0:
            msg = f"The carrier frequency must be positive, not {carrier_frequency} Hz."
            raise ValueError(msg)
        self.port.write(f"FREQ {carrier_frequency}")
        self.port.read()

    @command
    def set_video_bandwidth(self, video_bandwidth: Hertz) -> None:
        """Set the video bandwidth: 4e3, 2e5 or 6e5 Hz (NRT-Z14), 4e3, 2e5 or 4e6 Hz (NRT-Z44)."""
        self.port.write(f"FILT:VID {video_bandwidth}")
        self.port.read()

    @command
    def set_integration(self, integration_time: Annotated[Seconds, Range(5e-3, 0.1111)]) -> None:
        """Set the integration time of the A/D converters; also sets FILT:INT:MODE to USER."""
        self.port.write(f"FILT:INT:TIME {integration_time}")
        self.port.read()

    @command
    def set_averaging(self, averaging_count: AveragingCount) -> None:
        """Set the averaging count; also sets FILT:AVER:MODE to USER."""
        self.port.write(f"FILT:AVER:COUN {averaging_count}")
        self.port.read()

    @command
    def set_direction(self, direction: Direction) -> None:
        """Set the forward direction: AUTO (the greater power is forward), 1>2 or 2>1."""
        self.port.write(f"DIR {direction}")
        self.port.read()

    @command
    def set_forward_mode(self, forward_mode: ForwardMode) -> None:
        """Set the forward measurement: average power, CCDF, crest factor or measured burst average."""
        self.port.write(f"FOR:{forward_mode}")
        self.port.read()

    @command
    def set_reverse_mode(self, reverse_mode: ReverseMode) -> None:
        """Set the reverse measurement: power, reflection coefficient, return loss or standing wave ratio."""
        self.port.write(f"REV:{reverse_mode}")
        self.port.read()

    @command(returns=("forward", "reverse"))
    def trigger_remote_controlled_measurement(self) -> tuple[float, float]:
        """Start a new measurement and return the forward and reverse result; waits for the averaging."""
        self.port.write("RTRG")
        answer = self.port.read()

        # Read until the result appears; the buffer may still hold answers to previous settings
        while "old" in answer:
            answer = self.port.read()
        if "Error" in answer:
            msg = f"The NRT-Z sensor answered an error to the measurement: {answer}"
            raise CommandError(msg)

        split_answer = answer.split(" ")
        return float(split_answer[1]), float(split_answer[2])

    @command(returns=("forward", "reverse"))
    def start_continuous_measurement(self) -> tuple[float, float]:
        """Start the continuous measurement and return the last forward and reverse result; ignores the averaging."""
        self.port.write("FTRG")
        split_answer = self.port.read().split(" ")
        return float(split_answer[1]), float(split_answer[2])

    # --- Helpers ---

    @staticmethod
    def convert_w_to_dbm(power: float) -> float:
        """Convert a power from W to dBm; NaN for powers of 0 W or below."""
        if power <= 0:
            return float("nan")
        return 10 * math.log10(power) + 30
