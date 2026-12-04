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
# * Module: Switch
# * Instrument: PREVAC TMC13 (shutter control)

from __future__ import annotations

from pathlib import Path
from typing import Any

from pysweepme import load_source
from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

prevac_protocol_path = str(Path(__file__).resolve().parent / "libraries" / "prevac_protocol.py")
PrevacCommunication = load_source("prevac_protocol", prevac_protocol_path)

CHANNELS = ["1", "2", "3", "4", "5", "6"]
SWEEP_MODES = ["None", "State"]
STATES = ["As is", "Open", "Closed"]
SHUTTER_STATES = {
    0: "Closed",
    1: "Open",
}
SET_MASTER = "\x01"
RELEASE_MASTER = "\x00"


def channel_character(channel: int) -> str:
    """Return a channel number as the single character the protocol expects, e.g. 1 -> chr(1)."""
    return int(channel).to_bytes(1, byteorder="big").decode("latin1")


def handle_set_state_input(target_state: str | float | bool) -> int:
    """Return a shutter state given as 'open'/'closed', 0/1 or bool as 1 (open) or 0 (closed)."""
    if isinstance(target_state, str):
        if target_state.lower() == "open":
            return 1
        if target_state.lower() == "closed":
            return 0
        msg = f"Invalid state input {target_state}. Use 'open' or 'closed'."
        raise ValueError(msg)

    if isinstance(target_state, (bool, float)):
        return int(target_state)

    if isinstance(target_state, int):
        if target_state not in [0, 1]:
            msg = f"Invalid state input {target_state}. Use 0 or 1."
            raise ValueError(msg)
        return target_state

    msg = f"Invalid state input {target_state}. Use 'open', 'closed', 0 or 1."
    raise ValueError(msg)


