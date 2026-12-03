# Keysight 815xxA optical attenuator

This driver sets the attenuation of a Keysight 815xxA optical attenuator module in a Lightwave mainframe. The
attenuation can be set once or swept.

## Requirements

- Connection via GPIB or TCPIP.

## Parameters

- **SweepMode**: `None` sets **Attenuation in dB** once at configure; `Attenuation in dB` sets the sweep value at every
  point.
- **Channel**: the channel of the attenuator module, `1` or `2`.
- **Slot**: the slot of the mainframe the attenuator module is in.
- **Attenuation in dB**: the attenuation if it is not swept.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Attenuation | dB | the last set attenuation |

## Lifecycle

- Initialize: resets the instrument.
- Configure: sets the attenuation if it is not swept.
- Apply: sets the attenuation given as sweep value.
