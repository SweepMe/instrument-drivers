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
# * Instrument: Rohde&Schwarz NGx

# ruff: noqa: ARG002  # a command does not send the channel: @command selects it through apply_selectors

from __future__ import annotations

import time
from typing import Annotated, Any

from pysweepme.commands import Label, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# What the communication commands take and answer (checked by @command on every call).
# The instrument keeps the selected output (INST:OUT<n>), so the channel is a stateful selector: @command selects it
# through apply_selectors only when it differs from the output selected last.
Channel = Annotated[int, Selector(stateful=True), Range(1, 4)]
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Nplc = Annotated[float, Label("NPLC")]  # integration time in power line cycles
# The measurement ranges by GUI choice ("Auto" switches the autorange on). The commands take any value: the ranges
# known so far are NGU 20 V, 6 V and 10 A, 3 A, 100 mA, 10 mA, 1 mA, 10 µA; NGL/NGM 20 V, 5 V and 10 A, 1 A, 100 mA,
# 10 mA; the NGE and NGP series are not checked yet.
VOLTAGE_RANGES: dict[str, float] = {"20 V": 20, "6 V": 6, "5 V": 5}
CURRENT_RANGES: dict[str, float] = {
    "10 µA": 0.00001,
    "1 mA": 0.001,
    "10 mA": 0.01,
    "100 mA": 0.1,
    "1 A": 1,
    "3 A": 3,
    "10 A": 10,
}

# NPLC per speed; only the NGU series has NPLC (the NGL/NGM manual has no such command)
NPLC_NGU: dict[str, float] = {"Very fast": 0, "Fast": 5, "Medium": 10, "Slow": 50, "Very slow": 100}


