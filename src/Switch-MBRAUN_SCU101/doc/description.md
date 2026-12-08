# Switch (MBRAUN SCU 101)

**Module**: Switch

## Description

Controls one of the two shutters of the MBRAUN Shutter Control Unit SCU 101 over Modbus RTU (serial, RS-232 or
RS-485). The sweep value opens or closes the shutter, and the driver returns the shutter state.

## Requirements

- In the SCU 101 menu:
  - E0: set the MB address.
  - E1-E2: check the baud rate (19200) and the parity (Even).
  - E4: set the MB type to RS 232 or RS 485, depending on your adapter.
- The driver communicates through the Python package `minimalmodbus`, which SweepMe! ships.

## Usage

- Select the COM port of the adapter as Port.
- SweepMode `State`: the sweep value sets the shutter. It can be a number (1 = open, any other number = close), a
  bool (True = open, False = close) or a text ("open" = open, any other text = close). Note that a text such as "1"
  closes the shutter: only a number 1 opens it.
- SweepMode `None`: the driver only reads the shutter state; the shutter is moved at start and end only.
- After a shutter command the driver waits until the shutter reports the target state (at most 10 s).

## Parameters

- **Modbus address** — the address set under E0 of the SCU 101 menu, 1 to 247.
- **Shutter number** — the shutter to control, 1 or 2.
- **State at start** — `As is`, `Open` or `Closed`: the state the shutter is moved to before the run starts.
- **State at end** — `As is`, `Open` or `Closed`: the state the shutter is moved to after the run.

## Outputs

- **State** — the state of the shutter as text: Unknown, Open, Closed, Moving, Not connected or Blocked.
- **Open** — True when the shutter is open.

## Limitations

- The run stops with an error when the controller reports the shutter as "Not connected" or "Blocked", or when the
  shutter does not reach the target state within 10 s.

## Commands

In Instrument Control the driver offers `get_shutter_state` (the state code: 0 unknown, 1 open, 2 closed, 3 moving,
4 not connected, 5 blocked), `set_shutter_state` (command 1 opens, 2 closes, without waiting for the movement),
and the raw Modbus access `read_register` (function code 4) and `write_register` (function code 6). The actions
`open_shutter` and `close_shutter` move the shutter selected in the GUI and wait for the movement.
