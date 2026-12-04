# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: LakeShore M81 VS-10

"""SweepMe! Switch driver for the VS-10 voltage source module of the LakeShore M81-SSM."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Hertz = Annotated[float, Unit("Hz")]
Degrees = Annotated[float, Unit("°")]
VoltageRange = Annotated[Volts, Range(0.01, 10.0)]
VoltageLimit = Annotated[Volts, Range(-10.0, 10.0)]
Shape = Literal["DC", "SINusoid", "TRIangle", "SQUAre"]
SyncSource = Literal["S1", "S2", "S3"]

# Source channels of the M81; also the choices of the sync source
CHANNELS: list[str] = ["S1", "S2", "S3"]

SWEEP_MODES: list[str] = ["Amplitude in V", "Offset in V", "Frequency in Hz"]

# Source shapes of the VS-10; DC is only offered for amplitude sweeps
SHAPES: dict[str, str] = {
    "Sine": "SINusoid",
    "Triangle": "TRIangle",
    "Square": "SQUAre",
    "DC": "DC",
}

RANGE_MODES: list[str] = ["Auto", "Manual"]

# Voltage ranges of the VS-10 in V, used for the DC and the AC range
VOLTAGE_RANGES: dict[str, float] = {
    "10 V": 10.0,
    "1 V": 1.0,
    "100 mV": 0.1,
    "10 mV": 0.01,
}

# Frequency limit in Hz of the triangle and square shapes; sine waves reach 100 kHz
MAX_FREQUENCY_TRIANGLE_SQUARE = 5000.0


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def check_choice(options: list[str], key: str, label: str) -> str:
    """Return a GUI option that is used as it is, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {options}."
        raise ValueError(msg)
    return label


def to_number(parameters: dict[str, Any], key: str, default: float) -> float:
    """Return the GUI value of a number field as float, or raise a ValueError naming the field."""
    raw = parameters.get(key, default)
    try:
        return float(raw)
    except (ValueError, TypeError) as e:
        msg = f"{key} must be a number, not '{raw}'."
        raise ValueError(msg) from e


def to_optional_number(parameters: dict[str, Any], key: str) -> float | None:
    """Return the GUI value of an optional number field as float, or None if the field is empty."""
    raw = parameters.get(key)
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    return to_number(parameters, key, 0.0)


