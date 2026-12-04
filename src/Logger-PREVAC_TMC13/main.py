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
# * Module: Logger
# * Instrument: PREVAC TMC13

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from pysweepme import load_source
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

prevac_protocol_path = str(Path(__file__).resolve().parent / "libraries" / "prevac_protocol.py")
PrevacCommunication = load_source("prevac_protocol", prevac_protocol_path)

# the pressure gauge channel of the controller, 1 or 2
PressureChannel = Annotated[int, Selector()]
Nanometers = Annotated[float, Unit("nm")]
AngstromPerSecond = Annotated[float, Unit("A/s")]
Percent = Annotated[float, Unit("%")]
Hertz = Annotated[float, Unit("Hz")]
Millibar = Annotated[float, Unit("mbar")]
ToolingFactor = Annotated[float, Unit("%"), Range(0, 10000)]
Density = Annotated[float, Unit("g/cm^3"), Range(0.1, 999.99)]
AcousticImpedance = Annotated[float, Unit("1e5 g/cm^2/s"), Range(0.1, 999.99)]

CHANNELS = ["1", "2", "3", "4", "5", "6"]
PRESSURE_CHANNELS = [1, 2]
THICKNESS_UNITS = {
    0: "A",
    1: "kA",
    2: "nm",
}
RATE_UNITS = {
    4: "A/s",
    5: "kA/s",
    6: "nm/s",
    8: "A/min",
    9: "kA/min",
    10: "nm/min",
    12: "A/h",
    13: "kA/h",
    14: "nm/h",
}
PRESSURE_UNITS = {
    0: "mbar",
    1: "Torr",
    2: "Pa",
    3: "psia",
}
VACUUM_GAUGE_STATES = {
    -1: "Sensor Break!",
    0: "Vacuum",
    1: "Wait for emission",
    2: "No Emission",
    3: "Wait for ignition",
    4: "Not Calibrated",
    5: "Voltage",
    6: "Degasing",
    7: "Exter. Setpoint",
    8: "Low Pressure",
    9: "High Pressure",
    10: "0.00e+00",
}
CRITICAL_GAUGE_STATES = [-1]  # Can be extended if needed
SET_MASTER = "\x01"
RELEASE_MASTER = "\x00"


def channel_character(channel: int) -> str:
    """Return a channel number as the single character the protocol expects, e.g. 1 -> chr(1)."""
    return int(channel).to_bytes(1, byteorder="big").decode("latin1")


