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
# * Instrument: Metrohm Autolab PGSTAT

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import clr
from pysweepme import debug
from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice

CONFIG_SECTION = "Autolab HardwareSetup"
SWEEP_MODES = ["None", "Frequency in Hz", "Voltage bias in V"]
# GUI label -> name of the current range in the SDK
CURRENT_RANGES = {
    "1000 A": "CR00_1000A",
    "100 A": "CR01_100A",
    "80 A": "CR02_80A",
    "50 A": "CR03_50A",
    "40 A": "CR04_40A",
    "20 A": "CR05_20A",
    "10 A": "CR06_10A",
    "1 A": "CR07_1A",
    "100 mA": "CR08_100mA",
    "10 mA": "CR09_10mA",
    "1 mA": "CR10_1mA",
    "100 uA": "CR11_100uA",
    "10 uA": "CR12_10uA",
    "1 uA": "CR13_1uA",
    "100 nA": "CR14_100nA",
    "10 nA": "CR15_10nA",
    "1 nA": "CR16_1nA",
    "100 pA": "CR17_100pA",
    "10 pA": "CR18_10pA",
    "1 pA": "CR19_1pA",
}
# GUI label -> name of the bandwidth in the SDK
SPEEDS = {
    "Ultra High Speed": "UltraHigh_Speed",
    "High Speed": "High_Speed",
    "High Stability": "High_Stability",
}
MAXIMUM_CYCLES = 16
# If needed, this parameter could be added to the GUI
MINIMUM_INTEGRATION_TIME_S = 0.125
STABILIZATION_TIME_S = 1.0


