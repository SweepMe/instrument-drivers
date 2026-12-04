# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2023-2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Keysight N777x Tunable Laser

from __future__ import annotations

import contextlib
import struct
import time
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme import debug
from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# GUI trigger label -> trigger configuration
TRIGGER_MODES = {
    "Default": "DEF",
    "Disabled": "DIS",
    "Pass trough": "PASS",
}

# GUI power unit -> conversion factor to the unit of the instrument; the instrument does not support mW directly
POWER_UNITS = {
    "dBm": 1,  # default
    "W": 1,
    "mW": 1e-3,
}

# GUI wavelength unit -> conversion factor to m
WAVELENGTH_CONVERSIONS = {
    "nm": 1e-9,
    "µm": 1e-6,
    "mm": 1e-3,
    "m": 1e0,
    "pm": 1e-12,
}

# the value the instrument returns instead of a power it cannot measure
ERROR_VALUE = 3.402823e38

PowerUnit = Literal["dBm", "W", "mW"]
# DISabled or 0, DEFault or 1, PASSthrough or 2
TriggerConfiguration = Literal["DIS", "DEF", "PASS", "0", "1", "2"]
# DIS: never, STF: when a sweep step finishes, SWF: when a sweep cycle finishes, SWST: when a sweep cycle starts
TriggerOutput = Literal["DIS", "STF", "SWF", "SWST"]
SweepMode = Literal["STEP", "MAN", "CONT"]
Meters = Annotated[float, Unit("m")]
Nanometers = Annotated[float, Unit("nm")]
ScanSpeed = Annotated[float, Unit("nm/s")]


