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

# SweepMe! driver
# * Module: Logger
# * Instrument: Thorlabs PM100

from __future__ import annotations

from typing import Annotated, Any

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Nanometers = Annotated[float, Unit("nm")]
Watts = Annotated[float, Unit("W")]
Hertz = Annotated[int, Unit("Hz")]
TimeConstant = Annotated[float, Unit("s"), Range(0, 63)]
AverageCount = Annotated[int, Range(1, None)]

# could be useful in future to support also other sensors
MODES = {
    "Power in mW": "POW",
    "Power in W": "POW",
    "Power in dBm": "POW",
}
LINE_FREQUENCIES = [50, 60]
POWER_UNITS = ["W", "DBM"]
ADAPTER_TYPES = ["PHOT", "PHOTODIODE", "THER", "THERMAL", "PYR", "PYRO"]
# readings above this value are invalid, e.g. the first readings of a thermo sensor with acceleration
INVALID_READING = 1e37
READ_ATTEMPTS = 5
# pyvisa's RENLineOperation.address_gtl: send go-to-local to the device
ADDRESS_GTL = 6
# bits of the sensor flags of SYST:SENS:IDN?
SENSOR_FLAGS = {
    "Is power sensor": 1,
    "Is energy sensor": 2,
    "Response settable": 16,
    "Wavelength settable": 32,
    "Tau settable": 64,
    "Has temperature sensor": 256,
}


