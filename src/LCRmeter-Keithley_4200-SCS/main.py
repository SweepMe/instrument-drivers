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
import re
import time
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
Speed = Literal["Fast", "Normal", "Quiet"]
# measure_impedance answers resistance and reactance, so the driver selects no other model
MeasurementModel = Literal["RjX"]

# GUI label -> LPTlib measure range; only auto range is supported so far
MEASURE_RANGES: dict[str, MeasureRange] = {"Auto": "Auto"}

# GUI label -> LPTlib speed (KI_CVU_SPEED_FAST, _NORMAL, _QUIET), also the argument of the KXCI command :CVU:SPEED
SPEEDS: dict[str, int] = {"Fast": 0, "Normal": 1, "Quiet": 2}

# LPTlib measurement models (KI_CVU_TYPE_...), also the arguments of the KXCI command :CVU:MODEL; the driver measures
# RjX only
OPERATING_MODES: dict[str, int] = {"ZTH": 0, "RjX": 1, "CpGp": 2, "CsRs": 3, "CpD": 4, "CsD": 5, "YTH": 7}

SWEEP_MODES = ["None", "Frequency in Hz", "Voltage bias in V"]

LPTLIB_DLL = Path(r"C:\s4200\sys\bin\lptlib.dll")
LPTLIB_SERVER_PORT = 8888
MIN_FREQUENCY = 1000
OVERFLOW_VALUE = 1e37


def format_kxci_number(value: float) -> str:
    """Format a number for a KXCI command, which accepts at most 12 characters per value."""
    return f"{float(value):.6g}"


