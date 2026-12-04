# Nanotec SMCI

Driver for Nanotec SMCI stepper motor controllers, used with the Switch module.

## Requirements

- Connection via a COM port, 115200 baud (default), `CR` as termination.
- The driver does not support all motor parameters. Use the Nanotec software NanoPro 1.70 to adjust other
  parameters and write them to the memory of the motor controller.

## Caution

- Before you use this driver, make sure that the motor controller is correctly configured. For example, the
  reference move only works if all end position switches are set in the right manner.
- The reference move uses the moving direction stored in the controller. If this direction is changed to the wrong
  direction, accidental moves can happen, as no reference switch is found in the other direction or the reference
  position is incorrect.

## Parameters

- **SweepMode**: only `Absolute position in steps`.
- **Channel**: the motor address, 1 to 255.
- **Minimum frequency in Hz**, **Maximum frequency in Hz**: step frequencies of the moves.
- **Go home after run**: moves to position 0 at the end of the run and stops the motor with deceleration.

## Behaviour

- On connect, the configuration is read. A position error is cleared by setting the position counter to 0.
- At the start of the run, the motor does an external reference move: it runs with the maximum frequency until it
  reaches the end switch. Afterwards absolute positioning is used.
- Each sweep value starts a move; the driver waits until the controller reports that it is ready. A position error
  stops the run.

## Measurement Output

| Variable | Unit |
|---|---|
| Position | steps |

The position of the internal position counter, read after each move.

## Commands

The driver offers commands for all wrapped controller functions, e.g. `set_move_position`, `start_motor`,
`stop_motor`, `get_position`, `set_position`, `set_position_mode`, `set_direction`, the frequencies, the ramp mode,
`get_status` and `get_last_error`, for a CustomFunction script or pysweepme. The setters no longer return the
echoed value.
