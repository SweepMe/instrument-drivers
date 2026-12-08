# Logger Keithley 199

This driver reads one value per point from the Keithley 199 digital multimeter: DC or AC voltage, DC or AC current,
or resistance. The readings are transmitted with 6.5 digits over GPIB.

---

### Requirements:

- The instrument must be connected via **GPIB**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At run start the driver sets the GPIB end of line handling (`K2`, `Y0`).
- In configure it sets the output format without prefix (`G1`), the mode, range, resolution and filter, and prepares
  a single trigger.
- Each point triggers a measurement with `X` and reads the value.
- When leaving the branch the trigger is set back to continuous (`T0`).

---

### Parameters:

- **Mode**: `Voltage DC`, `Voltage AC`, `Voltage AC (db)`, `Current DC`, `Current AC`, `Current AC (db)` or
  `Resistance`.
- **Range**: `Auto`, or a fixed range; each label gives the range for voltage, current and resistance.
- **Resolution**: displayed digits, `5.5 digits (default)` or `4.5 digits`. The readings over GPIB are not affected.
- **Filter**: `Off`, `Internal Filter` (settings depend on range and mode) or `Front Panel Filter` (a fixed number of
  samples is averaged).

---

### Measurement Output:

- One variable named after the selected mode, in V, A, Ohm, dbV or dbA.

---

### Known limitations:

- The scanner card is not supported.
- The single trigger is set with `T05`, as in earlier versions of the driver.
