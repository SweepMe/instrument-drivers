# Robot Rotrics DexArm

This driver moves a Rotrics DexArm robot arm to x, y, z coordinates and controls its end effector: pen holder, laser
engraving module, pneumatic (pump) module, 3D printing module or rotary module.

---

### Requirements:

- A Rotrics DexArm connected via USB (**COM** port, 115200 baud).
- Firmware v2.3.5 or newer is recommended: older firmware returns only the setpoints of x, y and z instead of the real
  position.
- No further installation is needed. The driver ships the Rotrics Python library `pydexarm` to format the G-code; the
  communication is handled by the SweepMe! port manager.

---

### Usage:

- Coordinates: the home position is x = 0, y = 300, z = 0. y is the horizontal direction of the arm in the home
  position, x the horizontal direction perpendicular to y, and z the vertical direction.
- At run start the module type is set, and the arm goes home if 'GoHomeStart' is selected. The arm must be homed once
  after each power-on, otherwise the run stops with a message to use 'GoHomeStart' or the 'Go home' button.
- When the driver is configured, the length unit and the travel acceleration are set. In jump mode, the arm is lifted
  to the movement height.
- At each point the arm moves to the new x, y, z values (fast moves, G0). An axis without a value keeps its position.
  In jump mode the arm is first lifted to the movement height, moved laterally and then lowered to the new z value.
- Depending on the module type, the rotation angle, the pump state or the laser power is set after the move.
- At the end the laser is switched off (laser module), the arm is lifted in jump mode, goes home if 'GoHomeEnd' is
  selected, and the movement is stopped (M410, needs the latest firmware).

---

### Parameters:

- **Unit**: length unit of all coordinates, mm or inch.
- **Speed in unit/s**: feed rate of the moves.
- **Acceleration**: acceleration of travel moves (M204 T); printing and retract accelerations are fixed to 100 and 60.
- **Module type**: Pen, Laser, Pump, Printing or Rotation.
- **Reach position**: wait until each move is acknowledged and all movements are completed before the run continues.
- **GoHomeStart**, **GoHomeEnd**: go to the home position at the start or the end of the run.
- **Use jump mode**: lateral moves are done at the movement height, i.e. the arm is lifted, moved laterally and lowered.
- **Movement height**: z coordinate of the lateral moves in jump mode.

Axes of the Robot module:

- **x**, **y**, **z**: the target position in the selected unit.
- **Pump state** (module type Pump): 1 or True opens the soft gripper (M1000), 0 releases it to its natural state
  (M1002).
- **Laser state** (module type Laser): the laser power, an integer from 0 to 255; 0 switches the laser off.
- **Rotation angle in °** (module type Rotation): an angle from 0 to 360, truncated to an integer.

---

### Measurement Output:

- **x**, **y**, **z** in the selected unit: the position read from the arm (M114).

---

### Known limitations:

- **Caution**: with the laser module, use a cover box and laser safety goggles to protect your body and your eyes. If
  an error occurs, the laser may not be switched off after the run.
- A Laser state outside 0 to 255 stops the run.
- With firmware older than v2.3.5, the returned position is the setpoint, not the real position.
- The angle of the rotary module is not read during a run, as reading it takes time.

---

### Communication commands:

`go_home`, `set_module_type`, `get_module_type`, `set_length_unit`, `set_acceleration`, `move_to`, `get_position`,
`wait_for_movements`, `pause_movement`, `rotate_to`, `get_angle`, `set_laser_power`, `switch_laser_off`,
`open_soft_gripper`, `release_soft_gripper`. They need a connection, i.e. `connect()` must have run.
