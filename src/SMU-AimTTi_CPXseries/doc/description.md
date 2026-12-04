# SMU AimTTi CPX series

This driver sets the voltage or the current of one channel of an AimTTi CPX series power supply, e.g. the CPX400DP,
and measures voltage and current.

---

### Requirements:

- An AimTTi CPX series power supply connected via **COM** (USB virtual COM port or RS-232, 9600 baud).
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At run start the identification is read.
- When the driver is configured, the source of the selected channel is set to 0 and the compliance is set: the current
  limit when sourcing voltage, the voltage limit when sourcing current.
- The output of the channel is switched on when the driver's branch is entered and off when it is left.
- Each measurement point sets the sweep value, then measures current and voltage of the channel.

---

### Parameters:

- **SweepMode**: "Voltage in V" or "Current in A".
- **Channel**: 1 or 2.
- **Compliance**: the current limit in A when sourcing voltage, the voltage limit in V when sourcing current.
- **RouteOut**: only "Front".

---

### Measurement Output:

- **Voltage** in V and **Current** in A, as measured by the instrument at the output of the channel.

---

### Known limitations:

- Set values and the compliance are sent with three decimals.
- The identification is read but not checked, so a wrong instrument is only noticed by its answers.
