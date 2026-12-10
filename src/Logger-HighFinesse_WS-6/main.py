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
#
# SweepMe! driver
# * Module: Logger
# * Instrument: HighFinesse WS-6 wavelength meter

"""SweepMe! driver for the HighFinesse WS-6 wavelength meter, through the wlmData.dll of the HighFinesse software."""

from __future__ import annotations

import ctypes
import time
from pathlib import Path
from typing import Annotated, Any, Literal

from pysweepme import debug
from pysweepme.commands import CommandError, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# Base operation constants of the Operation function, see chapter 4.1.8 of the WS-6 manual
CTRL_STOP_ALL = 0
CTRL_START_MEASUREMENT = 2

# Return error values of GetWavelength and GetFrequency
WAVELENGTH_ERRORS = {
    0: "No new measurement value available.",
    -1: "No signal detected.",
    -2: "Signal cannot be calculated.",
    -3: "Signal is too small.",
    -4: "Signal is too large.",
    -5: "Wavelength meter is not active.",
    -6: "Function is not available for this wavelength meter.",
    -8: "Signal could not be divided into separated pulses.",
    -13: "Division by zero.",
    -14: "Signal is out of measurement range.",
}

# Trigger options of the GUI -> pulse mode of SetPulseMode, see chapter 4.1.2 of the WS-6 manual ('Standard version
# with external trigger option'). None keeps the pulse mode of the HighFinesse software and reads the latest result.
TRIGGER_MODES = {
    "Free running": None,
    "External TTL, mode 1": 2,
    "External TTL, mode 2": 3,
}
PULSE_MODE_EXTERNAL_2 = 3

# Constants of Instantiate and of the wait-for-event mechanism, see chapters 4.1.2 and 4.1.4 of the WS-6 manual
C_INST_NOTIFICATION = 1
C_NOTIFY_INSTALL_WAIT_EVENT = 2
C_NOTIFY_REMOVE_WAIT_EVENT = 3
CMI_DLL_DETACH = 30
CMI_WAVELENGTH_1 = 42

# Timeout of a single WaitForWLMEvent call in ms, short so that a run can be stopped while waiting for a trigger
WAIT_EVENT_TIMEOUT_MS = 100

# Return value of WaitForWLMEvent if the mechanism is not installed
WAIT_EVENT_NOT_INSTALLED = 0

# Error value of Set... functions if an option is not part of this wavelength meter, see chapter 4.1.3
RES_ERR_NOT_AVAILABLE = -6

# Speed of light in nm * THz, converts a vacuum wavelength in nm to a frequency in THz
SPEED_OF_LIGHT_NM_THZ = 299792.458

# All error values of GetTemperature are ErrTemperature (-1000) combined with the error values above
ERR_TEMPERATURE = -1000

# Windows resolves a bare file name from System32/SysWOW64, where the HighFinesse installer puts the dll.
DEFAULT_DLL_PATH = "wlmData.dll"

# Windows error code that LoadLibrary returns if the dll has the wrong architecture
ERROR_BAD_EXE_FORMAT = 193

# Quantities of the communication commands
Nanometers = Annotated[float, Unit("nm")]
Terahertz = Annotated[float, Unit("THz")]
Celsius = Annotated[float, Unit("°C")]
Microseconds = Annotated[int, Unit("µs")]
Seconds = Annotated[float, Unit("s")]

# Pulse modes of SetPulseMode, their meaning depends on the version of the wavelength meter (chapter 4.1.2)
PulseMode = Literal[0, 1, 2, 3]


