# Switch Arduino PWM

This driver sets the PWM output of an Arduino as a voltage between 0 and 5 V, translated to a PWM value between 0
and 255.

---

### Requirements:

- An Arduino with the firmware `Switch-Arduino_PWM.ino` of this driver uploaded, connected via **COM** port (USB).
- The output is pin 9; another pin can be chosen in the `.ino` file before uploading it.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At run start the driver reads the message that the Arduino sends after startup.
- The idle voltage is set when the branch of the Switch module is entered and when it is left.
- Each point sets the sweep value.

---

### Parameters:

- **SweepMode**: `PWM voltage in V`, 0 to 5 V. Values outside are limited to 0 or 5 V.
- **Idle voltage in V**: voltage set when the branch is entered and left.

---

### Measurement Output:

- **PWM voltage**: the sweep value in V, as given, also when it was limited.

---

### Known limitations:

- The PWM value is cut to an integer, so the voltage steps are about 20 mV.
- The returned value is the sweep value before it is limited to 0 to 5 V.
