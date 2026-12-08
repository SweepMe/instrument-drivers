# Robot (CNC Grbl)

**Module**: Robot

## Description

Controls x, y, z and the feed rate of a CNC machine that uses the open-source G-code parser and motion controller
Grbl, which runs on boards like Arduino or Raspberry Pi Pico. The driver was tested with a FoxAlien Master Pro CNC
machine. We thank TU Dresden and Shayan Miri A. S. for contributing the initial version of this driver.

## Usage

- Select the COM port of the machine (115200 baud).
- Enter the positions in the axes fields x, y, z and feed rate, or hand over values from other modules with the
  parameter syntax `{...}`. An axis without a value keeps its last position; the feed rate starts at 2000 mm/min.
- At the start of the run the driver clears the alarm lock and homes the machine; the home position is x = y = z =
  0 mm.

## Parameters

- **Reach position**: wait at each point until the machine is no longer moving.
- **Jump mode**: lift to the **Movement height** before each move, move above the new (x, y) position and go down to
  the new z. The driver always waits for the end of each of these moves.
- **x offset**, **y offset**, **z offset**: added to the sweep values.
- **GoHomeEnd**: move to the home position at the end of the run, in jump mode via the movement height.

## Returns

- **x**, **y**, **z**: the machine position (MPos) in mm.

## Warning

Make sure that all coordinates can be reached by the machine. Limit switches may only stop the movement, and the
next coordinates can then crash the machine.

## Commands

In Instrument Control the driver offers `get_robot_parameters`, `clear_alarms`, `load_data_eeprom`, `reset_robot`,
`move_xyz`, `homing`, `wait_reach_position`, `get_position` and `get_state`.
