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
# * Module: LCRmeter
# * Instrument: Keithley 4200-SCS

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Annotated, Any, Literal

import ProxyClass  # libraries/libs_common, the client of the LPTlib server on the 4200-SCS
from pysweepme.commands import Label, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# sys.modules is shared by all drivers: reload so that this driver uses its own copy of the client
importlib.reload(ProxyClass)
Proxy = ProxyClass.Proxy

Ohms = Annotated[float, Unit("Ohm")]
Hertz = Annotated[float, Unit("Hz"), Label("Frequency")]
Seconds = Annotated[float, Unit("s")]
DcBias = Annotated[float, Unit("V"), Label("DC bias")]
AcVoltage = Annotated[float, Unit("V"), Label("AC voltage")]
MeasureRange = Literal["Auto"]

# GUI label -> LPTlib measure range; only auto range is supported so far
MEASURE_RANGES: dict[str, MeasureRange] = {"Auto": "Auto"}

# GUI label -> LPTlib speed (KI_CVU_SPEED_FAST, _NORMAL, _QUIET)
SPEEDS: dict[str, int] = {"Fast": 0, "Normal": 1, "Quiet": 2}

# LPTlib measurement models (KI_CVU_TYPE_...); the driver measures RjX only
OPERATING_MODES: dict[str, int] = {"ZTH": 0, "RjX": 1, "CpGp": 2, "CsRs": 3, "CpD": 4, "CsD": 5, "YTH": 7}

SWEEP_MODES = ["None", "Frequency in Hz", "Voltage bias in V"]

LPTLIB_DLL = Path(r"C:\s4200\sys\bin\lptlib.dll")
LPTLIB_SERVER_PORT = 8888
MIN_FREQUENCY = 1000


