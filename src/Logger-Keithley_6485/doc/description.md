# Logger Keithley 6485

This driver reads the current from the Keithley 6485 picoammeter at each point, with optional averaging, zero check
and zero correction.

---

### Requirements:

- The instrument must be connected via **RS-232 (COM)** or **GPIB**.
- COM port: 9600 baud, carriage return as terminator.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At run start the GUI values are checked and the instrument is reset (`*RST`).
- In configure the median and advanced filters are switched off, the averaging filter is set, then the integration
  time. With **Perform zero check**, a zero check is done in the 2 nA range, which acquires the offset correction
  value. Then zero correction, autozero and the range are set.
- Each point triggers a measurement with `READ?` and reads the current.

---

### Parameters:

- **Rate**: integration time `Fast` (0.1 PLC), `Medium` (1 PLC) or `Slow` (5 PLC).
- **Range**: `Auto`, or a fixed range from `2 nA` to `20 mA`.
- **Average**: number of readings averaged by the repeating averaging filter, 1 to 100; 1 switches the filter off.
- **Autozero**: corrects temperature drifts internally, but slows down the readings.
- **Perform zero check**: acquire the offset correction value in the 2 nA range at the start of the branch.
- **Use zero correction**: apply the offset correction that **Perform zero check** acquired.

---

### Measurement Output:

- **Current**: current in A. A current above a fixed range is returned as `+9.91e37`, and the display shows
  "OVERFLOW".

---

### Known limitations:

- A correction value acquired by hand at the instrument cannot be used, because the reset at run start clears it.
