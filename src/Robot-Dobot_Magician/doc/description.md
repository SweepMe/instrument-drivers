# Robot Dobot Magician

This driver moves a Dobot Magician tabletop robot arm to the positions x, y, z and the rotation r given in the Robot
module, and returns the position the robot reports at every measurement point.

---

### Requirements:

- Install the Silicon Labs USB to UART bridge driver (CP210x) before connecting the robot:
  https://www.silabs.com/products/development-tools/software/usb-to-uart-bridge-vcp-drivers
- The robot is connected via its COM port at 115200 baud.
- No additional Python packages have to be installed. The library dobot-python ships with the driver as `lib` in its
  `libs` folder; it uses pyserial, which comes with SweepMe!.

---

### Usage:

- Enter the target values into the axis fields x, y, z and r of the Robot module. For more complex procedures, use the
  parameter syntax {...} to hand over values from other modules.
- The Robot module works best together with add-on modules such as ReadValues or TableValues, in which you create a
  list of x, y, z, r values that you hand over to the Robot module with the parameter syntax {...}.
- An axis without a value (empty or nan) keeps its last position.
- If the object attached to the robot is heavy, set the payload mass and, if needed, the eccentric distance of the
  object in Dobot Studio.

Coordinates:

- Home position: x = 320.0 mm, y = 0.0 mm, z = 0.0 mm, r = 0°.
- x: horizontal direction of the robot arm in the home position.
- y: horizontal direction perpendicular to x.
- z: vertical direction perpendicular to x and y.
- r: rotation angle in ° (-90 to +90).

---

### Parameters:

- **Unit**: The unit of the coordinates x, y and z; only mm.
- **Reach position**: If checked, the driver waits after each move until the robot has executed it, at most 30 s.
- **Global acceleration factor**: Affects the acceleration of all moves, 1 to 100.
- **Global speed factor**: Affects the speed of all moves, 1 to 100.
- **Use jump mode**: If checked, each move goes up to the movement height, across at that height and then down to the
  target. At the start, the robot moves up to the movement height, and at the end of the sequence it moves up again.
- **Movement height**: The z coordinate in mm used for the jump mode.
- **Go home at start** (GoHomeStart): Moves the robot to the fixed home position at the beginning of a run.
- **Go home at end** (GoHomeEnd): Moves the robot to the fixed home position at the end of a run.

At the start of a run, the driver clears the alarms of the robot, sets the home position and clears the command queue.

---

### Measurement Output:

| Variable | Unit | Meaning |
|---|---|---|
| x | mm | position along x reported by the robot |
| y | mm | position along y reported by the robot |
| z | mm | position along z reported by the robot |
| r | ° | rotation reported by the robot |

---

### Known limitations:

- The home position is fixed to x = 320 mm, y = 0 mm, z = 0 mm, r = 0° and is independent of a home position set in
  Dobot Studio. Check whether Go home at start or at end works for your setup.
- Homing does not work as expected yet, which is why Go home at start and Go home at end are unchecked by default.
  Alternatively, use Dobot Studio to home the robot before a run.
