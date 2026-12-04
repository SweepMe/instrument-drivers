# Ocean Controls KTx-290

Driver for the Ocean Controls KTx-290 stepper motor controller, used with the Switch module. Up to 16 motors can be
driven by connecting several KTx-290 units in series; each module controls one axis.

## Requirements

- The controller communicates through a virtual COM port of an FTDI USB to serial converter, 57600 baud (default),
  `CR LF` as termination. Most computers have a suitable FTDI driver; otherwise it can be downloaded from
  http://www.ftdichip.com/Drivers/VCP.htm.

## Parameters

- **SweepMode**: only `Position`, in the selected position unit.
- **Motor axis**: axis 1 to 16.
- **Position unit**: `Steps`, `mm`, `inch` or `°`. It is the unit of the output variable.
- **Conversion factor**: motor steps per position unit, e.g. 180 steps per mm.
- **Offset**: added to each position, in the position unit.
- **Use start position as zero**: quasi-relative mode. The position is read once at the beginning and used as zero
  for all further positions.
- **End position**: optional position to move to after the measurement, in the position unit.
- **Initial frequency in Hz**, **Frequency ramp in Hz/steps**, **Final frequency in Hz**: the driving pulse rate
  ramps from the initial to the final frequency with the given ramp for each move.

## Behaviour

- At the start, the controller is reset once, even if several axes are used.
- Each move waits until the controller reports that it is finished, at most 60 s.
- At the end, all axes are stopped and the positions are saved to the non-volatile memory, once for all axes, so
  that each move stays tracked after the reset of the next run.

## Measurement Output

| Variable | Unit |
|---|---|
| Position | position unit |

The position that was set.

## Commands

The driver offers the commands `absolute_move`, `relative_move`, `get_position`, `get_positions`, `set_position`,
`set_positions`, `set_initial_frequency`, `set_frequency_ramp`, `set_final_frequency`, `get_frequencies`,
`get_status`, `reset`, `save` and `stop`, e.g. for a CustomFunction script or pysweepme. The example in `examples`
shows their use.

## Known issues

- The keys of the dictionary returned by `get_status` might not match the axis numbers.
