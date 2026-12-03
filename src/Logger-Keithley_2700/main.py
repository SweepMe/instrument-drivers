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

# Contribution: We like to thank GRIP Molecular Technologies, Inc/John Myers-Bangsund, Ph.D.
# for providing the initial version of this driver.


# SweepMe! driver
# * Module: Logger
# * Instrument: Keithley 2700

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

import numpy as np
import pyvisa
from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# GUI mode -> SCPI function. The modes are displayed to the user in the field 'Mode'.
MODES = {
    "Voltage DC": "VOLT:DC",  # CONFigure:VOLTage[:DC] [<rang>], [<res>], [<clist>] Configure DCV
    "Voltage AC": "VOLT:AC",  # CONFigure:VOLTage:AC [<rang>], [<res>], [<clist>] Configure ACV
    "Current DC": "CURR:DC",  # CONFigure:CURRent[:DC] [<rang>], [<res>], [<clist>] Configure DCI
    "Current AC": "CURR:AC",  # CONFigure:CURRent:AC [<rang>], [<res>], [<clist>] Configure ACI
    "Resistance": "RES",  # CONFigure:RESistance [<rang>], [<res>], [<clist>] Configure Ω2
    "FResistance": "FRES",  # CONFigure:FRESistance [<rang>], [<res>], [<clist>] Configure Ω4
    "Frequency": "FREQ",  # CONFigure:FREQuency [<rang>], [<res>], [<clist>] Configure FREQ
    "Period": "PER",  # CONFigure:PERiod [<rang>], [<res>], [<clist>] Configure PERIOD
    "Temperature": "TEMP",  # CONFigure:TEMPerature [<clist>] Configure TEMP
    "Continuity": "CONT",  # CONFigure:CONTinuity [<clist>] Configure CONT
}

# GUI mode -> variable name without scanning
MODE_VARIABLES = {
    "Voltage DC": "DC Voltage",
    "Voltage AC": "AC Voltage",
    "Current DC": "DC Current",
    "Current AC": "AC Current",
    "Resistance": "Resistance",
    "FResistance": "FResistance",
    "Frequency": "Frequency",
    "Period": "Period",
    "Temperature": "K",
    "Continuity": "",
}

# GUI mode -> unit
MODE_UNITS = {
    "Voltage DC": "V",
    "Voltage AC": "V",
    "Current DC": "A",
    "Current AC": "A",
    "Resistance": "Ohm",
    "FResistance": "Ohm",
    "Frequency": "Hz",
    "Period": "s",
    "Temperature": "K",
    "Continuity": "",
}

# GUI trigger type -> SCPI trigger source. The trigger types are shown in the GUI field 'Trigger'.
TRIGGER_TYPES = {
    "Immediate": "IMM",
    "Timer": "TIM",
    "Manual": "MAN",
    "Internal": "BUS",
    "External": "EXT",
}

# GUI integration speed -> NPLC
INTEGRATION_SPEEDS = {
    "Fast": 0.1,
    "Medium": 1.0,
    "Slow": 10.0,
}

RANGES = ["Auto", "0.1", "1", "10", "100", "1000", "10000", "100000", "1000000"]
DIGITS = ["4", "5", "6", "7"]

Function = Literal["VOLT:DC", "VOLT:AC", "CURR:DC", "CURR:AC", "RES", "FRES", "FREQ", "PER", "TEMP", "CONT"]
# the measurement function whose settings a command changes
SenseFunction = Annotated[Function, Selector()]
# a channel list of the scanner cards, e.g. "101:120" or "101,105"
ChannelList = Annotated[str, Selector()]
TriggerSource = Literal["IMM", "TIM", "MAN", "BUS", "EXT"]
Seconds = Annotated[float, Unit("s")]


def parse_channel_list(channel_string: str) -> list[str]:
    """Return the channels of a channel list such as '101:103,105' as ['101', '102', '103', '105']."""
    channel_list: list[str] = []
    for part in str(channel_string).replace(",", ";").split(";"):
        if ":" in part:
            first, last = part.split(":")
            channel_list += [str(x) for x in range(int(first), int(last) + 1)]
        else:
            channel_list += [part]
    return channel_list


