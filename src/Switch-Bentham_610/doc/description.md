# Switch (Bentham 610)

**Module**: Switch

## Description

Controls the Bentham Instruments PSU 610, the power supply of a Bentham lamp, over USB. The driver sets the output
current and reads the output current, voltage and power and the burn time of the lamp. Thanks to TU Dresden for the
initial version of this driver.

## Usage

- Select the PSU 610 by its serial number in the Port field; connected units are found automatically.
- If the SweepMode is `None`, the current chosen in "Output current in A" is set at the start of the run.
- If the SweepMode is `Output current in A`, the current starts at 0 A and each sweep value is set as output current
  (0 A to 10.4 A).
- The output is switched on at the start of the run.

## Requirements

The driver uses the `bendev` and `hidapi` packages, which come with the driver.

## Parameters

- **Output current in A** — the fixed output current used when the SweepMode is `None`: 4, 5.4, 6.3, 8.5 or 10.4 A.
- **Turn lamp off after run** — switches the output off at the end of the run; otherwise the lamp stays on.
- **Reset burn time** — not supported yet: the run stops with a message when it is checked.

## Returns

- **Current** in A, **Voltage** in V, **Power** in W — as read from the PSU 610.
- **Burn time** in h — the burn time of the lamp.

## Limitations

- Resetting the burn time at the start of a run is not supported (see "Reset burn time").

## Commands

In Instrument Control the driver offers `get_identification`, `set_current`, `set_output`, `get_voltage`,
`get_current`, `get_power`, `get_burn_time` and `reset_burn_time`.