class Device(EmptyDevice):
    """Driver to use the PREVAC TMC13 thickness monitor controller as shutter control unit."""

    def __init__(self) -> None:
        """Define the port, the communication addresses and the default variables."""
        super().__init__()

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 1,
            "baudrate": 57600,  # default
            "bytesize": 8,
            "stopbits": 1,
            "raw_read": True,
            "raw_write": True,
        }

        self.shortname = "TMC13 Shutter"
        self.variables = ["State", "Open"]
        self.units = ["", ""]
        self.plottype = [False, True]
        self.savetype = [True, True]

        self.port_string: str = ""
        self.channel_number: str = "1"
        self.channel: str = channel_character(1)
        self.sweepmode: str = "None"

        self.shutter_number: int = 1  # not used yet: the shutter is addressed with the channel
        self.shutter_state: int = 0
        self.start_state: str = "As is"
        self.end_state: str = "As is"
        self.shutter_state_dict = SHUTTER_STATES

        # Prevac V2.x Communication Protocol
        self.host_address = chr(0xFF)
        self.unique_id: str = "\x53\x77\x65\x65\x70\x4d\x65"  # "SweepMe"
        self.unique_identifier: str = ""

        self.prevac_interface: PrevacCommunication.PrevacCommunicationInterface = None

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Channel": CHANNELS,
            "SweepMode": SWEEP_MODES,
            "Shutter number": ["1", "2"],
            "State at start": STATES,
            "State at end": STATES,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store channel, sweep mode, shutter number and the states at start and end."""
        self.port_string = str(parameters.get("Port", ""))
        self.channel_number = str(parameters.get("Channel", "1"))
        self.sweepmode = str(parameters.get("SweepMode", "None"))
        try:
            self.shutter_number = int(parameters.get("Shutter number", "1"))
        except (TypeError, ValueError):
            self.shutter_number = 1
        self.start_state = str(parameters.get("State at start", "As is"))
        self.end_state = str(parameters.get("State at end", "As is"))

    def connect(self) -> None:
        """Register as host and take over the remote control of the controller."""
        if self.channel_number not in CHANNELS:
            msg = f"Channel '{self.channel_number}' is not supported. Use one of {CHANNELS}."
            raise ValueError(msg)
        # Channel number must be of \x01 format
        self.channel = channel_character(int(self.channel_number))

        self.prevac_interface = PrevacCommunication.PrevacCommunicationInterface(
            self.port,
            self.host_address,
            self.channel,
        )

        self.register_host()
        self.unique_identifier = "PREVAC_TMC13 - " + self.port_string
        if self.unique_identifier not in self.device_communication:
            self.assign_master()
            self.device_communication[self.unique_identifier] = None

        self.get_master_status()

    def disconnect(self) -> None:
        """End the remote control mode on the controller."""
        if self.unique_identifier in self.device_communication:
            self.release_master()
            del self.device_communication[self.unique_identifier]

    def configure(self) -> None:
        """Set the state at start if selected."""
        if self.start_state != "As is":
            self.set_shutter_state(bool(handle_set_state_input(self.start_state)))

    def unconfigure(self) -> None:
        """Set the state at end if selected."""
        if self.end_state != "As is":
            self.set_shutter_state(bool(handle_set_state_input(self.end_state)))

    def apply(self) -> None:
        """Set the shutter state: 'Open', 'Closed', 1 or 0."""
        if self.sweepmode == "State":
            self.set_shutter_state(bool(handle_set_state_input(self.value)))

    def measure(self) -> None:
        """Read the state of the shutter."""
        self.shutter_state = int(self.get_shutter_state())

    def call(self) -> list[Any]:
        """Return the state as text and whether the shutter is open."""
        return [SHUTTER_STATES[self.shutter_state], bool(self.shutter_state)]

    # --- Shutter ---

    @command(returns=("shutter_open",), reads="state")
    def get_shutter_state(self) -> bool:
        """Return whether the shutter is open."""
        self.prevac_interface.send_data_frame(0x0207, f"{self.channel}0")
        answer = self.prevac_interface.receive_data_frame()
        return bool(ord(answer))

    @command
    def set_shutter_state(self, shutter_open: bool) -> None:
        """Open or close the shutter.

        TMC13 manual page 155, order number 0x0207: byte 1 is the index 0 to 6 (probably the output channel of the
        TMC), byte 2 the state, 0 closed and 1 open. The shutter channel might differ from the thickness channel of the
        Logger driver, so another GUI input for the shutter channel might be needed.
        """
        # data is needed in str format
        data = f"{self.channel}{chr(int(shutter_open))}"
        self.prevac_interface.send_data_frame(0x8207, data)  # +8 in MSB for write command
        self.prevac_interface.check_response_for_errors()

    # --- Remote control ---

    @command(returns=("host",), reads="state")
    def get_host(self) -> str:
        """Return the host address of the controller."""
        self.prevac_interface.send_data_frame(0x7FF0)
        return self.prevac_interface.receive_data_frame().decode("latin1")

    @command
    def register_host(self, host_id: str = "") -> None:
        """Register a host unique ID on the TMC, by default 'SweepMe'; its host address is used afterwards.

        A list of registered hosts can be seen in the TMC GUI under "Remote Control".
        """
        self.prevac_interface.send_data_frame(0x7FF0, host_id or self.unique_id)
        answer = self.prevac_interface.check_response_for_errors()

        self.host_address = answer.decode("latin1")
        self.prevac_interface.host_address = self.host_address

    @command(kind="run")
    def assign_master(self) -> None:
        """Take over the remote control as master; the host must be registered with register_host before."""
        self.prevac_interface.send_data_frame(0xFFF1, SET_MASTER)
        if self.prevac_interface.receive_data_frame() != b"\x00":
            msg = "Could not assign master to device"
            raise ConnectionError(msg)

    @command(returns=("master_status",), reads="state")
    def get_master_status(self) -> str:
        """Return the master status bits and report what they mean."""
        self.prevac_interface.send_data_frame(0x7FF1)
        answer = self.prevac_interface.receive_data_frame()

        status = bin(answer[0])[2:]
        # The status might be 11101, but it is still working. Hence, debug instead of raise is called.
        if status[-1] == "0":
            debug("Not working as Master.")
        if status[-3] == "0":
            debug("Device Remote Control not enabled in TMC GUI.")
        if status[-4] == "0":
            debug("Host not registered.")
        if status[-5] == "1":
            debug("Other MASTER host device in system.")

        return status

    @command(kind="run")
    def release_master(self) -> None:
        """End the remote control."""
        self.prevac_interface.send_data_frame(0xFFF1, RELEASE_MASTER)
        if self.prevac_interface.receive_data_frame() != b"\x00":
            msg = "Could not release master from device"
            raise ConnectionError(msg)
