# Temperature (Lake Shore Model 33x)

**Module**: Temperature

## Description

Controls a Lake Shore Model 33x temperature controller over RS-232 or GPIB: sets the temperature setpoint (closed loop
or zones) or the manual heater output (open loop) of one output and measures the temperature of one sensor input and
the heater output. The driver uses the command set of the Models 335 and 336 (e.g. `OUTMODE`, `RANGE <output>,<range>`);
other models of the family may differ.

## Usage

- Select the communication interface (RS-232 or GPIB) at the temperature controller. The driver opens the serial port
  with 57600 baud, 7 data bits, odd parity, 1 stop bit and the terminator `\r\n`.
- **Channel** selects the heater output (control loop) 1 to 4, **Sensor** the sensor input A to D that is measured and
  used as control input.
- SweepMode **Temperature** sets the sweep value as setpoint, in the selected temperature unit. SweepMode
  **Output in %** sets the manual heater output in % (0 to 100) in open-loop mode. With **None** the driver only
  measures.
- The module's built-in reach polls the temperature of the selected sensor until the setpoint is reached.

## Requirements

- The sensor input used as control input must have Kelvin as its preferred unit: the driver converts the setpoint to K
  before it sends it.

## Parameters

- **TemperatureUnit** — K, °C or °F; the setpoint, the idle temperature, the rate and the returned temperature are in
  this unit. The instrument is always read and set in K.
- **HeaterRange** — Off, Low, Medium, High or On (= Low) is set at the start of the sweep. Outputs 3 and 4 take only
  Off or On (Low). **Zones** sets no heater range but switches the output to zone mode in the SweepMode Temperature
  (with heater range Low to switch the output on); the zones must be set up at the instrument.
- **Rate** — setpoint ramp rate in the selected unit per minute; empty switches the ramp off.
- **ZeroPowerAfterSweep** — switches the heater range of the output off at the end.
- **IdleTemperature** — setpoint in the selected unit that is set at the end; empty leaves the setpoint as it is.

## Returns

- **Temperature** — the temperature of the selected sensor input, in the selected unit.
- **Power** — the heater output in %.

## Limitations

- The power-up enable of the output mode is always switched off.
- PID parameters and zones are not set by the sequencer; use the instrument or the commands below.

## Commands

In Instrument Control the driver offers `get_identification`, `reset`, `clear`, `get_temperature`,
`get_temperature_kelvin`, `get_temperature_celsius`, `set_temperature`, `get_temperature_setpoint`,
`set_manual_output`, `get_manual_output`, `get_heater_output`, `set_heater_range`, `get_heater_range`,
`set_heater_output_mode`, `get_heater_output_mode`, `set_setpoint_ramp_parameter`, `get_setpoint_ramp_parameter`,
`set_heater_pid`, `get_heater_pid`, `set_autotune`, `get_tuning_control_status` and `get_zone`.
