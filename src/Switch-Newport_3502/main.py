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
#
# The following DLL files CmdLib3502.dll, NpChopperLib.dll, NpChopperLibWrap.dll,
# and NpHIDLib.dll have been kindly provided by MKS Instruments, Inc. and are not
# part of the above MIT License. If you like to redistribute this driver please
# make sure your are allowed to ship the DLL files as well.

# Contribution: We like to thank TU Dresden/Jonas Kublitski for providing the initial version of this driver.

# SweepMe! driver
# * Module: Switch
# * Instrument: Newport 3502 Optical Chopper

from __future__ import annotations

import os
import time
from typing import Annotated, Any, Literal

from pysweepme.commands import CommandError, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# GUI option -> instrument command. The keys are the GUI labels of saved sequences and stay as they are.
WHEELS: dict[str, str] = {
    "60": "WHL0",
    "42/30": "WHL1",
    "7/5": "WHL2",
    "2": "WHL3",
    "100": "WHL4",
}
SYNC_SOURCES: dict[str, str] = {
    "INT": "SYN3",
    "EXT-": "SYN2",
    "EXT+": "SYN1",
    "V ext": "SYN0",
}
OPERATION_MODES: dict[str, str] = {
    "Normal": "MOD2",
    "+/-": "MOD1",
    "H/S": "MOD0",
}
# Output variable -> frequency query, in the order of the returned values.
FREQUENCY_QUERIES: dict[str, str] = {
    "SYNC IN": "FR1?",
    "F outer": "FR2?",
    "OUT 1": "FR3?",
    "OUT 2": "FR4?",
}
HARMONIC_OPTIONS: list[str] = [str(number) for number in range(1, 16)]

PHASE_MIN = -180.0
PHASE_MAX = 179.0
WHEEL_60_FREQUENCY_MIN = 120.0
WHEEL_60_FREQUENCY_MAX = 6.4e3
REACH_TIMEOUT = 5.0  # s
REACH_TOLERANCE = 0.01  # relative deviation of Fsync from the set frequency
ASSEMBLY_FILE = "NpChopperLibWrap.dll"

Wheel = Literal["60", "42/30", "7/5", "2", "100"]
SyncSource = Literal["INT", "EXT-", "EXT+", "V ext"]
OperationMode = Literal["Normal", "+/-", "H/S"]
Signal = Annotated[Literal["SYNC IN", "F outer", "OUT 1", "OUT 2"], Selector()]
Hertz = Annotated[float, Unit("Hz")]
Divider = Annotated[int, Range(1, 15)]
PhaseText = Annotated[str, Unit("°")]


