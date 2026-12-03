# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2021-2026 SweepMe! GmbH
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
# * Instrument: National Instruments VirtualBench, function generator

"""SweepMe! driver for the function generator of the National Instruments VirtualBench."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, Literal

import win32com.client
from pysweepme import EmptyDevice, error
from pysweepme.commands import Unit, command
from pyvirtualbench import PyVirtualBench, PyVirtualBenchException, Waveform

Volts = Annotated[float, Unit("V")]
Seconds = Annotated[float, Unit("s")]
Hertz = Annotated[float, Unit("Hz")]
Percent = Annotated[float, Unit("%")]
StandardWaveform = Literal["Sine", "Square", "Triangle", "DC"]

# command spelling -> library enum
WAVEFORM_ENUMS: dict[str, Waveform] = {
    "Sine": Waveform.SINE,
    "Square": Waveform.SQUARE,
    "Triangle": Waveform.TRIANGLE,
    "DC": Waveform.DC,
}

# GUI label -> standard waveform of the commands, None for the arbitrary waveform read from a file
WAVEFORMS: dict[str, StandardWaveform | None] = {
    "Sine": "Sine",
    "Square": "Square",
    "Triangle": "Triangle",
    "DC": "DC",
    "Arbitrary": None,
}

# SweepMode label -> returned variable and unit
SWEEP_MODES: dict[str, tuple[str, str] | None] = {
    "Frequency in Hz": ("Frequency", "Hz"),
    "Period in s": ("Period", "s"),
    "Amplitude in V": ("Amplitude", "V"),
    "Offset in V": ("Offset", "V"),
    "HiLevel in V": ("HiLevel", "V"),
    "LoLevel in V": ("LoLevel", "V"),
    "None": None,
}

# GUI labels of the type/value pairs -> the quantity the value field holds
PERIOD_FREQUENCY: dict[str, str] = {"Period in s": "Period", "Frequency in Hz": "Frequency"}
AMPLITUDE_HILEVEL: dict[str, str] = {"Amplitude in V": "Amplitude", "HiLevel in V": "HiLevel"}
OFFSET_LOLEVEL: dict[str, str] = {"Offset in V": "Offset", "LoLevel in V": "LoLevel"}
DUTY_CYCLE_PULSE_WIDTH: dict[str, str] = {"Duty cycle in %": "Duty cycle"}

LIBRARY_HINT = (
    "Install the NI VirtualBench driver software from ni.com, which provides nilcicapi.dll, and restart SweepMe!."
)


class Device(EmptyDevice):
    """Driver for the function generator of an NI VirtualBench (VB-8012, VB-8034)."""

    def __init__(self) -> None:
        """Define the returned variables and the attributes used later."""
        super().__init__()

        self.shortname = "VirtualBench"

        self.variables = ["Frequency"]
        self.units = ["Hz"]
        self.plottype = [True]
        self.savetype = [True]

        self.gui_parameters: dict[str, Any] = {}
        self.device_name: str = ""
        self.sweep_mode: str = "Frequency in Hz"
        self.delay_phase: str = ""

        self.virtualbench: PyVirtualBench | None = None
        self.fgen: Any = None  # the function generator session of the library

        self.waveform: StandardWaveform | None = "Sine"
        self.arbitrary_waveform: list[float] = []
        self.frequency: float = 1000.0  # in Hz
        self.amplitude_type: str = "Amplitude"
        self.amplitude_value: float = 1.0  # in V
        self.offset_type: str = "Offset"
        self.offset_value: float = 0.0  # in V
        self.duty_cycle: float = 50.0  # in %

    def find_ports(self) -> list[str]:
        """Return the names of the connected VirtualBench devices, e.g. 'VB8012-30A1C2D'."""
        return find_virtualbench_devices()

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": list(SWEEP_MODES),
            "Waveform": list(WAVEFORMS),
            "PeriodFrequency": list(PERIOD_FREQUENCY),
            "AmplitudeHiLevel": list(AMPLITUDE_HILEVEL),
            "OffsetLoLevel": list(OFFSET_LOLEVEL),
            "DutyCyclePulseWidth": list(DUTY_CYCLE_PULSE_WIDTH),
            "PeriodFrequencyValue": 1000,
            "AmplitudeHiLevelValue": 1.0,
            "OffsetLoLevelValue": 0.0,
            "DutyCyclePulseWidthValue": 50,
            "ArbitraryWaveformFile": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections and set the returned variable of the sweep mode."""
        self.gui_parameters = parameters
        self.device_name = str(parameters.get("Port", ""))
        self.sweep_mode = parameters.get("SweepMode", "Frequency in Hz")
        # read as before; the driver sets neither a delay nor a phase
        self.delay_phase = parameters.get("DelayPhase", "")

        variable = SWEEP_MODES.get(self.sweep_mode)
        if variable is None:
            self.variables = []
            self.units = []
            self.plottype = []
            self.savetype = []
        else:
            self.variables = [variable[0]]
            self.units = [variable[1]]
            self.plottype = [True]
            self.savetype = [True]

    def connect(self) -> None:
        """Load the VirtualBench library and open the function generator of the selected device."""
        if not self.device_name:
            msg = "No NI VirtualBench is selected. Click 'Find ports' and select the device, e.g. 'VB8012-30A1C2D'."
            raise ValueError(msg)

        self.virtualbench = open_virtualbench(self.device_name)
        try:
            self.fgen = self.virtualbench.acquire_function_generator(reset=False)
        except PyVirtualBenchException as e:
            # read the error text before the release, as it is looked up with the library handle
            details = library_error_text(e)
            self.virtualbench.release()
            self.virtualbench = None
            msg = (
                f"No NI VirtualBench named '{self.device_name}' was found. Check the USB connection and select "
                f"the device with 'Find ports'. The library reports: {details}"
            )
            raise ConnectionError(msg) from None

    def disconnect(self) -> None:
        """Close the function generator session and release the library; the output keeps its last state."""
        if self.fgen is not None:
            self.fgen.release()
            self.fgen = None
        if self.virtualbench is not None:
            self.virtualbench.release()
            self.virtualbench = None

    def configure(self) -> None:
        """Convert and check the GUI values, write the waveform and start the generation."""
        parameters = self.gui_parameters

        self.waveform = lookup(WAVEFORMS, parameters.get("Waveform", "Sine"), "waveform")

        period_frequency = lookup(PERIOD_FREQUENCY, parameters.get("PeriodFrequency", "Period in s"), "period type")
        period_frequency_value = to_float(
            parameters.get("PeriodFrequencyValue", 1000),
            f"The {period_frequency.lower()}",
            "s" if period_frequency == "Period" else "Hz",
        )
        self.frequency = self._to_frequency(period_frequency, period_frequency_value)

        self.amplitude_type = lookup(
            AMPLITUDE_HILEVEL,
            parameters.get("AmplitudeHiLevel", "Amplitude in V"),
            "amplitude type",
        )
        self.amplitude_value = to_float(parameters.get("AmplitudeHiLevelValue", 1.0), f"The {self.amplitude_type}", "V")
        self.offset_type = lookup(OFFSET_LOLEVEL, parameters.get("OffsetLoLevel", "Offset in V"), "offset type")
        self.offset_value = to_float(parameters.get("OffsetLoLevelValue", 0.0), f"The {self.offset_type}", "V")
        lookup(DUTY_CYCLE_PULSE_WIDTH, parameters.get("DutyCyclePulseWidth", "Duty cycle in %"), "duty cycle type")
        self.duty_cycle = to_float(parameters.get("DutyCyclePulseWidthValue", 50), "The duty cycle", "%")

        if self.waveform is None:
            self.arbitrary_waveform = read_waveform_file(str(parameters.get("ArbitraryWaveformFile", "")))

        self._write_waveform()
        self.start_generation()

    def unconfigure(self) -> None:
        """Set the amplitude and offset of the output to 0 V."""
        if self.fgen is not None:
            # the arbitrary waveform was replaced by a square wave here before; at 0 V amplitude the shape is irrelevant
            self.set_standard_waveform(self.waveform or "Square", 0.0, 0.0, 1000.0, 50.0)

    def apply(self) -> None:
        """Set the new sweep value and write the waveform again."""
        if SWEEP_MODES.get(self.sweep_mode) is not None:
            variable, unit = SWEEP_MODES[self.sweep_mode]
            value = to_float(self.value, f"The sweep value ({variable.lower()})", unit)
        if self.sweep_mode == "Frequency in Hz":
            self.frequency = self._to_frequency("Frequency", value)
        elif self.sweep_mode == "Period in s":
            self.frequency = self._to_frequency("Period", value)
        elif self.sweep_mode in ("Amplitude in V", "HiLevel in V"):
            self.amplitude_type = AMPLITUDE_HILEVEL[self.sweep_mode]
            self.amplitude_value = value
        elif self.sweep_mode in ("Offset in V", "LoLevel in V"):
            self.offset_type = OFFSET_LOLEVEL[self.sweep_mode]
            self.offset_value = value
        self._write_waveform()

    def call(self) -> list[Any]:
        """Return the applied sweep value, or nothing without a sweep mode."""
        if SWEEP_MODES.get(self.sweep_mode) is None:
            return []
        return [self.value]

    # ----------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the device name and the version of the VirtualBench library."""
        return f"NI VirtualBench {self.device_name}, library version {self.virtualbench.get_library_version()}"

    @command
    def set_standard_waveform(
        self,
        waveform: StandardWaveform,
        amplitude: Volts,
        dc_offset: Volts,
        frequency: Hertz,
        duty_cycle: Percent,
    ) -> None:
        """Output a standard waveform with the given amplitude, DC offset, frequency and duty cycle."""
        self.fgen.configure_standard_waveform(WAVEFORM_ENUMS[waveform], amplitude, dc_offset, frequency, duty_cycle)

    @command
    def set_arbitrary_waveform(self, arbitrary_waveform: list[Volts], sample_period: Seconds) -> None:
        """Output an arbitrary waveform, one value per sample period."""
        self.fgen.configure_arbitrary_waveform(arbitrary_waveform, sample_period)

    @command
    def start_generation(self) -> None:
        """Start the generation of the configured waveform."""
        self.fgen.run()

    # ----------------------------------------------------------------------------------------------------------------
    # Helpers of the semantic functions

    def _to_frequency(self, period_frequency: str, period_frequency_value: float) -> float:
        """Return the frequency in Hz of a period in s or a frequency in Hz."""
        if period_frequency == "Period":
            if period_frequency_value <= 0:
                msg = f"The period must be greater than 0 s, not {period_frequency_value} s."
                raise ValueError(msg)
            return 1.0 / period_frequency_value
        return period_frequency_value

    def _write_waveform(self) -> None:
        """Write the standard or arbitrary waveform with the current settings."""
        if self.waveform is None:
            if self.frequency <= 0:
                msg = f"The frequency of the arbitrary waveform must be greater than 0 Hz, not {self.frequency} Hz."
                raise ValueError(msg)
            # as before, the waveform file holds one value per period of the selected frequency
            self.set_arbitrary_waveform(self.arbitrary_waveform, 1.0 / self.frequency)
            return

        amplitude, offset = amplitude_and_offset(
            self.amplitude_type,
            self.amplitude_value,
            self.offset_type,
            self.offset_value,
        )
        self.set_standard_waveform(self.waveform, amplitude, offset, self.frequency, self.duty_cycle)


