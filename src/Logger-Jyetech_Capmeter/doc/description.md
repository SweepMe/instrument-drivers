# Logger Jyetech Capmeter

This driver reads the capacitance from a Jyetech capacitance meter that sends its readings over a serial port.

---

### Requirements:

- A Jyetech capacitance meter connected via **COM** (38400 baud), e.g. through a USB to serial adapter.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- The meter sends one line per reading without being asked. Each measurement point skips the lines that are
  waiting and reads the latest one.

---

### Parameters:

- None besides the port.

---

### Measurement Output:

- **Capacitance** in F, converted from the pF, nF or µF reading of the meter.
- **Reading**: the number of the reading, counted by the meter (not saved).
- **Time stamp** in s, as sent by the meter (not saved).

---

### Known limitations:

- If the meter sends nothing, the point waits for the port timeout of 5 s and the run stops with an error.
- Readings with a prefix other than p, n or u, e.g. mF, stop the run with an error.