class Device(EmptyDevice):
    """Driver for the Metrohm Autolab PGSTAT used as LCRmeter."""

    def __init__(self) -> None:
        """Define the variables and the measurement defaults."""
        super().__init__()

        self.variables = ["R", "X", "Frequency", "Voltage bias"]
        self.units = ["Ohm", "Ohm", "Hz", "V"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]
        self.identifier: str = ""
        self.port_string: str = ""

        # Nova SDK, loaded in connect
        self.instrument_class: Any = None
        self.instrument_extensions: Any = None
        self.autolab: Any = None
        self.adk_path: str = ""
        self.hardware_setup_file: str = ""
        self.Fra: Any = None
        self.Ei: Any = None

        # Sweep Parameter
        self.sweepmode: str = "None"
        self.stepmode: str = "None"

        # Measurement Parameters as given in the GUI, parsed in configure
        self.frequency_string: str = "1000.0"
        self.ac_amplitude_string: str = "0.02"
        self.dc_bias_string: str = "0.0"
        self.measure_range: str = "1 mA"
        self.speed: str = "High Speed"
        self.number_of_cycles_string: str = "1"
        self.measurement_ranges = CURRENT_RANGES
        self.speeds = SPEEDS

        # Measured Values
        self.resistance: float = 0.0
        self.reactance: float = 0.0
        self.measured_frequency: float = 0.0
        self.measured_dc_bias: float = 0.0

        self.is_connected: bool = False

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "StepMode": SWEEP_MODES,
            "ValueRMS": 0.02,
            "ValueBias": 0.0,
            "Frequency": 1000.0,
            "Integration": list(SPEEDS),
            "Range": list(CURRENT_RANGES),
            "Trigger": ["Internal"],
            "Average": list(range(1, MAXIMUM_CYCLES + 1)),
        }

    def find_ports(self) -> list[str]:
        """Return the hardware setup files listed in the .ini file."""
        hardware_setup_files = self.get_configoptions(CONFIG_SECTION).get("hardware_setup_files")
        if not hardware_setup_files:
            debug("Autolab: No HardwareSetup files found in .ini file. Ensure the .ini file is set up correctly.")
            return []
        return [file.strip() for file in hardware_setup_files.replace("\n", "").split(",") if file.strip()]

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; they are checked in connect and configure."""
        self.hardware_setup_file = str(parameters.get("Port", ""))

        self.sweepmode = str(parameters.get("SweepMode", "None"))
        self.stepmode = str(parameters.get("StepMode", "None"))

        self.ac_amplitude_string = str(parameters.get("ValueRMS", 0.02))
        self.dc_bias_string = str(parameters.get("ValueBias", 0.0))
        self.frequency_string = str(parameters.get("Frequency", 1000.0))
        self.speed = str(parameters.get("Integration", "High Speed"))
        self.measure_range = str(parameters.get("Range", "1 mA"))
        self.number_of_cycles_string = str(parameters.get("Average", 1))

    def connect(self) -> None:
        """Load the Nova SDK and connect to the Metrohm Autolab."""
        if not self.load_nova_sdk():
            msg = (
                "Autolab: Could not import Nova SDK. "
                "Ensure the Nova SDK is installed and the .ini file is set up correctly."
            )
            raise ImportError(msg)

        self.adk_path = self._get_adk_path()

        self.autolab = self.instrument_class()
        self.autolab.AutolabConnection.EmbeddedExeFileToStart = self.adk_path
        self.autolab.set_HardwareSetupFile(self.hardware_setup_file)

        try:
            self.autolab.Connect()
        except Exception as e:
            msg = "Autolab: Could not connect to the device. Ensure Nova is closed and the device is connected."
            raise ConnectionError(msg) from e
        self.is_connected = True

        self.Fra = self.autolab.Fra
        self.Ei = self.autolab.Ei

    def disconnect(self) -> None:
        """Disconnect from the Metrohm Autolab."""
        if self.is_connected:
            self.autolab.Disconnect()
            self.is_connected = False

    def configure(self) -> None:
        """Set bias and measurement parameters with the start values from the GUI and switch the cell on."""
        try:
            frequency = float(self.frequency_string)
            dc_bias = float(self.dc_bias_string)
            ac_amplitude = float(self.ac_amplitude_string)
            number_of_cycles = int(self.number_of_cycles_string)
        except ValueError as e:
            msg = f"Autolab: Frequency, ValueBias and ValueRMS must be numbers and Average an integer ({e})."
            raise ValueError(msg) from e

        # Initial Measurement Parameters
        self.set_frequency(frequency)
        self.set_dc_bias(dc_bias)
        self.set_ac_voltage(ac_amplitude)

        # General Measurement Parameters
        self.set_sine_wave()
        self.set_minimum_integration_time(MINIMUM_INTEGRATION_TIME_S)
        self.set_integration_cycles(number_of_cycles)
        self.set_current_range(self.measure_range)
        self.set_speed(self.speed)

        # Prepare device
        self.set_cell(True)
        self.switch_fra_on()
        time.sleep(STABILIZATION_TIME_S)  # wait to stabilize

    def unconfigure(self) -> None:
        """Switch the cell off."""
        self.set_cell(False)

    def apply(self) -> None:
        """Apply the sweep and step values."""
        if self.sweepmode != "None":
            self.handle_set_value(self.sweepmode, float(self.value))

        if self.stepmode != "None":
            self.handle_set_value(self.stepmode, float(self.stepvalue))

    def measure(self) -> None:
        """Run the measurement."""
        self.start_measurement()

    def request_result(self) -> None:
        """Retrieve the measured values from the device."""
        self.resistance, self.reactance = self.get_resistance_reactance()

        # Currently, the set values are returned
        # It is unclear whether it is possible to measure the applied values for frequency and bias voltage
        self.measured_frequency = self.get_frequency()
        self.measured_dc_bias = self.get_dc_bias()

    def call(self) -> list[float]:
        """Return R, X, frequency and voltage bias."""
        return [self.resistance, self.reactance, self.measured_frequency, self.measured_dc_bias]

    # --- Nova SDK ---

    def load_nova_sdk(self) -> bool:
        """Get the path to the Nova SDK from the .ini file and load the required libraries."""
        sdk_path = self.get_configoptions(CONFIG_SECTION).get("sdk_path")
        if not sdk_path:
            debug("Autolab: No sdk_path found in ini file. Ensure the .ini file is set up correctly.")
            return False

        if not Path(sdk_path).exists():
            debug("Autolab: Invalid sdk_path. Ensure the Nova SDK is installed and the .ini file is set up correctly.")
            return False

        try:
            clr.AddReference(str(Path(sdk_path) / "EcoChemie.Autolab.Sdk.dll"))
            clr.AddReference(str(Path(sdk_path) / "EcoChemie.Autolab.SDK.Extensions.dll"))

            from EcoChemie.Autolab.Sdk import Instrument  # noqa: PLC0415 - available after AddReference
            from EcoChemie.Autolab.SDK.Extensions import InstrumentExtensions  # noqa: PLC0415

        except Exception as e:  # pythonnet raises various exceptions
            debug(
                "Autolab: Cannot import libraries. "
                f"Ensure the Nova SDK is installed and the .ini file is set up correctly ({e}).",
            )
            return False

        self.instrument_class = Instrument
        self.instrument_extensions = InstrumentExtensions
        return True

    def _get_adk_path(self) -> str:
        """Return the adk path of the .ini file."""
        adk_path = self.get_configoptions(CONFIG_SECTION).get("adk_path")
        if not adk_path:
            debug("Autolab: No adk_path found in ini file.")
            return ""

        if not Path(adk_path).exists():
            msg = "Autolab: Invalid adk_path. Ensure the .ini file is set up correctly."
            raise FileNotFoundError(msg)

        return adk_path

    def handle_set_value(self, mode: str, value: float) -> None:
        """Set the value of the given sweep or step mode."""
        if mode == "Voltage bias in V":
            self.set_dc_bias(value)

        elif mode == "Voltage level in V":
            self.set_ac_voltage(value)

        elif mode == "Frequency in Hz":
            self.set_frequency(value)

    # --- Commands ---

    @command
    def set_frequency(self, frequency: float) -> None:
        """Set the frequency in Hz."""
        self.Fra.Frequency = frequency

    @command(returns=("frequency",), reads="setpoint")
    def get_frequency(self) -> float:
        """Return the frequency in Hz; this is the set frequency, not a measured one."""
        # Fra.AppliedFrequency[0] might return the applied frequency; not tested yet
        return self.Fra.Frequency

    @command
    def set_dc_bias(self, dc_bias: float) -> None:
        """Set the DC bias in V."""
        self.Ei.Setpoint = dc_bias

    @command(returns=("dc_bias",), reads="setpoint")
    def get_dc_bias(self) -> float:
        """Return the DC bias in V; this is the set DC bias, not a measured one."""
        return self.Ei.Setpoint

    @command
    def set_ac_voltage(self, ac_voltage: float) -> None:
        """Set the AC voltage amplitude in V."""
        self.Fra.Amplitude = ac_voltage

    @command(kind="run")
    def set_sine_wave(self) -> None:
        """Use a sine as wave type."""
        self.Fra.WaveType = self.Fra.WaveType.Sine

    @command
    def set_minimum_integration_time(self, integration_time: float) -> None:
        """Set the minimum integration time in s."""
        self.Fra.MinimumIntegrationTime = integration_time

    @command
    def set_integration_cycles(self, number_of_cycles: int) -> None:
        """Set the minimum number of integration cycles, 1 to 16."""
        self.Fra.MinimumIntegrationCycles = number_of_cycles

    @command
    def set_speed(self, speed: str) -> None:
        """Set the bandwidth of the measurement: 'Ultra High Speed', 'High Speed' or 'High Stability'."""
        if speed not in SPEEDS:
            msg = f"Autolab: Integration '{speed}' is not supported. Use one of {list(SPEEDS)}."
            raise ValueError(msg)
        self.Ei.Bandwidth = getattr(self.Ei.EIBandwidth, SPEEDS[speed])

    @command
    def set_current_range(self, current_range: str) -> None:
        """Set the current range, e.g. '1 mA'."""
        if current_range not in CURRENT_RANGES:
            msg = f"Autolab: Range '{current_range}' is not supported. Use one of {list(CURRENT_RANGES)}."
            raise ValueError(msg)
        range_setting = getattr(self.Ei.EICurrentRange, CURRENT_RANGES[current_range])
        try:
            self.Ei.CurrentRange = range_setting
        except Exception as e:
            if "Invalid argument." in str(e):
                msg = f"Autolab: Current Range {current_range} not supported by this device."
                raise ValueError(msg) from e
            raise

    @command
    def set_cell(self, cell_on: bool) -> None:
        """Switch the cell and the DSG input on or off."""
        if cell_on:
            self.Ei.EnableDsgInput = True
            self.Ei.CellOnOff = self.Ei.EICellOnOff.On
        else:
            self.Ei.CellOnOff = self.Ei.EICellOnOff.Off
            self.Ei.EnableDsgInput = False

    @command(kind="run")
    def switch_fra_on(self) -> None:
        """Switch the frequency response analyzer on."""
        self.instrument_extensions.SwitchFraOn(self.autolab)

    @command(kind="run")
    def start_measurement(self) -> None:
        """Start a frequency response measurement."""
        self.Fra.Start()

    @command(returns=("resistance", "reactance"), reads="measurement")
    def get_resistance_reactance(self) -> tuple[float, float]:
        """Return the resistance R and the reactance X in Ohm of the last measurement.

        The manual describes the following measurement values:
        Ztotal = Fra.Modulus[0]
        Phase = Fra.Phase[0]
        Resistance R: Zreal = Fra.Real[0]
        Reactance X: Zimag = - Fra.Imaginary[0]  # Nova handles the reactance as negative
        """
        return self.Fra.Real[0], -self.Fra.Imaginary[0]
