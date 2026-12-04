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
# * Instrument: Keithley 590

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Volts = Annotated[float, Unit("V")]
Farads = Annotated[float, Unit("F")]
Siemens = Annotated[float, Unit("S")]
BiasVoltage = Annotated[Volts, Range(-20.0, 20.0)]
Averaging = Annotated[int, Range(1, 1350)]

FrequencyLabel = Literal["100kHz", "1MHz"]
MeasurementRange = Literal[
    "Auto",
    "2pF/2uS",
    "20pF/20uS",
    "200pF/200uS",
    "2nF",
    "R1 x 10",
    "R2 x 10",
    "R3 x 10",
    "R4 x 10",
    "Auto off",
    "20pF/200uS",
    "200pF/2mS",
    "2nF/20mS",
]
ReadingRate = Literal["1000 /s", "75 /s", "18 /s", "10 /s", "1 /s"]
TriggerMode = Literal["One-shot, talk"]

# Options of the GUI field Range; only the keys are used. Only "Auto" and, at 100 kHz, "2nF" are also keys of the range
# tables below, so every other option stops the run in configure (see doc/description.md, Known limitations).
RANGE_OPTIONS: dict[str, str] = {
    "Auto": "R0",
    "2pF": "2pF",  # only for 100kHz
    "20pF": "20pF",
    "200pF": "200pF",
    "2nF": "2nF",
    "20nF": "20nF",
}

# Range label -> range command, per measurement frequency
RANGES: dict[str, dict[str, str]] = {
    "100kHz": {
        "Auto": "R0",
        "2pF/2uS": "R1",
        "20pF/20uS": "R2",
        "200pF/200uS": "R3",
        "2nF": "R4",
        "R1 x 10": "R5",
        "R2 x 10": "R6",
        "R3 x 10": "R7",
        "R4 x 10": "R8",
        "Auto off": "R9",
    },
    "1MHz": {
        "Auto": "R0",
        "20pF/200uS": "R1",
        # "20pF/200uS": "R2",  # doubled?
        "200pF/2mS": "R3",
        "2nF/20mS": "R4",
        "Auto off": "R9",
    },
}

# Trigger label -> trigger command. Only the first mode is tested and used; the others are kept for reference:
# "Sweep, talk": "T0,1", "One-shot, GET": "T1,0", "Sweep, GET": "T1,1", "One-shot, X": "T2,0", "Sweep, X": "T2,1",
# "One-shot, external": "T3,0", "Sweep, external": "T3,1", "One-shot, front panel": "T4,0", "Sweep, front panel": "T4,1"
TRIGGER_MODES: dict[str, str] = {
    "One-shot, talk": "T0,0",
}

# Reading rate label -> reading rate command
READING_RATES: dict[str, str] = {
    "1000 /s": "S0",
    "75 /s": "S1",
    "18 /s": "S2",
    "10 /s": "S3",
    "1 /s": "S4",
}

# The value of the GUI field Frequency selecting 1 MHz, and the values that pass without a debug message
FREQUENCY_1MHZ = 1e9
FREQUENCY_VALUES = (1e8, 1e9)


