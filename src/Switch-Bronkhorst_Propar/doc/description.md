# Bronkhorst Propar

**Module**: Switch

## Description

SweepMe! driver for Bronkhorst flow and pressure instruments that speak the **propar** protocol: EL-FLOW, ES-FLOW,
(mini) CORI-FLOW, IQ+FLOW, EL-PRESS and Flexi-Flow mass flow controllers. The sweep value is the flow setpoint.

## Requirements

- The instrument connected via RS-232 or FLOW-BUS (RS-485) to a COM port of the PC.
- Communication is handled by the bundled `bronkhorst-propar` package, which opens the COM port itself, so the
  SweepMe! port manager is **not** used. Select the COM port via "Find ports".

## Usage

1. Add the Switch module, select this driver and the COM port.
2. Choose the **Address**: `RS232` for a direct serial connection, or the matching `FLOW-BUS address` of the unit.
3. Choose the **SweepMode**:
   - **Flow in %**: the sweep value is the setpoint in percent of the full scale (0 to 100).
   - **Flow in custom unit**: enter a **Custom unit (c.u.)** and the **Flow in c.u. at 100%**; the sweep value is
     then interpreted in that unit and converted to percent.

## Parameters

- **SweepMode**: `Flow in %` or `Flow in custom unit`.
- **Address**: `RS232` or `FLOW-BUS address 1` to `120`.
- **Baudrate**: `38400` (default) or `115200`, only for RS-232. FLOW-BUS addresses use 38400.
- **Custom unit (c.u.)**: name of the custom unit, only with `Flow in custom unit`. It must not be empty in this mode.
- **Flow in c.u. at 100%**: flow in the custom unit at 100 %, a number other than zero.
- **Gas type**:
  - **Do not set**: leave the gas/fluid selection of the instrument unchanged.
  - **Read only**: leave it unchanged, but add a `Gas type` column with the name of the active fluid.
  - **N2 / Air / O2 / H2 / Ar / He / CH4 / CO2**: select that gas (writes fluidset index 0 to 7) when the module is
    configured.
- **Measure capacity**, **Measure valve output**, **Measure inlet pressure**, **Measure outlet pressure**: add the
  corresponding column.

## Measurement Output

Always returned, in this order:

- **Flow** (%; with a custom unit first in c.u., then in %): the measured flow.
- **Flow setpoint** (%; with a custom unit first in c.u., then in %): the applied sweep value.
- **Temperature** (°C) and **Density** (g/l) as reported by the instrument.

Optional columns:

- **Capacity** (ln/min): the value at 100 % in the capacity unit of the instrument; -1 if it cannot be read as a
  number.
- **Valve output** (%): the valve drive signal; -1 if it cannot be read as a number.
- **Gas type**: the name of the active fluid (with Gas type `Read only`).
- **Inlet pressure** / **Outlet pressure** (bar): require an instrument with the corresponding pressure sensor
  (e.g. Flexi-Flow).

## Communication commands

- `get_identification()`: the identification string including the serial number.
- `get_parameter(parameter)`, `set_parameter(parameter, parameter_data)`: read or write any parameter of the propar
  database by its dde_nr index or its name (case-sensitive), e.g. `get_parameter("Capacity unit")`.
- `set_flow_rate(flow_rate)`, `get_flow_rate_setpoint()`, `get_measured_flow_rate()`: flow setpoint and measured
  flow in %.
- `get_temperature()`, `get_density()`, `set_density(density)`, `get_capacity()`, `get_capacity_unit()`,
  `get_valve_output()`, `get_inlet_pressure()`, `get_outlet_pressure()`.
- `set_fluid_index(gas_name)`, `get_fluid_name()`: select the gas by name and read the active fluid name.

## Known limitations

- Not all device types have been tested; returned variables may need to be adapted for specific controller models.
- The unit of the Capacity column is always shown as ln/min; the capacity unit of the instrument is not read before
  the run. Use `get_capacity_unit()` to check it.
- The unit of the density depends on the instrument and is not checked by the driver.

## Acknowledgement

Based on the [bronkhorst-propar](https://pypi.org/project/bronkhorst-propar/) package, released under the MIT
license by Bronkhorst.