class Device(EmptyDevice):
    """Driver for the multimeter of the Keithley 2700 (and 2701), with optional scanning of a channel list."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "Keithley 2700"
        self.port_manager = True
        self.port_types = ["COM", "GPIB", "TCPIP"]  # Keithley 2701 has Ethernet connection
        self.port_properties = {
            "timeout": 10,
            "EOL": "\r",
            "baudrate": 9600,  # factory default
        }

        self.variables = ["Variable1"]
        self.units = ["Unit1"]
        self.plottype = [True]
        self.savetype = [True]

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.mode: str = "Voltage DC"
        self.digits: int = 4
        self.channel_string: str = "101:120"
        self.channel_list: list[str] = []
        self.channel_names: list[str] = []
        self.trigger_type: str = "Immediate"
        self.scanning: bool = False
        self.range: str = "Auto"
        self.integration_speed: str = "Fast"
        self.nplc: float = 0.1
        self.temperature_unit: str = "°C"

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Mode": list(MODES),
            "Digits": DIGITS,
            "Trigger": list(TRIGGER_TYPES),
            "Integration speed": list(INTEGRATION_SPEEDS),
            "Range": RANGES,
            "Temperature unit": ["°C", "K", "°F"],
            "Scanning": False,
            "Channel list": "101:120",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and validates them."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.mode = parameters.get("Mode", "Voltage DC")
        self.channel_string = parameters.get("Channel list", "101:120")
        try:
            self.channel_list = parse_channel_list(self.channel_string)
        except ValueError:
            self.channel_list = []  # configure() refuses the channel list with a message
        self.channel_names = ["Dev" + x[1:] for x in self.channel_list]
        self.trigger_type = parameters.get("Trigger", "Immediate")
        self.scanning = parameters.get("Scanning", False)
        self.range = parameters.get("Range", "Auto")
        self.integration_speed = parameters.get("Integration speed", "Fast")
        self.temperature_unit = str(parameters.get("Temperature unit", "°C"))

        # here, the variables and units are defined, based on the selection of the user
        # we have as many variables as channels are selected
        if self.scanning:
            self.variables = [self.mode + " " + str(name) for name in self.channel_names]
            if "Temperature" in self.mode:
                self.units = [self.temperature_unit] * len(self.channel_list)
            else:
                self.units = [MODE_UNITS.get(self.mode, "")] * len(self.channel_list)
            self.plottype = [True] * len(self.channel_list)  # True to plot data
            self.savetype = [True] * len(self.channel_list)
        else:
            self.variables = [MODE_VARIABLES.get(self.mode, self.mode)]
            self.units = [MODE_UNITS.get(self.mode, "")]
            self.plottype = [True]  # True to plot data
            self.savetype = [True]

    def connect(self) -> None:
        """Set the VISA attributes needed for the raw socket of the 2701."""
        if self.port_string.startswith("TCPIP"):
            # interface properties of the VISA session, no data is sent
            self.port.port.set_visa_attribute(pyvisa.constants.VI_ATTR_IO_PROT, 4)
            self.port.port.set_visa_attribute(pyvisa.constants.VI_ATTR_TERMCHAR_EN, 1)
            self.port.port.set_visa_attribute(pyvisa.constants.VI_ATTR_SEND_END_EN, 1)

    def initialize(self) -> None:
        """Reset the instrument, clear error queue and buffer, and switch the beeper off."""
        self.reset()
        self.clear_error_queue()
        self.clear_buffer()
        self.clear_status()
        self.set_beep(False)

    def deinitialize(self) -> None:
        """Switch the beeper on again."""
        self.set_beep(True)

    def configure(self) -> None:  # noqa: C901, PLR0912 - one branch per GUI option
        """Validate the GUI parameters and configure function, range, digits, trigger, NPLC and scanning."""
        if self.mode not in MODES:
            msg = f"Mode '{self.mode}' is not supported. Use one of {list(MODES)}."
            raise ValueError(msg)
        if self.trigger_type not in TRIGGER_TYPES:
            msg = f"Trigger '{self.trigger_type}' is not supported. Use one of {list(TRIGGER_TYPES)}."
            raise ValueError(msg)
        if self.integration_speed not in INTEGRATION_SPEEDS:
            msg = (
                f"Integration speed '{self.integration_speed}' is not supported. Use one of {list(INTEGRATION_SPEEDS)}."
            )
            raise ValueError(msg)
        try:
            self.channel_list = parse_channel_list(self.channel_string)
        except ValueError:
            msg = f"Channel list '{self.channel_string}' is not valid. Use e.g. '101:120' or '101,105'."
            raise ValueError(msg) from None
        self.digits = int(self.gui_parameters.get("Digits", 4))
        if self.range != "Auto":
            try:
                range_value = float(self.range)
            except ValueError:
                msg = f"Range '{self.range}' is not valid. Use 'Auto' or a number."
                raise ValueError(msg) from None

        function = MODES[self.mode]

        # Sense functions
        self.set_function(function, self.channel_string)

        if "Temperature" in self.mode or "Continuity" in self.mode:
            self.configure_measurement(function, self.channel_string)
        else:
            if self.range == "Auto":
                self.set_auto_range(function, True, self.channel_string)
            else:
                self.set_range(function, range_value, self.channel_string)

            # Write number of digits resolution
            self.set_digits(function, self.digits, self.channel_string)

        # Trigger
        self.set_continuous_initiation(False)  # disable continuous initiation, needed to use "READ?" command
        self.set_trigger_source(TRIGGER_TYPES[self.trigger_type])
        self.set_trigger_count(1)  # Only scan through a list once
        self.set_trigger_delay(0.5)

        # Speed
        self.nplc = INTEGRATION_SPEEDS[self.integration_speed]
        self.set_nplc(function, self.nplc)

        # Sample count:
        # Note, sample count is the number of measurements that will be returned,
        # not the number of measurements per channel.
        if self.scanning:
            self.set_sample_count(len(self.channel_list))
        else:
            self.set_sample_count(1)

        # Scanning
        if self.scanning:
            self.set_scan_list(self.channel_string)  # start scan in the background
            self.set_scan_trigger_source("IMM")  # Start scan immediately when enabled and triggered
            self.set_scan_list_selection("INT")  # Enable Scan

    def measure(self) -> None:
        """Trigger the acquisition of new data."""
        self.initiate()

    def read_result(self) -> None:
        """Wait until the buffer holds a reading of every channel."""
        # normally 16 bytes reserved for each entry in buffer: 8 bytes per measure value, 8 bytes per timestamp
        while True:
            if self.is_run_stopped():
                break

            _bytes_available, bytes_in_use = self.get_buffer_usage()

            if bytes_in_use >= len(self.channel_list) * 16:
                break

            time.sleep(0.1)

    def call(self) -> list:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        readings_list = np.array(self.fetch_readings())

        if self.scanning:
            # Currently averaging is not implemented for scanning
            return list(readings_list)

        return [np.mean(readings_list)]

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST)."""
        self.port.write("*RST")

    @command
    def clear_error_queue(self) -> None:
        """Clear the error queue."""
        self.port.write("STAT:QUE:CLE")

    @command
    def clear_buffer(self) -> None:
        """Clear the reading buffer."""
        self.port.write("trac:cle")

    @command
    def clear_status(self) -> None:
        """Clear the status registers (*CLS)."""
        self.port.write("*CLS")

    @command
    def set_beep(self, beep: bool) -> None:
        """Switch the beeper on or off."""
        self.port.write("SYST:BEEP:STAT ON" if beep else "SYST:BEEP:STAT OFF")

    @command
    def set_function(self, function: Function, channel_list: ChannelList) -> None:
        """Select the measurement function of the channels."""
        self.port.write(f"sense:function '{function}', (@{channel_list})")

    @command(kind="run")
    def configure_measurement(self, function: Function, channel_list: ChannelList) -> None:
        """Configure the channels for a measurement function with its default settings (CONF)."""
        self.port.write(f"CONF:{function} (@{channel_list})")

    @command
    def set_auto_range(self, sense_function: SenseFunction, auto_range: bool, channel_list: ChannelList) -> None:
        """Switch the auto range of a measurement function on or off."""
        self.port.write(f"{sense_function}:range:auto {'on' if auto_range else 'off'}, (@{channel_list})")

    @command
    def set_range(self, sense_function: SenseFunction, measurement_range: float, channel_list: ChannelList) -> None:
        """Set the range of a measurement function, in its unit."""
        self.port.write(f"{sense_function}:range {measurement_range}, (@{channel_list})")

    @command
    def set_digits(self, sense_function: SenseFunction, digits: int, channel_list: ChannelList) -> None:
        """Set the number of digits of the readings of a measurement function."""
        self.port.write(f"{sense_function}:dig {digits}, (@{channel_list})")

    @command
    def set_continuous_initiation(self, continuous_initiation: bool) -> None:
        """Switch the continuous initiation of the trigger model on or off; off is needed for READ? and FETCh?."""
        self.port.write("INIT:CONT ON" if continuous_initiation else "INIT:CONT OFF")

    @command
    def set_trigger_source(self, trigger_source: TriggerSource) -> None:
        """Set the trigger source: IMMediate, TIMer, MANual, BUS or EXTernal."""
        self.port.write(f"TRIG:SOUR {trigger_source}")

    @command
    def set_trigger_count(self, trigger_count: int) -> None:
        """Set the number of triggers."""
        self.port.write(f"trigger:count {trigger_count}")

    @command
    def set_trigger_delay(self, trigger_delay: Seconds) -> None:
        """Set the trigger delay in s."""
        self.port.write(f"TRIG:DEL {trigger_delay}")

    @command
    def set_nplc(self, sense_function: SenseFunction, nplc: float) -> None:
        """Set the integration time of a measurement function in power line cycles."""
        self.port.write(f":SENS:{sense_function}:NPLC {nplc}")

    @command
    def set_sample_count(self, sample_count: int) -> None:
        """Set the number of readings per trigger: one per channel when scanning."""
        self.port.write(f"sample:count {sample_count}")

    @command
    def set_scan_list(self, scan_list: str) -> None:
        """Set the channel list of the scan, e.g. '101:120'."""
        self.port.write("route:scan (@" + scan_list + ")")

    @command
    def set_scan_trigger_source(self, scan_trigger_source: str) -> None:
        """Set what starts the scan, e.g. 'IMM' to start it immediately when it is enabled and triggered."""
        self.port.write(f"ROUT:SCAN:TSO {scan_trigger_source}")

    @command
    def set_scan_list_selection(self, scan_list_selection: str) -> None:
        """Select the scan list, e.g. 'INT' to enable the scan of the internal scanner cards."""
        self.port.write(f"ROUT:SCAN:LSEL {scan_list_selection}")

    @command
    def initiate(self) -> None:
        """Start the measurement (INIT)."""
        self.port.write("INIT")

    @command(returns=("bytes_available", "bytes_in_use"), reads="state")
    def get_buffer_usage(self) -> tuple[int, int]:
        """Return the bytes available and the bytes in use of the reading buffer."""
        answer = self.port.query("TRAC:FREE?").split(",")
        return int(answer[0]), int(answer[1])

    @command(returns=("readings",), reads="last")
    def fetch_readings(self) -> list[float]:
        """Return the readings of the last measurement, in the unit of the measurement function."""
        answer = self.port.query("form:elem READ\n;FETCh?")
        return [float(x) for x in answer.strip("\n").split(",")]
