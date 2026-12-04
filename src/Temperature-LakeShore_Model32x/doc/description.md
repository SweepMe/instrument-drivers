# Temperature (Lake Shore Model 32x)

**Module**: Temperature

## Description

Controls a Lake Shore Model 32x temperature controller over its serial interface: sets the temperature setpoint, an
optional setpoint ramp and the heater range, and reads the temperature of the control sensor and the heater output.

## Requirements

Set the port options in Tools / Port manager according to the settings of the instrument:

- baudrate: 1200 (default of the driver) or 300
- terminator: `\r\n`
- parity: odd (O), 7 data bits, 1 stop bit

The driver waits 0.5 s between two commands, which avoids problems when reading the temperature.

## Usage

- Choose the SweepMode `Temperature` to use the sweep value as temperature setpoint, or `None` to only measure.
- The Temperature module's "Reach temperature" check polls the temperature of the control sensor until the setpoint is
  reached.

## Parameters

- **TemperatureUnit** — `K` or `°C`; sets the unit of the readings and the setpoint on the instrument.
- **HeaterRange** — `Off`, `Low` or `High`; set at every new sweep value.
- **Rate** — rate of the setpoint ramp in units per minute (SweepMode `Temperature` only). Empty sets the setpoint
  directly without a ramp.
- **ZeroPowerAfterSweep** — switch the heater off when the branch or the run ends.
- **IdleTemperature** — setpoint to set when the branch or the run ends; empty leaves the setpoint unchanged.

## Outputs

- **Temperature** — temperature of the control sensor, in the selected unit.
- **Power** — heater output in %.

## Limitations

The heater output mode and the remote setting of the PID parameters are not implemented.

## Commands

In Instrument Control the driver offers `get_identification`, `reset`, `clear`, `set_temperature_unit`,
`get_temperature`, `set_temperature`, `get_temperature_setpoint`, `set_manual_output`, `get_manual_output`,
`get_heater_output`, `set_heater_range`, `get_heater_range`, `set_ramp_rate`, `get_ramp_rate`, `set_ramp`,
`is_ramping`, `set_setpoint_ramp_parameter` and `get_setpoint_ramp_parameter`. Temperatures are in the unit set with
`set_temperature_unit`.
