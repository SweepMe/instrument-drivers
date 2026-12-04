# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2021-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Hamamatsu C12918

"""SweepMe! Logger driver for the Hamamatsu C12918 acquisition unit, controlled through the vendor's WRange.dll."""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import time
from typing import Annotated, Any, Literal, NoReturn

import numpy as np
from pysweepme.commands import CommandError, Elements, Range, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Points = Annotated[int, Range(1, None)]
TriggerType = Literal[0, 1]
ClockType = Literal[0, 1]
ReadType = Literal[1, 2, 3]
AnalogValues = Annotated[np.ndarray, Elements(int)]
CountValues = Annotated[np.ndarray, Elements(int)]

# GUI label -> nTrigger of WrlSetSetupInfo
TRIGGER_TYPES: dict[str, int] = {"Internal": 0, "External": 1}

# GUI label -> nClock of WrlSetSetupInfo
CLOCK_TYPES: dict[str, int] = {"1 MHz": 0, "100 kHz": 1}

# GUI label -> sampling frequency in Hz, used for the time axis
CLOCK_FREQUENCIES: dict[str, float] = {"1 MHz": 1e6, "100 kHz": 1e5}

# GUI label -> nType of WrlRead: 1 A/D converted data, 2 counter data, 3 both
ACQUISITION_MODES: dict[str, int] = {"Both": 3, "Analog": 1, "Counting": 2}

# nType of WrlRead -> returned variables
ACQUISITION_VARIABLES: dict[int, list[str]] = {1: ["Analog value"], 2: ["Counts"], 3: ["Analog value", "Counts"]}

MAXIMUM_MODULES = 16
"""Number of acquisition units WrlOpen searches for."""

STATUS_TIMEOUT_MS = 10000
"""Timeout of WrlGetStatus in ms."""

STATE_ERROR = -1
STATE_READ_COMPLETE = 4

STATUS_DESCRIPTIONS: dict[int, str] = {
    -1: "The function failed (check the detailed error information).",
    0: "Idle state",
    1: "Measurement is in progress.",
    2: "Measurement is completed.",
    3: "Data is being acquired.",
    4: "Data acquisition is complete.",
}
"""States of WrlGetStatus (WRL_STATE_ERROR, _IDLE, _MEAS_START, _MEAS_COMP, _READ_START, _READ_COMP)."""

