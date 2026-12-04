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
#
# Contribution: We like to thank Heliatek GmbH/Dustin Fischer for providing the initial version of this driver.
#
# SweepMe! driver
# * Module: SMU
# * Instrument: Power supply EA-PS 20xx

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme import debug
from pysweepme.commands import CommandError, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

try:
    # vendored in libraries/libs_common, which pysweepme puts on the path before loading the driver
    import ea_psu_controller
    from ea_psu_controller.psu_ea import ERR_STRINGS, ExceptionTimeout
except ImportError:
    ea_psu_controller = None

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Channel = Annotated[Literal[1, 2], Selector()]

SWEEP_MODES = ["Voltage in V", "Current in A"]
CHANNELS = ["1", "2"]
DEFAULT_COMPLIANCE = 1


class _PortStream:
    """The serial object the library reads from and writes to, routed through the port manager.

    The library only writes bytes, polls the bytes waiting, reads them and closes the port. Writing and reading via the
    port manager sends the same bytes, but lets the Port Terminal trace and the debug log see the traffic.
    """

    def __init__(self, port: Any) -> None:  # noqa: ANN401
        """Keep the port of the port manager."""
        self._port = port

    def write(self, data: bytes) -> None:
        """Send the bytes unchanged."""
        self._port.write_raw(bytes(data))

    def inWaiting(self) -> int:  # noqa: N802 - the pyserial name the library calls
        """Return the number of bytes waiting to be read."""
        return self._port.in_waiting()

    def read(self, size: int = 1) -> bytes:
        """Read size bytes."""
        return self._port.read_bytes(size)

    def close(self) -> None:
        """Do nothing: the port manager closes the port."""


def _attach_library_to_port() -> None:
    """Patch the PsuEA class so that it uses the port of the SweepMe! port manager.

    The library would search and open the COM port itself, and close it when the object is deleted.
    """

    def new_init(psu: Any, port: Any) -> None:  # noqa: ANN401
        psu._port = None  # noqa: SLF001
        psu._baud = None  # noqa: SLF001

        psu.psu = port  # the port of the SweepMe! port manager, wrapped by _PortStream
        # The private attributes of PsuEA, written with their mangled names
        psu._PsuEA__nom_voltage = 0.0  # noqa: SLF001
        psu._PsuEA__nom_current = 0.0  # noqa: SLF001
        psu._PsuEA__nom_power = 0.0  # noqa: SLF001
        psu._PsuEA__act_voltage = 0.0  # noqa: SLF001
        psu._PsuEA__max_current = 0.0  # noqa: SLF001
        psu._PsuEA__output1_connected = False  # noqa: SLF001
        psu._PsuEA__output2_connected = False  # noqa: SLF001

        psu.get_config()

    def new_del(psu: Any) -> None:  # noqa: ANN401
        """Keep the port open: the port manager closes it."""

    ea_psu_controller.PsuEA.__init__ = new_init
    ea_psu_controller.PsuEA.__del__ = new_del


