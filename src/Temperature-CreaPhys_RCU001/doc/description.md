# Temperature (CreaPhys RCU001)

**Module**: Temperature

## Description

Controls the source temperature or the output power of a CreaPhys RCU001 rate control unit over a serial (COM)
connection and records temperature and output power. To record film thickness, rate and crystal life of the RCU001,
use the driver "Logger-CreaPhys_RCU001".

## Usage

- Select the COM port of the RCU001. The port runs at 9600 baud, 8 data bits, 1 stop bit.
- Choose the SweepMode:
  - **Temperature** — the RCU001 is set to temperature control and each sweep value is the temperature setpoint in
    the selected temperature unit.
  - **Output in %** — the RCU001 is set to power control and each sweep value is the output power setpoint in %.
  - **None** — the RCU001 is set to idle; the driver only records temperature and output power.
- The Temperature module's reach check polls the temperature in the selected unit.

## Requirements

- A serial connection to the RCU001. The driver addresses the instrument as 0x41 ('A').

## Parameters

- **SweepMode** — `Temperature`, `Output in %` or `None`, see Usage.
- **TemperatureUnit** — `°C`, `K` or `°F`. The RCU001 works in °C; the driver converts setpoints and readings.
- **ZeroPowerAfterSweep** — sets the RCU001 to idle at the end of the run (on by default).

## Outputs

- **Temperature** in the selected unit — the current temperature (the RCU001 reads 999.9 °C when the sensor fails).
- **Output** in % — the current output power.

## Limitations

- The temperature setpoint accepts 0.0 to 999.9 °C and the output power setpoint 0.0 to 100.0 %; values outside
  are refused, not clipped. Setpoints are rounded to 0.1.
- An error answer of the RCU001 (checksum error, unknown command, unknown or read-only memory address, value out of
  bounds) raises an error naming the code. A wrong checksum of an answer is only written to the debug log.
- The control mode values were found by trial and error and differ from the manual: `set_idle` sends 1,
  `set_temperature_control` sends 0 and `set_power_control` sends 2. The Logger driver for the RCU001 sends other
  values.
- The protocol of the RCU001 has no identification command (only a request of the communications version, which
  the driver does not use), so the driver has no `get_identification`.

## Commands

In Instrument Control the driver offers `is_temperature_sensor_ok`, `is_rate_sensor_ok`, `get_temperature`,
`set_temperature`, `get_output`, `set_output`, `get_thickness`, `get_rate`, `get_crystal_life`, `reset_time`,
`reset_thickness`, `set_idle`, `set_temperature_control`, `set_power_control` and `set_output_control`. The actions
`reset_thickness` and `reset_time` can also be called from control widgets and the Condition module.