class Device(EmptyDevice):
    """Driver for the Keithley 590 C-V analyzer."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.variables = ["Capacitance", "Conductance", "Voltage bias"]
        self.units = ["F", "S", "V"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_string: str = ""

        # GUI parameters, as given; configure() converts and checks them
        self.sweepmode: str = "None"
        self.bias_type: str = "Voltage bias in V:"
        self.bias_value_input: Any = 0.0
        self.frequency_input: Any = 1e8
        self.measure_range: str = "Auto"
        self.trigger: str = "One-shot, talk"
        self.reading_rate: str = "1000 /s"

        # Values that configure() converts the GUI parameters to
        self.bias_value: float = 0.0
        self.frequency: str = "100kHz"
        self.average: int = 1

        # The frequency last sent with set_frequency, which decides the meaning of the range commands
        self._frequency_set: str = "100kHz"

        # Measured values
        self.capacitance: float = 0.0
        self.conductance: float = 0.0
        self.measured_dc_bias: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Address": "15",
            "SweepMode": ["None", "Voltage bias in V"],
            "ValueTypeBias": ["Voltage bias in V:"],
            "ValueBias": 0.0,
            "Frequency": 1e8,
            "MyCrazyParameter": True,
            "Integration": list(READING_RATES),
            # No Average field: it is unclear whether averaging works without a voltage sweep
            "Range": list(RANGE_OPTIONS),
            "Trigger": list(TRIGGER_MODES),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections of the GUI."""
        self.port_string = parameters.get("Port", "")

        self.sweepmode = parameters.get("SweepMode", "None")
        self.bias_type = parameters.get("ValueTypeBias", "Voltage bias in V:")
        self.bias_value_input = parameters.get("ValueBias", 0.0)
        self.frequency_input = parameters.get("Frequency", 1e8)
        self.reading_rate = parameters.get("Integration", "1000 /s")
        self.measure_range = parameters.get("Range", "Auto")
        self.trigger = parameters.get("Trigger", "One-shot, talk")

    def initialize(self) -> None:
        """Enable remote control."""
        self.enable_remote()

    def configure(self) -> None:
        """Check the GUI values, then set frequency, range, zero, trigger, reading rate, data format and bias."""
        try:
            self.bias_value = float(self.bias_value_input)
        except ValueError as e:
            msg = f"ValueBias must be a number, not '{self.bias_value_input}'."
            raise ValueError(msg) from e

        try:
            frequency = float(self.frequency_input)
        except ValueError as e:
            msg = f"Frequency must be a number, not '{self.frequency_input}'."
            raise ValueError(msg) from e

        if frequency not in FREQUENCY_VALUES:
            debug(f"Keithley 590: Frequency {frequency} is neither 1E8 nor 1E9, the driver measures at 100 kHz.")
        self.frequency = "1MHz" if frequency == FREQUENCY_1MHZ else "100kHz"

        if self.reading_rate not in READING_RATES:
            msg = f"Integration '{self.reading_rate}' is not supported. Choose one of {', '.join(READING_RATES)}."
            raise ValueError(msg)

        if self.trigger not in TRIGGER_MODES:
            msg = f"Trigger '{self.trigger}' is not supported. Choose one of {', '.join(TRIGGER_MODES)}."
            raise ValueError(msg)

        self.average = 1  # add an Average GUI field and read it here if averaging is needed without a sweep
        self._verify_average_setting()

        self.set_frequency(self.frequency)

        # Checked after the frequency was sent, as in earlier versions of the driver
        if self.measure_range not in RANGES[self.frequency]:
            msg = f"Range {self.measure_range} not available for frequency {self.frequency}."
            raise ValueError(msg)
        self.set_range(self.measure_range)

        self.set_zero_on(True)
        self.set_trigger_mode_and_source(self.trigger)
        self.set_reading_rate(self.reading_rate)

        # No setting of model via O0 command needed
        # Data is always stored and transmitted in parallel form. Conversion is only done when buffer data is displayed.
        self.set_data_format()

        # The option of ValueTypeBias ends with a colon, so this condition is never met (see doc/description.md)
        if self.bias_type == "Voltage bias in V":
            self.set_bias_on(True)
            self.set_voltage(self.bias_value, averaging=self.average)

    def unconfigure(self) -> None:
        """Switch the bias and the zero correction off."""
        self.set_bias_on(False)
        self.set_zero_on(False)

    def apply(self) -> None:
        """Set the bias voltage when it is swept."""
        if self.sweepmode == "Voltage bias in V":
            self.set_voltage(float(self.value), averaging=self.average)

    def measure(self) -> None:
        """Trigger a measurement and read capacitance, conductance and DC bias."""
        # Trigger a measurement (otherwise it will cause trigger overrun after 3 points)
        self.trigger_one_shot()
        self.capacitance, self.conductance, self.measured_dc_bias = self.get_capacitance_conductance_voltage()

    def call(self) -> tuple[float, float, float]:
        """Return the measured values."""
        return self.capacitance, self.conductance, self.measured_dc_bias

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands, see manual 4-19 for more commands. Each command ends with X, which makes the instrument
    # execute the commands it received.

    @command
    def enable_remote(self) -> None:
        """Send "RENX" to put the instrument into remote mode."""
        self.port.write("RENX")

    @command
    def set_frequency(self, frequency: FrequencyLabel) -> None:
        """Set the measurement frequency (F0: 100 kHz, F1: 1 MHz)."""
        command_string = "F0X" if frequency == "100kHz" else "F1X"
        self.port.write(command_string)
        self._frequency_set = frequency

    @command
    def set_range(self, measurement_range: MeasurementRange) -> None:
        """Set the measurement range; the ranges available depend on the frequency set last."""
        ranges = RANGES[self._frequency_set]
        if measurement_range not in ranges:
            msg = (
                f"Range {measurement_range} not available for frequency {self._frequency_set}. "
                f"Choose one of {', '.join(ranges)}."
            )
            raise ValueError(msg)
        self.port.write(f"{ranges[measurement_range]}X")

    @command
    def set_reading_rate(self, reading_rate: ReadingRate) -> None:
        """Set the reading rate; sent as "SS<n>X" as in earlier versions of the driver (see doc/description.md)."""
        self.port.write(f"S{READING_RATES[reading_rate]}X")

    @command
    def set_trigger_mode_and_source(self, trigger: TriggerMode) -> None:
        """Set trigger mode and source; sent as "TT<n>,<m>X" as in earlier versions (see doc/description.md)."""
        self.port.write(f"T{TRIGGER_MODES[trigger]}X")

    @command
    def trigger_one_shot(self) -> None:
        """Set one-shot trigger on talk (T0,0), which also re-arms the trigger for the next reading."""
        self.port.write("T0,0X")

    @command
    def set_zero_on(self, zero_on: bool = True) -> None:
        """Switch the zero correction on or off.

        When switched on, the instrument takes a reading, stores it as baseline and subtracts it from the following
        readings.
        """
        self.port.write("Z1X" if zero_on else "Z0X")

    @command
    def set_voltage(self, voltage: BiasVoltage, averaging: Averaging = 1) -> None:
        """Set the DC bias voltage (V,,,<voltage>,<averaging>); the smallest step is 5 mV.

        The commas skip the start, stop and step values of a sweep waveform.
        """
        self.port.write(f"V,,,{voltage},{averaging}X")

    @command
    def set_bias_on(self, bias_on: bool = True) -> None:
        """Switch the bias voltage on or off."""
        self.port.write("N1X" if bias_on else "N0X")

    @command
    def set_data_format(self) -> None:
        """Set the data format G0: prefix on, suffix off, one reading.

        The prefix gives the type of the data, e.g. NTPK: N normal or Z zeroed; T triple C, G, V (or C, G, V, Z 1/C^2,
        R C/Cp, D, N, C); S series or P parallel model; K 100 kHz, M 1 MHz or D disconnect. The suffix (G1, G2, G4, G5)
        is the buffer location, G3 to G5 send multiple readings.
        """
        self.port.write("G0X")

    @command
    def set_filter_on(self, filter_on: bool = True) -> None:
        """Switch the filter on or off; not used by the driver."""
        self.port.write("P1X" if filter_on else "P0X")

    @command(returns=("capacitance", "conductance", "voltage"))
    def get_capacitance_conductance_voltage(self) -> tuple[Farads, Siemens, Volts]:
        """Read capacitance, conductance and DC bias voltage from the A/D converter (B0)."""
        # The answer has the format NTPK 1.23E+0, 4.56E+0, 7.89E+0; the first 4 characters are the prefix.
        answer = self.port.query("B0X").split(",")
        return float(answer[0][4:]), float(answer[1]), float(answer[2])

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _verify_average_setting(self) -> None:
        """Check if the average setting is within limits."""
        if self.average < 1:
            msg = f"Average must be at least 1, not {self.average}."
            raise ValueError(msg)

        if self.average > 450 and self.reading_rate != "1000 /s":  # noqa: PLR2004
            msg = f"Average {self.average} is too high. Maximum is 450 for reading rate < 1000/s."
            raise ValueError(msg)

        if self.average > 1350 and self.reading_rate == "1000 /s":  # noqa: PLR2004
            msg = f"Average {self.average} is too high. Maximum is 1350 for reading rate of 1000/s."
            raise ValueError(msg)

    def _set_waveform(self) -> None:
        """Set the waveform for voltage sweeps. Currently not used; the values are fixed."""
        # Possible modes:
        # 0 DC, 1 Single Staircase, 2 Dual Staircase, 3 Pulse Train, 4 External bias source
        waveform = 1
        start = 1  # s
        stop = 10
        step = 0.1
        self.port.write(f"W {waveform},{start},{stop},{step}X")
