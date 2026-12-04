# PREVAC TMC13 Shutter

Switch driver to use the PREVAC TMC13 thickness monitor controller as shutter control unit. It opens and closes the
shutter of a channel and returns its state.

## Requirements

- Connection via the COM port of the controller, 57600 baud, PREVAC communication protocol V2.x.
- Enable remote control in the settings of the TMC13. The driver registers as host "SweepMe" and takes over the
  master role; it can share the controller with the Logger driver PREVAC_TMC13.

## Parameters

- **Channel**: the channel 1 to 6, according to your hardware.
- **SweepMode**: `State` sets the sweep value as shutter state (`Open`, `Closed`, 1 or 0); `None` only reads it.
- **Shutter number**: not used yet, the shutter is addressed with the channel.
- **State at start**, **State at end**: `Open` or `Closed` at the start and end of the run, or `As is`.

## Measurement output

| Variable | Unit |
|---|---|
| State | `Open` or `Closed` |
| Open | True or False |

## Limitations

- The shutter command (order number 0x0207) addresses the shutter with the channel index; whether this is the output
  channel of the TMC13 is not verified. A separate shutter channel may be needed.
