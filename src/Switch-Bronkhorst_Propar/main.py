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
# * Module: Switch
# * Instrument: Bronkhorst Propar

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme import EmptyDevice, debug
from pysweepme.commands import Selector, Unit, command
from pysweepme.FolderManager import addFolderToPATH

# must be done before 'import propar' so that the propar package of this driver is found
addFolderToPATH()

import propar  # noqa: E402

Percent = Annotated[float, Unit("%")]
Celsius = Annotated[float, Unit("°C")]
Bar = Annotated[float, Unit("bar")]
GasType = Literal["N2", "Air", "O2", "H2", "Ar", "He", "CH4", "CO2"]
ParameterId = Annotated[int | str, Selector()]  # a dde_nr index or a parameter name of the propar database
ParameterData = int | float | str

# GUI gas name -> fluidset index (dde_nr 24)
GAS_INDEX: dict[str, int] = {
    "N2": 0,
    "Air": 1,
    "O2": 2,
    "H2": 3,
    "Ar": 4,
    "He": 5,
    "CH4": 6,
    "CO2": 7,
}

SETPOINT_FULL_SCALE = 32000  # the raw setpoint and measure value at 100 %


class Device(EmptyDevice):
    """Driver for Bronkhorst Propar devices such as EL-Flow, ES-Flow, (mini) CORI-FLOW, IQ+FLOW, and EL-PRESS."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters.

        The port manager is not needed as the device communication is handled by the propar package.
        """
        super().__init__()

        self.shortname = "Bronkhorst"  # short name will be shown in the sequencer

        self.variables = ["Flow", "Flow setpoint", "Temperature", "Density"]
        self.units = ["%", "%", "°C", "g/l"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        # Communication Parameters
        self.port_types = ["COM"]  # Show COM ports in the find ports interface
        self.port_string: str = ""
        self.address: str = "RS232"
        self.baudrate: str = "38400"

        # Propar Parameters
        self.database: propar.database | None = None
        """Please find a full list of all parameters at the bottom of this file."""

        self.parameters_dict: dict[str, int] = {}
        """A dictionary self.parameters_dict with friendly parameter names as keys and their dde_nr index as values."""

        self.flow_controller: propar.instrument | None = None

        # Measurement Parameters
        self.sweepmode: str = "Flow in %"

        self.custom_unit: str = ""
        self.use_custom_unit: bool = False
        self.flow_at_100_percent: str = "1.0"
        self.conversion_factor: float = 1.0  # in c.u. per %, set in configure()

        self.flow_rate: float = 0.0
        self.temperature: float = 0.0
        self.density: float = 0.0

        self.measure_capacity: bool = False
        self.capacity: float = 0.0
        self.measure_valve_output: bool = False
        self.valve_output: float = 0.0

        self.gas_mode: str = "Do not set"
        self.gas_type_readout: str = ""
        self.measure_inlet_pressure: bool = False
        self.inlet_pressure: float = 0.0
        self.measure_outlet_pressure: bool = False
        self.outlet_pressure: float = 0.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        new_parameters: dict[str, Any] = {
            "SweepMode": ["Flow in %", "Flow in custom unit"],
            "Address": ["RS232"] + [f"FLOW-BUS address {i + 1}" for i in range(120)],
        }

        if parameters.get("Address", "RS232") == "RS232":
            new_parameters["Baudrate"] = ["38400", "115200"]

        if parameters.get("SweepMode", "Flow in %") == "Flow in custom unit":
            new_parameters.update(
                {
                    "": None,  # empty line
                    "Custom unit (c.u.)": "",
                    "Flow in c.u. at 100%": "",
                },
            )

        new_parameters.update(
            {
                " ": None,  # empty line
                "Gas type": ["Do not set", "Read only", *GAS_INDEX],
                "Measure capacity": False,
                "Measure valve output": False,
                "Measure inlet pressure": False,
                "Measure outlet pressure": False,
            },
        )

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Apply the parameters received from the SweepMe GUI or the pysweepme instance to the driver instance."""
        self.sweepmode = parameters.get("SweepMode", "Flow in %")
        self.port_string = parameters.get("Port", "")
        self.address = parameters.get("Address", "RS232")
        self.baudrate = parameters.get("Baudrate", "38400")

        self.custom_unit = parameters.get("Custom unit (c.u.)", "")
        self.use_custom_unit = self.custom_unit != ""
        self.flow_at_100_percent = parameters.get("Flow in c.u. at 100%", "1.0")

        if self.use_custom_unit:
            self.variables = ["Flow", "Flow", "Flow setpoint", "Flow setpoint", "Temperature", "Density"]
            self.units = [self.custom_unit, "%", self.custom_unit, "%", "°C", "g/l"]
            self.plottype = [True, True, True, True, True, True]
            self.savetype = [True, True, True, True, True, True]
        else:
            self.variables = ["Flow", "Flow setpoint", "Temperature", "Density"]
            self.units = ["%", "%", "°C", "g/l"]
            self.plottype = [True, True, True, True]
            self.savetype = [True, True, True, True]

        self.measure_capacity = parameters.get("Measure capacity", False)
        if self.measure_capacity:
            # the capacity unit of the instrument is not read before the run, so the unit is fixed here
            self.add_return_variable("Capacity", "ln/min", plottype=True, savetype=True)

        self.measure_valve_output = parameters.get("Measure valve output", False)
        if self.measure_valve_output:
            self.add_return_variable("Valve output", "%", plottype=True, savetype=True)

        self.gas_mode = parameters.get("Gas type", "Do not set")
        if self.gas_mode == "Read only":
            self.add_return_variable("Gas type", "", plottype=False, savetype=True)

        self.measure_inlet_pressure = parameters.get("Measure inlet pressure", False)
        if self.measure_inlet_pressure:
            self.add_return_variable("Inlet pressure", "bar", plottype=True, savetype=True)

        self.measure_outlet_pressure = parameters.get("Measure outlet pressure", False)
        if self.measure_outlet_pressure:
            self.add_return_variable("Outlet pressure", "bar", plottype=True, savetype=True)

    def add_return_variable(self, name: str, unit: str = "", plottype: bool = True, savetype: bool = True) -> None:
        """Add a return variable to the device class."""
        self.variables.append(name)
        self.units.append(unit)
        self.plottype.append(plottype)
        self.savetype.append(savetype)

    def connect(self) -> None:
        """Open the connection through the propar package, which opens the COM port itself."""
        self.database = propar.database()
        self.create_friendly_parameter_list()

        if self.address == "RS232":
            self.flow_controller = propar.instrument(self.port_string, baudrate=int(self.baudrate))

        elif self.address.startswith("FLOW-BUS"):
            address_number = int(self.address.split()[-1])
            self.flow_controller = propar.instrument(self.port_string, address=address_number)

        else:
            msg = f"Unknown address '{self.address}': use 'RS232' or 'FLOW-BUS address <1 to 120>'."
            raise ValueError(msg)

        self.flow_controller.master.start()

    def disconnect(self) -> None:
        """Stop the propar master, which closes the COM port."""
        # check in case there is an exception in connect before flow_controller is created
        if self.flow_controller is not None:
            self.flow_controller.master.stop()

    def configure(self) -> None:
        """Convert and check the GUI parameters, then set the gas type if selected."""
        if self.sweepmode == "Flow in custom unit" and not self.use_custom_unit:
            msg = "Sweep mode 'Flow in custom unit' needs a custom unit: enter one in 'Custom unit (c.u.)'."
            raise ValueError(msg)

        self.conversion_factor = 1.0
        if self.use_custom_unit:
            try:
                flow_at_100_percent = float(self.flow_at_100_percent)
            except (ValueError, TypeError) as exc:
                msg = f"'Flow in c.u. at 100%' must be a number, not '{self.flow_at_100_percent}'."
                raise ValueError(msg) from exc

            if flow_at_100_percent == 0.0:
                msg = "'Flow in c.u. at 100%' must not be zero."
                raise ValueError(msg)

            # in c.u. per %, so that it can be multiplied directly with any flow value in %
            self.conversion_factor = flow_at_100_percent / 100.0

        if self.gas_mode not in ("Do not set", "Read only"):
            self.set_fluid_index(self.gas_mode)

    def apply(self) -> None:
        """Set the new flow setpoint, available as self.value."""
        self.value = float(self.value)

        if self.sweepmode == "Flow in %":
            self.set_flow_rate(self.value)

        elif self.sweepmode == "Flow in custom unit":
            self.set_flow_rate(self.value / self.conversion_factor)

    def request_result(self) -> None:
        """Read the measured values.

        Inlet/outlet pressure readout requires a Flexi-Flow or other device with pressure sensors.
        Enable them via 'Measure inlet pressure' / 'Measure outlet pressure' in the GUI.
        """
        self.flow_rate = self.get_measured_flow_rate()
        self.temperature = self.get_temperature()
        self.density = self.get_density()

        if self.measure_capacity:
            self.capacity = self.get_capacity()

        if self.measure_valve_output:
            self.valve_output = self.get_valve_output()

        if self.gas_mode == "Read only":
            self.gas_type_readout = self.get_fluid_name()

        if self.measure_inlet_pressure:
            self.inlet_pressure = self.get_inlet_pressure()

        if self.measure_outlet_pressure:
            self.outlet_pressure = self.get_outlet_pressure()

    def call(self) -> list[float | str]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        results: list[float | str]
        if self.use_custom_unit:
            results = [self.flow_rate * self.conversion_factor, self.flow_rate]

            if self.sweepmode == "Flow in %":
                results.extend([self.value * self.conversion_factor, self.value])
            elif self.sweepmode == "Flow in custom unit":
                results.extend([self.value, self.value / self.conversion_factor])

            results.extend([self.temperature, self.density])

        else:
            results = [self.flow_rate, self.value, self.temperature, self.density]

        if self.measure_capacity:
            results.append(self.capacity)

        if self.measure_valve_output:
            results.append(self.valve_output)

        if self.gas_mode == "Read only":
            results.append(self.gas_type_readout)

        if self.measure_inlet_pressure:
            results.append(self.inlet_pressure)

        if self.measure_outlet_pressure:
            results.append(self.outlet_pressure)

        return results

    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string including the serial number."""
        return self._read_parameter("Identification string")

    @command(returns=("parameter_data",), reads="setpoint")
    def get_parameter(self, parameter: ParameterId) -> ParameterData:
        """Read a parameter given by its dde_nr index or its name in the propar database."""
        return self._read_parameter(parameter)

    @command
    def set_parameter(self, parameter: ParameterId, parameter_data: ParameterData) -> None:
        """Write a parameter given by its dde_nr index or its name in the propar database."""
        self._write_parameter(parameter, parameter_data)

    @command(returns=("flow_rate",), reads="setpoint")
    def get_flow_rate_setpoint(self) -> Percent:
        """Read back the flow rate setpoint in % (dde_nr 9)."""
        flow_rate = self._read_parameter(9)
        return float(flow_rate) / SETPOINT_FULL_SCALE * 100.0

    @command
    def set_flow_rate(self, flow_rate: Percent) -> None:
        """Set the flow rate setpoint in % (dde_nr 9)."""
        self._write_parameter(9, int(float(flow_rate) / 100.0 * SETPOINT_FULL_SCALE))

    @command(returns=("flow_rate",))
    def get_measured_flow_rate(self) -> Percent:
        """Measure the flow rate in % (dde_nr 8)."""
        flow_rate = self._read_parameter(8)
        return float(flow_rate) / SETPOINT_FULL_SCALE * 100.0

    @command(returns=("temperature",))
    def get_temperature(self) -> Celsius:
        """Measure the temperature of the sensor (dde_nr 142)."""
        return self._read_parameter(142)

    @command(returns=("density",))
    def get_density(self) -> float:
        """Measure the density (dde_nr 170), returned in the unit of the instrument."""
        return self._read_parameter(170)

    @command
    def set_density(self, density: float) -> None:
        """Write the density (dde_nr 170) in the unit of the instrument."""
        self._write_parameter(170, density)

    @command(returns=("capacity",), reads="state")
    def get_capacity(self) -> float:
        """Read the value at 100 % in the capacity unit (dde_nr 21); -1 if the answer is no number."""
        capacity = self._read_parameter(21)
        try:
            return float(capacity)
        except (TypeError, ValueError):
            debug(f"Bronkhorst: Cannot convert capacity value {capacity} to float. Returning -1.")
            return -1

    @command(returns=("capacity_unit",), reads="state")
    def get_capacity_unit(self) -> str:
        """Read the capacity unit (dde_nr 129)."""
        return self._read_parameter(129)

    @command(returns=("fluid_name",), reads="state")
    def get_fluid_name(self) -> str:
        """Read the name of the active fluid (dde_nr 25)."""
        return self._read_parameter(25)

    @command
    def set_fluid_index(self, gas_name: GasType) -> None:
        """Select the gas by name: writes its fluidset index (dde_nr 24)."""
        self._write_parameter(24, GAS_INDEX[gas_name])

    @command(returns=("inlet_pressure",))
    def get_inlet_pressure(self) -> Bar:
        """Measure the inlet pressure (process 34, parameter 0)."""
        return float(self._get_flow_controller().read(34, 0, 65))

    @command(returns=("outlet_pressure",))
    def get_outlet_pressure(self) -> Bar:
        """Measure the outlet pressure (process 35, parameter 0)."""
        return float(self._get_flow_controller().read(35, 0, 65))

    @command(returns=("valve_output",))
    def get_valve_output(self) -> Percent:
        """Measure the valve output signal in % (dde_nr 55); -1 if the answer is no number."""
        # Value is given as 24-bit number in range 0..14.3Vdc/0..23.3Vdc
        valve_output = self._read_parameter(55)
        try:
            return float(valve_output) / 2**24 * 100  # conversion to %
        except (TypeError, ValueError):
            debug(f"Bronkhorst: Cannot convert valve output value {valve_output} to float. Returning -1.")
            return -1

    # Helpers

    def create_friendly_parameter_list(self) -> dict[str, int]:
        """Create a dictionary self.parameters_dict with parameter names as keys and their dde_nr index as values."""
        self.parameters_dict = {}
        for index in range(1, 379, 1):
            try:
                params = self.database.get_parameter(index)
                self.parameters_dict[params["parm_name"]] = index
            except (IndexError, KeyError):
                # skip indices that do not exist in the database
                pass

        return self.parameters_dict

    # check_driver: ignore DC004 - a lookup in the propar database, no instrument command
    def get_index_from_friendly_name(self, name: str) -> int:
        """Get the dde_nr index of a parameter by its friendly name."""
        if name not in self.parameters_dict:
            msg = f"Bronkhorst: Parameter name '{name}' unknown. Please check use of capital letters."
            raise ValueError(msg)

        return self.parameters_dict[name]

    def _get_flow_controller(self) -> propar.instrument:
        """Return the propar instrument, raising if the driver is not connected."""
        if self.flow_controller is None:
            msg = "Bronkhorst: not connected, call connect() first."
            raise RuntimeError(msg)
        return self.flow_controller

    def _get_parameter_description(self, parameter: int | float | str) -> dict[str, Any]:
        """Return the propar database entry of a parameter given by its dde_nr index or its name."""
        if self.database is None:
            msg = "Bronkhorst: not connected, call connect() first."
            raise RuntimeError(msg)

        if isinstance(parameter, (int, float)):
            index = int(parameter)
        elif isinstance(parameter, str):
            index = self.get_index_from_friendly_name(parameter)
        else:
            msg = (
                f"Bronkhorst: Data type '{type(parameter)}' not supported. Please use int or float for the dde_nr "
                f"index or a string of a parameter name to identify a parameter."
            )
            raise TypeError(msg)

        return self.database.get_parameter(index)

    def _read_parameter(self, parameter: int | float | str) -> Any:  # noqa: ANN401 - the type depends on the parameter
        """Read the value of a parameter given by its dde_nr index or its name."""
        params = self._get_parameter_description(parameter)
        values = self._get_flow_controller().read_parameters([params])
        return values[0]["data"]

    def _write_parameter(self, parameter: int | float | str, parameter_data: ParameterData) -> None:
        """Write the value of a parameter given by its dde_nr index or its name."""
        params = self._get_parameter_description(parameter)
        params.update({"data": parameter_data})
        self._get_flow_controller().write_parameters([params])


"""
{'dde_nr': 1, 'proc_nr': 0, 'parm_nr': 0, 'parm_type': 96, 'parm_name': 'Identification string'}
{'dde_nr': 2, 'proc_nr': 0, 'parm_nr': 1, 'parm_type': 0, 'parm_name': 'Primary node address'}
{'dde_nr': 3, 'proc_nr': 0, 'parm_nr': 2, 'parm_type': 0, 'parm_name': 'Secondary node address'}
{'dde_nr': 4, 'proc_nr': 0, 'parm_nr': 3, 'parm_type': 0, 'parm_name': 'Next node address'}
{'dde_nr': 5, 'proc_nr': 0, 'parm_nr': 4, 'parm_type': 0, 'parm_name': 'Last node address'}
{'dde_nr': 6, 'proc_nr': 0, 'parm_nr': 5, 'parm_type': 0, 'parm_name': 'Arbitrage'}
{'dde_nr': 7, 'proc_nr': 0, 'parm_nr': 10, 'parm_type': 0, 'parm_name': 'Initreset'}
{'dde_nr': 8, 'proc_nr': 1, 'parm_nr': 0, 'parm_type': 34, 'parm_name': 'Measure'}
{'dde_nr': 9, 'proc_nr': 1, 'parm_nr': 1, 'parm_type': 32, 'parm_name': 'Setpoint'}
{'dde_nr': 10, 'proc_nr': 1, 'parm_nr': 2, 'parm_type': 32, 'parm_name': 'Setpoint slope'}
{'dde_nr': 11, 'proc_nr': 1, 'parm_nr': 3, 'parm_type': 34, 'parm_name': 'Analog input'}
{'dde_nr': 12, 'proc_nr': 1, 'parm_nr': 4, 'parm_type': 0, 'parm_name': 'Control mode'}
{'dde_nr': 13, 'proc_nr': 1, 'parm_nr': 5, 'parm_type': 65, 'parm_name': 'Polynomial constant A'}
{'dde_nr': 14, 'proc_nr': 1, 'parm_nr': 6, 'parm_type': 65, 'parm_name': 'Polynomial constant B'}
{'dde_nr': 15, 'proc_nr': 1, 'parm_nr': 7, 'parm_type': 65, 'parm_name': 'Polynomial constant C'}
{'dde_nr': 16, 'proc_nr': 1, 'parm_nr': 8, 'parm_type': 65, 'parm_name': 'Polynomial constant D'}
{'dde_nr': 17, 'proc_nr': 1, 'parm_nr': 9, 'parm_type': 65, 'parm_name': 'Polynomial constant E'}
{'dde_nr': 18, 'proc_nr': 1, 'parm_nr': 10, 'parm_type': 65, 'parm_name': 'Polynomial constant F'}
{'dde_nr': 19, 'proc_nr': 1, 'parm_nr': 11, 'parm_type': 65, 'parm_name': 'Polynomial constant G'}
{'dde_nr': 20, 'proc_nr': 1, 'parm_nr': 12, 'parm_type': 65, 'parm_name': 'Polynomial constant H'}
{'dde_nr': 21, 'proc_nr': 1, 'parm_nr': 13, 'parm_type': 65, 'parm_name': 'Capacity 100%'}
{'dde_nr': 22, 'proc_nr': 1, 'parm_nr': 14, 'parm_type': 0, 'parm_name': 'Sensor type'}
{'dde_nr': 23, 'proc_nr': 1, 'parm_nr': 15, 'parm_type': 0, 'parm_name': 'Capacity unit index'}
{'dde_nr': 24, 'proc_nr': 1, 'parm_nr': 16, 'parm_type': 0, 'parm_name': 'Fluidset index'}
{'dde_nr': 25, 'proc_nr': 1, 'parm_nr': 17, 'parm_type': 96, 'parm_name': 'Fluid name'}
{'dde_nr': 26, 'proc_nr': 1, 'parm_nr': 18, 'parm_type': 0, 'parm_name': 'Claim node'}
{'dde_nr': 27, 'proc_nr': 1, 'parm_nr': 19, 'parm_type': 0, 'parm_name': 'Modify'}
{'dde_nr': 28, 'proc_nr': 1, 'parm_nr': 20, 'parm_type': 0, 'parm_name': 'Alarm info'}
{'dde_nr': 29, 'proc_nr': 0, 'parm_nr': 12, 'parm_type': 0, 'parm_name': 'Channel amount'}
{'dde_nr': 30, 'proc_nr': 0, 'parm_nr': 13, 'parm_type': 0, 'parm_name': 'First channel'}
{'dde_nr': 31, 'proc_nr': 0, 'parm_nr': 14, 'parm_type': 0, 'parm_name': 'Last channel'}
{'dde_nr': 32, 'proc_nr': 9, 'parm_nr': 1, 'parm_type': 0, 'parm_name': '<hostcontrl>'}
{'dde_nr': 33, 'proc_nr': 10, 'parm_nr': 0, 'parm_type': 96, 'parm_name': 'Alarm message unit type'}
{'dde_nr': 34, 'proc_nr': 10, 'parm_nr': 1, 'parm_type': 96, 'parm_name': 'Alarm message number'}
{'dde_nr': 35, 'proc_nr': 10, 'parm_nr': 2, 'parm_type': 96, 'parm_name': 'Relay status'}
{'dde_nr': 36, 'proc_nr': 1, 'parm_nr': 0, 'parm_type': 65, 'parm_name': 'Actual counter value'}
{'dde_nr': 37, 'proc_nr': 1, 'parm_nr': 1, 'parm_type': 96, 'parm_name': 'Signal input selection'}
{'dde_nr': 38, 'proc_nr': 1, 'parm_nr': 2, 'parm_type': 96, 'parm_name': 'Reset input selection'}
{'dde_nr': 39, 'proc_nr': 1, 'parm_nr': 3, 'parm_type': 65, 'parm_name': '<limit>'}
{'dde_nr': 40, 'proc_nr': 1, 'parm_nr': 4, 'parm_type': 96, 'parm_name': 'Delay time'}
{'dde_nr': 41, 'proc_nr': 1, 'parm_nr': 5, 'parm_type': 96, 'parm_name': 'Duration time'}
{'dde_nr': 42, 'proc_nr': 1, 'parm_nr': 6, 'parm_type': 96, 'parm_name': 'Valve output setting'}
{'dde_nr': 43, 'proc_nr': 1, 'parm_nr': 7, 'parm_type': 96, 'parm_name': 'Relay output setting'}
{'dde_nr': 44, 'proc_nr': 1, 'parm_nr': 8, 'parm_type': 0, 'parm_name': 'Operation mode T/A'}
{'dde_nr': 45, 'proc_nr': 1, 'parm_nr': 9, 'parm_type': 96, 'parm_name': 'Readout unit'}
{'dde_nr': 46, 'proc_nr': 1, 'parm_nr': 10, 'parm_type': 65, 'parm_name': 'Readout factor'}
{'dde_nr': 47, 'proc_nr': 1, 'parm_nr': 12, 'parm_type': 0, 'parm_name': 'Reset unit'}
{'dde_nr': 48, 'proc_nr': 1, 'parm_nr': 9, 'parm_type': 65, 'parm_name': 'Valve differentiator down'}
{'dde_nr': 49, 'proc_nr': 1, 'parm_nr': 10, 'parm_type': 65, 'parm_name': 'Valve differentiator up'}
{'dde_nr': 50, 'proc_nr': 1, 'parm_nr': 11, 'parm_type': 65, 'parm_name': 'Sensor differentiator down'}
{'dde_nr': 51, 'proc_nr': 1, 'parm_nr': 12, 'parm_type': 65, 'parm_name': 'Sensor differentiator up'}
{'dde_nr': 52, 'proc_nr': 114, 'parm_nr': 12, 'parm_type': 0, 'parm_name': 'Cycle time'}
{'dde_nr': 53, 'proc_nr': 115, 'parm_nr': 3, 'parm_type': 0, 'parm_name': 'Analog mode'}
{'dde_nr': 54, 'proc_nr': 116, 'parm_nr': 6, 'parm_type': 32, 'parm_name': 'Reference voltage'}
{'dde_nr': 55, 'proc_nr': 114, 'parm_nr': 1, 'parm_type': 64, 'parm_name': 'Valve output'}
{'dde_nr': 56, 'proc_nr': 117, 'parm_nr': 1, 'parm_type': 65, 'parm_name': 'Dynamic display factor'}
{'dde_nr': 57, 'proc_nr': 117, 'parm_nr': 2, 'parm_type': 65, 'parm_name': 'Static display factor'}
{'dde_nr': 58, 'proc_nr': 115, 'parm_nr': 1, 'parm_type': 0, 'parm_name': 'Calibration mode'}
{'dde_nr': 59, 'proc_nr': 116, 'parm_nr': 7, 'parm_type': 33, 'parm_name': 'Valve offset'}
{'dde_nr': 60, 'proc_nr': 115, 'parm_nr': 2, 'parm_type': 0, 'parm_name': 'Monitor mode'}
{'dde_nr': 61, 'proc_nr': 114, 'parm_nr': 2, 'parm_type': 96, 'parm_name': 'Alarm register1'}
{'dde_nr': 62, 'proc_nr': 114, 'parm_nr': 3, 'parm_type': 96, 'parm_name': 'Alarm register2'}
{'dde_nr': 63, 'proc_nr': 116, 'parm_nr': 1, 'parm_type': 64, 'parm_name': '<CalRegZS1>'}
{'dde_nr': 64, 'proc_nr': 116, 'parm_nr': 2, 'parm_type': 64, 'parm_name': '<CalRegFS1>'}
{'dde_nr': 65, 'proc_nr': 116, 'parm_nr': 3, 'parm_type': 64, 'parm_name': '<CalRegZS2>'}
{'dde_nr': 66, 'proc_nr': 116, 'parm_nr': 4, 'parm_type': 64, 'parm_name': '<CalRegFS2>'}
{'dde_nr': 67, 'proc_nr': 114, 'parm_nr': 4, 'parm_type': 64, 'parm_name': 'ADC control register'}
{'dde_nr': 68, 'proc_nr': 116, 'parm_nr': 5, 'parm_type': 0, 'parm_name': 'Bridge potmeter'}
{'dde_nr': 69, 'proc_nr': 115, 'parm_nr': 4, 'parm_type': 0, 'parm_name': '<AlarmEnble>'}
{'dde_nr': 70, 'proc_nr': 115, 'parm_nr': 5, 'parm_type': 0, 'parm_name': 'Test mode'}
{'dde_nr': 71, 'proc_nr': 115, 'parm_nr': 6, 'parm_type': 0, 'parm_name': '<ADC channel select>'}
{'dde_nr': 72, 'proc_nr': 114, 'parm_nr': 5, 'parm_type': 0, 'parm_name': 'Normal step controller response'}
{'dde_nr': 73, 'proc_nr': 117, 'parm_nr': 3, 'parm_type': 65, 'parm_name': 'Setpoint exponential smoothing filter'}
{'dde_nr': 74, 'proc_nr': 117, 'parm_nr': 4, 'parm_type': 65, 'parm_name': 'Sensor exponential smoothing filter'}
{'dde_nr': 75, 'proc_nr': 1, 'parm_nr': 21, 'parm_type': 33, 'parm_name': 'Analog output zero scale'}
{'dde_nr': 76, 'proc_nr': 1, 'parm_nr': 22, 'parm_type': 32, 'parm_name': 'Analog output full scale'}
{'dde_nr': 77, 'proc_nr': 1, 'parm_nr': 23, 'parm_type': 33, 'parm_name': 'Analog input zero scale'}
{'dde_nr': 78, 'proc_nr': 1, 'parm_nr': 24, 'parm_type': 32, 'parm_name': 'Analog input full scale'}
{'dde_nr': 79, 'proc_nr': 115, 'parm_nr': 7, 'parm_type': 0, 'parm_name': 'Tuning mode'}
{'dde_nr': 80, 'proc_nr': 114, 'parm_nr': 6, 'parm_type': 0, 'parm_name': 'Valve default'}
{'dde_nr': 81, 'proc_nr': 0, 'parm_nr': 19, 'parm_type': 0, 'parm_name': 'Global modify'}
{'dde_nr': 82, 'proc_nr': 114, 'parm_nr': 7, 'parm_type': 65, 'parm_name': 'Valve span correction factor'}
{'dde_nr': 83, 'proc_nr': 114, 'parm_nr': 8, 'parm_type': 96, 'parm_name': 'Valve curve correction'}
{'dde_nr': 84, 'proc_nr': 114, 'parm_nr': 9, 'parm_type': 96, 'parm_name': '<MemShipNor>'}
{'dde_nr': 85, 'proc_nr': 114, 'parm_nr': 10, 'parm_type': 96, 'parm_name': '<MemShipOpn>'}
{'dde_nr': 86, 'proc_nr': 114, 'parm_nr': 11, 'parm_type': 0, 'parm_name': 'IO status'}
{'dde_nr': 90, 'proc_nr': 113, 'parm_nr': 1, 'parm_type': 96, 'parm_name': 'Device type'}
{'dde_nr': 91, 'proc_nr': 113, 'parm_nr': 2, 'parm_type': 96, 'parm_name': 'BHT model number'}
{'dde_nr': 92, 'proc_nr': 113, 'parm_nr': 3, 'parm_type': 96, 'parm_name': 'Serial number'}
{'dde_nr': 93, 'proc_nr': 113, 'parm_nr': 4, 'parm_type': 96, 'parm_name': 'Customer model number'}
{'dde_nr': 94, 'proc_nr': 118, 'parm_nr': 1, 'parm_type': 96, 'parm_name': 'BHT1'}
{'dde_nr': 95, 'proc_nr': 118, 'parm_nr': 2, 'parm_type': 32, 'parm_name': 'BHT2'}
{'dde_nr': 96, 'proc_nr': 118, 'parm_nr': 3, 'parm_type': 64, 'parm_name': 'BHT3'}
{'dde_nr': 97, 'proc_nr': 118, 'parm_nr': 4, 'parm_type': 32, 'parm_name': 'BHT4'}
{'dde_nr': 98, 'proc_nr': 118, 'parm_nr': 5, 'parm_type': 0, 'parm_name': 'BHT5'}
{'dde_nr': 99, 'proc_nr': 118, 'parm_nr': 6, 'parm_type': 0, 'parm_name': 'BHT6'}
{'dde_nr': 100, 'proc_nr': 118, 'parm_nr': 7, 'parm_type': 0, 'parm_name': 'BHT7'}
{'dde_nr': 101, 'proc_nr': 118, 'parm_nr': 8, 'parm_type': 0, 'parm_name': 'BHT8'}
{'dde_nr': 102, 'proc_nr': 118, 'parm_nr': 9, 'parm_type': 64, 'parm_name': 'BHT9'}
{'dde_nr': 103, 'proc_nr': 118, 'parm_nr': 10, 'parm_type': 0, 'parm_name': 'BHT10'}
{'dde_nr': 104, 'proc_nr': 114, 'parm_nr': 16, 'parm_type': 0, 'parm_name': 'Broadcast repeating time'}
{'dde_nr': 105, 'proc_nr': 113, 'parm_nr': 5, 'parm_type': 96, 'parm_name': 'Firmware version'}
{'dde_nr': 106, 'proc_nr': 115, 'parm_nr': 9, 'parm_type': 0, 'parm_name': 'Pressure sensor type'}
{'dde_nr': 107, 'proc_nr': 116, 'parm_nr': 8, 'parm_type': 65, 'parm_name': 'Barometer pressure'}
{'dde_nr': 108, 'proc_nr': 1, 'parm_nr': 25, 'parm_type': 33, 'parm_name': 'Sensor input zero scale'}
{'dde_nr': 109, 'proc_nr': 1, 'parm_nr': 26, 'parm_type': 32, 'parm_name': 'Sensor input full scale'}
{'dde_nr': 110, 'proc_nr': 1, 'parm_nr': 27, 'parm_type': 33, 'parm_name': 'Reference voltage input zero scale'}
{'dde_nr': 111, 'proc_nr': 1, 'parm_nr': 28, 'parm_type': 32, 'parm_name': 'Reference voltage input full scale'}
{'dde_nr': 112, 'proc_nr': 1, 'parm_nr': 29, 'parm_type': 33, 'parm_name': 'Analog setpoint zero scale'}
{'dde_nr': 113, 'proc_nr': 1, 'parm_nr': 30, 'parm_type': 32, 'parm_name': 'Analog setpoint full scale'}
{'dde_nr': 114, 'proc_nr': 115, 'parm_nr': 8, 'parm_type': 0, 'parm_name': 'Reset'}
{'dde_nr': 115, 'proc_nr': 113, 'parm_nr': 6, 'parm_type': 96, 'parm_name': 'User tag'}
{'dde_nr': 116, 'proc_nr': 97, 'parm_nr': 1, 'parm_type': 32, 'parm_name': 'Alarm limit maximum'}
{'dde_nr': 117, 'proc_nr': 97, 'parm_nr': 2, 'parm_type': 32, 'parm_name': 'Alarm limit minimum'}
{'dde_nr': 118, 'proc_nr': 97, 'parm_nr': 3, 'parm_type': 0, 'parm_name': 'Alarm mode'}
{'dde_nr': 119, 'proc_nr': 97, 'parm_nr': 4, 'parm_type': 0, 'parm_name': 'Alarm output mode'}
{'dde_nr': 120, 'proc_nr': 97, 'parm_nr': 5, 'parm_type': 0, 'parm_name': 'Alarm setpoint mode'}
{'dde_nr': 121, 'proc_nr': 97, 'parm_nr': 6, 'parm_type': 32, 'parm_name': 'Alarm new setpoint'}
{'dde_nr': 122, 'proc_nr': 104, 'parm_nr': 1, 'parm_type': 65, 'parm_name': 'Counter value'}
{'dde_nr': 123, 'proc_nr': 104, 'parm_nr': 2, 'parm_type': 0, 'parm_name': 'Counter unit index'}
{'dde_nr': 124, 'proc_nr': 104, 'parm_nr': 3, 'parm_type': 65, 'parm_name': 'Counter limit'}
{'dde_nr': 125, 'proc_nr': 104, 'parm_nr': 4, 'parm_type': 0, 'parm_name': 'Counter output mode'}
{'dde_nr': 126, 'proc_nr': 104, 'parm_nr': 5, 'parm_type': 0, 'parm_name': 'Counter setpoint mode'}
{'dde_nr': 127, 'proc_nr': 104, 'parm_nr': 6, 'parm_type': 32, 'parm_name': 'Counter new setpoint'}
{'dde_nr': 128, 'proc_nr': 104, 'parm_nr': 7, 'parm_type': 96, 'parm_name': 'Counter unit'}
{'dde_nr': 129, 'proc_nr': 1, 'parm_nr': 31, 'parm_type': 96, 'parm_name': 'Capacity unit'}
{'dde_nr': 130, 'proc_nr': 104, 'parm_nr': 8, 'parm_type': 0, 'parm_name': 'Counter mode'}
{'dde_nr': 131, 'proc_nr': 113, 'parm_nr': 7, 'parm_type': 96, 'parm_name': 'Minimum hardware revision'}
{'dde_nr': 132, 'proc_nr': 1, 'parm_nr': 1, 'parm_type': 65, 'parm_name': '<RCreadfact>'}
{'dde_nr': 133, 'proc_nr': 1, 'parm_nr': 2, 'parm_type': 0, 'parm_name': '<channumber>'}
{'dde_nr': 134, 'proc_nr': 1, 'parm_nr': 3, 'parm_type': 0, 'parm_name': '<masterchan>'}
{'dde_nr': 135, 'proc_nr': 1, 'parm_nr': 4, 'parm_type': 32, 'parm_name': '<RCslavefct>'}
{'dde_nr': 136, 'proc_nr': 1, 'parm_nr': 5, 'parm_type': 0, 'parm_name': '<inputnode>'}
{'dde_nr': 137, 'proc_nr': 1, 'parm_nr': 6, 'parm_type': 0, 'parm_name': '<inputproc>'}
{'dde_nr': 138, 'proc_nr': 1, 'parm_nr': 7, 'parm_type': 96, 'parm_name': '<RCreadunit>'}
{'dde_nr': 139, 'proc_nr': 33, 'parm_nr': 1, 'parm_type': 65, 'parm_name': 'Slave factor'}
{'dde_nr': 140, 'proc_nr': 33, 'parm_nr': 2, 'parm_type': 32, 'parm_name': 'Reference voltage input'}
{'dde_nr': 141, 'proc_nr': 114, 'parm_nr': 17, 'parm_type': 0, 'parm_name': 'Stable situation controller response'}
{'dde_nr': 142, 'proc_nr': 33, 'parm_nr': 7, 'parm_type': 65, 'parm_name': 'Temperature'}
{'dde_nr': 143, 'proc_nr': 33, 'parm_nr': 8, 'parm_type': 65, 'parm_name': 'Pressure'}
{'dde_nr': 144, 'proc_nr': 33, 'parm_nr': 9, 'parm_type': 65, 'parm_name': 'Time'}
{'dde_nr': 145, 'proc_nr': 33, 'parm_nr': 10, 'parm_type': 65, 'parm_name': 'Calibrated volume'}
{'dde_nr': 146, 'proc_nr': 1, 'parm_nr': 16, 'parm_type': 0, 'parm_name': 'Sensor number'}
{'dde_nr': 147, 'proc_nr': 115, 'parm_nr': 10, 'parm_type': 0, 'parm_name': 'Range select'}
{'dde_nr': 148, 'proc_nr': 1, 'parm_nr': 2, 'parm_type': 32, 'parm_name': 'Time out'}
{'dde_nr': 149, 'proc_nr': 33, 'parm_nr': 9, 'parm_type': 65, 'parm_name': 'Frequency'}
{'dde_nr': 150, 'proc_nr': 33, 'parm_nr': 10, 'parm_type': 65, 'parm_name': 'Impulses/m3'}
{'dde_nr': 151, 'proc_nr': 33, 'parm_nr': 5, 'parm_type': 65, 'parm_name': 'Normal volume flow'}
{'dde_nr': 152, 'proc_nr': 33, 'parm_nr': 6, 'parm_type': 65, 'parm_name': 'Volume flow'}
{'dde_nr': 153, 'proc_nr': 33, 'parm_nr': 11, 'parm_type': 65, 'parm_name': 'Delta-p'}
{'dde_nr': 154, 'proc_nr': 33, 'parm_nr': 13, 'parm_type': 32, 'parm_name': '<scalefact>'}
{'dde_nr': 155, 'proc_nr': 1, 'parm_nr': 17, 'parm_type': 96, 'parm_name': 'Sensor name'}
{'dde_nr': 156, 'proc_nr': 97, 'parm_nr': 9, 'parm_type': 0, 'parm_name': 'Reset alarm enable'}
{'dde_nr': 157, 'proc_nr': 104, 'parm_nr': 9, 'parm_type': 0, 'parm_name': 'Reset counter enable'}
{'dde_nr': 158, 'proc_nr': 33, 'parm_nr': 14, 'parm_type': 0, 'parm_name': 'Master node'}
{'dde_nr': 159, 'proc_nr': 33, 'parm_nr': 15, 'parm_type': 0, 'parm_name': 'Master process'}
{'dde_nr': 160, 'proc_nr': 33, 'parm_nr': 16, 'parm_type': 0, 'parm_name': 'Remote instrument node'}
{'dde_nr': 161, 'proc_nr': 33, 'parm_nr': 17, 'parm_type': 0, 'parm_name': 'Remote instrument process'}
{'dde_nr': 162, 'proc_nr': 33, 'parm_nr': 18, 'parm_type': 65, 'parm_name': 'Minimum custom range'}
{'dde_nr': 163, 'proc_nr': 33, 'parm_nr': 20, 'parm_type': 65, 'parm_name': 'Maximum custom range'}
{'dde_nr': 164, 'proc_nr': 115, 'parm_nr': 11, 'parm_type': 0, 'parm_name': 'Relay/TTL output'}
{'dde_nr': 165, 'proc_nr': 114, 'parm_nr': 18, 'parm_type': 0, 'parm_name': 'Open from zero controller response'}
{'dde_nr': 166, 'proc_nr': 114, 'parm_nr': 20, 'parm_type': 0, 'parm_name': 'Controller features'}
{'dde_nr': 167, 'proc_nr': 114, 'parm_nr': 21, 'parm_type': 65, 'parm_name': 'PID-Kp'}
{'dde_nr': 168, 'proc_nr': 114, 'parm_nr': 22, 'parm_type': 65, 'parm_name': 'PID-Ti'}
{'dde_nr': 169, 'proc_nr': 114, 'parm_nr': 23, 'parm_type': 65, 'parm_name': 'PID-Td'}
{'dde_nr': 170, 'proc_nr': 33, 'parm_nr': 21, 'parm_type': 65, 'parm_name': 'Density'}
{'dde_nr': 171, 'proc_nr': 113, 'parm_nr': 8, 'parm_type': 96, 'parm_name': 'Calibration certificate'}
{'dde_nr': 172, 'proc_nr': 113, 'parm_nr': 9, 'parm_type': 96, 'parm_name': 'Calibration date'}
{'dde_nr': 173, 'proc_nr': 113, 'parm_nr': 10, 'parm_type': 96, 'parm_name': 'Service number'}
{'dde_nr': 174, 'proc_nr': 113, 'parm_nr': 11, 'parm_type': 96, 'parm_name': 'Service date'}
{'dde_nr': 175, 'proc_nr': 113, 'parm_nr': 12, 'parm_type': 0, 'parm_name': 'Identification number'}
{'dde_nr': 176, 'proc_nr': 118, 'parm_nr': 11, 'parm_type': 0, 'parm_name': 'BHT11'}
{'dde_nr': 177, 'proc_nr': 115, 'parm_nr': 12, 'parm_type': 0, 'parm_name': 'Power mode'}
{'dde_nr': 178, 'proc_nr': 113, 'parm_nr': 13, 'parm_type': 65, 'parm_name': 'Pressure inlet'}
{'dde_nr': 179, 'proc_nr': 113, 'parm_nr': 14, 'parm_type': 65, 'parm_name': 'Pressure outlet'}
{'dde_nr': 180, 'proc_nr': 113, 'parm_nr': 15, 'parm_type': 65, 'parm_name': 'Orifice'}
{'dde_nr': 181, 'proc_nr': 113, 'parm_nr': 16, 'parm_type': 65, 'parm_name': 'Fluid temperature'}
{'dde_nr': 182, 'proc_nr': 97, 'parm_nr': 7, 'parm_type': 0, 'parm_name': 'Alarm delay'}
{'dde_nr': 183, 'proc_nr': 33, 'parm_nr': 22, 'parm_type': 65, 'parm_name': 'Capacity 0%'}
{'dde_nr': 184, 'proc_nr': 0, 'parm_nr': 18, 'parm_type': 0, 'parm_name': 'Number of channels'}
{'dde_nr': 185, 'proc_nr': 0, 'parm_nr': 20, 'parm_type': 0, 'parm_name': 'Device function'}
{'dde_nr': 186, 'proc_nr': 123, 'parm_nr': 1, 'parm_type': 0, 'parm_name': 'Scan channel'}
{'dde_nr': 187, 'proc_nr': 123, 'parm_nr': 3, 'parm_type': 0, 'parm_name': 'Scan parameter'}
{'dde_nr': 188, 'proc_nr': 123, 'parm_nr': 4, 'parm_type': 32, 'parm_name': 'Scan time'}
{'dde_nr': 189, 'proc_nr': 123, 'parm_nr': 10, 'parm_type': 96, 'parm_name': 'Scan data'}
{'dde_nr': 190, 'proc_nr': 114, 'parm_nr': 24, 'parm_type': 65, 'parm_name': 'Valve open'}
{'dde_nr': 191, 'proc_nr': 115, 'parm_nr': 13, 'parm_type': 0, 'parm_name': 'Number of runs'}
{'dde_nr': 192, 'proc_nr': 115, 'parm_nr': 14, 'parm_type': 0, 'parm_name': 'Minimum process time'}
{'dde_nr': 193, 'proc_nr': 116, 'parm_nr': 9, 'parm_type': 65, 'parm_name': 'Leak rate'}
{'dde_nr': 194, 'proc_nr': 115, 'parm_nr': 15, 'parm_type': 96, 'parm_name': 'Mode info request'}
{'dde_nr': 195, 'proc_nr': 115, 'parm_nr': 16, 'parm_type': 96, 'parm_name': 'Mode info option list'}
{'dde_nr': 196, 'proc_nr': 115, 'parm_nr': 17, 'parm_type': 96, 'parm_name': 'Mode info option description'}
{'dde_nr': 197, 'proc_nr': 115, 'parm_nr': 18, 'parm_type': 0, 'parm_name': 'Calibrations options'}
{'dde_nr': 198, 'proc_nr': 33, 'parm_nr': 4, 'parm_type': 65, 'parm_name': 'Mass flow'}
{'dde_nr': 199, 'proc_nr': 125, 'parm_nr': 10, 'parm_type': 0, 'parm_name': 'Fieldbus1 address'}
{'dde_nr': 200, 'proc_nr': 125, 'parm_nr': 3, 'parm_type': 0, 'parm_name': 'Interface configuration'}
{'dde_nr': 201, 'proc_nr': 125, 'parm_nr': 9, 'parm_type': 64, 'parm_name': 'Fieldbus1 baudrate'}
{'dde_nr': 202, 'proc_nr': 125, 'parm_nr': 20, 'parm_type': 96, 'parm_name': 'Fieldbus1 diagnostic string'}
{'dde_nr': 203, 'proc_nr': 115, 'parm_nr': 22, 'parm_type': 0, 'parm_name': 'Number of vanes'}
{'dde_nr': 204, 'proc_nr': 125, 'parm_nr': 21, 'parm_type': 96, 'parm_name': 'Fieldbus1 name'}
{'dde_nr': 205, 'proc_nr': 33, 'parm_nr': 0, 'parm_type': 65, 'parm_name': 'fMeasure'}
{'dde_nr': 206, 'proc_nr': 33, 'parm_nr': 3, 'parm_type': 65, 'parm_name': 'fSetpoint'}
{'dde_nr': 207, 'proc_nr': 33, 'parm_nr': 23, 'parm_type': 65, 'parm_name': 'Mass'}
{'dde_nr': 208, 'proc_nr': 119, 'parm_nr': 1, 'parm_type': 96, 'parm_name': 'Manufacturer status register'}
{'dde_nr': 209, 'proc_nr': 119, 'parm_nr': 2, 'parm_type': 96, 'parm_name': 'Manufacturer warning register'}
{'dde_nr': 210, 'proc_nr': 119, 'parm_nr': 3, 'parm_type': 96, 'parm_name': 'Manufacturer error register'}
{'dde_nr': 211, 'proc_nr': 119, 'parm_nr': 4, 'parm_type': 96, 'parm_name': 'Diagnostic history string'}
{'dde_nr': 212, 'proc_nr': 119, 'parm_nr': 5, 'parm_type': 0, 'parm_name': 'Diagnostic mode'}
{'dde_nr': 213, 'proc_nr': 119, 'parm_nr': 6, 'parm_type': 0, 'parm_name': 'Manufacturer status enable'}
{'dde_nr': 214, 'proc_nr': 116, 'parm_nr': 21, 'parm_type': 65, 'parm_name': 'Analog output zero adjust'}
{'dde_nr': 215, 'proc_nr': 116, 'parm_nr': 22, 'parm_type': 65, 'parm_name': 'Analog output span adjust'}
{'dde_nr': 216, 'proc_nr': 116, 'parm_nr': 23, 'parm_type': 65, 'parm_name': 'Analog input zero adjust'}
{'dde_nr': 217, 'proc_nr': 116, 'parm_nr': 24, 'parm_type': 65, 'parm_name': 'Analog input span adjust'}
{'dde_nr': 218, 'proc_nr': 116, 'parm_nr': 25, 'parm_type': 65, 'parm_name': 'Sensor input zero adjust'}
{'dde_nr': 219, 'proc_nr': 116, 'parm_nr': 26, 'parm_type': 65, 'parm_name': 'Sensor input span adjust'}
{'dde_nr': 220, 'proc_nr': 116, 'parm_nr': 27, 'parm_type': 65, 'parm_name': 'Temperature input zero adjust'}
{'dde_nr': 221, 'proc_nr': 116, 'parm_nr': 28, 'parm_type': 65, 'parm_name': 'Temperature input span adjust'}
{'dde_nr': 222, 'proc_nr': 117, 'parm_nr': 5, 'parm_type': 65, 'parm_name': 'Adaptive smoothing factor'}
{'dde_nr': 223, 'proc_nr': 33, 'parm_nr': 24, 'parm_type': 32, 'parm_name': 'Slope setpoint step'}
{'dde_nr': 224, 'proc_nr': 117, 'parm_nr': 6, 'parm_type': 32, 'parm_name': 'Filter length'}
{'dde_nr': 225, 'proc_nr': 33, 'parm_nr': 25, 'parm_type': 65, 'parm_name': 'Absolute accuracy'}
{'dde_nr': 226, 'proc_nr': 33, 'parm_nr': 26, 'parm_type': 0, 'parm_name': 'Lookup table index'}
{'dde_nr': 227, 'proc_nr': 33, 'parm_nr': 27, 'parm_type': 65, 'parm_name': 'Lookup table X'}
{'dde_nr': 228, 'proc_nr': 33, 'parm_nr': 28, 'parm_type': 65, 'parm_name': 'Lookup table Y'}
{'dde_nr': 229, 'proc_nr': 33, 'parm_nr': 29, 'parm_type': 0, 'parm_name': 'Lookup table temperature index'}
{'dde_nr': 230, 'proc_nr': 33, 'parm_nr': 30, 'parm_type': 65, 'parm_name': 'Lookup table temperature'}
{'dde_nr': 231, 'proc_nr': 114, 'parm_nr': 25, 'parm_type': 65, 'parm_name': 'Valve maximum'}
{'dde_nr': 232, 'proc_nr': 114, 'parm_nr': 26, 'parm_type': 0, 'parm_name': 'Valve mode'}
{'dde_nr': 233, 'proc_nr': 114, 'parm_nr': 27, 'parm_type': 65, 'parm_name': 'Valve open correction'}
{'dde_nr': 234, 'proc_nr': 114, 'parm_nr': 28, 'parm_type': 65, 'parm_name': 'Valve zero hold'}
{'dde_nr': 235, 'proc_nr': 114, 'parm_nr': 29, 'parm_type': 65, 'parm_name': 'Valve slope'}
{'dde_nr': 236, 'proc_nr': 0, 'parm_nr': 21, 'parm_type': 96, 'parm_name': 'IFI data'}
{'dde_nr': 237, 'proc_nr': 115, 'parm_nr': 20, 'parm_type': 96, 'parm_name': 'Range used'}
{'dde_nr': 238, 'proc_nr': 33, 'parm_nr': 31, 'parm_type': 0, 'parm_name': 'Fluidset properties'}
{'dde_nr': 239, 'proc_nr': 33, 'parm_nr': 12, 'parm_type': 0, 'parm_name': 'Lookup table unit type index'}
{'dde_nr': 240, 'proc_nr': 33, 'parm_nr': 13, 'parm_type': 96, 'parm_name': 'Lookup table unit type'}
{'dde_nr': 241, 'proc_nr': 33, 'parm_nr': 16, 'parm_type': 0, 'parm_name': 'Lookup table unit index'}
{'dde_nr': 242, 'proc_nr': 33, 'parm_nr': 17, 'parm_type': 96, 'parm_name': 'Lookup table unit'}
{'dde_nr': 243, 'proc_nr': 1, 'parm_nr': 29, 'parm_type': 0, 'parm_name': 'Capacity unit type index'}
{'dde_nr': 244, 'proc_nr': 1, 'parm_nr': 30, 'parm_type': 96, 'parm_name': 'Capacity unit type'}
{'dde_nr': 245, 'proc_nr': 33, 'parm_nr': 10, 'parm_type': 65, 'parm_name': 'Capacity unit type temperature'}
{'dde_nr': 246, 'proc_nr': 33, 'parm_nr': 11, 'parm_type': 65, 'parm_name': 'Capacity unit type pressure'}
{'dde_nr': 247, 'proc_nr': 1, 'parm_nr': 27, 'parm_type': 65, 'parm_name': 'Capacity minimum'}
{'dde_nr': 248, 'proc_nr': 1, 'parm_nr': 28, 'parm_type': 65, 'parm_name': 'Capacity maximum'}
{'dde_nr': 249, 'proc_nr': 113, 'parm_nr': 17, 'parm_type': 32, 'parm_name': 'Formula type'}
{'dde_nr': 250, 'proc_nr': 113, 'parm_nr': 18, 'parm_type': 65, 'parm_name': 'Heat capacity'}
{'dde_nr': 251, 'proc_nr': 113, 'parm_nr': 20, 'parm_type': 65, 'parm_name': 'Thermal conductivity'}
{'dde_nr': 252, 'proc_nr': 113, 'parm_nr': 21, 'parm_type': 65, 'parm_name': 'Viscosity'}
{'dde_nr': 253, 'proc_nr': 113, 'parm_nr': 22, 'parm_type': 65, 'parm_name': 'Standard flow'}
{'dde_nr': 254, 'proc_nr': 114, 'parm_nr': 30, 'parm_type': 65, 'parm_name': 'Controller speed'}
{'dde_nr': 255, 'proc_nr': 113, 'parm_nr': 23, 'parm_type': 32, 'parm_name': 'Sensor code'}
{'dde_nr': 256, 'proc_nr': 113, 'parm_nr': 24, 'parm_type': 0, 'parm_name': 'Sensor configuration code'}
{'dde_nr': 257, 'proc_nr': 113, 'parm_nr': 25, 'parm_type': 32, 'parm_name': 'Restriction code'}
{'dde_nr': 258, 'proc_nr': 113, 'parm_nr': 26, 'parm_type': 0, 'parm_name': 'Restriction configurator code'}
{'dde_nr': 259, 'proc_nr': 113, 'parm_nr': 27, 'parm_type': 64, 'parm_name': 'Restriction NxP'}
{'dde_nr': 260, 'proc_nr': 113, 'parm_nr': 28, 'parm_type': 96, 'parm_name': 'Seals information'}
{'dde_nr': 261, 'proc_nr': 113, 'parm_nr': 29, 'parm_type': 32, 'parm_name': 'Valve code'}
{'dde_nr': 262, 'proc_nr': 113, 'parm_nr': 30, 'parm_type': 0, 'parm_name': 'Valve configuration code'}
{'dde_nr': 263, 'proc_nr': 113, 'parm_nr': 31, 'parm_type': 64, 'parm_name': 'Instrument properties'}
{'dde_nr': 264, 'proc_nr': 116, 'parm_nr': 10, 'parm_type': 0, 'parm_name': 'Lookup table frequency index'}
{'dde_nr': 265, 'proc_nr': 116, 'parm_nr': 11, 'parm_type': 65, 'parm_name': 'Lookup table frequency frequency'}
{'dde_nr': 266, 'proc_nr': 116, 'parm_nr': 12, 'parm_type': 65, 'parm_name': 'Lookup table frequency temperature'}
{'dde_nr': 267, 'proc_nr': 116, 'parm_nr': 13, 'parm_type': 65, 'parm_name': 'Lookup table frequency density'}
{'dde_nr': 268, 'proc_nr': 116, 'parm_nr': 14, 'parm_type': 65, 'parm_name': 'Lookup table frequency span adjust'}
{'dde_nr': 269, 'proc_nr': 65, 'parm_nr': 15, 'parm_type': 0, 'parm_name': 'Capacity unit index (ext)'}
{'dde_nr': 270, 'proc_nr': 116, 'parm_nr': 15, 'parm_type': 65, 'parm_name': 'Density actual'}
{'dde_nr': 271, 'proc_nr': 116, 'parm_nr': 18, 'parm_type': 65, 'parm_name': 'Measured restriction'}
{'dde_nr': 272, 'proc_nr': 116, 'parm_nr': 8, 'parm_type': 0, 'parm_name': 'Temperature potmeter'}
{'dde_nr': 273, 'proc_nr': 116, 'parm_nr': 9, 'parm_type': 0, 'parm_name': 'Temperature potmeter gain'}
{'dde_nr': 274, 'proc_nr': 104, 'parm_nr': 10, 'parm_type': 65, 'parm_name': 'Counter controller overrun correction'}
{'dde_nr': 275, 'proc_nr': 104, 'parm_nr': 11, 'parm_type': 65, 'parm_name': 'Counter controller gain'}
{'dde_nr': 276, 'proc_nr': 65, 'parm_nr': 1, 'parm_type': 0, 'parm_name': 'Sub fluid number'}
{'dde_nr': 277, 'proc_nr': 116, 'parm_nr': 17, 'parm_type': 65, 'parm_name': 'Temperature compensation factor'}
{'dde_nr': 278, 'proc_nr': 116, 'parm_nr': 29, 'parm_type': 64, 'parm_name': 'DSP register address'}
{'dde_nr': 279, 'proc_nr': 116, 'parm_nr': 30, 'parm_type': 64, 'parm_name': 'DSP register long'}
{'dde_nr': 280, 'proc_nr': 116, 'parm_nr': 30, 'parm_type': 65, 'parm_name': 'DSP register floating point'}
{'dde_nr': 281, 'proc_nr': 116, 'parm_nr': 31, 'parm_type': 32, 'parm_name': 'DSP register integer'}
{'dde_nr': 282, 'proc_nr': 121, 'parm_nr': 0, 'parm_type': 65, 'parm_name': 'Standard deviation'}
{'dde_nr': 283, 'proc_nr': 121, 'parm_nr': 1, 'parm_type': 32, 'parm_name': 'Measurement status'}
{'dde_nr': 284, 'proc_nr': 121, 'parm_nr': 2, 'parm_type': 32, 'parm_name': 'Measurement stop criteria'}
{'dde_nr': 285, 'proc_nr': 121, 'parm_nr': 3, 'parm_type': 32, 'parm_name': 'Measurement time out'}
{'dde_nr': 286, 'proc_nr': 121, 'parm_nr': 4, 'parm_type': 32, 'parm_name': 'Maximum number of runs'}
{'dde_nr': 287, 'proc_nr': 121, 'parm_nr': 5, 'parm_type': 65, 'parm_name': 'Minimum standard deviation'}
{'dde_nr': 288, 'proc_nr': 114, 'parm_nr': 31, 'parm_type': 64, 'parm_name': 'IO switch status'}
{'dde_nr': 295, 'proc_nr': 65, 'parm_nr': 21, 'parm_type': 32, 'parm_name': 'Sensor bridge settings'}
{'dde_nr': 296, 'proc_nr': 65, 'parm_nr': 22, 'parm_type': 65, 'parm_name': 'Sensor bridge current'}
{'dde_nr': 297, 'proc_nr': 65, 'parm_nr': 23, 'parm_type': 65, 'parm_name': 'Sensor resistance'}
{'dde_nr': 298, 'proc_nr': 65, 'parm_nr': 24, 'parm_type': 65, 'parm_name': 'Sensor bridge voltage'}
{'dde_nr': 299, 'proc_nr': 65, 'parm_nr': 25, 'parm_type': 96, 'parm_name': 'Sensor group name'}
{'dde_nr': 300, 'proc_nr': 116, 'parm_nr': 20, 'parm_type': 65, 'parm_name': 'Sensor calibration temperature'}
{'dde_nr': 301, 'proc_nr': 115, 'parm_nr': 31, 'parm_type': 0, 'parm_name': 'Valve safe state'}
{'dde_nr': 302, 'proc_nr': 104, 'parm_nr': 12, 'parm_type': 0, 'parm_name': 'Counter unit type index'}
{'dde_nr': 303, 'proc_nr': 104, 'parm_nr': 13, 'parm_type': 96, 'parm_name': 'Counter unit type'}
{'dde_nr': 304, 'proc_nr': 104, 'parm_nr': 14, 'parm_type': 0, 'parm_name': 'Counter unit index (ext)'}
{'dde_nr': 305, 'proc_nr': 125, 'parm_nr': 8, 'parm_type': 0, 'parm_name': 'Fieldbus1 selection'}
{'dde_nr': 306, 'proc_nr': 125, 'parm_nr': 11, 'parm_type': 0, 'parm_name': 'Fieldbus1 medium'}
{'dde_nr': 307, 'proc_nr': 124, 'parm_nr': 7, 'parm_type': 0, 'parm_name': 'Fieldbus2 mode'}
{'dde_nr': 308, 'proc_nr': 124, 'parm_nr': 8, 'parm_type': 0, 'parm_name': 'Fieldbus2 selection'}
{'dde_nr': 309, 'proc_nr': 124, 'parm_nr': 10, 'parm_type': 0, 'parm_name': 'Fieldbus2 address'}
{'dde_nr': 310, 'proc_nr': 124, 'parm_nr': 9, 'parm_type': 64, 'parm_name': 'Fieldbus2 baudrate'}
{'dde_nr': 311, 'proc_nr': 124, 'parm_nr': 11, 'parm_type': 0, 'parm_name': 'Fieldbus2 medium'}
{'dde_nr': 312, 'proc_nr': 124, 'parm_nr': 20, 'parm_type': 96, 'parm_name': 'Fieldbus2 diagnostics'}
{'dde_nr': 313, 'proc_nr': 124, 'parm_nr': 21, 'parm_type': 96, 'parm_name': 'Fieldbus2 name'}
{'dde_nr': 314, 'proc_nr': 120, 'parm_nr': 0, 'parm_type': 0, 'parm_name': 'PIO channel selection'}
{'dde_nr': 315, 'proc_nr': 120, 'parm_nr': 2, 'parm_type': 32, 'parm_name': 'PIO parameter'}
{'dde_nr': 316, 'proc_nr': 120, 'parm_nr': 6, 'parm_type': 65, 'parm_name': 'PIO input/output filter'}
{'dde_nr': 317, 'proc_nr': 120, 'parm_nr': 7, 'parm_type': 65, 'parm_name': 'PIO parameter capacity 0%'}
{'dde_nr': 318, 'proc_nr': 120, 'parm_nr': 3, 'parm_type': 65, 'parm_name': 'PIO parameter capacity 100%'}
{'dde_nr': 319, 'proc_nr': 120, 'parm_nr': 1, 'parm_type': 0, 'parm_name': 'PIO configuration selection'}
{'dde_nr': 320, 'proc_nr': 120, 'parm_nr': 4, 'parm_type': 65, 'parm_name': 'PIO analog zero adjust'}
{'dde_nr': 321, 'proc_nr': 120, 'parm_nr': 5, 'parm_type': 65, 'parm_name': 'PIO analog span adjust'}
{'dde_nr': 322, 'proc_nr': 120, 'parm_nr': 8, 'parm_type': 65, 'parm_name': 'PIO hardware capacity max'}
{'dde_nr': 323, 'proc_nr': 120, 'parm_nr': 9, 'parm_type': 0, 'parm_name': 'PIO capacity set selection'}
{'dde_nr': 324, 'proc_nr': 120, 'parm_nr': 10, 'parm_type': 65, 'parm_name': 'PIO hardware capacity 0%'}
{'dde_nr': 325, 'proc_nr': 120, 'parm_nr': 11, 'parm_type': 65, 'parm_name': 'PIO hardware capacity 100%'}
{'dde_nr': 326, 'proc_nr': 0, 'parm_nr': 6, 'parm_type': 32, 'parm_name': 'Hardware platform id'}
{'dde_nr': 327, 'proc_nr': 0, 'parm_nr': 7, 'parm_type': 0, 'parm_name': 'Hardware platform sub id'}
{'dde_nr': 328, 'proc_nr': 124, 'parm_nr': 31, 'parm_type': 64, 'parm_name': 'Temporary baudrate'}
{'dde_nr': 329, 'proc_nr': 115, 'parm_nr': 23, 'parm_type': 0, 'parm_name': 'Setpoint monitor mode'}
{'dde_nr': 330, 'proc_nr': 118, 'parm_nr': 12, 'parm_type': 64, 'parm_name': 'BHT12'}
{'dde_nr': 331, 'proc_nr': 65, 'parm_nr': 26, 'parm_type': 65, 'parm_name': 'Nominal sensor voltage'}
{'dde_nr': 332, 'proc_nr': 116, 'parm_nr': 16, 'parm_type': 65, 'parm_name': 'Sensor voltage compensation factor'}
{'dde_nr': 333, 'proc_nr': 119, 'parm_nr': 31, 'parm_type': 96, 'parm_name': 'PCB serial number'}
{'dde_nr': 334, 'proc_nr': 115, 'parm_nr': 24, 'parm_type': 0, 'parm_name': 'Minimum measure time'}
{'dde_nr': 335, 'proc_nr': 125, 'parm_nr': 12, 'parm_type': 0, 'parm_name': 'Fieldbus1 parity'}
{'dde_nr': 336, 'proc_nr': 124, 'parm_nr': 12, 'parm_type': 0, 'parm_name': 'Fieldbus2 parity'}
{'dde_nr': 337, 'proc_nr': 0, 'parm_nr': 8, 'parm_type': 0, 'parm_name': 'Firmware id'}
{'dde_nr': 338, 'proc_nr': 114, 'parm_nr': 13, 'parm_type': 65, 'parm_name': 'Valve 100%'}
{'dde_nr': 339, 'proc_nr': 114, 'parm_nr': 14, 'parm_type': 65, 'parm_name': 'Setpoint minimum'}
{'dde_nr': 340, 'proc_nr': 119, 'parm_nr': 30, 'parm_type': 0, 'parm_name': 'PCB serial number index'}
{'dde_nr': 341, 'proc_nr': 125, 'parm_nr': 13, 'parm_type': 96, 'parm_name': 'Fieldbus1 MAC address'}
{'dde_nr': 342, 'proc_nr': 126, 'parm_nr': 0, 'parm_type': 0, 'parm_name': 'Source fluidset index'}
{'dde_nr': 343, 'proc_nr': 126, 'parm_nr': 1, 'parm_type': 32, 'parm_name': 'Capacity range calculation method'}
{'dde_nr': 344, 'proc_nr': 126, 'parm_nr': 2, 'parm_type': 0, 'parm_name': 'Actual fluid property index'}
{'dde_nr': 345, 'proc_nr': 126, 'parm_nr': 3, 'parm_type': 32, 'parm_name': 'Actual fluid property calculation method'}
{'dde_nr': 346, 'proc_nr': 126, 'parm_nr': 4, 'parm_type': 0, 'parm_name': 'Mix fraction type'}
{'dde_nr': 347, 'proc_nr': 126, 'parm_nr': 5, 'parm_type': 65, 'parm_name': 'Mix volume temperature'}
{'dde_nr': 348, 'proc_nr': 126, 'parm_nr': 6, 'parm_type': 65, 'parm_name': 'Mix volume pressure'}
{'dde_nr': 349, 'proc_nr': 126, 'parm_nr': 7, 'parm_type': 0, 'parm_name': 'Mix component index'}
{'dde_nr': 350, 'proc_nr': 126, 'parm_nr': 8, 'parm_type': 65, 'parm_name': 'Mix component fraction'}
{'dde_nr': 351, 'proc_nr': 126, 'parm_nr': 9, 'parm_type': 96, 'parm_name': 'Mix component fluid name'}
{'dde_nr': 352, 'proc_nr': 126, 'parm_nr': 10, 'parm_type': 96, 'parm_name': 'Equivalent measure fluid name'}
{'dde_nr': 353, 'proc_nr': 126, 'parm_nr': 11, 'parm_type': 65, 'parm_name': 'Equivalent measure'}
{'dde_nr': 354, 'proc_nr': 126, 'parm_nr': 12, 'parm_type': 32, 'parm_name': 'Fluid conversion conditions selection'}
{'dde_nr': 355, 'proc_nr': 126, 'parm_nr': 13, 'parm_type': 65, 'parm_name': 'Sensor+restriction capacity minimum'}
{'dde_nr': 356, 'proc_nr': 126, 'parm_nr': 14, 'parm_type': 65, 'parm_name': 'Sensor+restriction capacity maximum'}
{'dde_nr': 357, 'proc_nr': 126, 'parm_nr': 15, 'parm_type': 65, 'parm_name': 'Valve capacity minimum'}
{'dde_nr': 358, 'proc_nr': 126, 'parm_nr': 16, 'parm_type': 65, 'parm_name': 'Valve capacity maximum'}
{'dde_nr': 359, 'proc_nr': 104, 'parm_nr': 15, 'parm_type': 65, 'parm_name': 'Maximum allowed dosing time'}
{'dde_nr': 360, 'proc_nr': 104, 'parm_nr': 16, 'parm_type': 65, 'parm_name': 'Most recent dosing time'}
{'dde_nr': 361, 'proc_nr': 114, 'parm_nr': 15, 'parm_type': 65, 'parm_name': 'Controller hysteresis'}
{'dde_nr': 362, 'proc_nr': 126, 'parm_nr': 17, 'parm_type': 65, 'parm_name': 'Pressure sensor input zero adjust'}
{'dde_nr': 363, 'proc_nr': 126, 'parm_nr': 18, 'parm_type': 65, 'parm_name': 'Pressure sensor input span adjust'}
{'dde_nr': 364, 'proc_nr': 127, 'parm_nr': 0, 'parm_type': 64, 'parm_name': 'Special parameter index'}
{'dde_nr': 365, 'proc_nr': 127, 'parm_nr': 1, 'parm_type': 64, 'parm_name': 'Special parameter i long'}
{'dde_nr': 366, 'proc_nr': 127, 'parm_nr': 2, 'parm_type': 65, 'parm_name': 'Special parameter i float'}
{'dde_nr': 367, 'proc_nr': 127, 'parm_nr': 3, 'parm_type': 96, 'parm_name': 'Special parameter i name'}
{'dde_nr': 368, 'proc_nr': 127, 'parm_nr': 4, 'parm_type': 64, 'parm_name': 'Special parameter l1 long'}
{'dde_nr': 369, 'proc_nr': 127, 'parm_nr': 5, 'parm_type': 64, 'parm_name': 'Special parameter l2 long'}
{'dde_nr': 370, 'proc_nr': 127, 'parm_nr': 6, 'parm_type': 64, 'parm_name': 'Special parameter l3 long'}
{'dde_nr': 371, 'proc_nr': 127, 'parm_nr': 7, 'parm_type': 64, 'parm_name': 'Special parameter l4 long'}
{'dde_nr': 372, 'proc_nr': 127, 'parm_nr': 8, 'parm_type': 64, 'parm_name': 'Special parameter l5 long'}
{'dde_nr': 373, 'proc_nr': 127, 'parm_nr': 9, 'parm_type': 65, 'parm_name': 'Special parameter f1 float'}
{'dde_nr': 374, 'proc_nr': 127, 'parm_nr': 10, 'parm_type': 65, 'parm_name': 'Special parameter f2 float'}
{'dde_nr': 375, 'proc_nr': 127, 'parm_nr': 11, 'parm_type': 65, 'parm_name': 'Special parameter f3 float'}
{'dde_nr': 376, 'proc_nr': 127, 'parm_nr': 12, 'parm_type': 65, 'parm_name': 'Special parameter f4 float'}
{'dde_nr': 377, 'proc_nr': 127, 'parm_nr': 13, 'parm_type': 65, 'parm_name': 'Special parameter f5 float'}
{'dde_nr': 378, 'proc_nr': 125, 'parm_nr': 7, 'parm_type': 0, 'parm_name': 'Fieldbus interface index'}
"""
