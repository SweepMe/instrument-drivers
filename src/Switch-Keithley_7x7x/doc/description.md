# Switch (Keithley 7x7x through a 4200-SCS)

**Module**: Switch

## Description

Controls a Keithley 7174A, 7071 or 7072 switch matrix through a Keithley 4200-SCS Parameter Analyzer. The commands are
sent to the 4200-SCS through its Keithley External Control Interface (KXCI) and the `matrixulib` user library. Thanks
to GRIP Molecular Technologies for the initial version of this driver.

## Usage

The driver is a starting point: in a run it passes the sweep value on as **Channels** but does not switch the matrix
yet. Use the communication commands in Instrument Control or in a script:

1. `set_userlib_mode` — switch the KXCI to the user library mode, before any other command.
2. `open_all` — open all connections of the matrix.
3. `connect_pin(dut_pin, instrument_id)` — connect a pin of the device under test to an instrument; raises an error
   if the matrix does not answer 0.
4. `set_normal_mode` — switch the KXCI back to its standard mode at the end.

## Parameters

- **Switch settling time in ms** — kept for later use; the driver does not wait yet.

## Returns

- **Channels** — the sweep value, as text.
