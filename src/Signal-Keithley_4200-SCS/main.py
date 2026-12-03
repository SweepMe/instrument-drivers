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
# * Module: Signal
# * Instrument: Keithley 4200-SCS

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Annotated, Any, Literal

import ProxyClass  # libraries/libs_common, the client of the LPTlib server on the 4200-SCS
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# sys.modules is shared by all drivers: reload so that this driver uses its own copy of the client
importlib.reload(ProxyClass)
Proxy = ProxyClass.Proxy

PulseChannel = Annotated[int, Selector(), Range(1, 2)]
Seconds = Annotated[float, Unit("s")]
Volts = Annotated[float, Unit("V")]
Ohms = Annotated[float, Unit("Ohm")]
PulseMode = Literal["Burst", "Continuous", "Trigger burst"]

# Pulse mode -> LPTlib pulse_trig mode
PULSE_MODES: dict[PulseMode, int] = {"Burst": 0, "Continuous": 1, "Trigger burst": 2}

CHANNELS = ["PMU1 - CH1", "PMU1 - CH2"]
IMPEDANCES = ["50", "1e6"]

LPTLIB_DLL = Path(r"C:\s4200\sys\bin\lptlib.dll")
LPTLIB_SERVER_PORT = 8888
HIGH_IMPEDANCE = 1e6


