# Logger Leybold Combivac CM31

This driver reads the pressures of the three gauges PM1, TM1 and TM2 of a Leybold Combivac CM31 vacuum gauge
controller.

---

### Requirements:

- A Leybold Combivac CM31 connected via **COM** (RS-232, 2400 baud).
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Each measurement point asks the controller for the pressure of PM1, TM1 and TM2 (`MES R <gauge>`).

---

### Parameters:

- None besides the port.

---

### Measurement Output:

- **Pressure PM1**, **Pressure TM1** and **Pressure TM2** in mbar.
- A pressure is NaN if no sensor is connected (`NO_SEN`), the sensor is off, or the controller does not acknowledge
  the request.

---

### Known limitations:

- The pressure unit is taken as mbar; set the controller to mbar.
