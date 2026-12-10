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
- In configure it sets the frequency and the range, switches the zero correction off (`Z0`), so no baseline is
  subtracted from the readings, sets trigger, reading rate and the data format `G0` (prefix on, one reading). Then it
  selects the DC bias waveform (`W0`), sets ValueBias as DC bias voltage and switches the bias on (`N1`).
- With SweepMode `Voltage bias in V`, each sweep value is set as DC bias voltage, between -20 V and 20 V. The voltage
  is sent as first and default bias of the DC waveform (`V<v>,,,<v>,1`) in 1 mV steps; the instrument sets it in
  5 mV steps.
- Each point sets the one-shot trigger on talk (`T0,0`) and reads capacitance, conductance and DC bias from the A/D
  converter (`B0`). A reading whose prefix shows a zeroed reading, the series model or a disconnected test signal
  writes a debug message; a reading without capacitance, conductance and voltage stops the run.
- When leaving the branch the bias is switched off.

---

### Parameters:

- **SweepMode**: `None` or `Voltage bias in V`.
- **Frequency**: `1E9` measures at 1 MHz, every other value at 100 kHz (see Known limitations).
- **Integration**: the reading rate, `1000 /s`, `75 /s`, `18 /s`, `10 /s` or `1 /s`.
- **Range**: the capacitance range, `Auto`, `2pF`, `20pF`, `200pF`, `2nF` or `20nF`. The conductance range follows:
  2uS to 2mS at 100 kHz, 200uS to 20mS at 1 MHz. At 1 MHz `2pF` and `20nF` are not available. `20nF` uses the X10
  attenuator, which needs the Model 5904 input adapter.
- **Trigger**: `One-shot, talk`.
- **ValueTypeBias**, **ValueBias**: the DC bias voltage set in configure, between -20 V and 20 V.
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
- Autoranging cannot be used at the reading rates 75 /s and 1000 /s (manual 4.9.3); choose a fixed range there.
- The reading rate is sent as `SS<n>X` and the trigger setting as `TT0,0X`, with the command letter doubled, as in
  earlier versions of the driver. The trigger is set correctly (`T0,0X`) before each reading; whether the instrument
  applies the reading rate is not confirmed.
- Averaging is fixed to 1; the GUI has no Average field.
- Only the trigger mode `One-shot, talk` is supported.
- The filter command and the sweep waveforms of the instrument are not used.
