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
#
# SweepMe! driver
# * Module: Switch
# * Instrument: Keysight 8160xx

from __future__ import annotations

import contextlib
import struct
import time
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme import debug
from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# GUI output path -> instrument output path
OUTPUT_PATHS = {
    "High Power": "HIGHpower",
    "Low SSE": "LOWSse",
    "Both (High Power regulated)": "BHRegulated",
    "Both (Low SSE regulated)": "BLRegulated",
}

POWER_UNITS = ["dBm", "W"]

# the slot of the laser module in the mainframe
Slot = Annotated[int, Selector()]
OutputPath = Literal["HIGHpower", "LOWSse", "BHRegulated", "BLRegulated"]
PowerUnit = Literal["dBm", "W"]
# DISabled, AVGover (averaging over), MEASure (measurement), MODulation, STFinished (step finished), SWFinished (sweep
# finished), SWStarted (sweep started)
OutputTrigger = Literal["dis", "avg", "meas", "mod", "stf", "swf", "sws"]
SweepMode = Literal["stepped", "manual", "continuous"]
Nanometers = Annotated[float, Unit("nm")]
ScanSpeed = Annotated[float, Unit("nm/s")]


class Device(EmptyDevice):
    """Driver for the Keysight 8160xx Laser module."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "8160xx"  # short name will be shown in the sequencer

        self.variables = ["Wavelength", "Power"]
        self.units = ["nm", "W"]  # the power unit is set in apply_gui_parameters
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Communication Parameters
        self.port_string: str = ""
        self.port_manager = True
        self.port_types = ["GPIB"]
        self.port_properties = {
            # :SYSTem:PRESet of the mainframe takes several seconds, *OPC? only answers when it is done
            "timeout": 10,
        }

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.slot: int = 0
        self.output_path: str = "Low SSE"
        self.output_paths_dict = OUTPUT_PATHS

        # Power
        self.power_level: str = ""
        self.power_unit: str = ""
        self.power_min: float = -1  # in current unit
        self.power_max: float = -1  # in current unit

        # Wavelength
        self.wavelength: str = ""
        self.wavelength_max: float = -1  # in nm
        self.wavelength_min: float = -1  # in nm

        # Measurement variables
        self.sweep_mode: str = "None"
        self.measured_power: float = -1
        self.measured_wavelength: float | np.ndarray = -1

        # List mode
        self.list_mode: bool = False
        self.list_start: float = 0.0  # Start of the list in nm
        self.list_stop: float = 0.0  # Stop of the list in nm
        self.list_step: float = 10  # step size in nm
        self.scan_speed: float = 10.0  # Scan speed in nm/s

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        new_parameters: dict[str, Any] = {
            "SweepMode": ["None", "Wavelength", "Power"],
            "Slot": 0,
            "Output Path": list(OUTPUT_PATHS),
            "Wavelength in nm": "1550.0",
            "Power unit": POWER_UNITS,
            "Power": "0.0",
            "Mode": ["Single", "List"],
        }

        if "List" in parameters.get("Mode", "Single"):
            new_parameters.update(
                {
                    "List Start in nm": "1250",
                    "List Stop in nm": "1650",
                    "List Step in nm": "10",
                    "Scan speed in nm/s": "10",
                },
            )

            # remove wavelength from parameters
            with contextlib.suppress(KeyError):
                del new_parameters["Wavelength in nm"]

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.sweep_mode = parameters.get("SweepMode", "")
        self.output_path = parameters.get("Output Path", "")
        self.wavelength = parameters.get("Wavelength in nm", "")
        self.power_level = parameters.get("Power", "")
        self.power_unit = parameters.get("Power unit", "dBm")
        self.list_mode = parameters.get("Mode", "Single") == "List"

        self.units = ["nm", self.power_unit]

    def initialize(self) -> None:
        """Initialize the device. This function is called only once at the start of the measurement."""
        self.slot = int(self.gui_parameters.get("Slot", 0))

        # Reset / Preset. The preset affects all modules of the mainframe, and the mainframe does not answer other
        # queries until it is done, so wait for it before the first query.
        self.clear_status()
        self.preset()
        self.wait_for_operation_complete()

        # A query to an empty slot is never answered, which would show up as a timeout of the next query
        self.check_slot()
        self.update_wavelength_range()

    def configure(self) -> None:
        """Configure the device. This function is called every time the device is used in the sequencer."""
        self.slot = int(self.gui_parameters.get("Slot", 0))
        if self.output_path not in OUTPUT_PATHS:
            msg = f"Invalid output path '{self.output_path}'. Use {list(OUTPUT_PATHS)}."
            raise ValueError(msg)
        if self.power_unit not in POWER_UNITS:
            msg = f"Invalid power unit '{self.power_unit}'. Use {POWER_UNITS}."
            raise ValueError(msg)

        self.set_output_path(self.slot, OUTPUT_PATHS[self.output_path])
        self.set_power_unit(self.slot, self.power_unit)
        # the power range depends on the power unit
        self.update_power_range()

        if self.list_mode:
            if self.sweep_mode == "Wavelength":
                msg = "SweepMe! cannot sweep wavelength if the device does a wavelength sweep."
                raise ValueError(msg)
            self.configure_list_mode()

        if self.sweep_mode != "Power":
            try:
                power_level_float = float(self.power_level)
            except ValueError:
                msg = f"Invalid power level '{self.power_level}'. Must be a number."
                raise ValueError(msg) from None
            self.apply_power(power_level_float)

        if self.sweep_mode != "Wavelength" and not self.list_mode:
            try:
                wavelength_float = float(self.wavelength)
            except ValueError:
                msg = f"Invalid wavelength '{self.wavelength}'. Must be a number."
                raise ValueError(msg) from None
            self.verify_wavelength(wavelength_float)
            self.set_wavelength(self.slot, wavelength_float)

    def poweron(self) -> None:
        """Turn on the power."""
        self.set_output(self.slot, True)

    def poweroff(self) -> None:
        """Turn off the power."""
        self.set_output(self.slot, False)

    def apply(self) -> None:
        """Set the sweep value as wavelength or power; in list mode only the power can be swept."""
        value = float(self.value)

        if self.sweep_mode.startswith("Wavelength"):
            self.verify_wavelength(value)
            self.set_wavelength(self.slot, value)
        elif self.sweep_mode.startswith("Power"):
            self.apply_power(value)

    def measure(self) -> None:
        """Trigger the acquisition of new data."""
        if self.list_mode:
            self.start_sweep(self.slot)
        else:
            self.measured_wavelength = self.get_wavelength(self.slot)
            self.measured_power = self.get_power(self.slot)

    def request_result(self) -> None:
        """Wait for the sweep to finish."""
        if self.list_mode:
            self.wait_for_sweep_completion()
            self.measured_wavelength = self.get_lambda_logging_data(self.slot)
            self.measured_power = self.get_power(self.slot)

    def call(self) -> list[float | np.ndarray]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        return [
            self.measured_wavelength,
            self.measured_power,
        ]

    # --- Helper functions ---

    def configure_list_mode(self) -> None:
        """Configure the device for wavelength sweeps in list mode."""
        self.list_start = float(self.gui_parameters.get("List Start in nm", "1250"))
        self.list_stop = float(self.gui_parameters.get("List Stop in nm", "1650"))
        self.list_step = float(self.gui_parameters.get("List Step in nm", "10"))
        self.scan_speed = float(self.gui_parameters.get("Scan speed in nm/s", "10"))

        # activate trigger connectors (1 = DEFault)
        self.set_trigger_configuration(1)
        # Continuous sweep with lambda logging requires laser output trigger to be set to "Step Finished"
        self.set_output_trigger(self.slot, "stf")

        # Laser Lambda Logging settings. The sweep commands address the slot of the laser, as other slots of the
        # mainframe can hold further modules.
        self.set_sweep_mode(self.slot, "continuous")

        # Depending on the device model, only certain scan speeds might be allowed
        self.set_sweep_speed(self.slot, self.scan_speed)
        self.update_wavelength_range()  # range might change depending on scan speed

        for wavelength in [self.list_start, self.list_stop]:
            self.verify_wavelength(wavelength)

        self.set_sweep_start(self.slot, self.list_start)
        self.set_sweep_step(self.slot, self.list_step)
        self.set_sweep_stop(self.slot, self.list_stop)
        self.set_sweep_cycles(self.slot, 1)

        # Check if device accepts the settings
        status = self.check_sweep(self.slot)
        if "OK" not in status:
            msg = f"Laser sweep configuration not accepted by the device. Status: {status}"
            raise ValueError(msg)

        # turn on lambda logging for the laser. Important to allow readout of wavelength data afterwards
        self.set_lambda_logging(self.slot, True)

    def wait_for_sweep_completion(self) -> None:
        """Wait until the sweep is completed, the measurement is aborted, or the timeout is reached."""
        # Calculate expected measurement time
        expected_time = (self.list_stop - self.list_start) / self.scan_speed
        timeout_s = max(expected_time * 2, 15)

        time_start = time.time()
        while not self.is_run_stopped():
            if self.get_sweep_state(self.slot) == 0:
                # Sweep finished successfully
                break

            if time.time() - time_start > timeout_s:
                msg = f"Sweep did not finish within the timeout period of {timeout_s}s."
                raise TimeoutError(msg)

            time.sleep(0.1)

    def update_wavelength_range(self) -> None:
        """Read the allowed laser wavelength range in nm, which verify_wavelength checks against."""
        self.wavelength_min, self.wavelength_max = self.get_wavelength_range(self.slot)

    def verify_wavelength(self, wavelength_nm: float) -> None:
        """Check if the given wavelength in nm is supported by the device."""
        if self.wavelength_max <= 0 or self.wavelength_min <= 0:
            self.update_wavelength_range()

        if not self.wavelength_max >= wavelength_nm >= self.wavelength_min:
            msg = (
                f"Invalid wavelength {wavelength_nm} nm not in instrument range "
                f"[{round(self.wavelength_min)} nm, {round(self.wavelength_max)} nm]"
            )
            raise ValueError(msg)

    def update_power_range(self) -> None:
        """Read the allowed laser power range in the current unit, which apply_power checks against."""
        self.power_min, self.power_max = self.get_power_range(self.slot)

    def apply_power(self, power: float) -> None:
        """Check the power against the instrument range, set it and compare it with the power read back."""
        if self.power_max <= 0 or self.power_min <= 0:
            self.update_power_range()

        if not self.power_max >= power >= self.power_min:
            msg = (
                f"Invalid power {power} {self.power_unit} not in instrument range "
                f"[{self.power_min} {self.power_unit}, {self.power_max} {self.power_unit}]"
            )
            raise ValueError(msg)

        self.set_power(self.slot, power)
        set_power = self.get_power(self.slot)
        if power != 0 and abs(set_power - power) / abs(power) > 0.05:  # noqa: PLR2004 - 5 % tolerance
            debug(
                f"Set power {power} {self.power_unit} differs from readback power {set_power} {self.power_unit} by "
                f"more than 5%. Check attenuator settings.",
            )
        elif power == 0 and set_power != 0:
            debug(
                f"Set power is 0 {self.power_unit} but readback power is {set_power} {self.power_unit}. "
                f"Check attenuator settings.",
            )

    def check_slot(self) -> None:
        """Raise if the selected slot of the mainframe is empty.

        The check only gives a clearer error message, so a mainframe that does not answer the query is accepted.
        """
        try:
            slot_empty = self.is_slot_empty(self.slot)
        except Exception:  # VISA timeouts have no common exception class across pyvisa versions
            debug(f"Keysight 8160xx: cannot check whether slot {self.slot} of the mainframe is empty.")
            return

        if slot_empty:
            msg = (
                f"Slot {self.slot} of the mainframe is empty. Select the slot of the laser module, e.g. 0 for the "
                f"laser at the back of an 8164 mainframe."
            )
            raise ValueError(msg)

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the device."""
        return self.port.query("*IDN?")

    @command
    def clear_status(self) -> None:
        """Clear the status registers and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command
    def preset(self) -> None:
        """Set the instrument to its preset state."""
        self.port.write(":SYSTem:PRESet")

    @command
    def wait_for_operation_complete(self) -> None:
        """Wait until all pending operations, e.g. a preset, are completed.

        *OPC? is only answered when the operations are done, so the wait is limited by the port timeout.
        """
        response = self.port.query("*OPC?").strip()
        if response.lstrip("+") != "1":
            msg = f"Unexpected response '{response}' to *OPC? of the Keysight 8160xx mainframe."
            raise RuntimeError(msg)

    @command(returns=("slot_empty",), reads="state")
    def is_slot_empty(self, slot: Slot) -> bool:
        """Return whether a slot of the mainframe holds no module."""
        return self.port.query(f":SLOT{slot}:EMPTy?").strip().lstrip("+") == "1"

    @command(returns=("wavelength",), reads="setpoint")
    def get_wavelength(self, slot: Slot) -> Nanometers:
        """Get the current wavelength in nm."""
        return float(self.port.query(f"SOURce{slot}:WAVelength?")) * 1e9

    @command
    def set_wavelength(self, slot: Slot, wavelength: Nanometers) -> None:
        """Set the wavelength in nm."""
        self.port.write(f"SOURce{slot}:WAVelength {wavelength}NM")

    @command(returns=("wavelength_min", "wavelength_max"), reads="state")
    def get_wavelength_range(self, slot: Slot) -> tuple[Nanometers, Nanometers]:
        """Get the allowed laser wavelength range in nm."""
        wavelength_min = float(self.port.query(f"source{slot}:wav? min")) * 1e9
        wavelength_max = float(self.port.query(f"source{slot}:wav? max")) * 1e9
        return wavelength_min, wavelength_max

    @command
    def set_power(self, slot: Slot, power: float) -> None:
        """Set the power in dBm or W depending on set_power_unit."""
        self.port.write(f"SOURce{slot}:POWer:LEVel:IMMediate:AMPLitude {power}")

    @command(returns=("power",))
    def get_power(self, slot: Slot) -> float:
        """Get the output power in the current unit.

        The value returned is the actual amplitude that is output, which may be different from the value set for the
        output. If these two figures are not the same, it is indicated in the :STATus:OPERation register
        (see manual page 149)
        """
        return float(self.port.query(f"sour{slot}:pow?"))

    @command(returns=("power_min", "power_max"), reads="state")
    def get_power_range(self, slot: Slot) -> tuple[float, float]:
        """Get the allowed laser power range in current unit."""
        power_min = float(self.port.query(f"SOURce{slot}:POWer:LEVel:IMMediate:AMPLitude? MIN"))
        power_max = float(self.port.query(f"SOURce{slot}:POW? MAX"))
        return power_min, power_max

    @command
    def set_power_unit(self, slot: Slot, power_unit: PowerUnit) -> None:
        """Set the laser power unit, dBm or W; the power range changes with it."""
        self.port.write(f"SOURce{slot}:POWer:UNIT {power_unit}")

    @command
    def set_output_path(self, slot: Slot, output_path: OutputPath) -> None:
        """Set the output path of the tunable laser: high power, low SSE, or both regulated by one of them."""
        self.port.write(f"output{slot}:path {output_path}")

    @command
    def set_output(self, slot: Slot, output: bool) -> None:
        """Turn the laser output on or off."""
        self.port.write(f"OUTPut{slot}:STATe {1 if output else 0}")

    @command(returns=("sweeping",), reads="state")
    def is_sweeping(self, slot: Slot) -> bool:
        """Check if a wavelength sweep is active."""
        state = self.port.query(f"SOURce{slot}:WAV:SWEep:STATe?")
        return state.strip() != "0"

    @command(returns=("sweep_state",), reads="state")
    def get_sweep_state(self, slot: Slot) -> int:
        """Return the state of the wavelength sweep, 0 when no sweep runs."""
        # the status is returned with a leading '+'
        return int(self.port.query(f"source{slot}:wav:sweep:state?")[1])

    @command
    def set_trigger_configuration(self, trigger_configuration: int) -> None:
        """Set the trigger configuration of the mainframe; 1 (DEFault) activates the trigger connectors."""
        self.port.write(f"trigger:configuration {trigger_configuration}")

    @command
    def set_output_trigger(self, slot: Slot, output_trigger: OutputTrigger) -> None:
        """Set when the laser module sends an output trigger, e.g. 'stf' when a sweep step finished."""
        self.port.write(f"trigger{slot}:output {output_trigger}")

    @command
    def set_sweep_mode(self, slot: Slot, sweep_mode: SweepMode) -> None:
        """Set the mode of the wavelength sweep."""
        self.port.write(f"sour{slot}:wav:swe:mode {sweep_mode}")

    @command
    def set_sweep_speed(self, slot: Slot, scan_speed: ScanSpeed) -> None:
        """Set the speed of a continuous wavelength sweep; the allowed wavelength range may change with it."""
        self.port.write(f"sour{slot}:wav:swe:speed {scan_speed}nm/s")

    @command
    def set_sweep_start(self, slot: Slot, sweep_start: Nanometers) -> None:
        """Set the start wavelength of the sweep."""
        self.port.write(f"sour{slot}:wav:swe:start {sweep_start}nm")

    @command
    def set_sweep_step(self, slot: Slot, sweep_step: Nanometers) -> None:
        """Set the step width of the sweep."""
        self.port.write(f"sour{slot}:wav:swe:step:width {sweep_step}nm")

    @command
    def set_sweep_stop(self, slot: Slot, sweep_stop: Nanometers) -> None:
        """Set the stop wavelength of the sweep."""
        self.port.write(f"sour{slot}:wav:swe:stop {sweep_stop}nm")

    @command
    def set_sweep_cycles(self, slot: Slot, sweep_cycles: int) -> None:
        """Set the number of cycles of the sweep."""
        self.port.write(f"sour{slot}:wav:swe:cycles {sweep_cycles}")

    @command(returns=("sweep_check",), reads="state")
    def check_sweep(self, slot: Slot) -> str:
        """Return whether the sweep parameters are consistent: 'OK' or the reason why not."""
        return self.port.query(f"sour{slot}:wav:swe:chec?")

    @command
    def set_lambda_logging(self, slot: Slot, lambda_logging: bool) -> None:
        """Switch the lambda logging on or off; it records the wavelength of each step of a continuous sweep."""
        self.port.write(f"sour{slot}:wav:swe:llog {'ON' if lambda_logging else 'OFF'}")

    @command
    def start_sweep(self, slot: Slot) -> None:
        """Start the wavelength sweep."""
        self.port.write(f":sour{slot}:wav:swe START")

    @command(returns=("wavelength",), reads="last")
    def get_lambda_logging_data(self, slot: Slot) -> np.ndarray:
        """Get the lambda logging data in nm after a sweep in list mode.

        Data is returned from the device as a binary block that contains each wavelength step of the lambda logging
        operation. Each value is an 8-byte long double in Intel byte order.
        """
        self.port.write(f"sour{slot}:read:data? llog")

        # IEEE 488.2 definite length block: #<number of digits><length><payload>, then the terminator
        header = self.port.read_bytes(2)
        if header[0:1] != b"#":
            msg = "Lambda logging data does not start with a header. This is unexpected."
            raise ValueError(msg)
        num_bytes = int(self.port.read_bytes(int(header[1:2])))
        data = self.port.read_bytes(num_bytes)
        self.port.read_bytes(1)  # the terminator

        # Parse the binary data: each value is an 8-byte little-endian double
        num_values = len(data) // 8
        return np.array(list(struct.unpack("<" + "d" * num_values, data))) * 1e9
