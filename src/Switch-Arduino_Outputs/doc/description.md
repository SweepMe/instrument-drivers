# Switch Arduino Outputs

This driver sets a digital pin of an Arduino Nano as digital output or as PWM output, using the Firmata protocol.

---

### Requirements:

- An Arduino Nano with the StandardFirmata firmware (an example of the Arduino IDE), connected via **COM** port (USB).
- SweepMe! 1.6.1 or newer (Python 3.14). The driver uses the package pyFirmata, which is included in the driver.

---

### Usage:

- Select `Output` as SweepMode and sweep the value of the pin.
- When the run starts, the board is opened and the pin is set up as digital output or, with **PWM**, as PWM output.
- Each point sets the sweep value, limited to 0 to 1.

---

### Parameters:

- **SweepMode**: `Output`.
- **Pin**: `Digital0` to `Digital13`.
- **PWM**: use the pin as PWM output. The sweep value is then the duty cycle from 0 to 1; without PWM, 0 is low
  and 1 is high.

---

### Measurement Output:

- One variable named after the pin with the value that was set.

---

### Known limitations:

- The board is opened as Arduino Nano; other boards are not selectable.
- Only pins that support PWM can be used as PWM output.
- pyFirmata 1.1.0 calls `inspect.getargspec`, which Python 3.11 removed. The driver gives pyFirmata a copy of the
  `inspect` module that has it; the `inspect` module of SweepMe! is not changed.
