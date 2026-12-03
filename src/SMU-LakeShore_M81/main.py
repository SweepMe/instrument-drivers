# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2025-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: LakeShore M81

"""SweepMe! SMU driver combining a VS-10 voltage source and a CM-10 current measure module of the LakeShore M81-SSM."""

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Label, Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Nplc = Annotated[float, Label("Averaging time in NPLC"), Range(0.01, 600.0)]

# Source (S) and measure (M) slot pairs of the M81
CHANNELS: list[str] = [
    "S1 + M1",
    "S1 + M2",
    "S1 + M3",
    "S2 + M1",
    "S2 + M2",
    "S2 + M3",
    "S3 + M1",
    "S3 + M2",
    "S3 + M3",
]

# Voltage ranges of the VS-10 in V; 0 means autorange
VOLTAGE_RANGES: dict[str, float] = {
    "Auto": 0,
    "10 V": 10.0,
    "1 V": 1.0,
    "100 mV": 0.1,
    "10 mV": 0.01,
}

# Current ranges of the CM-10 in A; 0 means autorange
CURRENT_RANGES: dict[str, float] = {
    "Auto": 0,
    "100 mA": 100e-3,
    "10 mA": 10e-3,
    "1 mA": 1e-3,
    "100 µA": 100e-6,
    "10 µA": 10e-6,
    "1 µA": 1e-6,
    "100 nA": 100e-9,
    "10 nA": 10e-9,
    "1 nA": 1e-9,
}

# Speed -> averaging time of the CM-10 in NPLC
SPEEDS: dict[str, float] = {
    "Fast (0.1 NPLC)": 0.1,
    "Medium (1.0 NPLC)": 1.0,
    "Slow (10.0 NPLC)": 10.0,
    "Very slow (25.0 NPLC)": 25.0,
}

OVERLOAD = 9.90e37
"""Reading the M81 answers on an overload; converted to +inf."""

