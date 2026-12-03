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
# * Module: Logger
# * Instrument: LakeShore M81 VM-10

"""SweepMe! Logger driver for the VM-10 voltage measure module of the LakeShore M81-SSM."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Label, Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Ohms = Annotated[float, Unit("Ohm")]
Nplc = Annotated[float, Label("Averaging time in NPLC"), Range(0.01, 600.0)]
MeasurementMode = Literal["DC", "AC"]
InputConfiguration = Literal["AB", "A", "GROund"]
Coupling = Literal["DC", "AC"]
CornerFrequency = Literal["NONE", "F10", "F30", "F100", "F300", "F1000", "F3000", "F10000"]
Rolloff = Literal[6, 12]
FilterOptimization = Literal["NOISe", "REServe"]
ResistanceSource = Literal["S1", "S2", "S3", "M1", "M2", "M3"]

# Measurement modes of the VM-10 supported by this Logger driver
MODES: list[str] = ["DC", "AC"]

# Voltage ranges of the VM-10 in V; 0.0 stands for autorange
VOLTAGE_RANGES: dict[str, float] = {
    "Auto": 0.0,
    "10 V": 10.0,
    "1 V": 1.0,
    "100 mV": 0.1,
    "10 mV": 0.01,
}

# Input configurations of the VM-10
INPUT_CONFIGURATIONS: dict[str, str] = {
    "A-B": "AB",
    "A": "A",
    "Ground": "GROund",
}

# Corner frequency options for the analog input high/low pass filters
CUTOFF_FREQUENCIES: dict[str, str] = {
    "None": "NONE",
    "10 Hz": "F10",
    "30 Hz": "F30",
    "100 Hz": "F100",
    "300 Hz": "F300",
    "1 kHz": "F1000",
    "3 kHz": "F3000",
    "10 kHz": "F10000",
}

# Rolloff options for the analog input high/low pass filters
FILTER_ROLLOFFS: dict[str, int] = {"6 dB/oct": 6, "12 dB/oct": 12}

# Analog input filter optimization modes
FILTER_OPTIMIZATIONS: dict[str, str] = {
    "Lowest noise": "NOISe",
    "Highest reserve": "REServe",
}

RESISTANCE_SOURCES: list[str] = ["S1", "S2", "S3", "M1", "M2", "M3"]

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


class Device(EmptyDevice):
    """SweepMe! Logger driver for the VM-10 voltage measure module of the LakeShore M81-SSM.

    Supports DC and AC (RMS/peak) voltage measurements. For phase-sensitive detection at a reference frequency, use a
    LockIn driver instead.
    """

    def __init__(self) -> None:
        """Initialize driver parameters."""
        super().__init__()

        self.shortname = "M81 VM-10"

        self.variables = ["Voltage DC", "Resistance"]
        self.units = ["V", "Ohm"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_types = ["COM", "GPIB", "TCPIP", "SOCKET"]

        self.port_properties = {
            "baudrate": 921600,  # fixed baud rate of the M81 USB serial interface
            "EOL": "\n",
            # READ queries block until settling + averaging time are finished.
            # The maximum averaging time is 600 NPLC = 12 s at 50 Hz.
            "timeout": 30,
            "TCPIP_EOLwrite": "\n",
            "TCPIP_EOLread": "\n",
            "SOCKET_EOLwrite": "\n",
            "SOCKET_EOLread": "\n",
        }

        # Measurement parameters set via the GUI
        self.gui_parameters: dict[str, Any] = {}
        self.slot: str = ""  # measure channel number "1", "2", or "3"
        self.port_string: str = ""
        self.mode: str = "DC"
        self.range: float = 0.0  # 0.0 = autorange
        self.nplc: float = 1.0  # averaging time in number of power line cycles
        self.input_config: str = "AB"
        self.coupling: str = "DC"
        self.include_peaks: bool = False
        self.resistance_source: str = "S1"  # partner module for calculated resistance (DC mode)
        self.filter_on: bool = False
        self.filter_optimization: str = "NOISe"
        self.lowpass_corner: str = "NONE"
        self.lowpass_rolloff: int = 6
        self.highpass_corner: str = "NONE"
        self.highpass_rolloff: int = 6
        self.darkmode: bool = False

        # Result parameters
        self.results: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return a dictionary of GUI fields and defaults depending on the current parameters."""
        mode = parameters.get("Mode", "DC")

        gui_parameters: dict[str, Any] = {
            "Channel": ["M1", "M2", "M3"],  # physical measure channels of the M81
            "Mode": MODES,
            "Range": list(VOLTAGE_RANGES),
            "Averaging time (NPLC)": 1.0,
            "Input configuration": list(INPUT_CONFIGURATIONS),
            "Coupling": ["DC", "AC"],
        }

        if mode == "AC":
            # Peak detection is only meaningful for AC signals
            gui_parameters["Include peak values"] = False
        else:
            # Calculated resistance: pair this VM-10 with a current-type module.
            # DC excitation requires DC measure mode, so it is only offered here.
            # The instrument always has a resistance source selected (default S1).
            gui_parameters["Resistance source"] = RESISTANCE_SOURCES

        gui_parameters[" "] = None  # empty line
        gui_parameters["Analog input filter"] = False
        if parameters.get("Analog input filter"):
            gui_parameters["Filter optimization"] = list(FILTER_OPTIMIZATIONS)
            gui_parameters["Low pass corner frequency"] = list(CUTOFF_FREQUENCIES)
            gui_parameters["Low pass rolloff"] = list(FILTER_ROLLOFFS)
            if mode == "AC":
                # A hardware high pass would remove the DC component and falsify DC readings
                gui_parameters["High pass corner frequency"] = list(CUTOFF_FREQUENCIES)
                gui_parameters["High pass rolloff"] = list(FILTER_ROLLOFFS)

        gui_parameters["  "] = None  # empty line
        gui_parameters["Turn off LED"] = False
        return gui_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters

        channel = str(parameters.get("Channel", ""))
        if channel.strip().lower() in ("m1", "m2", "m3"):
            self.slot = channel.strip()[1]  # e.g. "1" for "M1"
        else:
            self.slot = ""

        self.port_string = parameters.get("Port", "")
        self.mode = parameters.get("Mode", "DC")
        self.include_peaks = bool(parameters.get("Include peak values", False))

        self.shortname = f"VM-10 @ M{self.slot}"

        # Returned variables depend on the mode
        if self.mode == "AC":
            self.variables = ["Voltage RMS", "Voltage DC"]
            self.units = ["V", "V"]
            if self.include_peaks:
                self.variables += ["Voltage Positive Peak", "Voltage Negative Peak", "Voltage Peak-Peak"]
                self.units += ["V", "V", "V"]
        else:
            self.variables = ["Voltage DC", "Resistance"]
            self.units = ["V", "Ohm"]
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    # --- semantic standard functions called by SweepMe! during a measurement ---

    def initialize(self) -> None:
        """Check channel selection and connected module, then load the module defaults."""
        if not self.slot:
            msg = "Please give a correct channel number (M1, M2 or M3)."
            raise ValueError(msg)
        self.check_device()
        self.preset()  # reset module to power-on defaults

    def configure(self) -> None:
        """Convert and check the GUI values, then write them to the instrument."""
        parameters = self.gui_parameters
        if self.mode not in MODES:
            msg = f"Mode '{self.mode}' is not supported. Choose one of {MODES}."
            raise ValueError(msg)
        self.range = lookup(VOLTAGE_RANGES, "Range", parameters.get("Range", "Auto"))
        self.input_config = lookup(
            INPUT_CONFIGURATIONS,
            "Input configuration",
            parameters.get("Input configuration", "A-B"),
        )
        self.coupling = parameters.get("Coupling", "DC")
        # Calculated DC resistance is only available in DC mode
        self.resistance_source = str(parameters.get("Resistance source", "S1"))
        try:
            self.nplc = float(parameters.get("Averaging time (NPLC)", 1.0))
        except (ValueError, TypeError) as e:
            msg = f"The averaging time (NPLC) must be a number, not '{parameters.get('Averaging time (NPLC)')}'."
            raise ValueError(msg) from e

        self.filter_on = bool(parameters.get("Analog input filter", False))
        if self.filter_on:
            self.filter_optimization = lookup(
                FILTER_OPTIMIZATIONS,
                "Filter optimization",
                parameters.get("Filter optimization", "Lowest noise"),
            )
            self.lowpass_corner = lookup(
                CUTOFF_FREQUENCIES,
                "Low pass corner frequency",
                parameters.get("Low pass corner frequency", "None"),
            )
            self.lowpass_rolloff = lookup(
                FILTER_ROLLOFFS,
                "Low pass rolloff",
                parameters.get("Low pass rolloff", "6 dB/oct"),
            )
            if self.mode == "AC":
                self.highpass_corner = lookup(
                    CUTOFF_FREQUENCIES,
                    "High pass corner frequency",
                    parameters.get("High pass corner frequency", "None"),
                )
                self.highpass_rolloff = lookup(
                    FILTER_ROLLOFFS,
                    "High pass rolloff",
                    parameters.get("High pass rolloff", "6 dB/oct"),
                )
            else:
                self.highpass_corner = "NONE"
        self.darkmode = bool(parameters.get("Turn off LED", False))

        self.set_mode(self.mode)
        self.set_input_configuration(self.input_config)
        self.set_coupling(self.coupling)
        # set filters before range: the range limits depend on them
        self.set_analog_filter(self.filter_on)
        if self.filter_on:
            self.set_filter_optimization(self.filter_optimization)
            self.set_lowpass_filter(self.lowpass_corner, self.lowpass_rolloff)
            self.set_highpass_filter(self.highpass_corner, self.highpass_rolloff)
        self.set_range(self.range)
        self.set_nplc(self.nplc)
        if self.mode == "DC":
            # calculated DC resistance is only used in DC mode
            self.set_resistance_source(self.resistance_source)
        self.set_dark_mode(self.darkmode)

    # check_driver: ignore DC014 - the READ query is split over measure and read_result, so that other instruments
    # measure while the M81 settles and averages; get_dc_voltage and get_rms_and_dc_voltage send it in one call
    def measure(self) -> None:
        """Trigger a new reading; the query returns after settling and the averaging time (NPLC)."""
        if self.mode == "AC":
            specifiers = f"MRMS,{self.slot},MDC,{self.slot}"
            if self.include_peaks:
                specifiers += f",MPPeak,{self.slot},MNPeak,{self.slot},MPTPeak,{self.slot}"
            # READ? acquires a fresh, time-synchronized reading of all requested values
            self.port.write(f"READ? {specifiers}")
        else:
            self.port.write(f"READ:SENSe{self.slot}:DC?")

    def read_result(self) -> None:
        """Read the acquired values from the instrument."""
        # The calculated resistance is queried separately and is not part of the READ response
        expected = len(self.variables) - (1 if self.mode == "DC" else 0)
        response = self.port.read().split(",")
        if len(response) != expected:
            msg = (
                f"Unexpected response length: expected {expected} values, "
                f"received {len(response)}: '{','.join(response)}'"
            )
            raise ValueError(msg)
        self.results = [self.convert_measurement(value) for value in response]

        if self.mode == "DC":
            # Calculated DC resistance from this module and the selected resistance source.
            # Returns NaN if the pairing is incompatible or a module reports an error.
            self.results.append(self.get_resistance())

    def call(self) -> list[float]:
        """Return the measurement results in the order of self.variables."""
        return self.results

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # The commands act on the measure channel selected in the GUI field 'Channel'.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the M81 (*IDN?)."""
        return self.port.query("*IDN?")

    @command(returns=("module_model",), reads="state")
    def get_module_model(self) -> str:
        """Return the model of the module connected to the selected measure channel."""
        return self.port.query(f"SENSe{self.slot}:MODel?")

    @command
    def preset(self) -> None:
        """Reset all settings of the module to their power-on defaults."""
        self.port.write(f"SENSe{self.slot}:PRESet")

    @command
    def set_mode(self, measurement_mode: MeasurementMode) -> None:
        """Set the measurement mode of the module (DC or AC)."""
        self.port.write(f"SENSe{self.slot}:MODE {measurement_mode}")
        self.mode = measurement_mode

    @command
    def set_input_configuration(self, input_configuration: InputConfiguration) -> None:
        """Set the input configuration: AB (differential), A (single-ended) or GROund (input grounded)."""
        self.port.write(f"SENSe{self.slot}:CONFiguration {input_configuration}")

    @command
    def set_coupling(self, coupling: Coupling) -> None:
        """Set the input coupling (DC or AC). AC coupling is refused in DC mode, as it blocks the DC signal."""
        if coupling == "AC" and self.mode == "DC":
            # AC coupling engages a 0.16 Hz high pass that blocks the DC component
            msg = "AC coupling cannot be used in DC mode as it blocks the DC signal."
            raise ValueError(msg)
        self.port.write(f"SENSe{self.slot}:COUPling {coupling}")

    @command
    def set_range(self, voltage_range: Annotated[Volts, Range(0.0, 10.0)]) -> None:
        """Set the voltage range in V (10, 1, 0.1 or 0.01), or switch on autorange with 0."""
        if voltage_range:
            if self.filter_on and self.filter_optimization == "NOISe" and voltage_range > VOLTAGE_RANGES["100 mV"]:
                # In 'Lowest noise' mode gain is placed before the analog filters, so the
                # filter stage would be overdriven on the high ranges. The VM-10 does not
                # support this combination and would quietly reduce the range.
                msg = (
                    "The 10 V and 1 V ranges cannot be used while the analog input filter "
                    "is enabled with filter optimization 'Lowest noise'. "
                    "Use 'Highest reserve' or a range of 100 mV or below."
                )
                raise ValueError(msg)
            self.port.write(f"SENSe{self.slot}:VOLTage:RANGe:AUTO 0")
            self.port.write(f"SENSe{self.slot}:VOLTage:RANGe {voltage_range}")
        else:
            self.port.write(f"SENSe{self.slot}:VOLTage:RANGe:AUTO 1")

    @command
    def set_nplc(self, nplc: Nplc) -> None:
        """Set the averaging time in number of power line cycles (0.01 to 600)."""
        self.port.write(f"SENSe{self.slot}:NPLCycles {nplc}")

    @command
    def set_analog_filter(self, analog_filter: bool) -> None:
        """Switch the analog input filter (hardware high and low pass) on or off."""
        self.port.write(f"SENSe{self.slot}:FILTer:STATe {1 if analog_filter else 0}")
        self.filter_on = analog_filter

    @command
    def set_filter_optimization(self, filter_optimization: FilterOptimization) -> None:
        """Optimize the analog input filter for the lowest noise (NOISe) or the highest reserve (REServe)."""
        self.port.write(f"SENSe{self.slot}:FILTer:OPTimization {filter_optimization}")
        self.filter_optimization = filter_optimization

    @command
    def set_lowpass_filter(self, lowpass_corner: CornerFrequency, lowpass_rolloff: Rolloff) -> None:
        """Set the corner frequency and the rolloff in dB/oct of the analog low pass filter."""
        self.port.write(f"SENSe{self.slot}:FILTer:LPASs:FREQuency {lowpass_corner}")
        self.port.write(f"SENSe{self.slot}:FILTer:LPASs:ATTenuation R{lowpass_rolloff}")

    @command
    def set_highpass_filter(self, highpass_corner: CornerFrequency, highpass_rolloff: Rolloff) -> None:
        """Set the corner frequency and the rolloff in dB/oct of the analog high pass filter (AC mode)."""
        self.port.write(f"SENSe{self.slot}:FILTer:HPASs:FREQuency {highpass_corner}")
        if highpass_corner != "NONE":
            self.port.write(f"SENSe{self.slot}:FILTer:HPASs:ATTenuation R{highpass_rolloff}")

    @command
    def set_resistance_source(self, resistance_source: ResistanceSource) -> None:
        """Select the partner module for the calculated resistance (R = V/I), a module other than this VM-10.

        Only the resistance source is written. The excitation type (ETYPe) is deliberately not set, because it would
        force the mode of this module and the shape of the source module, interfering with the drivers that control
        them. The instrument returns NaN for the resistance if the module pairing is incompatible.
        """
        if resistance_source == f"M{self.slot}":
            msg = (
                "The resistance source must be a different module than the measuring "
                "VM-10 itself. Select a current-type module (e.g. BCS-10 or CM-10)."
            )
            raise ValueError(msg)
        self.port.write(f"CALCulate:SENSe{self.slot}:RESistance:SOURce {resistance_source}")

    @command
    def set_dark_mode(self, dark_mode: bool) -> None:
        """Switch the LEDs of the module off (True) or on (False)."""
        self.port.write(f"SENSe{self.slot}:DMODe {'1' if dark_mode else '0'}")

    @command(returns=("dc_voltage",))
    def get_dc_voltage(self) -> Volts:
        """Measure the DC voltage in V; returns after settling and the averaging time. +inf on overload."""
        return self.convert_measurement(self.port.query(f"READ:SENSe{self.slot}:DC?"))

    @command(returns=("rms_voltage", "dc_voltage"))
    def get_rms_and_dc_voltage(self) -> tuple[Volts, Volts]:
        """Measure (RMS voltage in V, DC voltage in V) in one time-synchronized reading (AC mode)."""
        response = self.port.query(f"READ? MRMS,{self.slot},MDC,{self.slot}").split(",")
        if len(response) != 2:  # noqa: PLR2004 - the two requested values
            msg = f"Unexpected response: expected 2 values, received '{','.join(response)}'."
            raise ValueError(msg)
        return self.convert_measurement(response[0]), self.convert_measurement(response[1])

    @command(returns=("resistance",), reads="last")
    def get_resistance(self) -> Ohms:
        """Return the DC resistance in Ohm calculated from this module and the resistance source (NaN if invalid)."""
        return self.convert_measurement(self.port.query(f"CALCulate:SENSe{self.slot}:RESistance:DC?"))

    # --- helpers ---

    # check_driver: ignore DC004 - a check of initialize(), not a command
    def check_device(self) -> None:
        """Verify that the module connected to the selected channel is a VM-10."""
        model = self.get_module_model()
        if "VM-10" not in model:
            msg = f"Device connected on channel M{self.slot} does not match this driver. Found: '{model}'"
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
