# SMU BK Precision 178x

This driver sets the voltage or the current of a BK Precision 1785B, 1786B, 1787B or 1788 programmable DC power
supply and measures voltage and current.

---

### Requirements:

- A BK Precision 178x power supply connected via **COM**, 38400 baud.
- No further libraries are needed. The binary protocol is part of the driver and is sent through the SweepMe! port
  manager. It is ported from `lib1785b.py` of B&K Precision, which lies in the `libs` folder of the driver.

---

### Usage:

- At run start the instrument is switched to remote control.
- When the driver is configured, the source is set to 0 and the compliance is set: the current limit when sourcing
  voltage, the voltage limit when sourcing current. Afterwards the voltage is set to 0.
- The output is switched on when the driver's branch is entered and off when it is left. The voltage is set to 0 at
  the end.
- Each measurement point sets the sweep value, then reads voltage and current.

---

### Parameters:

- **SweepMode**: "Voltage in V" or "Current in A".
- **Compliance**: the current limit in A when sourcing voltage, the voltage limit in V when sourcing current.

---

### Measurement Output:

- **Voltage** in V and **Current** in A, as measured by the instrument.

---

### Known limitations:

- The maximum voltage can be set via the front panel menu of the instrument.
- Voltages are sent in mV and currents in mA, so finer values are cut off.
- When sourcing current, configuring the driver sets the voltage to 0 after the voltage limit, so the voltage limit
  from the Compliance field is overwritten.
- The instrument stays in remote control after the run.