class Device(EmptyDevice):
    """Driver for the Thorlabs PM100 power meters (PM100D, PM100A, PM100USB) with power sensors."""

    def __init__(self) -> None:
        """Define the port and the default variables."""
        super().__init__()

        self.shortname = "Thorlabs PM100"

        self.port_manager = True
        self.port_types = ["USBTMC"]
        self.port_properties = {
            "timeout": 10,  # in seconds
            "clear": False,  # there are problems if the port of the PM100 is cleared
        }

        self.variables = ["Power", "Correction wavelength"]
        self.units = ["mW", "nm"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.modes = MODES
        self.mode_str: str = "Power in mW"
        self._target_wavelength: Any = "880"  # correction wavelength from the user interface
        self._num_averages: Any = 1
        self.line_frequency: Any = 50
        self.use_thermo_sensor_acceleration: bool = False
        self.thermo_sensor_time_constant: Any = 1.1

        self._correction_wavelength: float | None = None  # correction wavelength that was set
        self._inst_wavelength: float | None = None  # correction wavelength read from the instrument
        self._meas_power: float = float("nan")
        self.sensor_status: dict[str, Any] = {}
        self.correction_wavelength_range: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Mode": list(MODES),
            "Correction wavelength in nm": "880",  # using string to make this field work with parameter syntax
            "Averages": 1,
            "Line frequency in Hz": LINE_FREQUENCIES,
            "": None,  # empty line
            "Thermo sensor": None,  # section heading
            "Acceleration": False,
            "Time constant in s": 1.1,  # an arbitrary value that needs to be adapted by the user to the thermo sensor
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the variables of the selected mode."""
        self.mode_str = str(parameters.get("Mode", "Power in mW"))
        self._target_wavelength = parameters.get("Correction wavelength in nm", "880")
        self._num_averages = parameters.get("Averages", 1)
        self.line_frequency = parameters.get("Line frequency in Hz", 50)
        self.use_thermo_sensor_acceleration = bool(parameters.get("Acceleration", False))
        self.thermo_sensor_time_constant = parameters.get("Time constant in s", 1.1)

        variable, _, unit = self.mode_str.partition(" in ")
        self.variables = [variable, "Correction wavelength"]
        self.units = [unit, "nm"]
        self.plottype = [True, True]
        self.savetype = [True, True]

    def initialize(self) -> None:
        """Set the line frequency and check that the sensor is a power sensor with settable wavelength."""
        # No reset at the beginning as done usually: a reset causes problems with thermo sensors during startup,
        # because thermo sensors need time until proper values can be returned as they need to accumulate data.
        self.get_identification()

        line_frequency = int(float(self.line_frequency))
        if line_frequency not in LINE_FREQUENCIES:
            msg = f"Line frequency must be one of {LINE_FREQUENCIES} Hz, not {self.line_frequency}."
            raise ValueError(msg)
        self.set_line_frequency(line_frequency)

        self.sensor_status = self.get_sensor_status()
        # the driver could be made more generic by adapting to the sensor (energy/power)
        flags = self.sensor_status["Flags"]
        if not (flags["Is power sensor"] and flags["Wavelength settable"]):
            msg = "PM100 sensor not compatible with instrument driver"
            raise ValueError(msg)

        self.correction_wavelength_range = list(self.get_correction_wavelength_range())

    def deinitialize(self) -> None:
        """Switch back from remote to local control."""
        self.go_to_local()

    def configure(self) -> None:
        """Set unit, mode, autorange, averages, correction wavelength and the thermo sensor options."""
        if self.mode_str not in MODES:
            msg = f"Mode '{self.mode_str}' is not supported. Use one of {list(MODES)}."
            raise ValueError(msg)
        self._target_wavelength = float(self._target_wavelength)
        self._num_averages = int(self._num_averages)
        if self._num_averages < 1:
            msg = "Please use averages of 1 or higher."
            raise ValueError(msg)
        time_constant = float(self.thermo_sensor_time_constant)

        self.set_power_unit("W" if "W" in self.units[0] else "dBm")
        self.set_measurement_mode(MODES[self.mode_str])
        self.set_autorange(True)
        self.set_average_count(self._num_averages)

        self.set_correction_wavelength(self._target_wavelength)
        self.verify_wavelength(self._target_wavelength)

        self.set_thermopile_acceleration(self.use_thermo_sensor_acceleration)
        self.set_thermopile_time_constant(time_constant)

    def reconfigure(self, parameters: dict[str, Any], keys: list[str]) -> None:
        """Set a new correction wavelength if it is changed with the {...} parameter syntax."""
        if "Correction wavelength in nm" in keys:
            self._target_wavelength = float(parameters.get("Correction wavelength in nm", self._target_wavelength))
            self.set_correction_wavelength(self._target_wavelength)
            self.verify_wavelength(self._target_wavelength)

    def measure(self) -> None:
        """Read the power; retry, as the first readings of a thermo sensor with acceleration can be invalid."""
        for _ in range(READ_ATTEMPTS):
            self._meas_power = self.read_power()
            if self._meas_power < INVALID_READING:
                break

        if self._meas_power > INVALID_READING:
            debug(f"PM100: Unable to read correct sensor value, received {self._meas_power:1.2e}.")
            self._meas_power = float("nan")  # NaN is shown as missing data in Plot and data files

        if self.units[0] == "mW":
            self._meas_power *= 1000.0  # conversion from W to mW

    def call(self) -> list[float | None]:
        """Return the power and the correction wavelength."""
        return [self._meas_power, self._correction_wavelength]

    # --- Sensor ---

    @command(returns=("sensor_status",), reads="state", composite=True)
    def get_sensor_status(self) -> dict[str, Any]:
        """Return name, serial number, calibration, type, sub type and the flags of the sensor."""
        # manual: <name>, <sn>, <cal_msg>, <type>, <subtype>, <flags>
        name, serial_n, cal_info, sens_type, sub_type, flags = self.get_sensor_info().split(",")
        flag_bits = int(flags)
        return {
            "Name": name,
            "Serial number": serial_n,
            "Calibration": cal_info,
            "Sensor type": sens_type,
            "Sub type": sub_type,
            "Flags": {key: flag_bits & bit != 0 for key, bit in SENSOR_FLAGS.items()},
        }

    def verify_wavelength(self, target_wavelength: float) -> None:
        """Raise if the correction wavelength of the instrument differs from the target."""
        wavelength = self.get_correction_wavelength()
        if round(target_wavelength, 1) != round(wavelength, 1):
            msg = f"Wavelength {target_wavelength} not reached properly set ({wavelength})"
            raise Warning(msg)

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the power meter."""
        return self.port.query("*IDN?")

    @command(returns=("scpi_version",), reads="state")
    def get_scpi_standard(self) -> str:
        """Return the SCPI version the power meter complies with."""
        return self.port.query("SYST:VERS?")

    @command(kind="run")
    def reset(self) -> None:
        """Reset the power meter."""
        self.port.write("*RST")

    @command(kind="run")
    def go_to_local(self) -> None:
        """Give the control back to the front panel with the go-to-local message of the VISA interface."""
        control_ren = getattr(self.port.port, "control_ren", None)
        if control_ren is None:
            debug("PM100: This interface cannot send go-to-local.")
            return
        control_ren(ADDRESS_GTL)

    @command(returns=("sensor_info",), reads="state")
    def get_sensor_info(self) -> str:
        """Return the sensor information: name, serial number, calibration, type, sub type and flags."""
        return self.port.query("SYST:SENS:IDN?")

    @command
    def set_line_frequency(self, line_frequency: Hertz) -> None:
        """Set the line frequency, 50 or 60 Hz."""
        if line_frequency not in LINE_FREQUENCIES:
            msg = f"Line frequency must be one of {LINE_FREQUENCIES} Hz, not {line_frequency}."
            raise ValueError(msg)
        self.port.write(f"SYST:LFR {line_frequency:d}")

    @command(returns=("line_frequency",), reads="setpoint")
    def get_line_frequency(self) -> Hertz:
        """Return the line frequency in Hz."""
        return int(self.port.query("SYST:LFR?"))

    @command
    def set_measurement_mode(self, measurement_mode: str) -> None:
        """Set the measurement mode, e.g. POW for power."""
        self.port.write(f"CONF:{measurement_mode}")

    @command(returns=("measurement_mode",), reads="setpoint")
    def get_mode(self) -> str:
        """Return the measurement mode."""
        return self.port.query("CONF?")

    @command
    def set_correction_wavelength(self, wavelength: Nanometers) -> None:
        """Set the wavelength used for the power correction in nm."""
        self.port.write(f"SENS:CORR:WAV {wavelength}")
        self._correction_wavelength = wavelength

    @command(returns=("wavelength",), reads="setpoint")
    def get_correction_wavelength(self) -> Nanometers:
        """Return the correction wavelength in nm."""
        self._inst_wavelength = float(self.port.query("SENS:CORR:WAV?"))
        return self._inst_wavelength

    @command(returns=("minimum_wavelength", "maximum_wavelength"), reads="state")
    def get_correction_wavelength_range(self) -> tuple[Nanometers, Nanometers]:
        """Return the minimum and maximum wavelength for which a correction exists, in nm."""
        minimum = float(self.port.query("SENS:CORR:WAV? MIN"))
        maximum = float(self.port.query("SENS:CORR:WAV? MAX"))
        return minimum, maximum

    @command
    def set_power_unit(self, power_unit: str) -> None:
        """Set the unit of the power readings, W or dBm."""
        power_unit = str(power_unit).upper()
        if power_unit not in POWER_UNITS:
            msg = f"Power unit must be one of {POWER_UNITS}, not '{power_unit}'."
            raise ValueError(msg)
        self.port.write(f"SENSE:POWER:UNIT {power_unit}")

    @command(returns=("power",), reads="measurement")
    def read_power(self) -> float:
        """Measure the power, in the unit set with set_power_unit: W or dBm."""
        self._meas_power = float(self.port.query("MEAS:POW?"))
        return self._meas_power

    @command
    def set_average_count(self, average_count: AverageCount) -> None:
        """Set the number of readings averaged per measurement."""
        self.port.write(f"SENS:AVER:COUN {average_count}")

    @command(returns=("average_count",), reads="setpoint")
    def get_average_count(self) -> int:
        """Return the number of readings averaged per measurement."""
        return int(self.port.query("SENS:AVER:COUN?"))

    @command
    def set_autorange(self, autorange: bool) -> None:
        """Switch the automatic power range on or off."""
        self.port.write(f"SENS:POW:RANG:AUTO {int(autorange)}")

    @command(returns=("power_range",), reads="setpoint")
    def get_power_range(self) -> Watts:
        """Return the power range in W."""
        return float(self.port.query("SENS:POW:RANGe?"))

    @command
    def set_thermopile_acceleration(self, acceleration: bool) -> None:
        """Switch the acceleration of a thermopile sensor on or off."""
        self.port.write(f"INP:THER:ACC {int(acceleration)}")

    @command
    def set_thermopile_time_constant(self, time_constant: TimeConstant) -> None:
        """Set the time constant of the thermopile sensor in s, 0 to 63."""
        self.port.write(f"INP:THER:TAU {time_constant:1.1f}")

    @command
    def set_sensor_adapter_type(self, adapter_type: str) -> None:
        """Set the type of a custom sensor input adapter: PHOTodiode, THERmal or PYRo."""
        if str(adapter_type).upper() not in ADAPTER_TYPES:
            msg = f"Adapter type must be one of PHOTodiode, THERmal or PYRo, not '{adapter_type}'."
            raise ValueError(msg)
        self.port.write(f"INP:ADAP:TYPE {adapter_type}")