class Device(EmptyDevice):
    """Driver for the PREVAC TMC13 thickness monitor controller: thickness, rate, crystal life and pressures."""

    def __init__(self) -> None:
        """Define the port, the communication addresses and the default variables."""
        super().__init__()

        self.port_manager = True
        self.port_types = ["COM"]
        self.port_properties = {
            "timeout": 1,
            "baudrate": 57600,  # default
            "bytesize": 8,
            "stopbits": 1,
            "raw_read": True,
            "raw_write": True,
        }

        self.shortname = "TMC13"
        self.variables = ["Thickness", "Rate", "XTAL life"]
        self.units = ["nm", "A/s", "%"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.channel_number: str = "1"
        self.channel: str = channel_character(1)

        self.should_reset_thickness: bool = False

        self.should_set_tooling: bool = False
        self.tooling_factor: float = 100.0

        self.use_custom_material: bool = False
        self.material_name: str = ""  # Not read out or returned yet, can be used for documentation
        self.acoustic_impedance: float = 1.0
        self.density: float = 1.3

        self.should_read_pressure_1: bool = False
        self.should_read_pressure_2: bool = False

        self.frequency_min: float = 0.0
        self.frequency_max: float = 0.0

        # Prevac V2.x Communication Protocol
        self.host_address = chr(0xFF)
        self.unique_id: str = "\x53\x77\x65\x65\x70\x4d\x65"  # "SweepMe"
        self.unique_identifier: str = ""

        self.prevac_interface: PrevacCommunication.PrevacCommunicationInterface

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Channel": CHANNELS,
            "Reset thickness": False,  # To avoid accidental resetting when recording
            "Set tooling": False,
            "Tooling in %": "100.0",
            "  ": None,
            "Custom material": False,
            "Name": "",
            "Density in g/cm^3": "1.3",
            "Acoustic impedance in 1e5 g/cm²/s": 1.0,
            " ": None,
            "Read pressure 1": False,
            "Read pressure 2": False,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and add a variable per pressure to read."""
        self.gui_parameters = parameters
        self.port_string = str(parameters.get("Port", ""))
        self.channel_number = str(parameters.get("Channel", "1"))

        self.should_reset_thickness = bool(parameters.get("Reset thickness", False))
        self.should_set_tooling = bool(parameters.get("Set tooling", False))
        self.use_custom_material = bool(parameters.get("Custom material", False))
        self.material_name = str(parameters.get("Name", ""))

        self.should_read_pressure_1 = bool(parameters.get("Read pressure 1", False))
        self.should_read_pressure_2 = bool(parameters.get("Read pressure 2", False))

        self.variables = ["Thickness", "Rate", "XTAL life"]
        self.units = ["nm", "A/s", "%"]
        for pressure_channel, read in [(1, self.should_read_pressure_1), (2, self.should_read_pressure_2)]:
            if read:
                self.variables.append(f"Pressure {pressure_channel}")
                self.units.append("mbar")
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def connect(self) -> None:
        """Register as host and take over the remote control of the controller."""
        if self.channel_number not in CHANNELS:
            msg = f"Channel '{self.channel_number}' is not supported. Use one of {CHANNELS}."
            raise ValueError(msg)
        # Channel number must be of \x01 format
        self.channel = channel_character(int(self.channel_number))

        self.prevac_interface = PrevacCommunication.PrevacCommunicationInterface(
            self.port,
            self.host_address,
            self.channel,
        )

        self.register_host()
        self.unique_identifier = "PREVAC_TMC13 - " + self.port_string
        if self.unique_identifier not in self.device_communication:
            self.assign_master()
            self.device_communication[self.unique_identifier] = None

    def disconnect(self) -> None:
        """End the remote control mode on the controller."""
        if self.unique_identifier in self.device_communication:
            self.release_master()
            del self.device_communication[self.unique_identifier]

    def initialize(self) -> None:
        """Check the GUI numbers and read the frequency range of the crystal."""
        if self.should_set_tooling:
            self.tooling_factor = self._float_parameter("Tooling in %", 100.0)
        if self.use_custom_material:
            self.density = self._float_parameter("Density in g/cm^3", 1.3)
            self.acoustic_impedance = self._float_parameter("Acoustic impedance in 1e5 g/cm²/s", 1.0)

        self.frequency_min = self.get_minimum_frequency()
        self.frequency_max = self.get_maximum_frequency()

    def configure(self) -> None:
        """Check status and units, reset the thickness and set tooling and material if selected."""
        self.check_device_status()
        self.check_vacuum_gauge_status()
        self.check_units()

        if self.should_reset_thickness:
            self.reset_thickness()

        if self.should_set_tooling:
            self.set_tooling_factor(self.tooling_factor)

        if self.use_custom_material:
            self.set_material_name(self.material_name)
            self.set_material_density(self.density)
            self.set_material_acoustic_impedance(self.acoustic_impedance)

    def call(self) -> list[float]:
        """Return thickness, rate, crystal life and the selected pressures."""
        measured_values = [self.get_thickness(), self.get_rate(), self.get_crystal_life()]

        if self.should_read_pressure_1:
            measured_values.append(self.get_pressure(1))
        if self.should_read_pressure_2:
            measured_values.append(self.get_pressure(2))

        return measured_values

    # --- Helpers ---

    def _float_parameter(self, key: str, default: float) -> float:
        """Return a GUI parameter as number."""
        value = self.gui_parameters.get(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"{key} must be a number, not '{value}'."
            raise ValueError(msg) from None

    # --- Status ---

    @command(kind="run", composite=True)
    def check_units(self) -> None:
        """Check that values are communicated in the units the driver expects; a different unit is reported."""
        thickness_unit = self.get_thickness_unit()
        rate_unit = self.get_rate_unit()
        pressure_unit = self.get_pressure_unit()

        # thickness is measured in A and converted to nm by get_thickness
        if thickness_unit != "A":
            debug(f"Thickness unit is {thickness_unit}, but should be A. Change the unit in the device GUI.")
        if rate_unit != "A/s":
            debug(f"Rate unit is {rate_unit}, but should be A/s. Change the unit in the device GUI.")
        if pressure_unit != "mbar":
            debug(f"Pressure unit is {pressure_unit}, but should be mbar. Change the unit in the device GUI.")

    @command(kind="run")
    def check_device_status(self) -> None:
        """Report the errors and warnings of the controller."""
        command_code = 0x7F50
        self.prevac_interface.send_data_frame(command_code)
        status = self.prevac_interface.receive_data_frame()

        number_of_errors = status[0]
        number_of_warnings = status[1]

        if number_of_errors > 0:
            debug(f"{number_of_errors} device errors detected")
            for error_index in range(number_of_errors):
                self.prevac_interface.check_error_status(error_index)
        if number_of_warnings > 0:
            debug(f"{number_of_warnings} device warnings detected")
            for warning_index in range(number_of_warnings):
                self.prevac_interface.check_warning_status(warning_index)

    @command(kind="run")
    def check_vacuum_gauge_status(self) -> None:
        """Report a critical vacuum gauge state. The TMC13 displays Sensor Break! near ambient pressure."""
        _channel, status = self.prevac_interface.get_byte_value_and_channel(0x0105)
        if status in CRITICAL_GAUGE_STATES:
            debug(f"Prevac Warning: {VACUUM_GAUGE_STATES[status]}")

    # --- Measurement ---

    @command(returns=("thickness",), reads="measurement")
    def get_thickness(self) -> Nanometers:
        """Return the thickness in nm (the controller communicates A)."""
        thickness_angstrom = self.prevac_interface.get_double_value(0x0202)
        return thickness_angstrom / 10

    @command(returns=("thickness_unit",), reads="setpoint")
    def get_thickness_unit(self) -> str:
        """Return the unit in which the thickness is communicated: A, kA or nm."""
        return THICKNESS_UNITS[self.prevac_interface.get_byte_value(0x0203)]

    @command(returns=("rate",), reads="measurement")
    def get_rate(self) -> AngstromPerSecond:
        """Return the rate in A/s."""
        return self.prevac_interface.get_double_value(0x0204)

    @command(returns=("rate_unit",), reads="setpoint")
    def get_rate_unit(self) -> str:
        """Return the unit in which the rate is communicated."""
        return RATE_UNITS[self.prevac_interface.get_byte_value(0x0205)]

    @command(returns=("pressure",), reads="measurement")
    def get_pressure(self, pressure_channel: PressureChannel) -> Millibar:
        """Return the pressure of a gauge channel in mbar."""
        if pressure_channel not in PRESSURE_CHANNELS:
            msg = f"Pressure channel must be one of {PRESSURE_CHANNELS}, not {pressure_channel}."
            raise ValueError(msg)
        # Channel number must be of \x01 format
        _channel, pressure = self.prevac_interface.get_double_value_and_channel(
            0x0101,
            channel_character(pressure_channel),
        )
        return pressure

    @command(returns=("pressure_unit",), reads="setpoint")
    def get_pressure_unit(self) -> str:
        """Return the unit in which the pressure is communicated."""
        _channel, unit = self.prevac_interface.get_byte_value_and_channel(0x0103)
        return PRESSURE_UNITS[unit]

    @command(returns=("crystal_life",), reads="measurement", composite=True)
    def get_crystal_life(self) -> Percent:
        """Return the crystal life in %, from the crystal frequency and the frequency range read at the start."""
        frequency_current = self.get_crystal_frequency()
        life = (frequency_current - self.frequency_min) / (self.frequency_max - self.frequency_min) * 100.0
        return round(life, 2)

    @command(returns=("frequency",), reads="measurement")
    def get_crystal_frequency(self) -> Hertz:
        """Return the crystal frequency."""
        return self.prevac_interface.get_double_value(0x0201)

    @command(returns=("maximum_frequency",), reads="setpoint")
    def get_maximum_frequency(self) -> Hertz:
        """Return the maximum crystal frequency."""
        return self.prevac_interface.get_double_value(0x020F)

    @command(returns=("minimum_frequency",), reads="setpoint")
    def get_minimum_frequency(self) -> Hertz:
        """Return the minimum crystal frequency."""
        return self.prevac_interface.get_double_value(0x020E)

    # --- Film settings ---

    @command(kind="run")
    def reset_thickness(self) -> None:
        """Reset the thickness to 0.0."""
        self.prevac_interface.send_data_frame(0x8211, self.channel)  # +8 in MSB for write command
        self.prevac_interface.check_response_for_errors()

    @command(returns=("tooling_factor",), reads="setpoint")
    def get_tooling_factor(self) -> Percent:
        """Return the tooling factor in %."""
        return self.prevac_interface.get_double_value(0x020D)

    @command
    def set_tooling_factor(self, tooling_factor: ToolingFactor) -> None:
        """Set the tooling factor in %, 0 to 10000."""
        self.prevac_interface.send_double_value_and_channel(0x820D, tooling_factor)
        self.prevac_interface.check_response_for_errors()

    @command(returns=("material_name",), reads="setpoint")
    def get_material_name(self) -> str:
        """Return the material name."""
        self.prevac_interface.send_data_frame(0x0213, self.channel)
        answer = self.prevac_interface.receive_data_frame()[1:-1]  # answer contains two additional bytes
        return answer.decode("latin1")

    @command
    def set_material_name(self, material_name: str) -> None:
        """Set the name of the material; it must not be empty."""
        if material_name == "":
            msg = "Custom material name cannot be empty."
            raise ValueError(msg)
        self.prevac_interface.send_data_frame(0x8213, material_name)  # +8 in MSB for write command
        self.prevac_interface.check_response_for_errors()

    @command(returns=("density",), reads="setpoint")
    def get_material_density(self) -> Density:
        """Return the density in g/cm³."""
        _channel, density = self.prevac_interface.get_double_value_and_channel(0x0214)
        return density

    @command
    def set_material_density(self, density: Density) -> None:
        """Set the density in g/cm³, 0.1 to 999.99."""
        self.prevac_interface.send_double_value_and_channel(0x8214, density)  # +8 in MSB for write command
        self.prevac_interface.check_response_for_errors()

    @command(returns=("acoustic_impedance",), reads="setpoint")
    def get_material_acoustic_impedance(self) -> AcousticImpedance:
        """Return the acoustic impedance in 1e5 g/cm²/s."""
        _channel, acoustic_impedance = self.prevac_interface.get_double_value_and_channel(0x0215)
        return acoustic_impedance

    @command
    def set_material_acoustic_impedance(self, acoustic_impedance: AcousticImpedance) -> None:
        """Set the acoustic impedance in 1e5 g/cm²/s, 0.1 to 999.99."""
        self.prevac_interface.send_double_value_and_channel(0x8215, acoustic_impedance)  # +8 in MSB for write command
        self.prevac_interface.check_response_for_errors()

    # --- Remote control ---

    @command(returns=("host",), reads="state")
    def get_host(self) -> str:
        """Return the host address of the controller."""
        self.prevac_interface.send_data_frame(0x7FF0)
        return self.prevac_interface.receive_data_frame().decode("latin1")

    @command
    def register_host(self, host_id: str = "") -> None:
        """Register a host unique ID on the TMC, by default 'SweepMe'; its host address is used afterwards.

        A list of registered hosts can be seen in the TMC GUI under "Remote Control".
        """
        self.prevac_interface.send_data_frame(0x7FF0, host_id or self.unique_id)
        answer = self.prevac_interface.check_response_for_errors()

        self.host_address = answer.decode("latin1")
        self.prevac_interface.host_address = self.host_address

    @command(kind="run")
    def assign_master(self) -> None:
        """Take over the remote control as master; the host must be registered with register_host before."""
        self.prevac_interface.send_data_frame(0xFFF1, SET_MASTER)
        if self.prevac_interface.receive_data_frame() != b"\x00":
            msg = "Could not assign master to device"
            raise ConnectionError(msg)

    @command(returns=("master_status",), reads="state")
    def get_master_status(self) -> str:
        """Return the master status bits and report what they mean."""
        self.prevac_interface.send_data_frame(0x7FF1)
        answer = self.prevac_interface.receive_data_frame()

        status = bin(answer[0])[2:]
        # The status might be 11101, but it is still working. Hence, debug instead of raise is called.
        if status[-1] == "0":
            debug("Not working as Master.")
        if status[-3] == "0":
            debug("Device Remote Control not enabled in TMC GUI.")
        if status[-4] == "0":
            debug("Host not registered.")
        if status[-5] == "1":
            debug("Other MASTER host device in system.")

        return status

    @command(kind="run")
    def release_master(self) -> None:
        """End the remote control."""
        self.prevac_interface.send_data_frame(0xFFF1, RELEASE_MASTER)
        if self.prevac_interface.receive_data_frame() != b"\x00":
            msg = "Could not release master from device"
            raise ConnectionError(msg)