ERROR_DESCRIPTIONS: dict[int, str] = {
    0: "Ended successfully",
    1: "An unknown error was detected",
    2: "No device was found",
    3: "No driver was found",
    4: "System memory is insufficient",
    5: "Device is not ready",
    6: "Communication timeout occurred",
    7: "An error occurred in library",
    10: "Not open",
    11: "Already open",
    12: "No device was found",
    13: "Maximum number of devices exceeded",
    20: "Measurement has not started",
    21: "Measurement has already started",
    22: "Master is not specified",
    23: "Two or more masters are specified",
    30: "Acquisition has not started",
    31: "Acquisition has already started",
    40: "Handle is invalid",
    41: "Device is invalid",
    42: "Function is incorrect",
    43: "Parameter is incorrect",
}
"""Error codes of WrlGetLastError (WRS_SUCCESS, WRS_UNKNOWN, ..., WRS_INVALID_ARGUMENT)."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """SweepMe! Logger driver for the Hamamatsu C12918 acquisition unit.

    Acquires an array of A/D converted values, counts or both with the internal or an external trigger, and returns
    the arrays or their averages.
    """

    def __init__(self) -> None:
        """Define the returned variables; the DLL is loaded in connect()."""
        super().__init__()

        self.shortname = "C12918"

        self.variables = ["AD", "CD"]
        self.units = ["", ""]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.gui_parameters: dict[str, Any] = {}
        self.lib: Any = None
        self.handles: dict[int, ctypes.wintypes.HANDLE] = {}
        self.handle: ctypes.wintypes.HANDLE | None = None

        self.points: int = 1000
        self.trigger_type: int = 0
        self.clock_type: int = 0
        self.clock_frequency: float = 1e6
        self.acquisition_mode: int = 3
        self.do_average: bool = True

        self.analog_values: Any = np.array([])
        self.count_values: Any = np.array([])

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002 - fixed fields
        """Return the GUI fields with their defaults."""
        return {
            "Points": 1000,
            "Trigger": list(TRIGGER_TYPES),
            "Clock": list(CLOCK_TYPES),
            "Acquisition": list(ACQUISITION_MODES),
            "Average array": True,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the returned variables; configure() converts and checks the values."""
        self.gui_parameters = parameters

        if parameters.get("Average array", True):
            self.variables = []
            self.units = []
            self.plottype = []
            self.savetype = []
        else:
            self.variables = ["Time"]
            self.units = ["s"]
            self.plottype = [True]
            self.savetype = [True]

        # an unknown label is refused in configure(); until then, the variables of "Both" are shown
        acquisition_mode = ACQUISITION_MODES.get(parameters.get("Acquisition", "Both"), 3)
        acquisition_variables = ACQUISITION_VARIABLES[acquisition_mode]
        self.variables += acquisition_variables
        self.units += [""] * len(acquisition_variables)
        self.plottype += [True] * len(acquisition_variables)
        self.savetype += [True] * len(acquisition_variables)

    # check_driver: ignore DC004 - a hook of the Logger module
    def find_ports(self) -> list[str]:
        """Return the IDs of all connected acquisition units."""
        self.load_dll()
        handles = self.open_modules()
        self.close_module()

        if len(handles) > 0:
            return list(map(str, handles.keys()))
        return ["No acquisition units found!"]

    def connect(self) -> None:
        """Load WRange.dll."""
        self.load_dll()

    def initialize(self) -> None:
        """Open the acquisition units and select the one whose ID is chosen as port."""
        self.open_modules()

        port_string = str(self.gui_parameters.get("Port", ""))
        if not port_string.isdigit():
            msg = (
                f"Port '{port_string}' is no acquisition unit ID. Use 'Find ports' and select the ID that is set at "
                "the C12918 acquisition unit."
            )
            raise ValueError(msg)

        if self.get_handle(int(port_string)) is None:
            msg = f"No acquisition unit with ID {port_string} was found. Found IDs: {list(self.handles)}."
            raise ValueError(msg)

        self.get_module_info()

    def deinitialize(self) -> None:
        """Close all acquisition units."""
        self.close_module()

    def configure(self) -> None:
        """Convert and check the GUI values, then write the setup to the acquisition unit."""
        parameters = self.gui_parameters

        try:
            self.points = int(parameters.get("Points", 1000))
        except (TypeError, ValueError) as e:
            msg = f"Points must be a whole number, not '{parameters.get('Points')}'."
            raise ValueError(msg) from e
        if self.points < 1:
            msg = f"Points must be at least 1, not {self.points}."
            raise ValueError(msg)

        self.trigger_type = lookup(TRIGGER_TYPES, "Trigger", parameters.get("Trigger", "Internal"))
        clock = parameters.get("Clock", "1 MHz")
        self.clock_type = lookup(CLOCK_TYPES, "Clock", clock)
        self.clock_frequency = CLOCK_FREQUENCIES[clock]
        self.acquisition_mode = lookup(ACQUISITION_MODES, "Acquisition", parameters.get("Acquisition", "Both"))
        self.do_average = bool(parameters.get("Average array", True))

        self.set_setup_info(self.points, self.trigger_type, self.clock_type)

    def measure(self) -> None:
        """Start the acquisition."""
        self.start_module()
        self.get_status()

    def request_result(self) -> None:
        """Wait for the acquired data, read it and stop the acquisition."""
        self.analog_values, self.count_values = self.read_data(self.acquisition_mode)
        self.get_status()
        self.stop_module()

    def call(self) -> list[Any]:
        """Return the time axis (unless averaged) and the selected data, as arrays or as their averages."""
        analog_values = self.analog_values
        count_values = self.count_values

        if self.do_average:
            analog_values = np.average(analog_values)
            count_values = np.average(count_values)
            results = []
        else:
            results = [np.arange(self.points) / self.clock_frequency]

        if self.acquisition_mode == 1:  # analog
            results += [analog_values]
        elif self.acquisition_mode == 2:  # noqa: PLR2004 - counter
            results += [count_values]
        else:  # both
            results += [analog_values, count_values]

        return results

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # The commands act on the acquisition unit selected as port. Every one of them is a call of WRange.dll.

    @command(returns=("identification",), reads="state", composite=True)
    def get_identification(self) -> str:
        """Return the module ID of the acquisition unit and the versions of the WRange library and driver."""
        module_id, max_points = self.get_module_info()
        library_version, driver_version = self.get_version()
        return (
            f"Hamamatsu C12918, module ID {module_id}, maximum points {max_points}, "
            f"WRange library version {library_version}, driver version {driver_version}"
        )

    @command(returns=("library_version", "driver_version"), reads="state")
    def get_version(self) -> tuple[int, int]:
        """Return the versions of the WRange library and of the device driver (WrlGetVersion)."""
        library_version = self.lib.WrlGetVersion(ctypes.c_int(0))
        driver_version = self.lib.WrlGetVersion(ctypes.c_int(1))
        return int(library_version), int(driver_version)

    @command(returns=("last_error",), reads="state")
    def get_last_error(self) -> int:
        """Return the code of the last error of the WRange library, 0 if none (WrlGetLastError)."""
        return int(self.lib.WrlGetLastError())

    @command(returns=("status",), reads="state")
    def get_status(self) -> int:
        """Return the state: 0 idle, 1 measuring, 2 measured, 3 reading data, 4 data read (WrlGetStatus)."""
        status = self.lib.WrlGetStatus(self.handle, ctypes.c_ulong(STATUS_TIMEOUT_MS))
        if status == STATE_ERROR:
            self._raise_last_error("WrlGetStatus")
        return int(status)

    @command(returns=("module_id", "max_points"), reads="state")
    def get_module_info(self) -> tuple[int, int]:
        """Return the module ID and the maximum number of points of the acquisition unit (WrlGetModuleInfo)."""
        module_id = ctypes.c_uint()
        max_points = ctypes.c_ulong()
        success = self.lib.WrlGetModuleInfo(self.handle, ctypes.byref(module_id), ctypes.byref(max_points))
        if success == 0:
            self._raise_last_error("WrlGetModuleInfo")
        return module_id.value, max_points.value

    @command
    def set_setup_info(self, points: Points, trigger_type: TriggerType, clock_type: ClockType) -> None:
        """Set the number of points, the trigger (0 internal, 1 external) and the clock (0 1 MHz, 1 100 kHz)."""
        power = ctypes.c_bool()  # only for compatibility with previous versions, not used by the unit
        success = self.lib.WrlSetSetupInfo(
            self.handle,
            ctypes.c_ulong(points),
            ctypes.c_uint(trigger_type),
            ctypes.c_uint(clock_type),
            power,
        )
        if success == 0:
            self._raise_last_error("WrlSetSetupInfo")
        self.points = points

    @command(returns=("points", "trigger_type", "clock_type"), reads="setpoint")
    def get_setup_info(self) -> tuple[int, int, int]:
        """Return the number of points, the trigger type and the clock type (WrlGetSetupInfo)."""
        trigger_type = ctypes.c_uint()
        clock_type = ctypes.c_uint()
        points = ctypes.c_ulong()
        power = ctypes.c_bool()
        success = self.lib.WrlGetSetupInfo(
            self.handle,
            ctypes.byref(points),
            ctypes.byref(trigger_type),
            ctypes.byref(clock_type),
            ctypes.byref(power),
        )
        if success == 0:
            self._raise_last_error("WrlGetSetupInfo")
        return points.value, trigger_type.value, clock_type.value

    @command
    def start_module(self) -> None:
        """Start the acquisition of the selected acquisition unit (WrlStart)."""
        handles = (ctypes.wintypes.HANDLE * 1)(self.handle)
        success = self.lib.WrlStart(handles, ctypes.c_uint(1))
        if success == 0:
            self._raise_last_error("WrlStart")

    @command
    def stop_module(self) -> None:
        """Stop the acquisition (WrlStop)."""
        success = self.lib.WrlStop()
        if success == 0:
            self._raise_last_error("WrlStop")

    # WrlRead is called here and not in a command of its own: it only starts the transfer into the buffers, which
    # are complete when the state is 'Data acquisition is complete'.
    @command(returns=("analog_value", "counts"), reads="last", composite=True)
    def read_data(self, read_type: ReadType) -> tuple[AnalogValues, CountValues]:
        """Read the acquired points: read type 1 A/D data, 2 counter data, 3 both; waits until the data is read."""
        points = self.points
        buffer_analog = (ctypes.c_ushort * points)()
        buffer_counts = (ctypes.c_byte * points)()
        buffer_mf = (ctypes.wintypes.PBYTE * points)()
        size = ctypes.c_ulong(points)

        success = self.lib.WrlRead(self.handle, ctypes.c_uint(read_type), buffer_analog, buffer_counts, buffer_mf, size)
        if success == 0:
            self._raise_last_error("WrlRead")

        while self.get_status() != STATE_READ_COMPLETE:
            if self.is_run_stopped():
                break
            time.sleep(0.01)

        # The A/D buffer is unsigned 16 bit but read as signed int16, as in the original driver
        analog_values = np.ndarray((points,), dtype=np.int16, buffer=buffer_analog, order="C")
        count_values = np.ndarray((points,), dtype=np.int8, buffer=buffer_counts, order="C")
        return analog_values, count_values

    # --- Helpers ---

    def load_dll(self) -> None:
        """Load WRange.dll, or raise naming where to put it."""
        try:
            self.lib = ctypes.windll.LoadLibrary("WRange.dll")
        except OSError as e:
            msg = (
                "WRange.dll was not found. Copy it from the CD shipped with the acquisition unit into the folder of "
                "this driver or into the folder 'ExternalLibraries' of the public SweepMe! folder."
            )
            raise FileNotFoundError(msg) from e

    def open_modules(self) -> dict[int, ctypes.wintypes.HANDLE]:
        """Open all connected acquisition units (WrlOpen) and return their handles by ID."""
        handle_array_type = ctypes.wintypes.HANDLE * MAXIMUM_MODULES
        id_array_type = ctypes.c_uint * MAXIMUM_MODULES

        self.lib.WrlOpen.restype = ctypes.c_short
        self.lib.WrlOpen.argtypes = [
            ctypes.POINTER(handle_array_type),
            ctypes.POINTER(id_array_type),
            ctypes.c_uint,
        ]

        handle_array = handle_array_type()
        id_array = id_array_type()
        number_of_modules = self.lib.WrlOpen(
            ctypes.byref(handle_array),
            ctypes.byref(id_array),
            ctypes.c_uint(MAXIMUM_MODULES),
        )

        self.handles = {}
        if number_of_modules == STATE_ERROR:
            debug(f"Hamamatsu C12918: WrlOpen failed: {self._last_error_text()}")
            return {}

        for i in range(number_of_modules):
            self.handles[id_array[i]] = ctypes.wintypes.HANDLE(handle_array[i])
        return self.handles

    def close_module(self) -> None:
        """Close all acquisition units (WrlClose); a failure is only logged, so that teardown continues."""
        if self.lib is None:
            return
        success = self.lib.WrlClose()
        if success == 0:
            debug(f"Hamamatsu C12918: WrlClose failed: {self._last_error_text()}")

    # check_driver: ignore DC004 - a helper of initialize() that selects a stored handle, no call of the DLL
    def get_handle(self, module_id: int) -> ctypes.wintypes.HANDLE | None:
        """Select and return the handle of the acquisition unit with the given ID, None if it was not found."""
        if module_id in self.handles:
            self.handle = self.handles[module_id]
            return self.handle
        return None

    def _last_error_text(self) -> str:
        """Return the last error of the WRange library as text."""
        error_code = self.get_last_error()
        return f"{ERROR_DESCRIPTIONS.get(error_code, 'Unknown error')} (code {error_code})"

    def _raise_last_error(self, function: str) -> NoReturn:
        """Raise a CommandError with the last error of the WRange library."""
        error_code = self.get_last_error()
        msg = f"Hamamatsu C12918: {function} failed: {ERROR_DESCRIPTIONS.get(error_code, 'Unknown error')}."
        raise CommandError(msg, code=error_code)
