# mb-Technologies HVM

Driver for the mb-Technologies HVM high voltage relay matrices, used with the Switch module.

## Requirements

- Connection via GPIB, TCPIP or COM. For TCPIP/LAN, register a raw socket with port 10001.
- On GPIB, commands that only set a property return no message; on the other interfaces every command does. The
  driver handles both.

## Parameters

- **SweepMode**: only `Channels`. Each sweep value is a channel configuration, see below.
- **Discharge**: at the end of a branch, the discharge mode is switched on for **Discharge time in s** and then off
  again.
- **Discharge time in s**: the time to wait in discharge mode.
- **Use resistance box**: digital output pin 1 controls an add-on resistance box. While the branch is processed, the
  pin is high and a resistance of 300 kOhm is used. Afterwards the pin is low, which shorts the resistor (0 Ohm).

## Channel configurations

- Enter comma or colon separated channels, e.g. `A1: A2: B3: D4`. Inputs are letters (A-D), outputs numbers (1-12),
  as defined in the user manual on page 8.
- Alternatively, a relay can be given by a 5 digit number `biioo` (b = board, always 1, ii = input, oo = output),
  e.g. `10101, 10102: 10203: 10404`. The instrument accepts it for compatibility reasons.
- `0` keeps all channels open. This is not part of the communication protocol but a convenience of the driver.
- Open means the relay is open, no current flows. Closed means the relay is closed and current flows.

## Behaviour

- On connect, the identification is read; the number of inputs and outputs is taken from it.
- At the start, the matrix is reset and the cover is locked. An open cover stops the run; the cover is unlocked at
  the end.
- Each sweep value opens all channels first and then closes the given channels; the driver waits until the
  operation is complete.

## Measurement Output

| Variable | Unit |
|---|---|
| Channels | # |

The channel configuration that was set.

## Commands

The driver offers commands for all wrapped functions, e.g. `close_channel`, `open_channel`, `open_all_channels`,
`get_closed_channels`, `get_open_channels`, `is_channel_closed`, `run_self_test`, `get_cover_state`,
`get_relay_cycle_counts`, `get_all_errors` and `reset`, for a CustomFunction script or pysweepme. The example in
`examples` shows their use.