def amplitude_and_offset(
    amplitude_type: str,
    amplitude_value: float,
    offset_type: str,
    offset_value: float,
) -> tuple[float, float]:
    """Return amplitude (peak to peak) and DC offset in V from an amplitude or high level and an offset or low level."""
    if amplitude_type == "Amplitude":
        if offset_type == "Offset":
            return amplitude_value, offset_value
        return amplitude_value, offset_value + amplitude_value / 2.0
    if offset_type == "Offset":
        return (amplitude_value - offset_value) * 2.0, offset_value
    return amplitude_value - offset_value, (amplitude_value + offset_value) / 2.0


def read_waveform_file(path: str) -> list[float]:
    """Read an arbitrary waveform file with one value in V per line."""
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        msg = f"The arbitrary waveform file '{path}' cannot be read. Select a text file with one value in V per line."
        raise ValueError(msg) from None
    try:
        return [float(line.strip()) for line in lines]
    except ValueError:
        msg = f"The arbitrary waveform file '{path}' must hold one number in V per line."
        raise ValueError(msg) from None


# --------------------------------------------------------------------------------------------------------------------
# Helpers


def to_float(value: Any, name: str, unit: str) -> float:  # noqa: ANN401 - a GUI value of any type
    """Convert a GUI value to a float or raise an error naming the field."""
    try:
        return float(value)
    except (TypeError, ValueError):
        msg = f"{name} must be a number in {unit}, not '{value}'."
        raise ValueError(msg) from None