class Device(EmptyDevice):
    """Driver for the pulse measure units (PMU) of the Keithley 4200-SCS as pulse generator, through LPTlib."""

    def __init__(self) -> None:
        """Define the returned variables; the driver returns none."""
        super().__init__()

        self.shortname = "4200-SCS"

        self.variables = []
        self.units = []
        self.plottype = []
        self.savetype = []

        # Communication: the LPTlib server on the 4200-SCS, not the port manager (KXCI is not supported yet)
        self.port_manager = False
        self.port_string: str = ""
        self.identifier: str = "Keithley_4200-SCS_"
        self.command_set: str = "LPTlib"
        self.lpt: Any = None
        self.param: Any = None

        # GUI parameters, as given
        self.gui_parameters: dict[str, Any] = {}
        self.channel: str = CHANNELS[0]
        self.card_name: str = "PMU1"
        self.pulse_channel: int = 1
        self.card_id: int = 0

        # Values that configure() converts from the GUI parameters
        self.periodfrequencyvalue: float = 2e-6
        self.amplitudehilevelvalue: float = 1.0
        self.offsetlolevelvalue: float = 0.0
        self.delayphasevalue: float = 0.0
        self.dutycyclepulsewidthvalue: float = 1e-6
        self.rise_time: float = 100e-9
        self.fall_time: float = 100e-9
        self.impedance: float = 50.0

    @staticmethod
    def find_ports() -> list[str]:
        """Offer the LPTlib server on this computer if the LPTlib DLL exists, otherwise a template for its address."""
        # The DLL also exists on a PC with Clarius installed
        return ["LPTlib via localhost"] if LPTLIB_DLL.exists() else ["LPTlib via xxx.xxx.xxx.xxx"]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["None"],
            "Channel": CHANNELS,
            "Waveform": ["Pulse"],
            "PeriodFrequency": ["Period in s"],
            "PeriodFrequencyValue": 2e-6,
            "AmplitudeHiLevel": ["High level in V"],
            "AmplitudeHiLevelValue": 1.0,
            "OffsetLoLevel": ["Low level in V"],
            "OffsetLoLevelValue": 0.0,
            "DelayPhase": ["Delay in s"],
            "DelayPhaseValue": 0.0,
            "DutyCyclePulseWidth": ["Pulse width in s"],
            "DutyCyclePulseWidthValue": 1e-6,
            "RiseTime": 100e-9,
            "FallTime": 100e-9,
            "Impedance": IMPEDANCES,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI; they are converted and checked in configure()."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.identifier = "Keithley_4200-SCS_" + self.port_string

        self.channel = parameters.get("Channel", CHANNELS[0])
        self.shortname = f"4200-SCS {self.channel}"

    def connect(self) -> None:
        """Connect to the LPTlib server and look up the PMU card of the selected channel."""
        if self.channel not in CHANNELS:
            msg = f"Channel '{self.channel}' is not supported. Choose one of {', '.join(CHANNELS)}."
            raise ValueError(msg)
        self.card_name = self.channel.split("-")[0].strip()
        self.pulse_channel = int(self.channel.split("-")[1][-1])

        self.command_set = "LPTlib"
        self.connect_to_lptlib_server()
        self.card_id = self.lpt.getinstid(self.card_name)

    def initialize(self) -> None:
        """Stop running pulses, reset all instruments and set up standard pulses, once per port."""
        if self.identifier not in self.device_communication:
            self.lpt.dev_abort()
            self.lpt.tstsel(1)
            self.lpt.devint()  # resets all active instruments of the system to their default states

            self.lpt.pg2_init(self.card_id, mode_id=0)  # standard pulse
            self.lpt.pulse_init(self.card_id)  # standard pulse settings to default
            self.lpt.pulse_trig_source(self.card_id, source=0)  # software trigger

            self.device_communication[self.identifier] = {}

    def deinitialize(self) -> None:
        """Reset all instruments and deselect the test station."""
        if self.identifier in self.device_communication:
            if self.lpt is not None:
                self.lpt.devint()
                self.lpt.tstdsl()
            del self.device_communication[self.identifier]

    def configure(self) -> None:
        """Convert the GUI values, then set up the pulse and start the continuous pulse output."""
        parameters = self.gui_parameters
        self.periodfrequencyvalue = float(parameters.get("PeriodFrequencyValue", 2e-6))
        self.amplitudehilevelvalue = float(parameters.get("AmplitudeHiLevelValue", 1.0))
        self.offsetlolevelvalue = float(parameters.get("OffsetLoLevelValue", 0.0))
        self.delayphasevalue = float(parameters.get("DelayPhaseValue", 0.0))
        self.dutycyclepulsewidthvalue = float(parameters.get("DutyCyclePulseWidthValue", 1e-6))
        self.rise_time = float(parameters.get("RiseTime", 100e-9))
        self.fall_time = float(parameters.get("FallTime", 100e-9))
        self.impedance = float(parameters.get("Impedance", IMPEDANCES[0]))

        self.select_pulse_pathway(self.pulse_channel)
        self.set_pulse_load(self.pulse_channel, self.impedance)

        # The 5 V range reaches 10 V into a high impedance load, else 5 V
        voltage_range_threshold = 10.0 if self.impedance >= HIGH_IMPEDANCE else 5.0
        if max(abs(self.amplitudehilevelvalue), abs(self.offsetlolevelvalue)) > voltage_range_threshold:
            voltage_range = 20.0
        else:
            voltage_range = 5.0
        self.set_pulse_range(self.pulse_channel, voltage_range)

        self.set_pulse_delay(self.pulse_channel, self.delayphasevalue)
        self.set_pulse_period(self.pulse_channel, self.periodfrequencyvalue)
        self.set_pulse_width(self.pulse_channel, self.dutycyclepulsewidthvalue)
        self.set_pulse_rise_time(self.pulse_channel, self.rise_time)
        self.set_pulse_fall_time(self.pulse_channel, self.fall_time)
        self.set_pulse_high_level(self.pulse_channel, self.amplitudehilevelvalue)
        self.set_pulse_low_level(self.pulse_channel, self.offsetlolevelvalue)

        # Sets the mode and starts the pulses; a burst mode would have to be sent once by one channel only
        self.set_pulse_mode("Continuous")

    def unconfigure(self) -> None:
        """Nothing to undo; the output is switched off in poweroff()."""

    def poweron(self) -> None:
        """Switch the pulse output on."""
        self.set_pulse_output(self.pulse_channel, output=True)

    def poweroff(self) -> None:
        """Switch the pulse output off."""
        self.set_pulse_output(self.pulse_channel, output=False)

    def apply(self) -> None:
        """No sweep mode is offered; the sweep value is only checked to be a number."""
        self.value = float(self.value)

    def call(self) -> list[Any]:
        """Return no values."""
        return []

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def connect_to_lptlib_server(self) -> None:
        """Connect to the LPTlib server running on the 4200-SCS."""
        if "localhost" in self.port_string.lower():
            # SweepMe! runs on the 4200-SCS itself
            tcp_ip = "localhost"
            tcp_port = LPTLIB_SERVER_PORT
        else:
            tcp_ip_port = self.port_string[11:].strip()  # removing "LPTlib via "
            tcp_ip_port_split = tcp_ip_port.split(":")  # in case a port is given
            tcp_ip = tcp_ip_port_split[0]
            tcp_port = int(tcp_ip_port_split[1]) if len(tcp_ip_port_split) == 2 else LPTLIB_SERVER_PORT  # noqa: PLR2004

        self.lpt = Proxy(tcp_ip, tcp_port, "lpt")
        self.param = Proxy(tcp_ip, tcp_port, "param")

        try:
            self.lpt.initialize()
        except ConnectionRefusedError as e:
            msg = (
                f"Cannot connect to the LPTlib server at {tcp_ip}:{tcp_port}. Check the network settings and that the "
                "LPTlib server application runs on the 4200-SCS."
            )
            raise ConnectionRefusedError(msg) from e
        except Exception as e:
            msg = f"The LPTlib server at {tcp_ip}:{tcp_port} failed to initialize: {e}"
            raise ConnectionError(msg) from e

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands (LPTlib functions of the PMU card)

    @command
    def select_pulse_pathway(self, channel: PulseChannel) -> None:
        """Connect the channel to the pulse path of an RPM remote amplifier/switch, if one is installed."""
        self.lpt.rpm_config(self.card_id, channel, self.param.KI_RPM_PATHWAY, self.param.KI_RPM_PULSE)

    @command
    def set_pulse_load(self, channel: PulseChannel, load: Ohms) -> None:
        """Set the load impedance the pulse levels refer to."""
        self.lpt.pulse_load(self.card_id, channel, load)

    @command
    def set_pulse_range(self, channel: PulseChannel, voltage_range: Volts) -> None:
        """Set the voltage range of the pulse output (5 V or 20 V into a high impedance)."""
        self.lpt.pulse_range(self.card_id, channel, voltage_range)

    @command
    def set_pulse_delay(self, channel: PulseChannel, delay: Seconds) -> None:
        """Set the delay of the pulse within the period."""
        self.lpt.pulse_delay(self.card_id, channel, delay)

    @command
    def set_pulse_period(self, channel: PulseChannel, period: Seconds) -> None:
        """Set the pulse period."""
        self.lpt.pulse_period(self.card_id, channel, period)

    @command
    def set_pulse_width(self, channel: PulseChannel, pulse_width: Seconds) -> None:
        """Set the pulse width."""
        self.lpt.pulse_width(self.card_id, channel, pulse_width)

    @command
    def set_pulse_rise_time(self, channel: PulseChannel, rise_time: Seconds) -> None:
        """Set the rise time of the pulse."""
        self.lpt.pulse_rise(self.card_id, channel, rise_time)

    @command
    def set_pulse_fall_time(self, channel: PulseChannel, fall_time: Seconds) -> None:
        """Set the fall time of the pulse."""
        self.lpt.pulse_fall(self.card_id, channel, fall_time)

    @command
    def set_pulse_high_level(self, channel: PulseChannel, high_level: Volts) -> None:
        """Set the high level of the pulse."""
        self.lpt.pulse_vhigh(self.card_id, channel, high_level)

    @command
    def set_pulse_low_level(self, channel: PulseChannel, low_level: Volts) -> None:
        """Set the low level of the pulse."""
        self.lpt.pulse_vlow(self.card_id, channel, low_level)

    @command
    def set_pulse_mode(self, pulse_mode: PulseMode) -> None:
        """Set the pulse mode of the card and start the pulses."""
        self.lpt.pulse_trig(self.card_id, PULSE_MODES[pulse_mode])

    @command
    def set_pulse_output(self, channel: PulseChannel, output: bool) -> None:
        """Switch the pulse output of the channel on or off."""
        self.lpt.pulse_output(self.card_id, channel, out_state=int(output))
