# Logger Keithley 194

This driver reads one value per point from the Keithley 194 high speed voltmeter, a 4.5/3.5 digit voltmeter that
samples at up to 1 MS/s. The instrument calculates the reading from the samples of one sampling time: average, true
RMS, peaks, standard deviation, integral, or the difference or ratio of the two channels.

---

### Requirements:

- The instrument must be connected via **GPIB**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At run start the driver sets the GPIB end of line handling (`K2`) and the output format (`G1`: one ASCII reading
  without prefix and suffix).
- In configure the channel that is not used is set to the single external trigger, which disables it. Then the
  channel, function, sampling rate and time, range, filter, coupling and trigger delay are set, and the reading
  buffer is disabled.
- Each point sends the trigger and reads the reading. With the internal triggers the trigger starts the measurement;
  with an external or a slope trigger the read waits for the trigger until the timeout of 3 s.
- When leaving the branch the trigger is set back to continuous internal (`T26`).

---

### Parameters:

- **Function Mode**: `Average`, `True RMS`, `Pos. Peak`, `Neg. Peak`, `Peak-to-Peak`, `Standard Deviation`,
  `Integral`, `CH1 - CH2` or `CH1 / CH2`.
- **Channel**: `Channel 1`, `Channel 2` or `Composite CH1 and CH2`.
- **Sampling Rate in S/s**: sampling rate, rounded to an integer.
- **Sampling Time in s**: time over which the samples of one reading are taken.
- **Range**: `Auto`, `320 mV`, `3.2 V`, `32 V` or `200 V`.
- **Trigger**: continuous or single, internal (`int`), external (`ext`), or on the positive or negative slope of
  the signal.
- **Trigger Level (V)**: level of the slope triggers; shown only for them.
- **Filter**: `Off`, `500kHz` or `50kHz`.
- **Coupling**: `DC`, `AC` or `Ground`.
- **Delay in s**: delay between trigger and sampling.

---

### Measurement Output:

- One variable named after the function mode, in V, V^2 (`Integral`) or without unit (`CH1 / CH2`).

---

### Known limitations:

- The waveform capture mode is not supported.
