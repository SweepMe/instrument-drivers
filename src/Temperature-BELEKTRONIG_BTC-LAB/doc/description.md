# Temperature (BelektroniG BTC-LAB)

**Module**: Temperature

## Description

Controls the BelektroniG BTC-LAB temperature controller (heating and cooling) over its serial interface with
the binary BTC protocol. The driver sets the setpoint temperature, the output in % or the output voltage, and reads
the temperature of the primary sensor and the output.

## Requirements

- The controller is connected as a COM port. The driver uses 9600 baud, CR as terminator and a
  1 ms delay between two commands, which the controller needs to answer reliably.
- At the start of a run the driver checks that the device configuration names a BTC; otherwise the run stops with a
  message to check the COM port.

## Usage

- **SweepMode**
  - `Temperature`: the sweep value is the setpoint temperature; the controller heats and cools.
  - `Temperature, heat-only`: as above, but the controller only heats.
  - `Output in %`: the sweep value is the output in % (-100 to 100). The controller is set to read-only mode, in
    which the output is set directly.
  - `Voltage in V`: the sweep value is the output voltage in V, also in read-only mode.
  - `None`: the control mode of the controller is not changed (used by the "Get T" button).
- **TemperatureUnit**: `°C`, `K` or `°F`; the setpoint and the returned temperature use this unit.
- **ZeroPowerAfterSweep**: at the end of the run the controller is set to read-only mode and the output to 0. With a
  Temperature module that has no IdleTemperature field, the setpoint is first set back to 20 °C.
- **IdleTemperature**: if given, this setpoint (in the selected unit) is set at the end of the run. Empty keeps the
  last setpoint.

The setpoint is written to the volatile memory of the controller (`s2`) and is lost at the next restart. The
permanent setpoint of the non-volatile memory is read with `get_setpoint_temperature_permanent`.

## PID parameters

The PID parameters are not set by the driver. Read or change them with the communication commands, e.g. in
Instrument Control or in a pysweepme script (`pysweepme.get_driver("Temperature-BELEKTRONIG_BTC-LAB", <folder>,
"COM3")`, see `examples/example_temperature_control.py`):

- `set_P_heating(6.0)` / `set_P_cooling(9.0)`: proportional gain in V/°C
- `set_I_heating(0.1)` / `set_I_cooling(0.15)`: integral gain in V/(s°C)
- `set_D_heating(0.0)` / `set_D_cooling(0.0)`: derivative gain in Vs/°C

The numbers are examples, not recommended values.

## Returns

- **Temperature**: the temperature of the primary sensor in the selected temperature unit.
- **Output**: the output of the controller in % (-100 to 100).

## Limitations

- An output or voltage beyond the output limits of the controller is not refused but limited to them, with a note in
  the debug log. The output is also limited to -100 to 100 % and the voltage to the rated voltage.
- The commands that need the primary sensor, the output limits or the rated voltage read them on first use when they
  are called outside a measurement.

## Commands

In Instrument Control the driver offers `get_identification`, `get_serial_number`, `get_firmware_version`,
`get_device_features`, `get_mode`, `set_mode`, `get_output_limits`, `set_output_limits`, `get_voltage_limits`,
`set_voltage_limits`, `get_primary_sensor`, `set_primary_sensor`, `get_temperature`,
`get_setpoint_temperature_permanent`, `get_setpoint_temperature_actual`, `set_temperature`, `get_output`,
`set_output`, `get_voltage`, `set_voltage`, `get_rated_voltage` and the PID commands `get_/set_P_heating`,
`get_/set_P_cooling`, `get_/set_I_heating`, `get_/set_I_cooling`, `get_/set_D_heating` and `get_/set_D_cooling`.

For scripts, the unit variants `get_temperature_C/_K/_F`, `get_setpoint_temperature(_C/_K/_F)`,
`get_setpoint_temperature_actual_C/_K/_F`, `set_temperature_C/_K/_F`, `set_setpoint_temperature(_C/_K/_F)` and
`get_device_configuration` (the same as `get_identification`) are kept.
