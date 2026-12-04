# Logger (CreaPhys RCU001)

**Module**: Logger

## Description

Records film thickness, deposition rate and crystal (oscillator) life of a CreaPhys RCU001 rate control unit over a
serial (COM) connection. To control the temperature of the RCU001, use the driver "Temperature-CreaPhys_RCU001".

## Usage

- Select the COM port of the RCU001. The port runs at 9600 baud, 8 data bits, 1 stop bit.
- Each measurement point reads the thickness, the rate and the crystal life.

## Requirements

- A serial connection to the RCU001. The driver addresses the instrument as 0x41 ('A').

## Parameters

- **Reset thickness** — resets the film thickness to zero when the run is configured. Off by default to avoid an
  accidental reset while recording.

## Outputs

- **Thickness** in nm — the film thickness (the RCU001 answers in Å; the driver divides by 10).
- **Rate** in A/s — the current rate in Å/s, unfiltered by the RCU001.
- **XTAL life** in % — the oscillator (crystal) life.

## Limitations

- The temperature setpoint accepts 0.0 to 999.9 and the power setpoint 0.0 to 100.0; values outside are refused,
  not clipped.
- An error answer of the RCU001 (checksum error, unknown command, unknown or read-only memory address, value out of
  bounds) raises an error naming the code. A wrong checksum of an answer is only written to the debug log.
- The control mode values sent by `set_idle` (0), `set_temperature_control` (1) and `set_power_control` (2) follow
  this driver's earlier versions; the Temperature driver for the RCU001 sends other values.

## Commands

In Instrument Control the driver offers `is_temperature_sensor_ok`, `is_rate_sensor_ok`, `get_temperature`,
`set_temperature`, `get_output`, `set_output`, `get_thickness`, `get_rate`, `get_crystal_life`, `reset_time`,
`reset_thickness`, `set_idle`, `set_temperature_control`, `set_power_control` and `set_output_control`. The actions
`reset_thickness` and `reset_time` can also be called from control widgets and the Condition module.