INVALID = 9.91e37
"""Reading the M81 answers while a value is invalid or settling; converted to NaN."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def to_float(parameters: dict[str, Any], key: str, default: float) -> float:
    """Return a GUI value as float, or raise a ValueError naming the field."""
    raw = parameters.get(key, default)
    try:
        return float(raw)
    except (ValueError, TypeError) as e:
        msg = f"{key} must be a number, not '{raw}'."
        raise ValueError(msg) from e


class Device(EmptyDevice):
    """SweepMe! SMU driver for a VS-10 voltage source paired with a CM-10 current measure module of the LakeShore M81.

    Sources a DC voltage with the VS-10 and measures the DC current with the CM-10. Not for the SMU-10 module.
    """

    def __init__(self) -> None:
        """Initialize driver parameters."""
        super().__init__()

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM", "GPIB", "TCPIP", "SOCKET"]

        self.port_properties = {
            "baudrate": 921600,  # fixed baud rate of the M81 USB serial interface
            "EOL": "\n",
            "timeout": 15,
            "TCPIP_EOLwrite": "\n",
            "TCPIP_EOLread": "\n",
            "SOCKET_EOLwrite": "\n",
            "SOCKET_EOLread": "\n",
        }

        # Parameters set via the GUI
        self.gui_parameters: dict[str, Any] = {}
        self.source_slot: str = ""  # source slot "1", "2" or "3" of the VS-10
        self.measure_slot: str = ""  # measure slot "1", "2" or "3" of the CM-10
        self.port_string: str = ""

        # Values that configure converts from the GUI parameters
        self.voltage_range: float = 0  # 0 = autorange
        self.current_protection: float = 0.1
        self.voltage_limit_low: float = -10.0
        self.voltage_limit_high: float = 10.0
        self.current_range: float = 0  # 0 = autorange
        self.nplc: float = 0.1
        self.dark_mode: bool = False

        # Results
        self.voltage: float = float("nan")
        self.current: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002 - fixed fields
        """Return a dictionary of GUI fields and their defaults."""
        return {
            "Channel": CHANNELS,
            "SweepMode": ["Voltage in V"],
            "Compliance": 0.1,  # the current protection of the VS-10 in A
            "Speed": list(SPEEDS),
            "RangeVoltage": list(VOLTAGE_RANGES),
            "Range": list(CURRENT_RANGES),
            "High voltage output limit in V": 10.0,
            "Low voltage output limit in V": -10.0,
            "Turn off LEDs": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and the slots; configure() converts and checks the values."""
        self.gui_parameters = parameters

        # "S1 + M2" -> source slot "1", measure slot "2"
        parts = [part.strip() for part in str(parameters.get("Channel", "")).split("+")]
        if len(parts) == 2 and parts[0].startswith("S") and parts[1].startswith("M"):  # noqa: PLR2004 - S and M
            self.source_slot = parts[0][1:]
            self.measure_slot = parts[1][1:]
        else:
            self.source_slot = ""
            self.measure_slot = ""

        self.port_string = parameters.get("Port", "")
        self.shortname = f"SMU @ S{self.source_slot} + M{self.measure_slot}"

    # --- semantic standard functions called by SweepMe! during a measurement ---

    def initialize(self) -> None:
        """Check the channel selection and the connected modules, then load the module defaults."""
        if not self.source_slot or not self.measure_slot:
            msg = f"Please select a channel such as 'S1 + M1', not '{self.gui_parameters.get('Channel', '')}'."
            raise ValueError(msg)
        self.check_device()
        self.preset_source()
        self.preset_measure()

    def configure(self) -> None:
        """Convert and check the GUI values, then write them to the instrument."""
        parameters = self.gui_parameters
        self.voltage_range = lookup(VOLTAGE_RANGES, "RangeVoltage", parameters.get("RangeVoltage", "Auto"))
        self.current_range = lookup(CURRENT_RANGES, "Range", parameters.get("Range", "Auto"))
        self.nplc = lookup(SPEEDS, "Speed", parameters.get("Speed", "Fast (0.1 NPLC)"))
        self.current_protection = to_float(parameters, "Compliance", 0.1)
        # set_amplitude checks against these limits, also the safe starting value written below
        self.voltage_limit_high = to_float(parameters, "High voltage output limit in V", 10.0)
        self.voltage_limit_low = to_float(parameters, "Low voltage output limit in V", -10.0)
        self.dark_mode = bool(parameters.get("Turn off LEDs", False))

        # source module
        self.set_ranging_source(self.voltage_range)
        self.set_amplitude(0)  # safe starting value
        self.set_dark_mode(self.dark_mode)
        self.set_voltage_limits(self.voltage_limit_low, self.voltage_limit_high)
        self.set_current_protection(self.current_protection)
        # measure module
        self.set_range_measure(self.current_range)
        self.set_nplc(self.nplc)

    def poweron(self) -> None:
        """Switch the source output on."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the source output off."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the new sweep value."""
        self.set_amplitude(float(self.value))

    def read_result(self) -> None:
        """Measure the current and read back the applied voltage."""
        self.current = self.get_current()
        self.voltage = self.get_voltage_setpoint()

    def call(self) -> list[float]:
        """Return voltage in V and current in A."""
        return [self.voltage, self.current]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # The commands act on the source slot (VS-10) and the measure slot (CM-10) selected in the GUI field 'Channel'.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the M81 (*IDN?)."""
        return self.port.query("*IDN?")

    @command(returns=("source_module_model",), reads="state")
    def get_source_module_model(self) -> str:
        """Return the model of the module connected to the selected source slot."""
        return self.port.query(f"SOURce{self.source_slot}:MODel?")

    @command(returns=("measure_module_model",), reads="state")
    def get_measure_module_model(self) -> str:
        """Return the model of the module connected to the selected measure slot."""
        return self.port.query(f"SENSe{self.measure_slot}:MODel?")

    @command
    def preset_source(self) -> None:
        """Reset all settings of the source module to their power-on defaults."""
        self.port.write(f"SOURce{self.source_slot}:PRESet")

    @command
    def preset_measure(self) -> None:
        """Reset all settings of the measure module to their power-on defaults."""
        self.port.write(f"SENSe{self.measure_slot}:PRESet")

    @command
    def set_ranging_source(self, voltage_range: Annotated[Volts, Range(0.0, 10.0)]) -> None:
        """Set the source voltage range in V (10, 1, 0.1 or 0.01), or switch on autorange with 0."""
        if voltage_range == 0:
            self.port.write(f"SOURce{self.source_slot}:VOLTage:RANGe:AUTO 1")
        else:
            self.port.write(f"SOURce{self.source_slot}:VOLTage:RANGe:AUTO 0")
            self.port.write(f"SOURce{self.source_slot}:VOLTage:RANGe:DC {voltage_range}")

    @command
    def set_amplitude(self, voltage: Annotated[Volts, Range(-10.0, 10.0)]) -> None:
        """Set the source voltage (peak amplitude) in V; refused outside the voltage output limits."""
        if not self.voltage_limit_low <= voltage <= self.voltage_limit_high:
            msg = (
                f"The voltage {voltage} V is outside the voltage output limits "
                f"{self.voltage_limit_low} V to {self.voltage_limit_high} V."
            )
            raise ValueError(msg)
        self.port.write(f"SOURce{self.source_slot}:VOLTage:LEVel:AMPLitude:PEAK {voltage}")

    @command
    def set_dark_mode(self, dark_mode: bool) -> None:
        """Switch the LEDs of the source module off (True) or on (False)."""
        self.port.write(f"SOURce{self.source_slot}:DMODe {'1' if dark_mode else '0'}")

    # check_driver: ignore DC012 - checks the order of the two limits, which no annotation states
    @command
    def set_voltage_limits(
        self,
        voltage_limit_low: Annotated[Volts, Range(-10.0, 10.0)],
        voltage_limit_high: Annotated[Volts, Range(-10.0, 10.0)],
    ) -> None:
        """Set the low and the high software voltage output limit in V; the low one must be below the high one."""
        if voltage_limit_low >= voltage_limit_high:
            msg = (
                f"The low voltage output limit ({voltage_limit_low} V) must be smaller than "
                f"the high one ({voltage_limit_high} V)."
            )
            raise ValueError(msg)
        self.port.write(f"SOURce{self.source_slot}:VOLTage:LIMit:LOW {voltage_limit_low}")
        self.port.write(f"SOURce{self.source_slot}:VOLTage:LIMit:HIGH {voltage_limit_high}")
        self.voltage_limit_low = voltage_limit_low
        self.voltage_limit_high = voltage_limit_high

    @command
    def set_current_protection(self, current_protection: Amperes) -> None:
        """Set the current protection (compliance) of the source module in A; it must be greater than 0."""
        if current_protection <= 0:
            msg = f"The current protection must be greater than 0 A, not {current_protection} A."
            raise ValueError(msg)
        self.port.write(f"SOURce{self.source_slot}:CURRent:PROTection {current_protection}")

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output of the source module on (True) or off (False)."""
        self.port.write(f"SOURce{self.source_slot}:STATe {'1' if output else '0'}")

    @command
    def set_range_measure(self, current_range: Annotated[Amperes, Range(0.0, 0.1)]) -> None:
        """Set the current range of the measure module in A (0.1 down to 1e-9 in decades), or autorange with 0."""
        if current_range == 0:
            self.port.write(f"SENSe{self.measure_slot}:CURRent:RANGe:AUTO 1")
        else:
            self.port.write(f"SENSe{self.measure_slot}:CURRent:RANGe:AUTO 0")
            self.port.write(f"SENSe{self.measure_slot}:CURRent:RANGe {current_range}")

    @command
    def set_nplc(self, nplc: Nplc) -> None:
        """Set the averaging time of the measure module in number of power line cycles (0.01 to 600)."""
        self.port.write(f"SENSe{self.measure_slot}:NPLCycles {nplc}")

    @command(returns=("current",))
    def get_current(self) -> Amperes:
        """Measure the DC current in A; returns after settling and the averaging time. +inf on overload."""
        return self.convert_measurement(self.port.query(f"READ:SENS{self.measure_slot}:DC?"))

    @command(returns=("voltage",), reads="setpoint")
    def get_voltage_setpoint(self) -> Volts:
        """Read back the source voltage (peak amplitude) in V."""
        return self.convert_measurement(self.port.query(f"SOURce{self.source_slot}:VOLTage:LEVel:AMPLitude:PEAK?"))

    # --- helpers ---

    # check_driver: ignore DC004 - a check of initialize(), not a command
    def check_device(self) -> None:
        """Verify that a VS-10 is connected to the source slot and a CM-10 to the measure slot."""
        source_model = self.get_source_module_model()
        measure_model = self.get_measure_module_model()
        if "VS-10" not in source_model:
            msg = f"Source module on channel S{self.source_slot} is not a VS-10. Found: '{source_model}'"
            raise ValueError(msg)
        if "CM-10" not in measure_model:
            msg = f"Measure module on channel M{self.measure_slot} is not a CM-10. Found: '{measure_model}'"
            raise ValueError(msg)

    @staticmethod
    def convert_measurement(value_string: str) -> float:
        """Convert an M81 reading to float, mapping the SCPI sentinel values.

        The M81 uses two special values:
        * 9.90e37 -> measurement overload -> converted to +inf
        * 9.91e37 -> value invalid/settling -> converted to NaN
        """
        try:
            value = float(value_string)
        except (ValueError, TypeError):
            return float("nan")
        if value == OVERLOAD:
            return float("inf")
        if value == INVALID:
            return float("nan")
        return value