class Device(EmptyDevice):
    """Driver for the Rohde & Schwarz NGx power supplies and source measure units (NGE, NGL, NGM, NGP, NGU)."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "NGx"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]  # True to plot data
        self.savetype = [True, True]  # True to save data

        self.port_manager = True
        self.port_types = ["COM", "USBTMC", "GPIB", "TCPIP"]
        self.port_properties = {"timeout": 1}

        # "NGU" once connect() identified an NGU, which has one output and does not understand INST:OUT
        self.model: str | None = None

        # The raw GUI parameters; the numbers are converted in configure
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.source: str = "Voltage in V"
        self.protection: float = 5.0
        self.channel: int = 1
        self.current_range: str = "Auto"
        self.voltage_range: str = "Auto"
        self.speed: str = "Very fast"

        self.v: float = float("nan")
        self.i: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields of the SMU module."""
        return {
            "SweepMode": ["Voltage in V", "Voltage in V (with wait)", "Current in A", "Current in A (with wait)"],
            "Channel": [1, 2],
            "RouteOut": ["Front"],
            "Compliance": 5.0,
            "Range": ["Auto", *CURRENT_RANGES],
            "RangeVoltage": ["Auto", *VOLTAGE_RANGES],
            "Speed": ["Very fast", "Fast", "Medium", "Slow", "Very slow"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user selections; the numbers are converted in configure."""
        self.gui_parameters = parameters
        self.port_string = str(parameters.get("Port", ""))
        self.source = str(parameters.get("SweepMode", "Voltage in V"))
        self.current_range = str(parameters.get("Range", "Auto"))
        self.voltage_range = str(parameters.get("RangeVoltage", "Auto"))
        self.speed = str(parameters.get("Speed", "Very fast"))

    def apply_selectors(self, channel: int) -> None:
        """Select the output the following commands act on, and let the stages act on it too.

        @command calls it when a command takes another channel than the one selected last, Instrument Control after
        connect() with the channel a bench entry binds. pysweepme remembers the selection per Port.
        """
        if self.model == "NGU":
            if int(channel) != 1:
                msg = f"The NGU has one output, channel {channel} does not exist."
                raise ValueError(msg)
        else:
            self.port.write(f"INST:OUT{int(channel)}")
        self.channel = int(channel)

    def connect(self) -> None:
        """Set the socket terminations and identify the model."""
        if self.port_string.startswith("TCPIP") and self.port_string.endswith("SOCKET"):
            self.port.port.write_termination = "\n"
            self.port.port.read_termination = "\n"

        # The model decides how outputs are selected (the NGU has one and no INST:OUT), so it is identified first
        if "NGU" in self.get_identification():
            self.model = "NGU"

    def initialize(self) -> None:
        """Reset the instrument."""
        self.reset_instrument()

    def deinitialize(self) -> None:
        """Nothing to do."""

    def configure(self) -> None:
        """Set ranges, limits, the start value and the speed of the selected channel."""
        self._convert_gui_parameters()

        if self.voltage_range in VOLTAGE_RANGES:
            self.set_voltage_range(self.channel, VOLTAGE_RANGES[self.voltage_range])
        else:
            self.set_voltage_autorange(self.channel, True)
        if self.current_range in CURRENT_RANGES:
            self.set_current_range(self.channel, CURRENT_RANGES[self.current_range])
        else:
            self.set_current_autorange(self.channel, True)

        if self.source.startswith("Voltage"):
            self.set_current_limit(self.channel, self.protection)
            self.set_voltage(self.channel, 0.0)
            self.set_current(self.channel, self.protection)
        elif self.source.startswith("Current"):
            self.set_voltage_limit(self.channel, self.protection)
            self.set_current(self.channel, 0.0)
            self.set_voltage(self.channel, self.protection)

        # Speed sets the NPLC, which only the NGU series has; on the other models it is not sent
        if self.model == "NGU" and self.speed in NPLC_NGU:
            self.set_nplc(self.channel, NPLC_NGU[self.speed])

    def unconfigure(self) -> None:
        """Set the source back to zero and unlock the front panel."""
        if self.source.startswith("Voltage"):
            self.set_voltage(self.channel, 0.0)
        elif self.source.startswith("Current"):
            self.set_current(self.channel, 0.0)

        self.unlock_local_interface()

    def poweron(self) -> None:
        """Arm the output of the channel and switch the output generation on."""
        self.set_output_on(self.channel)
        self.set_generation_on()

    def poweroff(self) -> None:
        """Switch the output generation off and disarm the output of the channel."""
        self.set_generation_off()
        self.set_output_off(self.channel)

    def apply(self) -> None:
        """Set the new sweep value."""
        if self.source.startswith("Voltage"):
            self.set_voltage(self.channel, float(self.value))
        elif self.source.startswith("Current"):
            self.set_current(self.channel, float(self.value))

        # wait for achieving the set voltage or set current before other channels are changed
        if "(with wait)" in self.source:
            time.sleep(0.5)

    def measure(self) -> None:
        """Measure voltage and current of the channel."""
        self.v, self.i = self.read_data(self.channel)

    def call(self) -> list[float]:
        """Return the measured voltage and current."""
        return [self.v, self.i]

    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification: Rohde&Schwarz,<device type>,<part number>/<serial number>,<firmware version>."""
        return self.port.query("*IDN?")

    @command(returns=("options",), reads="state")
    def get_options(self) -> str:
        """Return the options installed in the instrument."""
        return self.port.query("*OPT?")

    @command(warnings="Resets every setting of the instrument to its default.")
    def reset_instrument(self) -> None:
        """Reset the instrument to its default settings (*RST)."""
        self.port.write("*RST")
        # the reset also changes the selected output
        self.forget_selections()

    def set_channel(self, channel: int) -> None:  # check_driver: ignore DC004 - kept for scripts; no command
        """Select the output the following commands act on; kept for scripts, every command takes its channel now."""
        self.apply_selectors(channel=channel)

    @command
    def set_safety_limits(self, channel: Channel, safety_limits: bool) -> None:
        """Switch the safety limits of the channel on (True) or off (False)."""
        self.port.write(f"ALIM {1 if safety_limits else 0}")

    @command(returns=("safety_limits",), reads="setpoint")
    def get_safety_limits(self, channel: Channel) -> bool:
        """Return whether the safety limits of the channel are on."""
        return self.port.query("ALIM?").strip() in ("1", "ON")

    # check_driver: ignore DC008 - the upper limit has no command of its own; switching the limits on stays part of it
    @command(composite=True)
    def set_voltage_limit(self, channel: Channel, voltage_limit: Volts) -> None:
        """Switch the safety limits of the channel on and set the upper voltage limit."""
        self.set_safety_limits(channel, True)
        self.port.write(f"VOLT:ALIM {voltage_limit:1.3f}")

    @command(returns=("voltage_limit",), reads="setpoint")
    def get_voltage_limit(self, channel: Channel) -> Volts:
        """Return the upper voltage limit of the channel."""
        return float(self.port.query("VOLT:ALIM?"))

    # check_driver: ignore DC008 - the upper limit has no command of its own; switching the limits on stays part of it
    @command(composite=True)
    def set_current_limit(self, channel: Channel, current_limit: Amperes) -> None:
        """Switch the safety limits of the channel on and set the upper current limit."""
        self.set_safety_limits(channel, True)
        self.port.write(f"CURR:ALIM {current_limit:1.4f}")

    @command(returns=("current_limit",), reads="setpoint")
    def get_current_limit(self, channel: Channel) -> Amperes:
        """Return the upper current limit of the channel."""
        return float(self.port.query("CURR:ALIM?"))

    @command
    def set_voltage(self, channel: Channel, voltage: Volts) -> None:
        """Set the voltage of the channel; the output is switched on with set_output_on and set_generation_on."""
        self.port.write(f"VOLT {voltage:1.3f}")

    @command(returns=("voltage",), reads="setpoint")
    def get_voltage_setpoint(self, channel: Channel) -> Volts:
        """Return the voltage the channel is set to."""
        return float(self.port.query("VOLT?"))

    @command(returns=("voltage",))
    def get_voltage(self, channel: Channel) -> Volts:
        """Measure the voltage at the terminals of the channel."""
        return float(self.port.query("MEAS:VOLT?"))

    @command
    def set_current(self, channel: Channel, current: Amperes) -> None:
        """Set the current of the channel; the output is switched on with set_output_on and set_generation_on."""
        self.port.write(f"CURR {current:1.4f}")

    @command(returns=("current",), reads="setpoint")
    def get_current_setpoint(self, channel: Channel) -> Amperes:
        """Return the current the channel is set to."""
        return float(self.port.query("CURR?"))

    @command(returns=("current",))
    def get_current(self, channel: Channel) -> Amperes:
        """Measure the current through the terminals of the channel."""
        return float(self.port.query("MEAS:CURR?"))

    @command
    def set_output_on(self, channel: Channel) -> None:
        """Arm the output of the channel; it delivers once set_generation_on switches the output generation on."""
        self.port.write("OUTP:SEL 1")

    @command
    def set_output_off(self, channel: Channel) -> None:
        """Disarm the output of the channel."""
        self.port.write("OUTP:SEL 0")

    @command(composite=True)
    def set_output(self, channel: Channel, output: bool) -> None:
        """Arm (True) or disarm (False) the output of the channel."""
        if output:
            self.set_output_on(channel)
        else:
            self.set_output_off(channel)

    @command(returns=("output",), reads="setpoint")
    def get_output(self, channel: Channel) -> bool:
        """Return whether the output of the channel is armed."""
        return self.port.query("OUTP:SEL?").strip() in ("1", "ON")

    @command
    def set_generation_on(self) -> None:
        """Switch the output generation on: every armed output delivers."""
        self.port.write("OUTP:GEN 1")

    @command
    def set_generation_off(self) -> None:
        """Switch the output generation off: no output delivers."""
        self.port.write("OUTP:GEN 0")

    @command(composite=True)
    def set_generation(self, generation: bool) -> None:
        """Switch the output generation on (True) or off (False), for every armed output at once."""
        if generation:
            self.set_generation_on()
        else:
            self.set_generation_off()

    @command(returns=("generation",), reads="setpoint")
    def get_generation(self) -> bool:
        """Return whether the output generation is on."""
        return self.port.query("OUTP:GEN?").strip() in ("1", "ON")

    @command
    def unlock_local_interface(self) -> None:
        """Unlock the front panel, which the first remote command has locked."""
        self.port.write("SYST:LOCal")

    @command(returns=("voltage", "current"))
    def read_data(self, channel: Channel) -> tuple[Volts, Amperes]:
        """Measure voltage and current of the channel at once."""
        voltage, current = self.port.query("READ?").split(",")
        return float(voltage), float(current)

    @command
    def set_voltage_range(self, channel: Channel, voltage_range: Volts) -> None:
        """Set the voltage measurement range of the channel, e.g. 20 or 6 V on the NGU, 20 or 5 V on the NGL/NGM."""
        self.port.write(f"SENS:VOLT:RANG {voltage_range:g}")

    @command(returns=("voltage_range",), reads="setpoint")
    def get_voltage_range(self, channel: Channel) -> Volts:
        """Return the voltage measurement range of the channel."""
        return float(self.port.query("SENS:VOLT:RANG?"))

    @command
    def set_voltage_autorange(self, channel: Channel, voltage_autorange: bool) -> None:
        """Switch the autorange of the voltage measurement of the channel on (True) or off (False)."""
        self.port.write(f"SENS:VOLT:RANG:AUTO {1 if voltage_autorange else 0}")

    @command(returns=("voltage_autorange",), reads="setpoint")
    def get_voltage_autorange(self, channel: Channel) -> bool:
        """Return whether the voltage measurement of the channel ranges automatically."""
        return self.port.query("SENS:VOLT:RANG:AUTO?").strip() in ("1", "ON")

    @command
    def set_current_range(self, channel: Channel, current_range: Amperes) -> None:
        """Set the current measurement range of the channel; doc/description.md lists the ranges known per series."""
        # A plain decimal (0.00001, not 1e-05), as the manuals write the ranges
        self.port.write(f"SENS:CURR:RANG {current_range:.6f}".rstrip("0").rstrip("."))

    @command(returns=("current_range",), reads="setpoint")
    def get_current_range(self, channel: Channel) -> Amperes:
        """Return the current measurement range of the channel."""
        return float(self.port.query("SENS:CURR:RANG?"))

    @command
    def set_current_autorange(self, channel: Channel, current_autorange: bool) -> None:
        """Switch the autorange of the current measurement of the channel on (True) or off (False)."""
        self.port.write(f"SENS:CURR:RANG:AUTO {1 if current_autorange else 0}")

    @command(returns=("current_autorange",), reads="setpoint")
    def get_current_autorange(self, channel: Channel) -> bool:
        """Return whether the current measurement of the channel ranges automatically."""
        return self.port.query("SENS:CURR:RANG:AUTO?").strip() in ("1", "ON")

    @command
    def set_nplc(self, channel: Channel, nplc: Nplc) -> None:
        """Set the integration time in power line cycles (NGU series only): a high NPLC measures slowly."""
        self.port.write(f"NPLC {nplc:0.1f}")

    # Helpers

    def _convert_gui_parameters(self) -> None:
        """Convert the raw GUI parameters to typed attributes and check them."""
        channel = self.gui_parameters.get("Channel", 1)
        try:
            self.channel = int(channel)
        except ValueError:
            msg = f"The channel must be a number, not '{channel}'."
            raise ValueError(msg) from None
        compliance = self.gui_parameters.get("Compliance", 5.0)
        try:
            self.protection = float(compliance)
        except ValueError:
            msg = f"The compliance must be a number, not '{compliance}'."
            raise ValueError(msg) from None
        if self.protection < 0:
            msg = f"The compliance must not be negative, not {self.protection:g}."
            raise ValueError(msg)
