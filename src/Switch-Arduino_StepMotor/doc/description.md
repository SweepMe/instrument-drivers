# Switch Arduino StepMotor

This driver moves a stepper motor driven by an Arduino to the sweep value, given as angle in degrees or as motor
position in steps.

---

### Requirements:

- An Arduino with the firmware `Switch-Arduino_StepMotor.ino` of this driver uploaded, connected via **COM** port
  (USB).
- A motor driver at the pins set in the firmware: direction A on pin 2, direction B on pin 8, PWM A on pin 3, PWM B on
  pin 9.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At run start the driver reads the message that the Arduino sends after startup.
- In configure the speed and the steps per round are set.
- Each point moves the motor by the steps between the current position and the sweep value, and waits until the
  firmware reports the new position. The position is counted from the position at run start.

---

### Parameters:

- **SweepMode**: `Angle in deg` (a round is 360 deg) or `Motor position in steps` (a round is the steps per round).
- **Speed in RPMs**: speed in rounds per minute.
- **Steps per round**: steps of one round of the motor: `200`, `100` or `2048`.
- **Go to start afterwards**: not used by this driver.

---

### Measurement Output:

- One variable named after the sweep mode with the sweep value. Its unit is the sweep mode without its last
  character, as in earlier versions.

---

### Known limitations:

- The unit of the variable is not `deg` or `steps`, but the sweep mode text without its last character.
- The motor does not go back to the start position; **Go to start afterwards** has no effect.
- The position is counted by the driver only; it is not read from the motor.
