# Switch Arduino StepperMotor

This driver moves a stepper motor connected to an Arduino to the sweep value. The Arduino runs the AccelStepper
library and supports a lower and an upper limit switch, homing at the lower switch and saving the position to its
EEPROM.

---

### Requirements:

- An Arduino with the firmware `Switch-Arduino_StepperMotor.ino` of this driver uploaded, connected via **COM** port
  (USB). The firmware needs the library AccelStepper (tested with version 1.6.4), installed with the library manager
  of the Arduino IDE.
- Motor pins 6 and 7 (Driver: step and direction), plus 8 and 9 for the 3 and 4 wire types. Lower limit switch at pin
  2, upper limit switch at pin 3; a switch counts as pressed while its pin reads high. The LED at pin 13 lights while
  a limit switch is pressed.
- The serial settings (57600 baud, line feed as terminator) are set by the driver. Communication is handled by the
  SweepMe! port manager.

---

### Usage:

- Opening the port resets the Arduino. The driver waits up to 15 s for the start message of the firmware, then sends
  the motor type, which the firmware accepts only as the first command after it started, and the limit switch
  configuration.
- Before the sweep, speed and acceleration are set and, if selected, the motor is homed at the lower limit switch.
- Each sweep value is converted to steps: `steps = int(Conversion factor * (value + Offset))`. If the motor still
  moves in the opposite direction, it is stopped before the new target is sent.
- With `Reach position`, the driver waits until the motor stands still, at most `Timeout in s`. A stopped run ends
  the wait.
- At the end of the run, the motor goes back to step 0 if `Go home at end` is selected, and is stopped.

---

### Parameters:

- **Motor type**: how the motor is connected, `Driver` (step and direction), `Full 2 wire`, `Full 3 wire`,
  `Full 4 wire`, `Half 3 wire`, `Half 4 wire`.
- **SweepMode**: `Position`.
- **Position unit**: `Steps`, `mm`, `inch` or `°`. Only the unit label of the output; the conversion to steps is set
  with `Conversion factor`.
- **Conversion factor**: steps per position unit.
- **Offset**: added to the sweep value before the conversion, in the position unit.
- **Timeout in s**: longest wait for the motor to stop, in `Reach position` and when going home at the end.
- **Speed**: maximum speed in steps/s.
- **Acceleration**: acceleration in steps/s².
- **Homing**: `Home at the lower switch` moves the motor to the lower limit switch, out of it again and sets that
  position to 0; it needs `Lower limit switch`. `Home at the current position` and `None` send no homing command.
- **Upper limit switch**, **Lower limit switch**: activate the limit switches. While an active switch is pressed, the
  motor stops and only moves away from it.
- **Reach position**: wait at each point until the motor stands still.
- **Go home at end**: move back to step 0 at the end of the run.

---

### Measurement Output:

- **Position**: the current position of the motor in steps, read from the Arduino, with the unit label of
  `Position unit`.

---

### Known limitations:

- The output `Position` is the position in steps, not converted back with `Conversion factor` and `Offset`, while its
  unit label is the selected `Position unit`.
- `Half 3 wire` sends the motor type 5 and `Half 4 wire` the type 6. In the AccelStepper library, 6 is the half step
  3 wire type, 8 the half step 4 wire type, and 5 is no type, so these two options probably do not drive the motor
  as their names say.
- `Home at the current position` sends nothing: the position is 0 only right after the Arduino started.
- If homing fails because the motor does not leave the lower limit switch within 1000 steps (`max_homing_steps` in
  the `.ino` file), the run stops. The firmware then sends a second line that the driver does not read, so the next
  command of the same connection reads that line as its answer.
- `set_relative_position`: when a limit switch blocks the move, the firmware answers with three extra lines that the
  driver does not read.
- `Go home at end` moves to step 0, not to the position of sweep value 0.
- The identification (`get_identification`) needs the firmware of this driver; older firmware answers
  `Unknown command: IDN?`.
