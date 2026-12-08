# Switch Arduino Servo

This driver moves a servo motor connected to an Arduino to the sweep value, an angle in degrees.

---

### Requirements:

- An Arduino with the firmware `Switch-Arduino_Servo.ino` of this driver uploaded, connected via **COM** port (USB).
- The servo signal line is connected to pin 9.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Select `Motor position` as SweepMode and sweep the angle in degrees.
- Each point sends the angle as an integer. The driver then waits for the estimated move time, which grows with the
  angle from the last position and saturates at about 0.7 s.

---

### Parameters:

- **SweepMode**: `Motor position`, the angle in degrees, usually 0 to 180.

---

### Measurement Output:

- **Position**: the angle that was set, in deg.

---

### Known limitations:

- The position is not read back; the move time is an estimate.
- The first move time is estimated from 90 degrees, the position the firmware is assumed to start at.