class Device(EmptyDevice):
    """Driver for the Keysight N777x Tunable Laser Module."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "N777x"  # short name will be shown in the sequencer
        self.variables = ["Wavelength", "Power"]
        self.units = ["nm", "W"]  # will be overwritten in apply_gui_parameters
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Port configuration
        self.port_manager = True
        self.port_types = ["GPIB", "USBTMC", "TCPIP"]
        self.port_properties = {
            "timeout": 10,
            "EOL": "\n",
        }
        self.port_string = ""

        # Trigger
        self.trigger_modes = TRIGGER_MODES
        self.trigger_config: str = "DEF"

        # Power
        self.power_level: float = -1
        self.power_units = POWER_UNITS
        self.power_unit: str = ""
        self.power_conversion: float = 1
        self.pow_max: float = -1
        self.pow_min: float = -1

        # Wavelength
        self.wavelength: float = -1
        self.wavelength_conversions = WAVELENGTH_CONVERSIONS
        self.wavelength_unit: str = ""
        self.wavelength_conversion: float = 1
        self.wln_max: float = -1
        self.wln_min: float = -1

        # Measurement variables
        self.sweepmode: str = "None"
        self.measured_power: float | np.ndarray = -1
        self.measured_wavelength: float | np.ndarray = -1

        # List mode
        self.list_mode: bool = False
        self.list_start: float = 0.0  # Start of the list in nm
        self.list_stop: float = 0.0  # Stop of the list in nm
        self.list_step: float = 10  # step size in nm
        self.scan_speed: float = 10.0  # Scan speed in nm/s

        self.debug_mode: bool = False  # Debug errors and warnings

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Returns a dictionary with keys and values to generate GUI elements in the SweepMe! GUI."""
        new_parameters: dict[str, Any] = {
            "Power level": "0.0",  # default is 0 dBm = 1 mW
            "Power unit": list(POWER_UNITS),
            "Wavelength": "1550.0",
            "Wavelength unit": list(WAVELENGTH_CONVERSIONS),
            "SweepMode": ["None", "Wavelength", "Power"],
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
                del new_parameters["Wavelength"]
                del new_parameters["Wavelength unit"]
        else:
            new_parameters["Trigger"] = list(TRIGGER_MODES)

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.sweepmode = parameters.get("SweepMode", "None")
        self.port_string = parameters.get("Port", "")  # auto used by port manager

        self.power_level = float(parameters.get("Power level", "0.0"))
        self.wavelength = float(parameters.get("Wavelength", "1550.0"))
        self.power_unit = parameters.get("Power unit", "W")
        self.power_conversion = POWER_UNITS.get(self.power_unit, 1)
        self.wavelength_unit = parameters.get("Wavelength unit", "nm")
        self.wavelength_conversion = WAVELENGTH_CONVERSIONS.get(self.wavelength_unit, 1e-9)

        self.units = [self.wavelength_unit, self.power_unit]

        if parameters.get("Mode", "Single") == "List":
            self.list_mode = True
            self.list_start = float(parameters.get("List Start in nm", "1250"))
            self.list_stop = float(parameters.get("List Stop in nm", "1650"))
            self.list_step = float(parameters.get("List Step in nm", "10"))
            self.scan_speed = float(parameters.get("Scan speed in nm/s", "10"))
        else:
            self.list_mode = False
            trigger_mode_str = parameters.get("Trigger", "Default")
            self.trigger_config = TRIGGER_MODES.get(trigger_mode_str, "DEF")

    def initialize(self) -> None:
        """Initialize the device. This function is called only once at the start of the measurement."""
        if self.power_unit not in POWER_UNITS:
            msg = f"Invalid power unit {self.power_unit}. Choose from {list(POWER_UNITS)}."
            raise ValueError(msg)
        if self.wavelength_unit not in WAVELENGTH_CONVERSIONS:
            msg = f"Invalid wavelength unit {self.wavelength_unit}. Choose from {list(WAVELENGTH_CONVERSIONS)}."
            raise ValueError(msg)

        self.reset()
        self.clear_status()

        self.set_power_unit(self.power_unit)
        self.update_power_range()
        self.update_wavelength_range()

        if not self.check_key_turned():
            msg = "Laser key is in OFF state."
            raise ValueError(msg)

    def deinitialize(self) -> None:
        """Deinitialize the device. This function is called only once at the end of the measurement."""
        errors = self.check_errors()
        if errors and self.debug_mode:
            debug("Errors for laser after measurement: ", errors)

    def configure(self) -> None:
        """Configure the device. This function is called every time the device is used in the sequencer."""
        if self.list_mode:
            if self.sweepmode == "Wavelength":
                msg = "SweepMe! cannot sweep wavelength if the device does a wavelength sweep."
                raise ValueError(msg)
            self.configure_list_mode()
        else:
            self.set_trigger_configuration(self.trigger_config)

        if self.sweepmode != "Power":
            self.apply_power(self.power_level)

        if self.sweepmode != "Wavelength" and not self.list_mode:
            self.set_wavelength(self.wavelength * self.wavelength_conversion)

    def unconfigure(self) -> None:
        """Restore the previous trigger configuration after list mode, e.g. 2 for passthrough."""
        if self.list_mode:
            self.set_trigger_configuration(self.trigger_config)

    def poweron(self) -> None:
        """Turn on the device when entering a sequencer branch if it was not already used in the previous branch."""
        self.set_laser(True)

    def poweroff(self) -> None:
        """Turn off the device when leaving a sequencer branch."""
        self.set_laser(False)

    def apply(self) -> None:
        """This function is called if the set value has changed. Applies the new value available as self.value.

        If the device is in list mode, it should only set the power
        """
        value = float(self.value)

        if self.sweepmode == "Wavelength":
            self.set_wavelength(value * self.wavelength_conversion)
        elif self.sweepmode == "Power":
            self.apply_power(value)

    def measure(self) -> None:
        """Trigger the acquisition of new data."""
        if self.list_mode:
            self.start_sweep()
        else:
            self.measured_wavelength = self.get_wavelength()
            self.measured_power = self.get_power()

    def request_result(self) -> None:
        """Wait for the sweep to finish."""
        if self.list_mode:
            self.wait_for_sweep_completion()
            self.measured_wavelength = self.get_lambda_logging_data()
            self.measured_power = self.get_power() * np.ones_like(self.measured_wavelength)

    def call(self) -> list[float | np.ndarray]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        return [
            self.measured_wavelength / self.wavelength_conversion,
            self.measured_power / self.power_conversion,
        ]

    # --- Helper functions ---

    def configure_list_mode(self) -> None:
        """Configure the device for wavelength sweeps in list mode."""
        # Configure trigger: The Input Trigger Connector is activated, the incoming trigger response for each slot.
        self.configure_trigger_output("STF")  # Trigger when a sweep step finishes

        # Configure list parameters
        # Save the previous trigger configuration to restore it later
        self.trigger_config = self.get_trigger_configuration()
        self.set_trigger_configuration("1")  # default
        self.set_sweep_mode("CONT")  # Set sweep mode to continuous
        self.set_sweep_cycles(1)
        self.set_sweep_speed(self.scan_speed)
        self.set_sweep_start(self.list_start)
        self.set_sweep_stop(self.list_stop)
        self.set_sweep_step(self.list_step)

        # use lambda logging
        self.set_lambda_logging(True)

        # Check the sweep parameters
        status = self.check_sweep()
        if status != "0,OK":
            msg = f"Sweep parameters not set correctly. Status: {status}"
            raise ValueError(msg)

    def wait_for_sweep_completion(self) -> None:
        """Wait until the sweep is completed, the measurement is aborted, or the timeout is reached."""
        # Calculate expected measurement time
        expected_time = (self.list_stop - self.list_start) / self.scan_speed
        timeout_s = expected_time * 2

        while True:
            if self.get_sweep_state() == 0:
                # Sweep finished successfully
                break

            if self.is_run_stopped():
                break

            if timeout_s <= 0:
                msg = f"Sweep did not finish within the timeout period of {expected_time * 2}s."
                raise TimeoutError(msg)

            time.sleep(0.1)
            timeout_s -= 0.1

    def update_power_range(self) -> None:
        """Read the power range in the unit of the instrument into self.pow_min and self.pow_max."""
        self.pow_min, self.pow_max = self.get_power_range()

    def update_wavelength_range(self) -> None:
        """Read the wavelength range in m into self.wln_min and self.wln_max."""
        self.wln_min, self.wln_max = self.get_wavelength_range()

    def apply_power(self, power_level: float) -> None:
        """Set a power given in the power unit; raise if it is outside the range of the instrument."""
        # Check if the power level is within the allowed range
        if self.pow_max < 0 or self.pow_min < 0:
            self.update_power_range()

        if not self.pow_min <= power_level * self.power_conversion <= self.pow_max:
            msg = (
                f"Power level {power_level} {self.power_unit} is outside the range of the instrument "
                f"[{self.pow_min / self.power_conversion}, {self.pow_max / self.power_conversion}] {self.power_unit}."
            )
            raise ValueError(msg)

        self.set_power(power_level, self.power_unit)

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Get the instrument identification string."""
        return self.port.query("*IDN?")

    @command
    def reset(self) -> None:
        """Reset the instrument to its default state."""
        self.port.write("*RST")

    @command
    def clear_status(self) -> None:
        """Clear the instrument status and error queue."""
        self.port.write("*CLS")

    @command(returns=("power",))
    def get_power(self) -> float:
        """Returns the power in W or dBm, NaN if the instrument cannot measure it."""
        response = float(self.port.query("sour0:pow?"))
        return float("nan") if response == ERROR_VALUE else response

    @command(returns=("power_min", "power_max"), reads="state")
    def get_power_range(self) -> tuple[float, float]:
        """Return the power range in the unit of the instrument."""
        power_min = float(self.port.query(":sour0:pow? min"))
        power_max = float(self.port.query(":sour0:pow? max"))
        return power_min, power_max

    @command
    def set_power_unit(self, power_unit: PowerUnit) -> None:
        """Set the power unit to W or dBm; for mW, the instrument uses W and the driver converts the values."""
        unit = power_unit.lower()
        if unit == "mw":
            unit = "w"  # instrument does not support mW directly, use W instead and calculate the conversion in call()
        elif unit not in ["w", "dbm"]:
            msg = f"Invalid power unit {power_unit}. Choose either W or DBM."
            raise ValueError(msg)
        self.port.write(f":sour0:pow:unit {unit}")

    @command(returns=("power_unit",), reads="setpoint")
    def get_power_unit(self) -> str:
        """Get the current power unit."""
        return self.port.query(":sour0:pow:unit?")

    @command
    def set_power(self, power: float, unit: PowerUnit) -> None:
        """Set the power level, given in the unit W, mW or dBm."""
        if unit not in POWER_UNITS:
            msg = f"Invalid power unit {unit}. Choose from {list(POWER_UNITS)}."
            raise ValueError(msg)
        unit_suffix = "Watt" if unit == "W" else unit  # this command requires W written in full
        self.port.write(f"sour0:pow {power} {unit_suffix.upper()}")

    @command
    def set_wavelength(self, wavelength: Meters) -> None:
        """Set the laser wavelength in m and wait until it is reached."""
        wavelength_m = float(wavelength)
        if not self.wln_max >= wavelength_m >= self.wln_min:
            msg = (
                f"Invalid wavelength {wavelength_m * 1e9:.0f} nm not in instrument range "
                f"[{self.wln_min * 1e9:.0f} nm ,{self.wln_max * 1e9:.0f} nm]"
            )
            raise ValueError(msg)

        self.port.write(f":sour0:wav {wavelength_m}")
        self.port.query("*OPC?")

    @command(returns=("wavelength",), reads="setpoint")
    def get_wavelength(self) -> Meters:
        """Get the laser wavelength in meters."""
        return float(self.port.query(":sour0:wav?"))

    @command(returns=("wavelength_min", "wavelength_max"), reads="state")
    def get_wavelength_range(self) -> tuple[Meters, Meters]:
        """Get the allowed laser wavelength range in meters."""
        wavelength_min = float(self.port.query(":sour0:wav? min"))
        wavelength_max = float(self.port.query(":sour0:wav? max"))
        return wavelength_min, wavelength_max

    @command(kind="run")
    def turn_key(self, lock: bool, password: int = 1234) -> None:
        """Change the state of the laser safety key. WARNING: THIS IS A POSSIBLE SAFETY RISK!"""
        self.port.write(f":LOCK {int(lock)},{password}")

    @command(returns=("key_turned",), reads="state")
    def check_key_turned(self) -> bool:
        """Check if the laser safety key is turned."""
        # any non-empty answer counts as turned; the meaning of the answer of :LOCK? is not verified
        return bool(self.port.query(":LOCK?"))

    @command
    def set_laser(self, laser: bool) -> None:
        """Switch the laser on or off."""
        self.port.write(f"SOUR0:POW:STATE {int(laser)}")

    @command(returns=("laser",), reads="setpoint")
    def is_laser_on(self) -> bool:
        """Returns True if the laser is on, False if it is off."""
        return bool(int(self.port.query("SOUR0:POW:STATE?")))

    @command(returns=("errors",), reads="state")
    def check_errors(self) -> str:
        """Return the entries of the error queue, separated by commas, or an empty string."""
        err_count = int(self.port.query(":SYSTem:ERRor:COUNt?"))
        if err_count == 0:
            return ""

        errors = []
        for _ in range(err_count):
            err = self.port.query("SYST:ERR?")
            if not err.startswith("0"):
                errors.append(err)

        return ",".join(errors)

    @command(returns=("trigger_configuration",), reads="setpoint")
    def get_trigger_configuration(self) -> str:
        """Return the trigger configuration, e.g. 'DEF'."""
        return self.port.query(":TRIGger:CONFiguration?")

    @command
    def set_trigger_configuration(self, trigger_configuration: TriggerConfiguration) -> None:
        """Set the trigger configuration: DISabled or 0, DEFault or 1, PASSthrough or 2."""
        self.port.write(f":TRIGger:CONFiguration {trigger_configuration}")

    @command
    def set_sweep_mode(self, sweep_mode: SweepMode) -> None:
        """Set the sweep mode: stepped, manual or continuous."""
        self.port.write(f":sour0:wav:swe:mode {sweep_mode}")

    @command
    def set_sweep_cycles(self, sweep_cycles: int) -> None:
        """Set the number of sweep cycles to be performed."""
        if not isinstance(sweep_cycles, int) or sweep_cycles < 1:
            msg = "Number of cycles must be a positive integer."
            raise ValueError(msg)
        self.port.write(f":sour0:wav:swe:cycl {sweep_cycles}")

    @command
    def set_sweep_speed(self, scan_speed: ScanSpeed) -> None:
        """Sets the speed for continuous sweeping in nm/s."""
        if not isinstance(scan_speed, (int, float)) or scan_speed <= 0:
            msg = "Sweep speed must be a positive number."
            raise ValueError(msg)
        self.port.write(f":sour0:wav:swe:spe {scan_speed}nm/s")

    @command
    def set_sweep_start(self, sweep_start: Nanometers) -> None:
        """Set the start wavelength for the sweep in nm."""
        if not self.wln_min * 1e9 <= sweep_start <= self.wln_max * 1e9:
            msg = f"Start wavelength must be between {self.wln_min * 1e9:.0f} nm and {self.wln_max * 1e9:.0f} nm."
            raise ValueError(msg)
        self.port.write(f":sour0:wav:swe:star {sweep_start}nm")

    @command
    def set_sweep_stop(self, sweep_stop: Nanometers) -> None:
        """Set the stop wavelength for the sweep in nm."""
        if not self.wln_min * 1e9 <= sweep_stop <= self.wln_max * 1e9:
            msg = f"Stop wavelength must be between {self.wln_min * 1e9:.0f} nm and {self.wln_max * 1e9:.0f} nm."
            raise ValueError(msg)
        self.port.write(f":sour0:wav:swe:stop {sweep_stop}nm")

    @command
    def set_sweep_step(self, sweep_step: Nanometers) -> None:
        """Set the step size for the sweep in nm."""
        if sweep_step <= 0:
            msg = "Sweep step size must be a positive number."
            raise ValueError(msg)
        self.port.write(f":sour0:wav:swe:step {sweep_step}nm")

    @command
    def configure_trigger_output(self, trigger_output: TriggerOutput) -> None:
        """Specifies when an output trigger is generated and arms the module."""
        supported_modes = ["DIS", "STF", "SWF", "SWST"]
        if trigger_output.upper() not in supported_modes:
            msg = f"Invalid output trigger mode {trigger_output}. Choose from {supported_modes}."
            raise ValueError(msg)

        self.port.write(f":trig0:outp {trigger_output.lower()}")

    @command
    def set_lambda_logging(self, lambda_logging: bool) -> None:
        """Switch the lambda logging on or off; it records the wavelength of each step of a continuous sweep."""
        self.port.write(f":sour0:wav:swe:llog {'ON' if lambda_logging else 'OFF'}")

    @command(returns=("sweep_check",), reads="state")
    def check_sweep(self) -> str:
        """Return whether the sweep parameters are consistent: '0,OK' or the reason why not."""
        return self.port.query(":sour0:wav:swe:chec?")

    @command
    def start_sweep(self) -> None:
        """Start the wavelength sweep."""
        self.port.write(":sour0:wav:swe START")

    @command(returns=("sweep_state",), reads="state")
    def get_sweep_state(self) -> int:
        """Return the state of the wavelength sweep, 0 when no sweep runs."""
        # the status is returned with a leading '+'
        return int(self.port.query(":sour0:wav:swe:stat?")[-1])

    @command(returns=("wavelength",), reads="last")
    def get_lambda_logging_data(self) -> np.ndarray:
        """Get the lambda logging data in m after a sweep in list mode.

        Data is returned from the device as a binary block that contains each wavelength step of the lambda logging
        operation. Each value is an 8-byte long double in Intel byte order.
        """
        self.port.write("sour0:read:data? llog")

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
        return np.array(list(struct.unpack("<" + "d" * num_values, data)))
