# Switch (AR Amplifier)

**Module**: Switch

## Description

Sets and reads back the gain of RF amplifiers by Amplifier Research (now AMETEK), such as 15S1G3, 30W1000B and other
models with the same communication protocol, over GPIB.

## Usage

- Set the Remote-Local switch of the amplifier to Remote. The status display then shows `POWER: STDBY REMOTE`.
- At the start of the run the amplifier is reset. When the run enters the branch of the driver, the power is
  switched on; when it leaves the branch, the amplifier goes back to standby.

## Parameters

- **SweepMode**:
  - `Amplification (12 Bit)`: the sweep value is the gain from 0 to 4095.
  - `Amplification in Percent`: the sweep value is the gain from 0 to 100 %.

## Returns

- **Gain**: the gain read back from the amplifier, from 0 to 4095 or in %.

## Limitations

- Only GPIB is supported.

## Commands

In Instrument Control the driver offers `reset`, `set_power`, `set_gain` and `get_gain`.