def parse_kxci_impedance(answer: str) -> tuple[float, float]:
    """Return the two values of a KXCI impedance reading like '1.2345E+03;-5.6789E+04'; overflow becomes NaN.

    The manual separates the two values of a reading with ';' and readings with ',', so both count as separators.
    A leading status letter, as in the SMU readings, is removed.
    """
    parts = [part.strip() for part in re.split(r"[;,]", answer) if part.strip()]
    try:
        values = [float(part.lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ").replace(" ", "")) for part in parts[:2]]
    except ValueError:
        values = []
    if len(values) != 2:  # noqa: PLR2004 - two values per reading
        msg = f"The CVU returned '{answer}' instead of an impedance reading of two values."
        raise ValueError(msg)
    first, second = (float("nan") if abs(value) > OVERFLOW_VALUE else value for value in values)
    return first, second


class Device(EmptyDevice):
    """Driver for the CVU cards (4210-CVU, 4215-CVU) of the Keithley 4200-SCS, through the LPTlib server or KXCI."""

    def __init__(self) -> None:
        """Define the returned variables."""
        super().__init__()

        self.shortname = "Keithley 4200-SCS"

        self.variables = ["R", "X", "Frequency", "Voltage bias"]
        self.units = ["Ohm", "Ohm", "Hz", "V"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        # KXCI (GPIB, LAN) uses the port manager, the LPTlib server does not; apply_gui_parameters() decides by the
        # port. True here, as pysweepme reads port_manager right after creating the instance
        self.port_manager = True
        self.port_types = ["GPIB", "TCPIP"]
        self.port_properties = {
            "EOL": "\r\n",
            "timeout": 10.0,
            "TCPIP_EOLwrite": "\x00",
            "TCPIP_EOLread": "\x00",
        }

        # Communication: "LPTlib" for the LPTlib server on the 4200-SCS, "KXCI" for KXCI user mode
        self.port_string: str = ""
        self.identifier: str = "Keithley_4200-SCS_"
        self.command_set: str = "LPTlib"
        self.lpt: Any = None
        self.param: Any = None

        # A second CVU card would need the Channel key, which the LCRmeter module does not offer yet
        self.card_name: str = "CVU1"
        self.card_id: int = 0
        self.kxci_initialized: bool = False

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

        # KXCI user mode cannot read back frequency and DC bias, so measure() returns the last set values
        self.frequency_setpoint: float = float("nan")
        self.dc_bias_setpoint: float = float("nan")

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
        self.port_manager = "lptlib" not in self.port_string.lower()

        self.sweepmode = parameters.get("SweepMode", "None")
        self.stepmode = parameters.get("StepMode", "None")
        self.trigger_type = parameters.get("Trigger", "Internal")  # only the internal trigger so far
        self.measure_range = parameters.get("Range", "Auto")

    def connect(self) -> None:
        """Clear the KXCI session, or connect to the LPTlib server and look up the CVU card, depending on the port."""
        if self.port_manager:
            self.command_set = "KXCI"
            # Device clear, as SMU-Keithley_4200-SCS does: KXCI returns correct values only from a cleared session
            self.port.clear()
        else:
            self.command_set = "LPTlib"
            self.connect_to_lptlib_server()
            self.card_id = self.lpt.getinstid(self.card_name)

    def initialize(self) -> None:
        """Via LPTlib, select the test station and reset all instruments, once per port; via KXCI, reset the CVU."""
        if self.command_set == "KXCI":
            # Only the CVU card: the setup of the KXCI session for the SMUs belongs to SMU-Keithley_4200-SCS, which uses
            # the same device_communication key once per port
            self.set_cvu_card(int(self.card_name[-1]))
            self.enable_user_mode()
            self.reset_cvu()
            self.kxci_initialized = True
            return

        if self.identifier not in self.device_communication:
            self.lpt.tstsel(1)
            self.lpt.devint()  # resets all active instruments of the system to their default states
            self.device_communication[self.identifier] = {}

    def deinitialize(self) -> None:
        """Via LPTlib, reset all instruments and deselect the test station; via KXCI, reset the CVU."""
        if self.command_set == "KXCI":
            if self.kxci_initialized:
                self.reset_cvu()
                self.kxci_initialized = False
            return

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

        if self.command_set == "KXCI":
            # KXCI keeps model and speed as settings of the card, LPTlib passes them with every measurement
            self.set_measurement_model(self.operating_mode)
            self.set_speed(speed)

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
        if self.command_set == "KXCI":
            # KXCI user mode cannot read them back
            self.measured_frequency = self.frequency_setpoint
            self.measured_dc_bias = self.dc_bias_setpoint
        else:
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

    def require_kxci(self) -> None:
        """Raise if the driver is not connected through KXCI, as the KXCI commands need the port."""
        if self.command_set != "KXCI":
            msg = "This command needs a KXCI connection (GPIB or LAN port), not the LPTlib server."
            raise RuntimeError(msg)

    def require_lptlib(self) -> None:
        """Raise if the driver is not connected through the LPTlib server."""
        if self.command_set != "LPTlib":
            msg = "This command needs the LPTlib server; KXCI user mode has no equivalent."
            raise RuntimeError(msg)

    def _send_kxci(self, kxci_command: str) -> None:
        """Send a KXCI command that returns no data; over LAN, KXCI answers it with ACK, over GPIB not at all."""
        if self.port_string.startswith("TCPIP"):
            self.port.query(kxci_command)
        else:
            self.port.write(kxci_command)

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands: LPTlib functions or KXCI commands of the CVU card, depending on the connection

    @command
    def set_dc_bias(self, dc_bias: DcBias) -> None:
        """Set the DC bias voltage."""
        if self.command_set == "KXCI":
            self._send_kxci(f":CVU:DCV {format_kxci_number(dc_bias)}")
        else:
            self.lpt.forcev(self.card_id, dc_bias)
        self.dc_bias_setpoint = dc_bias

    @command
    def set_ac_voltage(self, ac_voltage: AcVoltage) -> None:
        """Set the RMS level of the AC voltage."""
        if self.command_set == "KXCI":
            self._send_kxci(f":CVU:ACV {format_kxci_number(ac_voltage)}")
        else:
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

        if self.command_set == "KXCI":
            # A 4210-CVU coerces the frequency to the nearest of its discrete frequencies
            self._send_kxci(f":CVU:FREQ {format_kxci_number(frequency)}")
        else:
            self.lpt.setfreq(self.card_id, frequency)
        self.frequency_setpoint = frequency

    @command
    def set_delay(self, delay: Seconds) -> None:
        """Pause for the delay (LPTlib rdelay); KXCI has no such command, so the driver waits itself."""
        if self.command_set == "KXCI":
            time.sleep(delay)
        else:
            self.lpt.rdelay(delay)

    @command
    def set_measure_range(self, measure_range: MeasureRange) -> None:  # noqa: ARG002 - only auto range so far
        """Set the measure range; only auto range is supported."""
        if self.command_set == "KXCI":
            self._send_kxci(":CVU:ACZ:RANGE 0")  # 0 is auto range; the default after a reset is 1 mA
        else:
            self.lpt.setauto(self.card_id)

    @command(returns=("resistance", "reactance"))
    def measure_impedance(self) -> tuple[Ohms, Ohms]:
        """Measure the impedance as resistance and reactance."""
        if self.command_set == "KXCI":
            # The measurement model and the speed were set before with set_measurement_model and set_speed
            return parse_kxci_impedance(self.port.query(":CVU:MEASZ?"))
        operating_mode = OPERATING_MODES[self.operating_mode]
        resistance, reactance = self.lpt.measz(self.card_id, operating_mode, self.integration)
        return float(resistance), float(reactance)

    @command(returns=("frequency",), reads="last")
    def measure_frequency(self) -> Hertz:
        """Return the frequency sourced during the last measurement (LPTlib server only)."""
        self.require_lptlib()
        return float(self.lpt.measf(self.card_id))

    @command(returns=("dc_bias",), reads="last")
    def measure_dc_bias(self) -> DcBias:
        """Return the DC bias sourced during the last measurement (LPTlib server only)."""
        self.require_lptlib()
        return float(self.lpt.measv(self.card_id))

    @command
    def reset_cvu(self) -> None:
        """Reset to the default states: via LPTlib all instruments of the 4200-SCS, via KXCI only the CVU card."""
        if self.command_set == "KXCI":
            self._send_kxci(":CVU:RESET")
        else:
            self.lpt.devint()

    # KXCI only: LPTlib selects the card by its id and passes model and speed with every measurement

    @command
    def set_cvu_card(self, cvu_card: int) -> None:
        """Select the CVU card by its number (1 for CVU1) on which the following KXCI CVU commands act."""
        self.require_kxci()
        self._send_kxci(f":CVU:CHANNEL {int(cvu_card)}")

    @command
    def enable_user_mode(self) -> None:
        """Switch the CVU to KXCI user mode, in which every command takes effect at once."""
        self.require_kxci()
        self._send_kxci(":CVU:MODE 0")

    @command
    def set_measurement_model(self, measurement_model: MeasurementModel) -> None:
        """Set the measurement model; only RjX (resistance and reactance) is supported."""
        self.require_kxci()
        self._send_kxci(f":CVU:MODEL {OPERATING_MODES[measurement_model]}")

    @command
    def set_speed(self, speed: Speed) -> None:
        """Set the measurement speed: Fast, Normal or Quiet."""
        self.require_kxci()
        self._send_kxci(f":CVU:SPEED {SPEEDS[speed]}")
