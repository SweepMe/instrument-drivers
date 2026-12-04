# SMU EA PS2000

This driver sets the voltage or the current of one output of an Elektro-Automatik PS 2000 B power supply, e.g. the
PS 2042-06B or the two-output PS 2342-10B, and measures voltage and current.

---

### Requirements:

- An EA PS 2000 B power supply connected via **COM** (USB virtual COM port, 115200 baud).
- The library `ea_psu_controller` is included in the driver folder (`libraries/libs_common`). The driver hands it
  the COM port opened by the SweepMe! port manager.

---

### Usage:

- At run start the selected output is switched to remote control, and name and serial number of the instrument are
  read. At the end of the run the output is switched back to local control.
- When the driver is configured, the source is set to 0 and the protection is set: the overcurrent protection when
  sourcing voltage, the overvoltage protection when sourcing current.
- The output is switched on when the driver's branch is entered and off when it is left.
- Each measurement point sets the sweep value, then measures current and voltage.

---

### Parameters:

- **SweepMode**: "Voltage in V" or "Current in A".
- **Channel**: the output, 1 or 2. Output 2 exists only on two-output models.
- **Compliance**: the overcurrent protection in A when sourcing voltage, the overvoltage protection in V when
  sourcing current.
- **RouteOut**: only "Front".

---

### Measurement Output:

- **Voltage** in V and **Current** in A, as measured by the instrument at the output.

---

### Known limitations:

- The library limits a set voltage to the nominal voltage and to the nominal power divided by the set current, and a
  set current to the nominal current and to the nominal power divided by the set voltage, without an error.
- Set values are sent as a percentage of the nominal value with a resolution of 1/25600.
- When it connects, the library sets the overvoltage and overcurrent protection of output 1 to the nominal values.
- Name and serial number are read but not checked, so a wrong instrument is only noticed by its answers.
