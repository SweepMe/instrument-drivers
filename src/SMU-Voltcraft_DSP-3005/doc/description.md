# SMU Voltcraft DSP 3005

This driver sets the voltage or the current of a Voltcraft DSP 3005 power supply and measures voltage and current.

---

### Requirements:

- A Voltcraft DSP 3005 connected via **COM** (USB virtual COM port, 115200 baud).
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At run start the instrument is reset (`*RST`).
- When the driver is configured, the compliance is set: the current limit when sourcing voltage, the voltage limit
  when sourcing current.
- The output is switched on when the driver's branch is entered and off when it is left.
- Each measurement point sets the sweep value, then requests voltage and current (`MEAS:ALL?`) and reads them.

---

### Parameters:

- **SweepMode**: "Voltage in V" or "Current in A". Sequences saved with "Voltage [V]" or "Current [A]" still work
  and send `VSET` or `ISET` as earlier versions did.
- **Compliance**: the current limit in A when sourcing voltage, the voltage limit in V when sourcing current.
- **RouteOut**: only "Front".

---

### Measurement Output:

- **Voltage** in V and **Current** in A, as measured by the instrument.

---

### Known limitations:

- Set values and the compliance are sent with two decimals; finer values are rounded.
- The sweep modes "Voltage [V]" and "Current [A]" send `VSET` and `ISET`, kept for sequences saved with earlier
  versions; prefer "Voltage in V" and "Current in A".