def lookup(options: dict[str, Any], label: Any, name: str) -> Any:  # noqa: ANN401 - a GUI value of any type
    """Return the value of a GUI option or raise an error naming the allowed options."""
    if label not in options:
        msg = f"Unknown {name} '{label}'. Allowed: {', '.join(options)}."
        raise ValueError(msg)
    return options[label]


def to_bool(value: Any) -> bool:  # noqa: ANN401 - a GUI value of any type
    """Convert a check box value, which an old sequence may hold as text, to a bool."""
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "on")
    return bool(value)


def library_error_text(exception: PyVirtualBenchException) -> str:
    """Return the description of a library error, or its status code if the library cannot describe it."""
    try:
        return str(exception).strip()
    except OSError:
        return f"status code {exception.status}"


def open_virtualbench(device_name: str) -> PyVirtualBench:
    """Load the VirtualBench library for the given device or raise an error naming the missing library."""
    try:
        return PyVirtualBench(device_name)
    except OSError:
        msg = f"The NI VirtualBench library nilcicapi.dll cannot be loaded. {LIBRARY_HINT}"
        raise ImportError(msg) from None


def find_virtualbench_devices() -> list[str]:
    """Return the names of the VirtualBench devices connected via USB, as '<model>-<serial number>'."""
    controllers: dict[str, str] = {}  # vendor and product id -> serial number of the USB device
    models: dict[str, str] = {}  # vendor and product id -> model, e.g. 'VB8012'
    try:
        services = win32com.client.Dispatch("WbemScripting.SWbemLocator").ConnectServer(".", r"root\cimv2")
        for item in services.ExecQuery("SELECT * FROM Win32_PnPEntity"):
            device_id = str(getattr(item, "DeviceID", None) or "")
            name = str(getattr(item, "Name", None) or "")
            service = str(getattr(item, "Service", None) or "")
            if "VID" not in device_id or "PID" not in device_id:
                continue
            parts = device_id.split("\\")
            if len(parts) < 3:  # noqa: PLR2004 - bus, ids and serial number
                continue
            ids = parts[1].split("&")
            try:
                vendor_and_product = ids[0].split("_")[1] + ids[1].split("_")[1]
            except IndexError:
                continue
            if "VID_3923" in device_id and service == "usbccgp":
                controllers[vendor_and_product] = parts[2]
            if "NI VB-" in name and "Interface 1 of 4" in name:
                models[vendor_and_product] = name.split(" ")[1].replace("-", "")
    except Exception:  # the search must not stop SweepMe!
        error("The search for NI VirtualBench devices failed.")
        return []
    return [f"{models[key]}-{serial}" for key, serial in controllers.items() if key in models]
