# LCRmeter Keithley 590

This driver measures capacitance, conductance and the DC bias voltage with the Keithley 590 C-V analyzer at 100 kHz
or 1 MHz. The DC bias voltage can be swept.

---

### Requirements:

- The instrument must be connected via **GPIB**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At run start the driver sends `RENX` to put the instrument into remote mode.
- In configure it sets the frequency, the range, switches the zero correction on (the instrument takes a reading and
  subtracts it from the following readings), sets trigger, reading rate and the data format `G0` (prefix on, one
  reading).
- With SweepMode `Voltage bias in V`, each sweep value is set as DC bias voltage, between -20 V and 20 V. The
  smallest step of the instrument is 5 mV.
- Each point sets the one-shot trigger on talk (`T0,0`) and reads capacitance, conductance and DC bias from the A/D
  converter (`B0`).
- When leaving the branch the bias and the zero correction are switched off.

---

### Parameters:

- **SweepMode**: `None` or `Voltage bias in V`.
- **Frequency**: `1E9` measures at 1 MHz, every other value at 100 kHz (see Known limitations).
- **Integration**: the reading rate, `1000 /s`, `75 /s`, `18 /s`, `10 /s` or `1 /s`.
- **Range**: `Auto`, `2pF`, `20pF`, `200pF`, `2nF` or `20nF` (see Known limitations).
- **Trigger**: `One-shot, talk`.
- **ValueTypeBias**, **ValueBias**: shown, but the bias value is not applied (see Known limitations).
- **Address**, **MyCrazyParameter**: shown in the Parameters box, not used by the driver.

---

### Measurement Output:

- **Capacitance** in F
- **Conductance** in S
- **Voltage bias** in V: the DC bias voltage measured by the instrument

The variables are not named R, X and Frequency, so the post-processing of the LCRmeter module (Z, phase, Cp, Rp, ...)
cannot be used with this driver.

---

### Known limitations:

- The Frequency field is compared with `1E8` (100 kHz) and `1E9` (1 MHz) instead of 1E5 and 1E6 Hz. Enter `1E9` to
  measure at 1 MHz; every other value, `1E6` included, measures at 100 kHz.
- Of the Range options only `Auto`, and `2nF` at 100 kHz, are known to the driver's range tables. Every other option
  stops the run in configure with "Range ... not available for frequency ...".
- The reading rate is sent as `SS<n>X` and the trigger setting as `TT0,0X`, with the command letter doubled, as in
  earlier versions of the driver. The trigger is set correctly (`T0,0X`) before each reading; whether the instrument
  applies the reading rate is not confirmed.
- The bias option of ValueTypeBias ends with a colon, so the condition that applies ValueBias in configure is never
  met: ValueBias is never set, and the driver never switches the bias on (`N1`), also not with SweepMode
  `Voltage bias in V`, which only sets the voltage. The bias is switched off (`N0`) when leaving the branch.
- Averaging is fixed to 1; the GUI has no Average field.
- Only the trigger mode `One-shot, talk` is supported.
- The filter command and the sweep waveforms of the instrument are not used.
