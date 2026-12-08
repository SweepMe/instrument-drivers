# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2023-2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: Switch
# * Instrument: mb-Technologies HVM

from __future__ import annotations

import string
import time
from collections.abc import Iterator, Sequence
from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

# Note: There is a difference between GPIB communication and the other interfaces. Typically, all commands trigger a
# return message, independent whether the commands set or read a property. However, in case of GPIB commands that just
# set a property do not trigger a return message.

CHUNK_SIZE = 50
COVER_OPEN = 0
COVER_CLOSED = 1
COVER_LOCKED = 2
COVER_LOCK_TIMEOUT_S = 10
COVER_POLL_S = 0.5
NO_ERROR = "0,No error"


def split_list(list_: Sequence[str], chunk_size: int = CHUNK_SIZE) -> Iterator[Sequence[str]]:
    """Return chunks of a list to be processed."""
    for i in range(0, len(list_), chunk_size):
        yield list_[i : i + chunk_size]


class Device(EmptyDevice):
    """Driver for the mb-Technologies HVM high voltage relay matrices."""

    def __init__(self) -> None:
        """Define the port and the variables."""
        super().__init__()

        self.shortname = "HVM"

        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP", "COM"]
        self.port_properties = {
            "timeout": 3,
            "EOL": "\n",
            "TCPIP_EOLwrite": "\n",
            "TCPIP_EOLread": "\n",
        }

        self.variables = ["Channels"]
        self.units = ["#"]
        self.plottype = [True]  # as before, when SweepMe! filled in the missing list
        self.savetype = [True]

        self.port_string: str = ""
        self.device: str = ""
        self.sweepmode: str = "Channels"
        self.use_discharge: bool = True
        self.discharge_time: Any = "1.0"
        self.use_resistance_box: bool = False
        self.available_channels: list[str] = []
        self.available_channels_5digit: list[str] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": ["Channels"],
            "Discharge": True,
            "Discharge time in s": "1.0",
            "Use resistance box": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the port, discharge settings and whether the resistance box is used."""
        self.port_string = str(parameters.get("Port", ""))
        self.device = str(parameters.get("Device", ""))
        self.sweepmode = str(parameters.get("SweepMode", "Channels"))
        self.use_discharge = bool(parameters.get("Discharge", True))
        self.discharge_time = parameters.get("Discharge time in s", "1.0")
        self.use_resistance_box = bool(parameters.get("Use resistance box", False))

    def connect(self) -> None:
        """Read the identification and the available channels."""
        # Identifier must be called in 'connect' because for unknown reason the identifier can not be called again once
        # other commands like *RST or OPEN ALL are used. Thus, other instances of the driver could not call the
        # identification anymore. However, it works if they do it one after another in the 'connect' phase.
        identifier = self.get_identification()

        # Retrieving the number of inputs and outputs from the identification string by using the second entry
        # "HVMiioo" where i is the input number and oo is the output number
        n_inputs = int(identifier.split(",")[1][3:5])
        n_outputs = int(identifier.split(",")[1][5:7])

        # available channels as defined by mb-Technologies using a letter from A-L followed by a number from 1 to 12
        self.available_channels = [
            f"{letter}{i}" for letter in list(string.ascii_uppercase[:n_inputs]) for i in range(1, n_outputs + 1)
        ]
        # available channels in the format as used by Keysight supported for compatibility reasons
        self.available_channels_5digit = [
            f"1{j:02d}{i:02d}" for j in range(1, n_inputs + 1) for i in range(1, n_outputs + 1)
        ]

    def initialize(self) -> None:
        """Check the discharge time, reset the matrix and lock the cover."""
        try:
            self.discharge_time = float(self.discharge_time)
        except ValueError:
            msg = f"Discharge time in s '{self.discharge_time}' must be a number."
            raise ValueError(msg) from None

        self.reset()
        self._operation_complete()

        cover_state = self.get_cover_state()

        if cover_state == COVER_OPEN:
            msg = "Cover is open. Please close the cover"
            raise RuntimeError(msg)

        if cover_state == COVER_CLOSED:
            self.lock_cover()

            start_time = time.time()
            while self.get_cover_state() != COVER_LOCKED:
                if time.time() - start_time > COVER_LOCK_TIMEOUT_S:
                    msg = "Unable to lock the cover before timeout. Please check the cover."
                    raise TimeoutError(msg)
                time.sleep(COVER_POLL_S)

    def deinitialize(self) -> None:
        """Unlock the cover."""
        if self.get_cover_state() == COVER_LOCKED:
            self.unlock_cover()

    def configure(self) -> None:
        """Allow multiple connections per input and enable the resistance box if selected."""
        self.set_connection_rule_free(free_rule=True)  # multiple connections are possible

        if self.use_resistance_box:
            self.enable_resistance_box(True)
            self._operation_complete()

    def unconfigure(self) -> None:
        """Discharge if selected, short the resistance box and open all channels."""
        if self.use_discharge:
            self.set_discharge_mode(True)
            self._operation_complete()

            time.sleep(float(self.discharge_time))

            self.set_discharge_mode(False)
            self._operation_complete()

        if self.use_resistance_box:
            self.enable_resistance_box(False)
            self._operation_complete()

        self.open_all_channels()
        self._operation_complete()

    def apply(self) -> None:
        """Open all channels and close the channels of the sweep value; '0' keeps all channels open."""
        self.value = str(self.value)

        self.open_all_channels()

        # "0" is not part of the communication protocol but can be used to keep all channels open
        if self.value.strip(" ") != "0":
            self.close_channel(self.value)

            # we do not wait in 'reach' phase to make sure all channels are closed before any other device can apply
            # a voltage for example
            self._operation_complete()

    def call(self) -> list[str]:
        """Return the channels."""
        return [self.value]

    def check_connections(self, connections: str | Sequence[str]) -> list[str]:
        """Return the channels of a string or a list, or raise if they are not all available in the same format."""
        if isinstance(connections, str):
            connections = connections.replace(" ", "").replace(";", ",").replace(":", ",").split(",")
        connections = list(connections)

        if all(x in self.available_channels_5digit for x in connections):  # 5 digits
            return connections
        if all(x in self.available_channels for x in connections):  # 2 digits - alphanumeric
            return connections
        msg = "Channel configuration has wrong format"
        raise ValueError(msg)

    # --- Internal helpers ---

    def _write(self, cmd: str) -> None:
        """Send a command and read its return message, which is not sent on GPIB."""
        self.port.write(cmd)
        if not self.port_string.startswith("GPIB"):
            self.port.read()

    def _query(self, cmd: str) -> str:
        """Send a query and return the answer."""
        self.port.write(cmd)
        return self.port.read()

    def _operation_complete(self) -> bool:
        """Wait until all pending operations are complete."""
        return self._query("*OPC?") == "1"

    def _channel_states(self, query: str, channels: str | Sequence[str]) -> list[int]:
        """Return the states 1 or 0 of channels, queried in chunks as e.g. the GPIB buffer is too small for all."""
        states = []
        for chunk in split_list(self.check_connections(channels)):
            states += [int(x) for x in self._query(f"{query} {','.join(chunk)}").split(" ")]
        return states

    def _set_digital_output(self, pin: int) -> None:
        """Set the given IO line as output."""
        self._write(f"DIG:OUT {int(pin)}")

    def _set_digital_output_value(self, pin: int, value: int) -> None:
        """Set an output pin of the IO line to high (1) or low (0)."""
        self._write(f"DIG {int(pin)},{int(value)}")

    # --- Commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification: manufacturer, model number, serial number, hardware and software version."""
        return self._query("*IDN?")

    @command(returns=("operation_complete",), reads="state")
    def get_operation_complete(self) -> bool:
        """Wait until all pending operations are complete, then return True; otherwise it times out."""
        return self._operation_complete()

    @command(kind="run")
    def reset(self) -> None:
        """Reset the instrument and open all relays."""
        self._write("*RST")

    @command(kind="run")
    def start_self_test(self) -> None:
        """Start the relay matrix self-test; it does not wait for the end. Use run_self_test for a full test.

        Depending on the matrix size the test may take up to 1 minute. Disconnect all measurement cables before
        starting the self-test! The test may fail if cables are connected.
        """
        self._write("*TST")

    @command(returns=("self_test_result",), reads="state")
    def get_self_test_result(self) -> str:
        """Return the result of the self-test: '0' passed, or the number of failing relays and their list."""
        return self._query("*TST?")

    @command(returns=("self_test_result",), reads="state")
    def run_self_test(self) -> str:
        """Start the self-test, wait until it is finished and return its result."""
        self._write("*TST")
        self._operation_complete()
        return self._query("*TST?")

    @command(kind="run")
    def set_remote(self) -> None:
        """Set the device to remote mode, which disables the keyboard."""
        self._write("*REM")

    @command(kind="run")
    def set_local(self) -> None:
        """Set the device to local mode, which enables the keyboard."""
        self._write("*LOC")

    @command(kind="run")
    def open_all_channels(self) -> None:
        """Open all relays."""
        self._write("OPEN ALL")

    @command
    def close_channel(self, channels_to_close: str | list[str]) -> None:
        """Close the given channels, a string like 'A1, B2' or '10101, 10202' or a list of strings."""
        self._write(f"CLOS {','.join(self.check_connections(channels_to_close))}")

    @command
    def open_channel(self, channels_to_open: str | list[str]) -> None:
        """Open the given channels, a string like 'A1, B2' or '10101, 10202' or a list of strings."""
        self._write(f"OPEN {','.join(self.check_connections(channels_to_open))}")

    @command(returns=("closed",), reads="state")
    def is_channel_closed(self, channels: str | list[str]) -> list[int]:
        """Return for each of the given channels 1 if it is closed, 0 if it is open."""
        return self._channel_states(":CLOS?", channels)

    @command(returns=("open",), reads="state")
    def is_channel_open(self, channels: str | list[str]) -> list[int]:
        """Return for each of the given channels 1 if it is open, 0 if it is closed."""
        return self._channel_states(":OPEN?", channels)

    @command(returns=("closed_channels",), reads="state")
    def get_closed_channels(self) -> list[str]:
        """Return all closed channels."""
        states = self._channel_states(":CLOS?", self.available_channels)
        return [channel for channel, state in zip(self.available_channels, states, strict=False) if state]

    @command(returns=("open_channels",), reads="state")
    def get_open_channels(self) -> list[str]:
        """Return all open channels."""
        states = self._channel_states(":OPEN?", self.available_channels)
        return [channel for channel, state in zip(self.available_channels, states, strict=False) if state]

    @command
    def set_connection_rule_free(self, free_rule: bool = True) -> None:
        """Set the connection rule: True free, an input can connect to several outputs; False single output only."""
        self._write("CONN:RULE ALL,FREE" if free_rule else "CONN:RULE ALL,SROU")

    @command(returns=("relay_cycle_counts",), reads="state")
    def get_relay_cycle_counts(self, channels: str | list[str]) -> list[str]:
        """Return the number of relay switch cycles of the given channels."""
        return self._query(f"SYST:STA:REL? {','.join(self.check_connections(channels))}").split(" ")

    @command
    def set_discharge_mode(self, discharge_mode: bool) -> None:
        """Switch the discharge mode on (True or 1) or off (False or 0)."""
        self._write(f"ROUT:DIS {int(discharge_mode)}")

    @command(returns=("discharge_mode",), reads="setpoint")
    def get_discharge_mode(self) -> int:
        """Return the discharge mode, 1 on or 0 off."""
        return int(self._query("ROUT:DIS?"))

    @command
    def enable_resistance_box(self, resistance_box_on: bool = True) -> None:
        """Set the resistor of an add-on resistance box at output pin 1: True 300 kOhm, False shorted (0 Ohm)."""
        self._set_digital_output(1)
        self._set_digital_output_value(1, int(resistance_box_on))

    @command
    def set_digital_output_value(self, pin: int, digital_output_value: int) -> None:
        """Set an output pin of the IO line to high (1 or True) or low (0 or False)."""
        self._set_digital_output_value(pin, int(digital_output_value))

    @command
    def set_digital_output(self, output_pin: int) -> None:
        """Set the given IO line as output."""
        self._set_digital_output(output_pin)

    @command(returns=("serial_number",), reads="state")
    def get_serial_number(self, board: int) -> list[str]:
        """Return serial number and date of a board: 1-12 relay board, 101 logic, 102 power, 103 display, 104 back."""
        return self._query(f"SYSTEM:BOARD:SERIAL? {board}").split(",")

    @command(returns=("cover_state",), reads="state")
    def get_cover_state(self) -> int:
        """Return the cover state: 0 open, 1 closed, 2 locked."""
        return int(self._query("COVER?"))

    @command(kind="run")
    def lock_cover(self) -> None:
        """Lock the cover."""
        self.port.write("COV:LOCK")

    @command(kind="run")
    def unlock_cover(self) -> None:
        """Unlock the cover."""
        self.port.write("COV:UNLOCK")

    @command(returns=("error",), reads="state")
    def get_error(self) -> str:
        """Return the first error of the error list and remove it; the list is cleared at power-on and by *RST."""
        return self._query(":SYST:ERR?")

    @command(returns=("errors",), reads="state")
    def get_all_errors(self) -> list[str]:
        """Return all errors of the error list and clear it."""
        errors = []
        while (error_message := self._query(":SYST:ERR?")) != NO_ERROR:
            errors.append(error_message)
        return errors