class Device(EmptyDevice):
    """SweepMe! Switch driver for the VS-10 voltage source module of the LakeShore M81-SSM.

    Sweeps the amplitude, the offset or the frequency of a DC, sine, triangle or square output.
    """

    def __init__(self) -> None:
        """Initialize driver parameters."""
        super().__init__()

        self.shortname = "M81 VS-10"

        self.variables = ["Voltage RMS", "Voltage Peak", "Frequency", "Offset"]
        self.units = ["V", "V", "Hz", "V"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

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

        # Parameters set via the GUI, converted in configure()
        self.gui_parameters: dict[str, Any] = {}
        self.slot: str = ""  # source channel number "1", "2" or "3"
        self.port_string: str = ""
        self.sweep_mode: str = "Amplitude in V"
        self.shape: str = "DC"  # SCPI spelling; the power-on default of the module
        self.autorange: bool = True
        self.dc_voltage_range: float = 10.0
        self.ac_voltage_range: float = 10.0
        self.amplitude: float = 0.0  # peak amplitude in V
        self.offset: float = 0.0  # DC offset in V, also kept by set_offset for the check of set_amplitude
        self.frequency: float = 11.0  # in Hz, the power-on default
        self.duty: float = 0.5  # duty cycle of triangle and square shapes
        self.sync_enabled: bool = False
        self.sync_source: str = "S1"
        self.sync_phase: float = 0.0  # in degrees
        self.voltage_limit_low: float | None = None  # None: not set by the driver
        self.voltage_limit_high: float | None = None
        self.current_protection: float | None = None  # in A; None: not set by the driver
        self.dark_mode: bool = False

        # Read-back values
        self.peak_read: float = float("nan")
        self.rms_read: float = float("nan")
        self.offset_read: float = float("nan")
        self.frequency_read: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return a dictionary of GUI fields and defaults depending on the current parameters."""
        sweep_mode = parameters.get("SweepMode", "")
        shape = parameters.get("Shape", "")

        gui_parameters: dict[str, Any] = {
            "Channel": list(CHANNELS),
            "SweepMode": list(SWEEP_MODES),
        }
        if sweep_mode != "Amplitude in V":
            gui_parameters["Amplitude in V"] = 0.0

        # DC is not meaningful for offset or frequency sweeps
        gui_parameters["Shape"] = [label for label in SHAPES if label != "DC" or sweep_mode == "Amplitude in V"]
        gui_parameters["Range mode"] = list(RANGE_MODES)

        if shape and shape != "DC":
            if sweep_mode != "Offset in V":
                gui_parameters["Offset in V"] = 0.0
            if sweep_mode != "Frequency in Hz" and not parameters.get("Sync", False):
                # a synchronized output takes the frequency of its sync source
                gui_parameters["Frequency in Hz"] = 11.0
            if shape in ("Square", "Triangle"):
                gui_parameters["Duty"] = 0.5

        if parameters.get("Range mode", "Auto") == "Manual":
            # DC and AC ranges are set independently
            gui_parameters["Manual DC range limit"] = list(VOLTAGE_RANGES)
            if shape != "DC":
                gui_parameters["Manual AC range limit"] = list(VOLTAGE_RANGES)

        gui_parameters[" "] = None  # empty line
        gui_parameters["Optional advanced settings"] = None
        gui_parameters["Current protection in mA"] = 100.0
        gui_parameters["High output limit in V"] = 10.0
        gui_parameters["Low output limit in V"] = -10.0
        if shape != "DC":
            gui_parameters["Sync"] = False
            if parameters.get("Sync", False):
                gui_parameters["Sync source"] = list(CHANNELS)
                gui_parameters["Sync phase in degree"] = 0.0
        gui_parameters["Turn off LED"] = False

        return gui_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters

        channel = str(parameters.get("Channel", "")).strip()
        self.slot = channel[1] if channel.lower() in ("s1", "s2", "s3") else ""
        self.port_string = parameters.get("Port", "")

        self.shortname = f"VS-10 @ S{self.slot}"

        # Returned variables depend on the shape
        shape = parameters.get("Shape", "Sine")
        if shape == "DC":
            self.variables = ["Voltage"]
            self.units = ["V"]
        elif shape == "Sine":
            self.variables = ["Voltage RMS", "Voltage Peak", "Frequency", "Offset"]
            self.units = ["V", "V", "Hz", "V"]
        else:
            self.variables = ["Voltage Peak", "Frequency", "Offset"]
            self.units = ["V", "Hz", "V"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    # --- semantic standard functions called by SweepMe! during a measurement ---

    def initialize(self) -> None:
        """Check channel selection and connected module, then load the module defaults."""
        if not self.slot:
            msg = "Please give a correct channel number (S1, S2 or S3)."
            raise ValueError(msg)
        self.check_device()
        self.preset()  # reset module to power-on defaults

    def configure(self) -> None:
        """Convert and check the GUI values, then write them to the instrument."""
        self.convert_gui_parameters()
        self.convert_limit_parameters()

        # Ranging: AC and DC ranges (Auto or Manual)
        self.set_voltage_autorange(self.autorange)
        if not self.autorange:
            self.set_dc_voltage_range(self.dc_voltage_range)
            if self.shape != "DC":
                self.set_ac_voltage_range(self.ac_voltage_range)

        self.set_shape(self.shape)
        if self.shape in ("TRIangle", "SQUAre"):
            self.set_duty(self.duty)

        # Sync is only valid for non-DC shapes and switched off for DC
        self.set_sync(self.sync_enabled)
        if self.sync_enabled:
            self.set_sync_source(self.sync_source)
            self.set_sync_phase(self.sync_phase)

        # Voltage limits and current protection; an empty field keeps the preset (+-10 V, 100 mA)
        if self.voltage_limit_low is not None:
            self.set_low_voltage_limit(self.voltage_limit_low)
        if self.voltage_limit_high is not None:
            self.set_high_voltage_limit(self.voltage_limit_high)
        if self.current_protection is not None:
            self.set_current_protection(self.current_protection)
        self.set_dark_mode(self.dark_mode)

        # The swept quantity starts at 0, the sweep value is set in apply()
        self.set_amplitude(self.amplitude)
        self.set_offset(self.offset)
        if self.sweep_mode != "Frequency in Hz" and self.shape != "DC" and not self.sync_enabled:
            self.set_frequency(self.frequency)

    def poweron(self) -> None:
        """Switch the output on."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the output off."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the new sweep value."""
        value = float(self.value)
        if self.sweep_mode == "Amplitude in V":
            self.set_amplitude(value)
        elif self.sweep_mode == "Frequency in Hz":
            self.set_frequency(value)
        elif self.sweep_mode == "Offset in V":
            self.set_offset(value)

    # check_driver: ignore DC014 - the amplitude query is split over measure and read_result as in the original
    # driver, so that other instruments measure in between; get_amplitude sends it in one call
    def measure(self) -> None:
        """Request the applied peak amplitude."""
        self.port.write(f"SOURce{self.slot}:VOLTage:LEVel:AMPLitude:PEAK?")

    def read_result(self) -> None:
        """Read the applied amplitude, and for non-DC shapes offset, frequency and (sine) RMS amplitude."""
        self.peak_read = self.to_float(self.port.read())
        if self.shape != "DC":
            self.offset_read = self.get_offset()
            self.frequency_read = self.get_frequency()
            if self.shape == "SINusoid":
                self.rms_read = self.get_rms_amplitude()

    def call(self) -> list[float]:
        """Return the read-back values in the order of self.variables."""
        if self.shape == "DC":
            return [self.peak_read]
        if self.shape == "SINusoid":
            return [self.rms_read, self.peak_read, self.frequency_read, self.offset_read]
        return [self.peak_read, self.frequency_read, self.offset_read]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # The commands act on the source channel selected in the GUI field 'Channel'.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the M81 (*IDN?)."""
        return self.port.query("*IDN?")

    @command(returns=("module_model",), reads="state")
    def get_module_model(self) -> str:
        """Return the model of the module connected to the selected source channel."""
        return self.port.query(f"SOURce{self.slot}:MODel?")

    @command
    def preset(self) -> None:
        """Reset all settings of the module to their power-on defaults."""
        self.port.write(f"SOURce{self.slot}:PRESet")

    @command
    def set_voltage_autorange(self, voltage_autorange: bool) -> None:
        """Switch the automatic selection of the DC and AC voltage ranges on or off."""
        self.port.write(f"SOURce{self.slot}:VOLTage:RANGe:AUTO {1 if voltage_autorange else 0}")

    @command
    def set_dc_voltage_range(self, dc_voltage_range: VoltageRange) -> None:
        """Set the DC voltage range in V (10, 1, 0.1 or 0.01), used while autorange is off."""
        self.port.write(f"SOURce{self.slot}:VOLTage:RANGe:DC {dc_voltage_range}")

    @command
    def set_ac_voltage_range(self, ac_voltage_range: VoltageRange) -> None:
        """Set the AC voltage range in V (10, 1, 0.1 or 0.01), used while autorange is off."""
        self.port.write(f"SOURce{self.slot}:VOLTage:RANGe:AC {ac_voltage_range}")

    @command
    def set_shape(self, shape: Shape) -> None:
        """Set the shape of the output: DC, SINusoid, TRIangle or SQUAre."""
        self.port.write(f"SOURce{self.slot}:FUNCtion:SHAPe {shape}")
        self.shape = shape

    @command
    def set_duty(self, duty: Annotated[float, Range(0.0, 1.0)]) -> None:
        """Set the duty cycle of the triangle and square shapes; 0 and 1 give a constant output."""
        self.port.write(f"SOURce{self.slot}:DCYCle {duty}")

    @command
    def set_sync(self, sync: bool) -> None:
        """Synchronize the output to the sync source (True) or run it on its own frequency (False)."""
        self.port.write(f"SOURce{self.slot}:SYNChronize:STATe {'1' if sync else '0'}")
        self.sync_enabled = sync

    @command
    def set_sync_source(self, sync_source: SyncSource) -> None:
        """Select the source channel the output is synchronized to, a channel other than this VS-10."""
        if sync_source == f"S{self.slot}":
            msg = f"The sync source must be a different channel than the VS-10 itself (S{self.slot})."
            raise ValueError(msg)
        self.port.write(f"SOURce{self.slot}:SYNChronize:SOURce {sync_source}")
        self.sync_source = sync_source

    @command
    def set_sync_phase(self, sync_phase: Annotated[Degrees, Range(-360.0, 360.0)]) -> None:
        """Set the phase shift in degrees between the output and the sync source."""
        self.port.write(f"SOURce{self.slot}:SYNChronize:PHASe {sync_phase}")

    @command
    def set_low_voltage_limit(self, low_voltage_limit: VoltageLimit) -> None:
        """Set the low voltage output limit in V; for non-DC shapes it applies to offset minus amplitude."""
        self.port.write(f"SOURce{self.slot}:VOLTage:LIMit:LOW {low_voltage_limit}")
        self.voltage_limit_low = low_voltage_limit

    @command
    def set_high_voltage_limit(self, high_voltage_limit: VoltageLimit) -> None:
        """Set the high voltage output limit in V; for non-DC shapes it applies to offset plus amplitude."""
        self.port.write(f"SOURce{self.slot}:VOLTage:LIMit:HIGH {high_voltage_limit}")
        self.voltage_limit_high = high_voltage_limit

    @command
    def set_current_protection(self, current_protection: Annotated[Amperes, Range(0.0, 0.1)]) -> None:
        """Set the DC current protection level in A; it does not limit AC components above 100 Hz."""
        self.port.write(f"SOURce{self.slot}:CURRent:PROTection {current_protection}")

    @command
    def set_dark_mode(self, dark_mode: bool) -> None:
        """Switch the LEDs of the module off (True) or on (False)."""
        self.port.write(f"SOURce{self.slot}:DMODe {'1' if dark_mode else '0'}")

    @command
    def set_amplitude(self, amplitude: Volts) -> None:
        """Set the peak amplitude in V; refused if amplitude and offset exceed the voltage limits set by the driver."""
        low = self.voltage_limit_low
        high = self.voltage_limit_high
        if (low is not None and low > -abs(amplitude) + self.offset) or (
            high is not None and high < abs(amplitude) + self.offset
        ):
            msg = (
                f"The output (amplitude {amplitude} V, offset {self.offset} V) must be within the voltage limits "
                f"({low} V to {high} V)."
            )
            raise ValueError(msg)
        self.port.write(f"SOURce{self.slot}:VOLTage:LEVel:AMPLitude:PEAK {amplitude}")

    @command
    def set_offset(self, offset: Volts) -> None:
        """Set the DC offset in V."""
        self.port.write(f"SOURce{self.slot}:VOLTage:LEVel:OFFSet {offset}")
        self.offset = offset

    @command
    def set_frequency(self, frequency: Annotated[Hertz, Range(0.0001, 100000.0)]) -> None:
        """Set the frequency in Hz, up to 100 kHz for sine and 5 kHz for triangle and square shapes."""
        if self.shape in ("TRIangle", "SQUAre") and frequency > MAX_FREQUENCY_TRIANGLE_SQUARE:
            msg = f"The frequency must be between 0.1 mHz and 5 kHz for triangle and square shapes, not {frequency} Hz."
            raise ValueError(msg)
        if self.sync_enabled:
            msg = "The frequency cannot be set while the output is synchronized, it follows the sync source."
            raise ValueError(msg)
        self.port.write(f"SOURce{self.slot}:FREQuency:FIXed {frequency}")

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output on (True) or off (False)."""
        self.port.write(f"SOURce{self.slot}:STATe {1 if output else 0}")

    @command(returns=("amplitude",), reads="setpoint")
    def get_amplitude(self) -> Volts:
        """Return the applied peak amplitude in V (NaN if the answer is no number)."""
        return self.to_float(self.port.query(f"SOURce{self.slot}:VOLTage:LEVel:AMPLitude:PEAK?"))

    @command(returns=("rms_amplitude",), reads="setpoint")
    def get_rms_amplitude(self) -> Volts:
        """Return the applied RMS amplitude in V (NaN if the answer is no number)."""
        return self.to_float(self.port.query(f"SOURce{self.slot}:VOLTage:LEVel:AMPLitude:RMS?"))

    @command(returns=("offset",), reads="setpoint")
    def get_offset(self) -> Volts:
        """Return the applied DC offset in V (NaN if the answer is no number)."""
        return self.to_float(self.port.query(f"SOURce{self.slot}:VOLTage:LEVel:OFFSet?"))

    @command(returns=("frequency",), reads="setpoint")
    def get_frequency(self) -> Hertz:
        """Return the frequency in Hz; while synchronized, the frequency of the sync source."""
        slot = self.sync_source[1] if self.sync_enabled else self.slot
        return self.to_float(self.port.query(f"SOURce{slot}:FREQuency?"))

    # --- helpers ---

    def convert_gui_parameters(self) -> None:
        """Convert and check the sweep mode, shape, ranges and waveform values (called first in configure)."""
        parameters = self.gui_parameters

        self.sweep_mode = check_choice(SWEEP_MODES, "SweepMode", parameters.get("SweepMode", "Amplitude in V"))
        self.shape = lookup(SHAPES, "Shape", parameters.get("Shape", "Sine"))

        self.autorange = check_choice(RANGE_MODES, "Range mode", parameters.get("Range mode", "Auto")) == "Auto"
        if not self.autorange:
            self.dc_voltage_range = lookup(
                VOLTAGE_RANGES,
                "Manual DC range limit",
                parameters.get("Manual DC range limit", "10 V"),
            )
            if self.shape != "DC":
                self.ac_voltage_range = lookup(
                    VOLTAGE_RANGES,
                    "Manual AC range limit",
                    parameters.get("Manual AC range limit", "10 V"),
                )

        # The swept quantity starts at 0
        self.amplitude = 0.0
        if self.sweep_mode != "Amplitude in V":
            self.amplitude = to_number(parameters, "Amplitude in V", 0.0)
        self.offset = 0.0
        if self.shape != "DC" and self.sweep_mode != "Offset in V":
            self.offset = to_number(parameters, "Offset in V", 0.0)
        if self.shape in ("TRIangle", "SQUAre"):
            self.duty = to_number(parameters, "Duty", 0.5)

        self.sync_enabled = self.shape != "DC" and bool(parameters.get("Sync", False))
        if self.sync_enabled:
            if self.sweep_mode == "Frequency in Hz":
                msg = "A frequency sweep is not possible while the output is synchronized to a sync source."
                raise ValueError(msg)
            self.sync_source = check_choice(CHANNELS, "Sync source", parameters.get("Sync source", "S1"))
            self.sync_phase = to_number(parameters, "Sync phase in degree", 0.0)
        elif self.shape != "DC" and self.sweep_mode != "Frequency in Hz":
            self.frequency = to_number(parameters, "Frequency in Hz", 11.0)

    def convert_limit_parameters(self) -> None:
        """Convert and check the voltage limits, current protection and LED setting (called first in configure)."""
        parameters = self.gui_parameters

        self.voltage_limit_low = to_optional_number(parameters, "Low output limit in V")
        self.voltage_limit_high = to_optional_number(parameters, "High output limit in V")
        if (
            self.voltage_limit_low is not None
            and self.voltage_limit_high is not None
            and self.voltage_limit_high <= self.voltage_limit_low
        ):
            msg = (
                f"The high output limit ({self.voltage_limit_high} V) must be above the low output limit "
                f"({self.voltage_limit_low} V)."
            )
            raise ValueError(msg)
        current_protection_ma = to_optional_number(parameters, "Current protection in mA")
        self.current_protection = None if current_protection_ma is None else current_protection_ma / 1000

        self.dark_mode = bool(parameters.get("Turn off LED", False))

    # check_driver: ignore DC004 - a check of initialize(), not a command
    def check_device(self) -> None:
        """Verify that the module connected to the selected channel is a VS-10."""
        model = self.get_module_model()
        if "VS-10" not in model:
            msg = f"Device connected on channel S{self.slot} does not match this driver. Found: '{model}'"
            raise ValueError(msg)

    @staticmethod
    def to_float(answer: str) -> float:
        """Convert an answer of the M81 to float; NaN if it is no number."""
        try:
            return float(answer)
        except (ValueError, TypeError):
            return float("nan")