class Device(EmptyDevice):
    """Driver for the Elektro-Automatik PS 2000 B power supplies: sets voltage or current and measures both."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "EA Power supply"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "baudrate": 115200,
        }

        # GUI values as entered; connect and configure convert them
        self.sweepmode: str = SWEEP_MODES[0]
        self.channel_text: Any = CHANNELS[0]
        self.protection_text: Any = DEFAULT_COMPLIANCE
        self.port_string: str = ""

        self.psu: Any = None
        self.channel: int = 1
        self.protection: float = float(DEFAULT_COMPLIANCE)
        self.v: float = float("nan")
        self.i: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": list(SWEEP_MODES),
            "Channel": list(CHANNELS),
            "RouteOut": ["Front"],
            "Compliance": DEFAULT_COMPLIANCE,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store sweep mode, channel and compliance; connect and configure convert them."""
        self.sweepmode = parameters.get("SweepMode", SWEEP_MODES[0])
        self.channel_text = parameters.get("Channel", CHANNELS[0])
        self.protection_text = parameters.get("Compliance", DEFAULT_COMPLIANCE)
        self.port_string = parameters.get("Port", "")

    def connect(self) -> None:
        """Hand the COM port to the ea_psu_controller library and switch the channel to remote control."""
        if ea_psu_controller is None:
            msg = (
                "The library ea_psu_controller cannot be imported. It is part of the driver folder "
                "(libraries/libs_common); reinstall the driver."
            )
            raise ImportError(msg)

        if str(self.channel_text) not in CHANNELS:
            msg = f"Channel '{self.channel_text}' is not supported. Choose one of {', '.join(CHANNELS)}."
            raise ValueError(msg)
        # the channel is needed already here to switch it to remote control
        self.channel = int(self.channel_text)

        _attach_library_to_port()
        try:
            self.psu = ea_psu_controller.PsuEA(_PortStream(self.port))
        except ExceptionTimeout as e:
            msg = "Unable to connect to EA PS2000 power supply"
            raise ConnectionError(msg) from e

        self.set_remote_control(self.channel, True)

    def initialize(self) -> None:
        """Read the name and the serial number of the instrument; they are not checked."""
        name, serial_number = self.get_identification(self.channel)
        debug(f"EA PS2000: {name}, serial number {serial_number}")

    def deinitialize(self) -> None:
        """Switch the channel back to local control."""
        if self.psu is not None:
            self.set_remote_control(self.channel, False)

    def configure(self) -> None:
        """Set the source to 0 and the protection: overcurrent when sourcing voltage, else overvoltage."""
        if self.sweepmode not in SWEEP_MODES:
            msg = f"Sweep mode '{self.sweepmode}' is not supported. Choose one of {', '.join(SWEEP_MODES)}."
            raise ValueError(msg)
        try:
            self.protection = float(self.protection_text)
        except ValueError as e:
            msg = f"Compliance '{self.protection_text}' is not a number."
            raise ValueError(msg) from e

        if self.sweepmode == "Voltage in V":
            self.set_voltage(self.channel, 0)
            self.set_overcurrent_protection(self.channel, self.protection)
        else:
            self.set_current(self.channel, 0)
            self.set_overvoltage_protection(self.channel, self.protection)

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output(self.channel, True)

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output(self.channel, False)

    def apply(self) -> None:
        """Set the sweep value as voltage or current."""
        if self.sweepmode == "Voltage in V":
            self.set_voltage(self.channel, float(self.value))
        else:
            self.set_current(self.channel, float(self.value))

    def measure(self) -> None:
        """Measure current and voltage."""
        self.i = self.get_current(self.channel)
        self.v = self.get_voltage(self.channel)

    def call(self) -> list[float]:
        """Return voltage and current."""
        return [self.v, self.i]

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    @staticmethod
    def _check_answer(answer: int, action: str) -> None:
        """Raise a CommandError if the instrument answered an error code."""
        if answer != 0:
            msg = f"EA PS2000: {action} failed: {ERR_STRINGS.get(answer, 'unknown error')}."
            raise CommandError(msg, code=answer)

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands, each one call of the ea_psu_controller library. The library numbers the outputs from 0.

    @command(returns=("device_name", "serial_number"), reads="state")
    def get_identification(self, channel: Channel) -> tuple[str, str]:
        """Return the device name and the serial number."""
        name, serial_number = self.psu.get_device_description(channel - 1)
        return name, serial_number

    @command
    def set_remote_control(self, channel: Channel, remote_control: bool) -> None:
        """Switch remote control of the output on or off."""
        if remote_control:
            self._check_answer(self.psu.remote_on(channel - 1), "Remote on")
        else:
            self._check_answer(self.psu.remote_off(channel - 1), "Remote off")

    @command
    def set_output(self, channel: Channel, output: bool) -> None:
        """Switch the output on or off."""
        if output:
            self._check_answer(self.psu.output_on(channel - 1), "Output on")
        else:
            self._check_answer(self.psu.output_off(channel - 1), "Output off")

    @command
    def set_voltage(self, channel: Channel, voltage: Volts) -> None:
        """Set the voltage; the library limits it to the nominal voltage and to nominal power over set current."""
        self.psu.set_voltage(voltage, channel - 1)

    @command
    def set_current(self, channel: Channel, current: Amperes) -> None:
        """Set the current; the library limits it to the nominal current and to nominal power over set voltage."""
        self.psu.set_current(current, channel - 1)

    @command
    def set_overvoltage_protection(self, channel: Channel, overvoltage_protection: Volts) -> None:
        """Set the overvoltage protection threshold."""
        self.psu.set_ovp(overvoltage_protection, channel - 1)

    @command
    def set_overcurrent_protection(self, channel: Channel, overcurrent_protection: Amperes) -> None:
        """Set the overcurrent protection threshold."""
        self.psu.set_ocp(overcurrent_protection, channel - 1)

    @command(returns=("voltage",), reads="measurement")
    def get_voltage(self, channel: Channel) -> Volts:
        """Return the measured output voltage."""
        return float(self.psu.get_voltage(channel - 1))

    @command(returns=("current",), reads="measurement")
    def get_current(self, channel: Channel) -> Amperes:
        """Return the measured output current."""
        return float(self.psu.get_current(channel - 1))