class Device(EmptyDevice):
    """Driver for the HighFinesse WS-6 wavelength meter."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "WS-6"  # short name will be shown in the sequencer
        self.variables = ["Wavelength", "Frequency", "Temperature"]
        self.units = ["nm", "THz", "°C"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        # The wavelength meter is accessed through wlmData.dll and not through a communication port
        self.port_manager = False

        self._dll: ctypes.WinDLL | None = None

        # GUI parameters
        self.gui_parameters: dict[str, Any] = {}
        self.pulse_mode: int | None = None
        self.pulse_integration: int = 2000
        self.trigger_timeout: float = 10.0

        # Server state to restore in unconfigure(), None if it was not changed
        self.original_pulse_mode: int | None = None
        self.original_pulse_integration: int | None = None
        self.wait_event_installed = False

        # Measurement results
        self.wavelength: float = float("nan")
        self.frequency: float = float("nan")
        self.temperature: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI parameters, the trigger settings are only shown when they apply."""
        pulse_mode = TRIGGER_MODES.get(parameters.get("Trigger", "Free running"))

        new_parameters: dict[str, Any] = {
            "Trigger": list(TRIGGER_MODES),
        }
        if pulse_mode == PULSE_MODE_EXTERNAL_2:
            new_parameters["Integration window in µs"] = 2000
        if pulse_mode is not None:
            new_parameters["Trigger timeout in s"] = 10.0

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters, they are converted in configure()."""
        self.gui_parameters = parameters

    @property
    def dll(self) -> ctypes.WinDLL:
        """Return the loaded wlmData.dll, raise an error if it has not been loaded in connect()."""
        if self._dll is None:
            msg = "wlmData.dll is not loaded."
            raise RuntimeError(msg)
        return self._dll

    def _get_dll_path(self) -> str:
        """Get the path to wlmData.dll from the config file, or the default name if it is not configured.

        The config file is 'Logger-HighFinesse_WS-6.ini' in the 'CustomFiles' folder of the public SweepMe!
        folder. A template is part of this driver folder.
        """
        return self.get_configoptions("DLL").get("path", DEFAULT_DLL_PATH) or DEFAULT_DLL_PATH

    @staticmethod
    def _get_dll_error_message(dll_path: str, error: OSError) -> str:
        """Turn a dll loading error into a message that names the likely cause."""
        hint = (
            "The HighFinesse software installs wlmData.dll into the Windows System32 folder, and the 32-bit "
            "version into SysWOW64. Use the config file 'Logger-HighFinesse_WS-6.ini' as described in the "
            "documentation."
        )

        if error.winerror == ERROR_BAD_EXE_FORMAT:
            hint = (
                "The dll has the wrong architecture: a 64-bit SweepMe! can only load a 64-bit dll and a "
                "32-bit SweepMe! only a 32-bit one. The bitness is the second field of the dll version "
                "stamp, e.g. 7.64.263.5 is 64-bit and 7.32.263.5 is 32-bit. Note that the folder names of "
                "the HighFinesse installation do not necessarily tell the bitness."
            )
        elif Path(dll_path).name != dll_path and not Path(dll_path).is_file():
            hint = f"The file does not exist. {hint}"

        return f"Cannot load '{dll_path}'. {hint} Details: {error}"

    def connect(self) -> None:
        """Load wlmData.dll and check that a wavelength meter server application is running."""
        dll_path = self._get_dll_path()

        try:
            self._dll = ctypes.WinDLL(dll_path)
        except OSError as e:
            raise OSError(self._get_dll_error_message(dll_path, e)) from e

        try:
            self.define_dll_signatures()
            self._check_server()
        except Exception:
            # Release the dll, so that the teardown does not stop a server that the driver refused to use
            self._dll = None
            raise

    def disconnect(self) -> None:
        """Release the handle to wlmData.dll."""
        self._dll = None

    def initialize(self) -> None:
        """Start the measurement of the wavelength meter server application."""
        self.start_measurement_mode()

    def deinitialize(self) -> None:
        """Stop the measurement of the wavelength meter server application."""
        # Teardown also runs if connect() failed, then there is no dll to talk to
        if self._dll is not None:
            self.stop_measurement_mode()

    def configure(self) -> None:
        """Set the pulse mode for the selected trigger and prepare waiting for triggered results."""
        trigger = self.gui_parameters.get("Trigger", "Free running")
        if trigger not in TRIGGER_MODES:
            msg = f"Unknown trigger '{trigger}'. Choose one of {', '.join(TRIGGER_MODES)}."
            raise ValueError(msg)
        self.pulse_mode = TRIGGER_MODES[trigger]

        self.trigger_timeout = float(self.gui_parameters.get("Trigger timeout in s", 10.0))
        if self.trigger_timeout <= 0:
            msg = f"Trigger timeout must be larger than 0 s, not {self.trigger_timeout} s."
            raise ValueError(msg)

        self.pulse_integration = int(self.gui_parameters.get("Integration window in µs", 2000))

        if self.pulse_mode is None:
            return

        if self.original_pulse_mode is None:
            self.original_pulse_mode = self.get_pulse_mode()
        self.set_pulse_mode(self.pulse_mode)

        if self.pulse_mode == PULSE_MODE_EXTERNAL_2:
            if self.original_pulse_integration is None:
                self.original_pulse_integration = self.get_pulse_integration()
            self.set_pulse_integration(self.pulse_integration)

        if not self.wait_event_installed:
            self._install_wait_event()

    def unconfigure(self) -> None:
        """Remove the wait-for-event mechanism and restore the pulse mode of the HighFinesse software."""
        # Teardown also runs if connect() failed, then there is no dll to talk to
        if self._dll is None:
            return

        if self.wait_event_installed:
            self._remove_wait_event()

        if self.original_pulse_integration is not None:
            self.set_pulse_integration(self.original_pulse_integration)
            self.original_pulse_integration = None

        if self.original_pulse_mode is not None:
            self.set_pulse_mode(self.original_pulse_mode)
            self.original_pulse_mode = None

    def start(self) -> None:
        """Discard results of earlier triggers, so that only a trigger of this measurement point is used.

        This runs before any module applies its value, so a trigger that another module causes in this point is
        collected and not discarded.
        """
        if self.pulse_mode is not None:
            self.clear_events()

    def measure(self) -> None:
        """Read wavelength, frequency, and temperature of the last measurement shot when free running."""
        if self.pulse_mode is not None:
            return

        self.wavelength = self.fetch_wavelength()
        self.frequency = self.fetch_frequency()
        self.temperature = self.fetch_temperature()

    def read_result(self) -> None:
        """Wait for the result of the next external trigger.

        This runs after all modules have measured, so a trigger source in the same branch can fire before.
        The frequency is calculated from the same shot instead of reading the latest one, which might already
        belong to a later trigger.
        """
        if self.pulse_mode is None:
            return

        self.wavelength = self.wait_for_wavelength(self.trigger_timeout)
        self.frequency = SPEED_OF_LIGHT_NM_THZ / self.wavelength
        self.temperature = self.fetch_temperature()

    def call(self) -> list[float]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        return [self.wavelength, self.frequency, self.temperature]

    def define_dll_signatures(self) -> None:
        """Declare the argument and return types of the used wlmData.dll functions.

        This is required because the driver loads the dll directly instead of using the HighFinesse
        Python header 'wlmData.py', which would declare the same signatures. ctypes assumes a c_int
        return value for every function, so without an explicit restype the measurement functions,
        which return a C double, would deliver meaningless numbers.
        """
        self.dll.GetWLMCount.argtypes = [ctypes.c_long]
        self.dll.GetWLMCount.restype = ctypes.c_long

        self.dll.GetWLMVersion.argtypes = [ctypes.c_long]
        self.dll.GetWLMVersion.restype = ctypes.c_long

        self.dll.Operation.argtypes = [ctypes.c_ushort]
        self.dll.Operation.restype = ctypes.c_long

        self.dll.Instantiate.argtypes = [ctypes.c_long, ctypes.c_long, ctypes.c_long, ctypes.c_long]
        self.dll.Instantiate.restype = ctypes.c_long

        self.dll.WaitForWLMEvent.argtypes = [
            ctypes.POINTER(ctypes.c_long),
            ctypes.POINTER(ctypes.c_long),
            ctypes.POINTER(ctypes.c_double),
        ]
        self.dll.WaitForWLMEvent.restype = ctypes.c_long

        self.dll.ClearWLMEvents.argtypes = []
        self.dll.ClearWLMEvents.restype = None

        self.dll.GetPulseMode.argtypes = [ctypes.c_ushort]
        self.dll.GetPulseMode.restype = ctypes.c_ushort

        self.dll.SetPulseMode.argtypes = [ctypes.c_ushort]
        self.dll.SetPulseMode.restype = ctypes.c_long

        self.dll.GetPulseIntegration.argtypes = [ctypes.c_long]
        self.dll.GetPulseIntegration.restype = ctypes.c_long

        self.dll.SetPulseIntegration.argtypes = [ctypes.c_long]
        self.dll.SetPulseIntegration.restype = ctypes.c_long

        for function in (self.dll.GetWavelength, self.dll.GetFrequency, self.dll.GetTemperature):
            function.argtypes = [ctypes.c_double]
            function.restype = ctypes.c_double

    def _check_server(self) -> None:
        """Check that exactly one wavelength meter server application is running."""
        server_count = self.get_server_count()
        if server_count == 0:
            msg = "No running wavelength meter server found. Please start the HighFinesse software."
            raise RuntimeError(msg)

        # With several servers, the dll talks to the last accessed one, which need not be the intended instrument
        if server_count > 1:
            msg = (
                f"{server_count} wavelength meter servers are running, but the driver supports only one. Please close "
                "the HighFinesse software of the other instruments."
            )
            raise RuntimeError(msg)

    def _install_wait_event(self) -> None:
        """Install the wait-for-event mechanism that collects every new measurement result for wait_for_wavelength."""
        self.dll.Instantiate(C_INST_NOTIFICATION, C_NOTIFY_INSTALL_WAIT_EVENT, WAIT_EVENT_TIMEOUT_MS, 0)
        self.wait_event_installed = True

    def _remove_wait_event(self) -> None:
        """Remove the wait-for-event mechanism."""
        self.dll.Instantiate(C_INST_NOTIFICATION, C_NOTIFY_REMOVE_WAIT_EVENT, 0, 0)
        self.wait_event_installed = False

    @staticmethod
    def report_error(error_code: float) -> None:
        """Print the meaning of an API error code to the debug widget."""
        message = WAVELENGTH_ERRORS.get(int(error_code), f"Unknown error code {int(error_code)}.")
        debug(f"HighFinesse WS-6: {message}")

    # Communication commands

    @command(returns=("version",), reads="state")
    def get_version(self) -> str:
        """Get the version of the wavelength meter as '<type>.<version>.<revision>.<build>'."""
        return ".".join(str(self.dll.GetWLMVersion(detail)) for detail in range(4))

    @command(returns=("server_count",), reads="state")
    def get_server_count(self) -> int:
        """Get the number of running wavelength meter server applications."""
        return int(self.dll.GetWLMCount(0))

    @command
    def start_measurement_mode(self) -> None:
        """Start the measurement mode of the HighFinesse software."""
        result = int(self.dll.Operation(CTRL_START_MEASUREMENT))
        if result < 0:
            msg = "Cannot start the measurement via the API. Please start it in the HighFinesse software."
            raise CommandError(msg, code=result)

    @command
    def stop_measurement_mode(self) -> None:
        """Stop all measurement activities of the HighFinesse software."""
        result = int(self.dll.Operation(CTRL_STOP_ALL))
        if result < 0:
            msg = "Cannot stop the measurement via the API."
            raise CommandError(msg, code=result)

    @command(returns=("pulse_mode",), reads="setpoint")
    def get_pulse_mode(self) -> int:
        """Get the pulse mode of the HighFinesse software, 0 is continuous wave."""
        return int(self.dll.GetPulseMode(0))

    @command
    def set_pulse_mode(self, pulse_mode: PulseMode) -> None:
        """Set the pulse mode: 0 cw, 1 optically triggered, 2 and 3 external trigger modes 1 and 2.

        The numbering is that of the standard version with external trigger option. Older versions, IR3 and
        double pulse devices number the modes differently, see SetPulseMode in chapter 4.1.2 of the manual.
        """
        result = int(self.dll.SetPulseMode(pulse_mode))
        if result == RES_ERR_NOT_AVAILABLE:
            msg = (
                f"Pulse mode {pulse_mode} is not available. The external TTL trigger is an upgrade option of the "
                "wavelength meter, check whether the HighFinesse software offers 'Pulsed (externally triggered)'."
            )
            raise CommandError(msg, code=result)
        if result < 0:
            msg = f"Cannot set pulse mode {pulse_mode}."
            raise CommandError(msg, code=result)

    @command(returns=("pulse_integration",), reads="setpoint")
    def get_pulse_integration(self) -> Microseconds:
        """Get the integration window of external trigger mode 2, 0 if the mode is not available."""
        return int(self.dll.GetPulseIntegration(0))

    @command
    def set_pulse_integration(self, pulse_integration: Microseconds) -> None:
        """Set the integration window of external trigger mode 2, about 1000 µs to 10000 µs."""
        result = int(self.dll.SetPulseIntegration(pulse_integration))
        if result < 0:
            msg = f"Cannot set the integration window to {pulse_integration} µs."
            raise CommandError(msg, code=result)

    @command
    def clear_events(self) -> None:
        """Discard all results collected for wait_for_wavelength, so that it waits for the next trigger."""
        self.dll.ClearWLMEvents()

    @command(returns=("wavelength",))
    def wait_for_wavelength(self, timeout: Seconds) -> Nanometers:
        """Wait for the next measured wavelength, nan if it could not be calculated.

        Results are collected only while an external trigger is configured. Other events, such as temperature or
        state changes, are skipped.
        """
        mode = ctypes.c_long()
        int_value = ctypes.c_long()
        double_value = ctypes.c_double()

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.is_run_stopped():
                return float("nan")

            result = self.dll.WaitForWLMEvent(ctypes.byref(mode), ctypes.byref(int_value), ctypes.byref(double_value))

            if result == WAIT_EVENT_NOT_INSTALLED:
                msg = "No results are collected. Select an external trigger in the GUI of the driver."
                raise RuntimeError(msg)

            # Negative values are a timeout of this call (-1) or an unknown event (-2), keep waiting
            if result < 0:
                continue

            if mode.value == CMI_DLL_DETACH:
                msg = "The HighFinesse software was closed during the measurement."
                raise RuntimeError(msg)

            if mode.value == CMI_WAVELENGTH_1:
                wavelength = float(double_value.value)
                if wavelength <= 0:
                    self.report_error(wavelength)
                    return float("nan")
                return wavelength

        msg = (
            f"No triggered measurement within {timeout} s. Check the TTL signal at the trigger input 'I' at the rear "
            "of the wavelength meter and that the laser pulse falls into the integration window."
        )
        raise TimeoutError(msg)

    @command(returns=("wavelength",), reads="last")
    def fetch_wavelength(self) -> Nanometers:
        """Get the vacuum wavelength of the last measurement, nan if no value could be measured."""
        wavelength = float(self.dll.GetWavelength(0.0))
        if wavelength <= 0:
            self.report_error(wavelength)
            return float("nan")
        return wavelength

    @command(returns=("frequency",), reads="last")
    def fetch_frequency(self) -> Terahertz:
        """Get the frequency of the last measurement, nan if no value could be measured."""
        frequency = float(self.dll.GetFrequency(0.0))
        if frequency <= 0:
            self.report_error(frequency)
            return float("nan")
        return frequency

    @command(returns=("temperature",), reads="last")
    def fetch_temperature(self) -> Celsius:
        """Get the temperature inside the optical unit, nan if it cannot be measured."""
        temperature = float(self.dll.GetTemperature(0.0))
        if temperature <= ERR_TEMPERATURE:
            self.report_error(temperature - ERR_TEMPERATURE)
            return float("nan")
        return temperature