class Device(EmptyDevice):
    """Driver for the CVU cards (4210-CVU, 4215-CVU) of the Keithley 4200-SCS, through the LPTlib server."""

    def __init__(self) -> None:
        """Define the returned variables."""
        super().__init__()

        self.shortname = "Keithley 4200-SCS"

        self.variables = ["R", "X", "Frequency", "Voltage bias"]
        self.units = ["Ohm", "Ohm", "Hz", "V"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        # Communication: the LPTlib server on the 4200-SCS, not the port manager (KXCI is not supported yet)
        self.port_string: str = ""
        self.identifier: str = "Keithley_4200-SCS_"
        self.command_set: str = "LPTlib"
        self.lpt: Any = None
        self.param: Any = None

        # A second CVU card would need the Channel key, which the LCRmeter module does not offer yet
        self.card_name: str = "CVU1"
        self.card_id: int = 0

        # GUI parameters, as given
        self.gui_parameters: dict[str, Any] = {}
        self.sweepmode: str = "None"
        self.stepmode: str = "None"
        self.measure_range: str = "Auto"
        self.trigger_type: str = "Internal"

        # Values that configure() converts from the GUI parameters
        self.value_level_rms: float = 0.02
        self.value_bias: float = 0.0
        self.frequency: float = 1000.0
        self.integration: int = 0
        self.trigger_delay: float = 0.1
        self.operating_mode: str = "RjX"

        # Measured values
        self.resistance: float = float("nan")
        self.reactance: float = float("nan")
        self.measured_frequency: float = float("nan")
        self.measured_dc_bias: float = float("nan")

    @staticmethod
    def find_ports() -> list[str]:
        """Offer the LPTlib server on this computer if the LPTlib DLL exists, otherwise a template for its address."""
        # The DLL also exists on a PC with Clarius installed
        return ["LPTlib via localhost"] if LPTLIB_DLL.exists() else ["LPTlib via xxx.xxx.xxx.xxx"]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "StepMode": SWEEP_MODES,
            "ValueRMS": 0.02,
            "ValueBias": 0.0,
            "Frequency": 1000.0,
            "Integration": list(SPEEDS),
            "Trigger": ["Internal"],
            "TriggerDelay": "0.1",
            "Range": list(MEASURE_RANGES),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI; they are converted and checked in configure()."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.identifier = "Keithley_4200-SCS_" + self.port_string

        self.sweepmode = parameters.get("SweepMode", "None")
        self.stepmode = parameters.get("StepMode", "None")
        self.trigger_type = parameters.get("Trigger", "Internal")  # only the internal trigger so far
        self.measure_range = parameters.get("Range", "Auto")

    def connect(self) -> None:
        """Connect to the LPTlib server and look up the CVU card."""
        self.command_set = "LPTlib"
        self.connect_to_lptlib_server()
        self.card_id = self.lpt.getinstid(self.card_name)

    def initialize(self) -> None:
        """Select the test station and reset all instruments, once per port."""
        if self.identifier not in self.device_communication:
            self.lpt.tstsel(1)
            self.lpt.devint()  # resets all active instruments of the system to their default states
            self.device_communication[self.identifier] = {}

    def deinitialize(self) -> None:
        """Reset all instruments and deselect the test station."""
        if self.identifier in self.device_communication:
            if self.lpt is not None:
                self.lpt.devint()
                self.lpt.tstdsl()
            del self.device_communication[self.identifier]

    def configure(self) -> None:
        """Convert and check the GUI values, then set bias and measurement parameters."""
        parameters = self.gui_parameters
        if self.stepmode != "None" and self.sweepmode == self.stepmode:
            msg = f"Sweep mode and step mode cannot both be '{self.sweepmode}'."
            raise ValueError(msg)

        self.value_level_rms = float(parameters.get("ValueRMS", 0.02))
        self.value_bias = float(parameters.get("ValueBias", 0.0))
        self.frequency = float(parameters.get("Frequency", 1000.0))
        self.trigger_delay = float(parameters.get("TriggerDelay", "0.1"))

        speed = parameters.get("Integration", "Fast")
        if speed not in SPEEDS:
            msg = f"Integration '{speed}' is not supported. Choose one of {', '.join(SPEEDS)}."
            raise ValueError(msg)
        self.integration = SPEEDS[speed]

        if self.measure_range not in MEASURE_RANGES:
            msg = f"Range '{self.measure_range}' is not supported. Choose one of {', '.join(MEASURE_RANGES)}."
            raise ValueError(msg)

        # The driver measures resistance and reactance only
        self.operating_mode = "RjX"

        self.set_frequency(self.frequency)
        self.set_delay(self.trigger_delay)
        self.set_dc_bias(self.value_bias)
        self.set_ac_voltage(self.value_level_rms)
        self.set_measure_range(MEASURE_RANGES[self.measure_range])

    def unconfigure(self) -> None:
        """Reset the CVU."""
        self.reset_cvu()

    def apply(self) -> None:
        """Set the sweep and the step value."""
        if self.sweepmode != "None":
            self.handle_set_value(self.sweepmode, float(self.value))

        if self.stepmode != "None":
            self.handle_set_value(self.stepmode, float(self.stepvalue))

    def measure(self) -> None:
        """Measure resistance and reactance, then the frequency and the DC bias of that measurement."""
        self.resistance, self.reactance = self.measure_impedance()
        self.measured_frequency = self.measure_frequency()
        self.measured_dc_bias = self.measure_dc_bias()

    def call(self) -> list[float]:
        """Return resistance, reactance, frequency and DC bias."""
        return [self.resistance, self.reactance, self.measured_frequency, self.measured_dc_bias]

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

    def handle_set_value(self, mode: str, value: float) -> None:
        """Set the value of the sweep or step mode."""
        if mode == "Voltage bias in V":
            self.set_dc_bias(value)
        elif mode == "Voltage level in V":
            self.set_ac_voltage(value)
        elif mode == "Frequency in Hz":
            self.set_frequency(value)

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands (LPTlib functions of the CVU card)

    @command
    def set_dc_bias(self, dc_bias: DcBias) -> None:
        """Set the DC bias voltage."""
        self.lpt.forcev(self.card_id, dc_bias)

    @command
    def set_ac_voltage(self, ac_voltage: AcVoltage) -> None:
        """Set the RMS level of the AC voltage."""
        self.lpt.setlevel(self.card_id, ac_voltage)

    @command
    def set_frequency(self, frequency: Hertz) -> None:
        """Set the AC frequency, 1 kHz or more."""
        if round(frequency, 0) == MIN_FREQUENCY:
            # Handle rounding errors like 999.999 Hz
            frequency = MIN_FREQUENCY
        elif frequency < MIN_FREQUENCY:
            msg = f"Frequency {frequency} Hz is not supported. It must be at least {MIN_FREQUENCY} Hz."
            raise ValueError(msg)

        self.lpt.setfreq(self.card_id, frequency)

    @command
    def set_delay(self, delay: Seconds) -> None:
        """Set the delay before a measurement."""
        self.lpt.rdelay(delay)

    @command
    def set_measure_range(self, measure_range: MeasureRange) -> None:  # noqa: ARG002 - only auto range so far
        """Set the measure range; only auto range is supported."""
        self.lpt.setauto(self.card_id)

    @command(returns=("resistance", "reactance"))
    def measure_impedance(self) -> tuple[Ohms, Ohms]:
        """Measure the impedance as resistance and reactance."""
        operating_mode = OPERATING_MODES[self.operating_mode]
        resistance, reactance = self.lpt.measz(self.card_id, operating_mode, self.integration)
        return float(resistance), float(reactance)

    @command(returns=("frequency",), reads="last")
    def measure_frequency(self) -> Hertz:
        """Return the frequency sourced during the last measurement."""
        return float(self.lpt.measf(self.card_id))

    @command(returns=("dc_bias",), reads="last")
    def measure_dc_bias(self) -> DcBias:
        """Return the DC bias sourced during the last measurement."""
        return float(self.lpt.measv(self.card_id))

    @command
    def reset_cvu(self) -> None:
        """Reset all instruments of the 4200-SCS to their default states."""
        self.lpt.devint()