class Device(EmptyDevice):
    """Driver for the Newport (New Focus) Model 3502 Optical Chopper, controlled through the vendor .NET library."""

    def __init__(self) -> None:
        """Define the returned variables and the defaults of every attribute."""
        super().__init__()

        self.shortname = "Newport 3502"

        self.variables = list(FREQUENCY_QUERIES)
        self.units = ["Hz"] * len(self.variables)
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

        # GUI selections, as they come from the GUI
        self.device_key: str = ""
        self.sweep_mode: str = "Frequency in Hz"
        self.wheel: str = "60"
        self.sync: str = "INT"
        self.mode: str = "Normal"
        self.phase_text: str = "0.0"
        self.harmonic_text: str = "1"
        self.subharmonic_text: str = "1"

        # values converted from the GUI texts in configure
        self.harmonic: int = 1
        self.subharmonic: int = 1

        # the vendor library, loaded in connect()
        self.lib: Any = None
        self.string_builder: Any = None

        self.value_float: float = float("nan")
        self.measured_frequencies: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["Frequency in Hz"],
            "Wheel": list(WHEELS),
            "Sync": list(SYNC_SOURCES),
            "Mode": list(OPERATION_MODES),
            "Phase in °": "0.0",
            "Harmonic multiplier H": list(HARMONIC_OPTIONS),
            "Subharmonic divide ratio S": list(HARMONIC_OPTIONS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections; converted and checked in configure()."""
        self.device_key = parameters.get("Port", "")
        self.sweep_mode = parameters.get("SweepMode", "Frequency in Hz")
        self.wheel = parameters.get("Wheel", "60")
        self.sync = parameters.get("Sync", "INT")
        self.mode = parameters.get("Mode", "Normal")
        self.phase_text = parameters.get("Phase in °", "0.0")
        self.harmonic_text = parameters.get("Harmonic multiplier H", "1")
        self.subharmonic_text = parameters.get("Subharmonic divide ratio S", "1")

        self.variables = list(FREQUENCY_QUERIES)
        self.units = ["Hz"] * len(self.variables)
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    # check_driver: ignore DC004 - a hook of the Switch module (the Find ports button), not a command
    def find_ports(self) -> list[str]:
        """Return the device keys of the connected choppers."""
        self._load_library()
        import Newport.Chopper  # noqa: PLC0415  # available only after _load_library()

        lib = Newport.Chopper.USB(True)  # bLogging, switched off right after
        lib.Logging = False
        lib.Discover()

        devices_c_array = lib.GetDeviceKeys()  # a .NET array, None if no device is connected
        ports: list[str] = []

        if not devices_c_array:
            return []

        for device_key in devices_c_array:
            ports.append(str(device_key))
            # The answer is not used; the query is kept as the driver always sent it.
            identification = self.string_builder()
            lib.Query(device_key, "IDN?", identification)

        # Shutdown is called twice, as the driver always did (see Known limitations in doc/description.md).
        lib.Shutdown()
        lib.Shutdown()

        return ports

    def connect(self) -> None:
        """Load the vendor library and discover the choppers."""
        if self.device_key == "":
            msg = "No port selected. Connect a Newport Model 3502 Optical Chopper and use 'Find ports'."
            raise ValueError(msg)

        self._load_library()
        import Newport.Chopper  # noqa: PLC0415  # available only after _load_library()

        self.lib = Newport.Chopper.USB(True)  # bLogging, switched off right after
        self.lib.Logging = False
        self.lib.Discover()

    def disconnect(self) -> None:
        """Release the vendor library."""
        if self.lib is not None:
            self.lib.Shutdown()
            self.lib = None

    def initialize(self) -> None:
        """Remind the user of the frequency range of other wheels than the 60-slot one."""
        if WHEELS.get(self.wheel) != "WHL0":
            debug("Newport 3502: Check which wheel is installed and consult the manual to see the frequency range")

    def configure(self) -> None:
        """Convert and check the GUI values, then send wheel, sync, mode, H, S and phase."""
        if self.wheel not in WHEELS:
            msg = f"Wheel '{self.wheel}' is unknown. Choose one of {', '.join(WHEELS)}."
            raise ValueError(msg)
        if self.sync not in SYNC_SOURCES:
            msg = f"Sync '{self.sync}' is unknown. Choose one of {', '.join(SYNC_SOURCES)}."
            raise ValueError(msg)
        if self.mode not in OPERATION_MODES:
            msg = f"Mode '{self.mode}' is unknown. Choose one of {', '.join(OPERATION_MODES)}."
            raise ValueError(msg)

        self.harmonic = self._to_divider("Harmonic multiplier H", self.harmonic_text)
        self.subharmonic = self._to_divider("Subharmonic divide ratio S", self.subharmonic_text)

        # The phase is sent as the text typed in the GUI without its decimal point, as the driver always did.
        phase_text = str(self.phase_text)
        self._check_phase(phase_text)

        self.set_wheel(self.wheel)  # type: ignore[arg-type]  # checked against WHEELS above
        self.set_sync_source(self.sync)  # type: ignore[arg-type]  # checked against SYNC_SOURCES above
        self.set_operation_mode(self.mode)  # type: ignore[arg-type]  # checked against OPERATION_MODES above
        self.set_harmonic_multiplier(self.harmonic)
        self.set_subharmonic_divide_ratio(self.subharmonic)
        self.set_phase(phase_text)

    def apply(self) -> None:
        """Check the frequency against the 60-slot wheel's range and set it."""
        self.value_float = float(self.value)

        wheel = self.get_wheel()

        if wheel == "60":
            if self.value_float < WHEEL_60_FREQUENCY_MIN:
                msg = f"For the 60-slot wheel, the lowest frequency is 120 Hz, not {self.value_float} Hz."
                raise ValueError(msg)
            if self.value_float > WHEEL_60_FREQUENCY_MAX:
                msg = f"For the 60-slot wheel, the highest frequency is 6.4 kHz, not {self.value_float} Hz."
                raise ValueError(msg)

        self.set_frequency(self.value_float)

    def reach(self) -> None:
        """Wait up to 5 s until Fsync is within 1 % of the set frequency."""
        start_time = time.perf_counter()

        while True:
            if time.perf_counter() - start_time > REACH_TIMEOUT:
                break
            if self.is_run_stopped():
                break

            # Fsync (SYNC IN) is compared, not Fouter measured at the wheel.
            frequency_reached = self.get_frequency("SYNC IN")

            if abs(frequency_reached - self.value_float) < REACH_TOLERANCE * self.value_float:
                break

            time.sleep(0.1)

    def measure(self) -> None:
        """Measure the four frequencies."""
        self.measured_frequencies = [self.get_frequency(signal) for signal in FREQUENCY_QUERIES]  # type: ignore[arg-type]

    def call(self) -> list[float]:
        """Return SYNC IN, F outer, OUT 1 and OUT 2 in Hz."""
        return self.measured_frequencies

    # --- Communication commands ---------------------------------------------------------------------------------

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the chopper (IDN?)."""
        return self._query("IDN?")

    @command
    def set_wheel(self, wheel: Wheel) -> None:
        """Set the type of the installed chopping wheel, named by its slot count."""
        self._write(WHEELS[wheel])

    @command(returns=("wheel",), reads="setpoint")
    def get_wheel(self) -> str:
        """Return the selected wheel type by its slot count, or the instrument's answer if it is not known."""
        answer = self._query("WHL?")
        for wheel, wheel_command in WHEELS.items():
            if answer == wheel_command:
                return wheel
        return answer

    @command
    def set_sync_source(self, sync_source: SyncSource) -> None:
        """Set the source of the sync frequency: internal synthesizer, external edge or external voltage."""
        self._write(SYNC_SOURCES[sync_source])

    @command
    def set_operation_mode(self, operation_mode: OperationMode) -> None:
        """Set the operating mode: Normal, sum/difference (+/-) or harmonic/subharmonic (H/S)."""
        self._write(OPERATION_MODES[operation_mode])

    @command
    def set_harmonic_multiplier(self, harmonic_multiplier: Divider) -> None:
        """Set the harmonic multiplier H used in H/S mode."""
        self._write(f"HAR{harmonic_multiplier}")

    @command
    def set_subharmonic_divide_ratio(self, subharmonic_divide_ratio: Divider) -> None:
        """Set the subharmonic divide ratio S used in H/S mode."""
        self._write(f"SUB{subharmonic_divide_ratio}")

    @command
    def set_phase(self, phase: PhaseText) -> None:
        """Set the phase delay, given as text in degrees with one decimal (45.0); the decimal point is removed."""
        self._check_phase(phase)
        self._write("PHS" + phase.replace(".", ""))

    @command
    def set_frequency(self, frequency: Hertz) -> None:
        """Set the internal synthesizer frequency, rounded to whole Hz; in INT sync this is the chopping frequency."""
        self._write(f"OSC{frequency:.0f}00")

    @command(returns=("frequency",))
    def get_frequency(self, signal: Signal) -> Hertz:
        """Measure the frequency of SYNC IN (Fsync), the outer slots (F outer), OUT 1 or OUT 2."""
        answer = self._query(FREQUENCY_QUERIES[signal])
        return float(answer[2:])

    # --- Helpers ------------------------------------------------------------------------------------------------

    def _load_library(self) -> None:
        """Load pythonnet and the vendor assembly from the libs folder of the driver."""
        try:
            import clr  # noqa: PLC0415  # pythonnet is loaded only when the chopper is used
        except ImportError as e:
            msg = "Newport 3502: pythonnet (module 'clr') is needed to load the vendor library and is not installed."
            raise ImportError(msg) from e

        assembly_path = os.path.join(self.get_folder("SELF"), "libs", ASSEMBLY_FILE)  # noqa: PTH118
        try:
            clr.AddReference(assembly_path)
        except Exception as e:
            msg = (
                f"Newport 3502: {ASSEMBLY_FILE} cannot be loaded from {assembly_path}. If Windows blocks the file, "
                f"open its properties and check 'Unblock'. The Newport chopper software must be installed."
            )
            raise OSError(msg) from e

        from System.Text import StringBuilder  # noqa: PLC0415  # available only after clr is loaded

        self.string_builder = StringBuilder

    def _check_phase(self, phase_text: str) -> None:
        """Raise a ValueError if the phase text is no number from -180 to 179 degrees."""
        try:
            phase = float(phase_text)
        except ValueError as e:
            msg = f"Phase in ° must be a number from -180.0 to 179.0, not '{phase_text}'."
            raise ValueError(msg) from e
        if not PHASE_MIN <= phase <= PHASE_MAX:
            msg = f"Phase in ° must be from -180.0 to 179.0, not {phase_text}."
            raise ValueError(msg)

    @staticmethod
    def _to_divider(name: str, text: str) -> int:
        """Convert the text of H or S to an integer from 1 to 15 and raise a ValueError otherwise."""
        try:
            number = int(text)
        except ValueError as e:
            msg = f"{name} must be a whole number from 1 to 15, not '{text}'."
            raise ValueError(msg) from e
        if not 1 <= number <= 15:  # noqa: PLR2004  # the range of H and S
            msg = f"{name} must be from 1 to 15, not {number}."
            raise ValueError(msg)
        return number

    def _write(self, command_text: str) -> None:
        """Send a command through the vendor library and raise a CommandError if it reports a failure."""
        if self.lib is None:
            msg = "Newport 3502 is not connected."
            raise CommandError(msg)
        if not self.lib.Write(self.device_key, command_text):
            msg = f"Newport 3502 '{self.device_key}': sending '{command_text}' failed."
            raise CommandError(msg)

    def _query(self, command_text: str) -> str:
        """Send a query through the vendor library and return the answer; raise a CommandError on a failure."""
        if self.lib is None:
            msg = "Newport 3502 is not connected."
            raise CommandError(msg)
        buffer = self.string_builder("")
        if not self.lib.Query(self.device_key, command_text, buffer):
            msg = f"Newport 3502 '{self.device_key}': the query '{command_text}' failed."
            raise CommandError(msg)
        return str(buffer.ToString())
